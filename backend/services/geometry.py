import math
from dataclasses import dataclass
from typing import Any

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union


class GeometryInputError(ValueError):
    """Raised when an uploaded floorplan cannot be processed safely."""


@dataclass
class ProcessedGeometry:
    normalized: dict[str, Any]
    original_for_validator: dict[str, Any]
    spatial: dict[str, Any]


def _coordinate_scale(data: dict[str, Any]) -> float:
    units = data.get("units")
    unit_name = units.get("name") if isinstance(units, dict) else None
    unit_name = unit_name or data.get("coordinate_unit")

    if not isinstance(unit_name, str):
        raise GeometryInputError(
            "Floorplan must declare coordinate units as millimeters or meters."
        )

    normalized_unit = unit_name.strip().lower()
    if normalized_unit in {"mm", "millimeter", "millimeters", "millimetre", "millimetres"}:
        return 0.001
    if normalized_unit in {"m", "meter", "meters", "metre", "metres"}:
        return 1.0
    raise GeometryInputError(
        f"Unsupported floorplan coordinate unit: {unit_name}."
    )


def _point(value: Any, scale: float, context: str) -> dict[str, float]:
    if not isinstance(value, dict) or "x" not in value or "y" not in value:
        raise GeometryInputError(f"{context} must contain numeric x and y values.")

    x, y = value["x"], value["y"]
    if (
        isinstance(x, bool)
        or isinstance(y, bool)
        or not isinstance(x, (int, float))
        or not isinstance(y, (int, float))
        or not math.isfinite(x)
        or not math.isfinite(y)
    ):
        raise GeometryInputError(f"{context} must contain finite numeric x and y values.")

    return {"x": float(x) * scale, "y": float(y) * scale}


def _collection(structural: dict[str, Any], category: str) -> list[dict[str, Any]]:
    items = structural.get(category, [])
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise GeometryInputError(
            f"structural_elements.{category} must be a list of objects."
        )
    return items


def process_floorplan(data: Any) -> ProcessedGeometry:
    """Apply the ingestion and spatial processing steps from notebooks 01 and 02."""
    if not isinstance(data, dict):
        raise GeometryInputError("Floorplan JSON must contain an object.")

    if not isinstance(data.get("rooms"), list) or not data["rooms"]:
        raise GeometryInputError("Floorplan must contain a non-empty rooms list.")

    structural = data.get("structural_elements")
    if not isinstance(structural, dict):
        raise GeometryInputError("Floorplan must contain structural_elements.")

    scale = _coordinate_scale(data)
    source_rooms = data["rooms"]
    room_ids: set[str] = set()
    normalized_rooms: list[dict[str, Any]] = []
    room_polygons: dict[str, Polygon] = {}
    warnings: list[str] = []

    for index, room in enumerate(source_rooms):
        if not isinstance(room, dict):
            raise GeometryInputError(f"rooms[{index}] must be an object.")

        room_id = room.get("id")
        if not isinstance(room_id, str) or not room_id.strip() or len(room_id) > 120:
            raise GeometryInputError(f"rooms[{index}] must have a valid string id.")
        if room_id in room_ids:
            raise GeometryInputError(f"Duplicate room id: {room_id}.")
        room_ids.add(room_id)

        source_polygon = room.get("polygon")
        if not isinstance(source_polygon, list) or len(source_polygon) < 3:
            raise GeometryInputError(f"{room_id}: polygon must contain at least 3 points.")
        points = [
            _point(point, scale, f"{room_id}.polygon[{point_index}]")
            for point_index, point in enumerate(source_polygon)
        ]
        polygon = Polygon([(point["x"], point["y"]) for point in points])
        if polygon.is_empty or not polygon.is_valid or polygon.area <= 0:
            raise GeometryInputError(f"{room_id}: room polygon is invalid.")

        centroid = _point(room["centroid"], scale, f"{room_id}.centroid") if room.get("centroid") else {
            "x": polygon.centroid.x,
            "y": polygon.centroid.y,
        }
        label_point = _point(room["label_point"], scale, f"{room_id}.label_point") if room.get("label_point") else centroid
        min_x, min_y, max_x, max_y = polygon.bounds
        normalized_room = dict(room)
        normalized_room.update({
            "id": room_id,
            "name": str(room.get("name") or f"Room {index + 1}"),
            "centroid": centroid,
            "label_point": label_point,
            "polygon": points,
            "area_m2": round(polygon.area, 6),
            "perimeter_m": float(polygon.length),
            "bounding_dimensions_m": {
                "width": max_x - min_x,
                "length": max_y - min_y,
            },
        })
        normalized_rooms.append(normalized_room)
        room_polygons[room_id] = polygon

        if not room.get("is_approved", True):
            warnings.append(f"{room_id}: Room is not approved.")

    normalized_structural: dict[str, list[dict[str, Any]]] = {}
    for category in ("walls", "columns", "windows", "doors"):
        normalized_structural[category] = _collection(structural, category)

    normalized_walls: list[dict[str, Any]] = []
    for index, wall in enumerate(normalized_structural["walls"]):
        wall_id = wall.get("id") or f"wall_{index + 1}"
        start = _point(wall.get("start"), scale, f"{wall_id}.start")
        end = _point(wall.get("end"), scale, f"{wall_id}.end")
        measured_length = math.dist(
            (start["x"], start["y"]),
            (end["x"], end["y"]),
        )
        declared_length = wall.get("length_m")
        if declared_length is not None and (
            isinstance(declared_length, bool)
            or not isinstance(declared_length, (int, float))
            or not math.isfinite(declared_length)
            or not math.isclose(measured_length, declared_length, abs_tol=0.01)
        ):
            raise GeometryInputError(f"{wall_id}: wall length does not match its endpoints.")
        normalized_walls.append({
            **wall,
            "id": wall_id,
            "start": start,
            "end": end,
            "length_m": measured_length,
        })

    normalized_columns: list[dict[str, Any]] = []
    for index, column in enumerate(normalized_structural["columns"]):
        column_id = column.get("id") or f"column_{index + 1}"
        radius = column.get("radius_m")
        if (
            isinstance(radius, bool)
            or not isinstance(radius, (int, float))
            or not math.isfinite(radius)
            or radius <= 0
        ):
            raise GeometryInputError(f"{column_id}: radius_m must be a positive number.")
        center = _point(column.get("centroid"), scale, f"{column_id}.centroid")
        column_polygon = column.get("polygon", [])
        if not isinstance(column_polygon, list):
            raise GeometryInputError(f"{column_id}.polygon must be a list.")
        normalized_columns.append({
            **column,
            "id": column_id,
            "centroid": center,
            "radius_m": float(radius),
            "polygon": [
                _point(point, scale, f"{column_id}.polygon[{point_index}]")
                for point_index, point in enumerate(column_polygon)
            ],
        })

    normalized_doors: list[dict[str, Any]] = []
    for index, door in enumerate(normalized_structural["doors"]):
        door_id = door.get("id") or f"door_{index + 1}"
        start = _point(door.get("start"), scale, f"{door_id}.start")
        end = _point(door.get("end"), scale, f"{door_id}.end")
        width = door.get("width_m")
        if (
            isinstance(width, bool)
            or not isinstance(width, (int, float))
            or not math.isfinite(width)
            or width <= 0
        ):
            raise GeometryInputError(f"{door_id}: width_m must be a positive number.")
        connected_rooms = door.get("connected_rooms", [])
        if not isinstance(connected_rooms, list) or any(
            not isinstance(room_id, str) or room_id not in room_ids
            for room_id in connected_rooms
        ):
            raise GeometryInputError(f"{door_id}: connected_rooms contains an unknown room.")
        normalized_doors.append({
            **door,
            "id": door_id,
            "start": start,
            "end": end,
            "center": _point(door["center"], scale, f"{door_id}.center")
            if door.get("center")
            else {
                "x": (start["x"] + end["x"]) / 2,
                "y": (start["y"] + end["y"]) / 2,
            },
            "width_m": float(width),
            "connected_rooms": connected_rooms,
        })

    normalized_windows: list[dict[str, Any]] = []
    for index, window in enumerate(normalized_structural["windows"]):
        window_id = window.get("id") or f"window_{index + 1}"
        connected_rooms = window.get("connected_rooms", [])
        if not isinstance(connected_rooms, list) or any(
            not isinstance(room_id, str) or room_id not in room_ids
            for room_id in connected_rooms
        ):
            raise GeometryInputError(f"{window_id}: connected_rooms contains an unknown room.")
        normalized_window = dict(window, id=window_id, connected_rooms=connected_rooms)
        for field in ("start", "end", "center"):
            if field in window:
                normalized_window[field] = _point(
                    window[field],
                    scale,
                    f"{window_id}.{field}",
                )
        normalized_windows.append(normalized_window)

    spatial_rooms: dict[str, dict[str, Any]] = {}
    column_shapes = {
        column["id"]: Point(
            column["centroid"]["x"],
            column["centroid"]["y"],
        ).buffer(column["radius_m"])
        for column in normalized_columns
    }
    for room_id, polygon in room_polygons.items():
        clipped_obstacles = {}
        for column_id, obstacle in column_shapes.items():
            clipped = polygon.intersection(obstacle)
            if clipped.area > 1e-6:
                clipped_obstacles[column_id] = clipped
        obstacle_union = (
            unary_union(list(clipped_obstacles.values()))
            if clipped_obstacles
            else None
        )
        usable_polygon = (
            polygon.difference(obstacle_union)
            if obstacle_union is not None
            else polygon
        )
        obstacles = [{"id": column_id} for column_id in clipped_obstacles]
        doors = [
            {"id": door["id"]}
            for door in normalized_doors
            if room_id in door["connected_rooms"]
        ]
        windows = [
            {"id": window["id"]}
            for window in normalized_windows
            if room_id in window["connected_rooms"]
        ]
        spatial_rooms[room_id] = {
            "original_area_m2": polygon.area,
            "usable_area_m2": usable_polygon.area,
            "polygon": [
                {"x": x, "y": y}
                for x, y in list(polygon.exterior.coords)[:-1]
            ],
            "obstacles": obstacles,
            "doors": doors,
            "windows": windows,
        }

    normalized = {
        "schema_version": "1.0.0",
        "source_file": None,
        "coordinate_unit": "meters",
        "rooms": normalized_rooms,
        "structural_elements": {
            "walls": normalized_walls,
            "columns": normalized_columns,
            "windows": normalized_windows,
            "doors": normalized_doors,
        },
        "validation": {
            "valid": True,
            "errors": [],
            "warnings": warnings,
        },
    }

    original_for_validator = {
        "structural_elements": {
            "columns": [
                {
                    **column,
                    "centroid": {
                        "x": column["centroid"]["x"] * 1000,
                        "y": column["centroid"]["y"] * 1000,
                    },
                }
                for column in normalized_columns
            ],
            "doors": [
                {
                    **door,
                    "start": {
                        "x": door["start"]["x"] * 1000,
                        "y": door["start"]["y"] * 1000,
                    },
                    "end": {
                        "x": door["end"]["x"] * 1000,
                        "y": door["end"]["y"] * 1000,
                    },
                }
                for door in normalized_doors
            ],
        },
    }
    spatial = {
        "coordinate_unit": "meters",
        "rooms": spatial_rooms,
    }
    return ProcessedGeometry(
        normalized=normalized,
        original_for_validator=original_for_validator,
        spatial=spatial,
    )
