from typing import Any

from pydantic import BaseModel


class RoomResponse(BaseModel):
    id: str
    name: str
    room_type: str | None = None
    area_m2: float
    perimeter_m: float
    polygon: list[dict[str, float]]


class GeometryValidationResponse(BaseModel):
    valid: bool
    errors: list[str]
    warnings: list[str]


class DetectRoomsResponse(BaseModel):
    project_id: str
    rooms: list[RoomResponse]
    geometry_validation: GeometryValidationResponse


class HealthResponse(BaseModel):
    status: str


class DesignResponse(BaseModel):
    project_id: str
    room_id: str
    status: str
    room: dict[str, Any]
    design_brief: dict[str, Any]
    retrieval: dict[str, Any]
    layout: dict[str, Any]
    visualization: dict[str, Any]
    warnings: list[str]
    limitations: list[str]
