import logging
from pathlib import Path
from typing import Any

from shapely.geometry import mapping

from backend.config import PROJECT_ROOT, RESULTS_DIR, VISUALIZATIONS_DIR
from backend.services.store import Project
from backend.services.visualization import generate_visualization
from src.geometry.validator import GeometryValidator
from src.pipeline import ArchAIPipeline


logger = logging.getLogger(__name__)


def create_pipeline(validator: GeometryValidator) -> ArchAIPipeline:
    return ArchAIPipeline(
        project_root=PROJECT_ROOT,
        geometry_validator=validator,
    )


def _unique_warnings(values: list[str]) -> list[str]:
    return list(dict.fromkeys(value for value in values if value))


def generate_design(
    project: Project,
    room_id: str,
    prompt: str,
) -> tuple[dict[str, Any], Path | None, Path | None]:
    geometry = project.geometry
    validator = GeometryValidator(
        normalized_geometry=geometry.normalized,
        original_geometry=geometry.original_for_validator,
        spatial_geometry=geometry.spatial,
    )
    pipeline = create_pipeline(validator)

    analysis = pipeline.analyze_request(prompt, room_id)
    layout_result = pipeline.generate_seating_layout(
        room_id=room_id,
        design_brief=analysis["design_brief"],
        retrieval_result=analysis["retrieval"],
    )
    design_brief = analysis["design_brief"]
    retrieval = analysis["retrieval"]
    room = next(item for item in project.rooms if item["id"] == room_id)

    layout = {
        "status": layout_result["status"],
        "reason": layout_result.get("reason"),
        "selected_count": layout_result.get("selected_count", 0),
        "requested_count": layout_result.get("requested_count"),
        "seating_capacity_defaulted": layout_result.get(
            "seating_capacity_defaulted",
            False,
        ),
        "candidate_summary": layout_result.get("candidate_summary", {}),
        "furniture": [
            {
                "id": item["id"],
                "product_id": item["product_id"],
                "name": item["name"],
                "article_code": item.get("article_code"),
                "size_index": item.get("size_index"),
                "center": {
                    "x": item["center"][0],
                    "y": item["center"][1],
                },
                "rotation_deg": item["rotation_deg"],
                "footprint": mapping(item["footprint"]),
            }
            for item in layout_result.get("selected_placements", [])
        ],
        "validation": layout_result.get("final_validation"),
    }

    validation = layout.get("validation") or {}
    warnings = list(validation.get("warnings", []))
    warnings.extend(validation.get("review_required", []))
    warnings.extend(
        item.get("reason", "")
        for item in retrieval.get("unavailable_requirements", [])
    )
    warnings.extend(
        item.get("reason", "")
        for item in retrieval.get("review_required", [])
    )
    warnings.extend(
        item.get("reason", "")
        for item in retrieval.get("unclassified_preferences", [])
    )
    if layout["seating_capacity_defaulted"]:
        warnings.append(
            "Your prompt did not specify a seating capacity; the current MVP "
            "used its default of four chairs."
        )

    limitations = [
        "Only the existing four-chair seating arrangement is implemented.",
        "Furniture placement is geometrically validated, but room styling is not.",
        "AI visualization is illustrative and does not guarantee exact furniture positioning.",
    ]

    result: dict[str, Any] = {
        "project_id": project.project_id,
        "room_id": room_id,
        "status": layout_result["status"],
        "room": {
            "id": room["id"],
            "name": room["name"],
            "room_type": room.get("room_type"),
            "area_m2": room["area_m2"],
        },
        "design_brief": design_brief,
        "retrieval": retrieval,
        "layout": layout,
        "visualization": {
            "status": "not_generated",
            "reason": "A valid layout is required before image generation.",
        },
        "warnings": _unique_warnings(warnings),
        "limitations": limitations,
    }

    if layout_result["status"] != "accepted":
        result["error"] = layout_result.get("reason") or (
            "The requested layout could not be generated and validated."
        )
        logger.info(
            "Design requires review for project %s, room %s: %s",
            project.project_id,
            room_id,
            result["error"],
        )
        return result, None, None

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    VISUALIZATIONS_DIR.mkdir(parents=True, exist_ok=True)
    layout_path = RESULTS_DIR / f"{project.project_id}.json"
    pipeline.export_layout(
        layout_result=layout_result,
        design_brief=design_brief,
        output_path=layout_path,
    )
    logger.info(
        "Exported design layout for project %s to %s",
        project.project_id,
        layout_path,
    )

    image_path = VISUALIZATIONS_DIR / f"{project.project_id}.png"
    image_result = generate_visualization(
        design_brief=design_brief,
        layout_result=layout_result,
        room_polygon=validator.get_room_geometry(room_id)["polygon"],
        output_path=image_path,
    )
    if image_result["status"] != "generated":
        image_path = None
        result["warnings"] = _unique_warnings(
            result["warnings"] + [image_result["reason"]]
        )

    result["visualization"] = image_result
    result["layout"]["exported"] = True
    return result, layout_path, image_path
