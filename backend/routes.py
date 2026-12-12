import json
import logging
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from groq import APIError

from backend.config import MAX_UPLOAD_BYTES
from backend.schemas import (
    DetectRoomsResponse,
    DesignResponse,
    HealthResponse,
)
from backend.services.design import generate_design
from backend.services.geometry import GeometryInputError, process_floorplan
from backend.services.store import ProjectStore


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


def _store(request: Request) -> ProjectStore:
    return request.app.state.project_store


def _get_project(request: Request, project_id: UUID):
    project = _store(request).get(str(project_id))
    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found. Upload a floorplan to create a project.",
        )
    return project


@router.get("/health", response_model=HealthResponse)
def health():
    return {"status": "ok"}


@router.post("/rooms/detect", response_model=DetectRoomsResponse)
def detect_rooms(request: Request, file: UploadFile = File(...)):
    contents = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(contents) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Floorplan upload exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit.",
        )
    try:
        uploaded_data = json.loads(contents.decode("utf-8-sig"))
    except UnicodeDecodeError as error:
        raise HTTPException(
            status_code=400,
            detail="Floorplan must be a UTF-8 encoded JSON file.",
        ) from error
    except json.JSONDecodeError as error:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid JSON at line {error.lineno}, column {error.colno}.",
        ) from error

    try:
        geometry = process_floorplan(uploaded_data)
    except GeometryInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    project = _store(request).create(geometry)
    rooms = [
        {
            "id": room["id"],
            "name": room["name"],
            "room_type": room.get("room_type"),
            "area_m2": room["area_m2"],
            "perimeter_m": room["perimeter_m"],
            "polygon": room["polygon"],
        }
        for room in project.rooms
    ]
    logger.info(
        "Detected %d rooms in uploaded project %s",
        len(rooms),
        project.project_id,
    )
    return {
        "project_id": project.project_id,
        "rooms": rooms,
        "geometry_validation": geometry.normalized["validation"],
    }


@router.post("/design", response_model=DesignResponse)
def create_design(
    request: Request,
    project_id: UUID = Form(...),
    room_id: str = Form(...),
    prompt: str = Form(...),
):
    project = _get_project(request, project_id)
    prompt = prompt.strip()
    if not prompt:
        raise HTTPException(status_code=422, detail="A design prompt is required.")
    if len(prompt) > 4000:
        raise HTTPException(
            status_code=422,
            detail="Design prompt must not exceed 4000 characters.",
        )
    if not any(room["id"] == room_id for room in project.rooms):
        raise HTTPException(status_code=422, detail="Selected room is not in this project.")

    if (
        project.result is not None
        and project.design_prompt == prompt
        and project.result.get("room_id") == room_id
    ):
        logger.info("Returning cached design for project %s", project.project_id)
        return project.result

    try:
        result, layout_path, image_path = generate_design(project, room_id, prompt)
    except FileNotFoundError as error:
        logger.exception("ArchAI catalogue or pipeline data is missing.")
        raise HTTPException(
            status_code=503,
            detail="The design pipeline is not fully configured. Check catalogue data.",
        ) from error
    except APIError as error:
        logger.exception("Groq prompt interpretation failed.")
        raise HTTPException(
            status_code=502,
            detail="The prompt interpretation service failed. Please retry later.",
        ) from error
    except ValueError as error:
        if "GROQ_API_KEY" in str(error):
            logger.error("GROQ_API_KEY is not configured.")
            raise HTTPException(
                status_code=503,
                detail="Prompt interpretation is not configured on the backend.",
            ) from error
        logger.exception("The design pipeline rejected the request.")
        raise HTTPException(status_code=422, detail=str(error)) from error
    except OSError as error:
        logger.exception("Failed to export the generated layout.")
        raise HTTPException(
            status_code=500,
            detail="The generated layout could not be saved.",
        ) from error

    _store(request).save_result(
        project=project,
        result=result,
        design_prompt=prompt,
        layout_path=layout_path,
        image_path=image_path,
    )
    if result["status"] != "accepted":
        raise HTTPException(
            status_code=422,
            detail={
                "message": result.get("error", "Design needs review."),
                "result": result,
            },
        )
    return result


@router.get("/results/{project_id}")
def get_result(request: Request, project_id: UUID):
    project = _get_project(request, project_id)
    if project.result is None:
        raise HTTPException(
            status_code=404,
            detail="No design has been generated for this project.",
        )
    return project.result


@router.get("/results/{project_id}/image")
def get_result_image(request: Request, project_id: UUID):
    project = _get_project(request, project_id)
    image_path: Path | None = project.image_path
    if image_path is None or not image_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="No generated visualization is available for this project.",
        )
    return FileResponse(image_path, media_type="image/png")
