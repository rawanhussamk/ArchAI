
import json

from shapely.geometry import Polygon, Point, LineString, box
from shapely import affinity


class GeometryValidator:

    def __init__(
        self,
        normalized_geometry_path=None,
        original_geometry_path=None,
        spatial_geometry_path=None,
        *,
        normalized_geometry=None,
        original_geometry=None,
        spatial_geometry=None
    ):

        self.normalized = (
            normalized_geometry
            if normalized_geometry is not None
            else self._load_json(normalized_geometry_path)
        )
        self.original = (
            original_geometry
            if original_geometry is not None
            else self._load_json(original_geometry_path)
        )
        self.spatial = (
            spatial_geometry
            if spatial_geometry is not None
            else self._load_json(spatial_geometry_path)
        )

        rooms = self.normalized["rooms"]

        if isinstance(rooms, list):
            self.rooms = {
                room["id"]: room for room in rooms
            }
        else:
            self.rooms = rooms

        self.columns = {
            item["id"]: item
            for item in self.original["structural_elements"].get(
                "columns", []
            )
        }

        self.doors = {
            item["id"]: item
            for item in self.original["structural_elements"].get(
                "doors", []
            )
        }

        self.spatial_rooms = self.spatial.get("rooms", {})

    # --------------------------------------------------
    # LOAD DATA
    # --------------------------------------------------

    @staticmethod
    def _load_json(path):

        if path is None:
            raise ValueError(
                "Provide either a geometry object or a JSON file path."
            )

        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)

    # --------------------------------------------------
    # ROOM GEOMETRY
    # --------------------------------------------------

    @staticmethod
    def _make_polygon(points):

        coordinates = [
            (point["x"], point["y"])
            if isinstance(point, dict)
            else tuple(point)
            for point in points
        ]

        polygon = Polygon(coordinates)

        if polygon.is_empty or not polygon.is_valid:
            raise ValueError("Invalid room polygon.")

        return polygon

    def get_room_geometry(self, room_id):

        if room_id not in self.rooms:
            raise KeyError(f"Unknown room: {room_id}")

        room = self.rooms[room_id]
        room_polygon = self._make_polygon(room["polygon"])

        spatial_room = self.spatial_rooms.get(room_id, {})

        obstacle_ids = {
            item["id"]
            for item in spatial_room.get("obstacles", [])
        }

        door_ids = {
            item["id"]
            for item in spatial_room.get("doors", [])
        }

        obstacles = {}

        for column_id in obstacle_ids:

            column = self.columns.get(column_id)

            if column is None:
                continue

            center = column.get("centroid")
            radius = column.get("radius_m")

            if not center or not isinstance(radius, (int, float)):
                continue

            if radius <= 0:
                continue

            center_point = Point(
                center["x"] / 1000,
                center["y"] / 1000
            )

            circle = center_point.buffer(radius)
            clipped_circle = circle.intersection(room_polygon)

            if not clipped_circle.is_empty:
                obstacles[column_id] = clipped_circle

        doors = {}

        for door_id in door_ids:

            door = self.doors.get(door_id)

            if door is None:
                continue

            start = door.get("start")
            end = door.get("end")

            if not start or not end:
                continue

            opening = LineString([
                (start["x"] / 1000, start["y"] / 1000),
                (end["x"] / 1000, end["y"] / 1000)
            ])

            doors[door_id] = opening

        return {
            "room_id": room_id,
            "polygon": room_polygon,
            "obstacles": obstacles,
            "doors": doors,
            "windows_detected": bool(
                spatial_room.get("windows", [])
            )
        }

    # --------------------------------------------------
    # FURNITURE FOOTPRINTS
    # --------------------------------------------------

    @staticmethod
    def rectangular_footprint(
        center_x_m,
        center_y_m,
        length_m,
        depth_m,
        rotation_deg=0
    ):

        if length_m <= 0 or depth_m <= 0:
            raise ValueError("Furniture dimensions must be positive.")

        footprint = box(
            center_x_m - length_m / 2,
            center_y_m - depth_m / 2,
            center_x_m + length_m / 2,
            center_y_m + depth_m / 2
        )

        return affinity.rotate(
            footprint,
            rotation_deg,
            origin=(center_x_m, center_y_m)
        )

    @staticmethod
    def circular_footprint(
        center_x_m,
        center_y_m,
        diameter_m
    ):

        if diameter_m <= 0:
            raise ValueError("Diameter must be positive.")

        return Point(
            center_x_m,
            center_y_m
        ).buffer(diameter_m / 2)

    # --------------------------------------------------
    # INDIVIDUAL FURNITURE VALIDATION
    # --------------------------------------------------

    def validate_placement(
        self,
        room_id,
        footprint,
        door_clearance_m=None,
        obstacle_clearance_m=None,
        wall_clearance_m=None
    ):

        context = self.get_room_geometry(room_id)
        room_polygon = context["polygon"]

        rejected_reasons = []
        review_reasons = []
        warnings = []

        if footprint is None or footprint.is_empty or not footprint.is_valid:

            rejected_reasons.append(
                "Invalid furniture footprint."
            )

        else:

            if not room_polygon.covers(footprint):

                rejected_reasons.append(
                    "Furniture extends outside the room boundary."
                )

            for obstacle_id, obstacle in context["obstacles"].items():

                if footprint.intersects(obstacle):

                    rejected_reasons.append(
                        f"Furniture intersects obstacle: {obstacle_id}."
                    )

                elif obstacle_clearance_m is not None:

                    if obstacle_clearance_m < 0:
                        raise ValueError(
                            "Obstacle clearance cannot be negative."
                        )

                    if footprint.distance(obstacle) < obstacle_clearance_m:

                        rejected_reasons.append(
                            f"Furniture violates clearance from obstacle: "
                            f"{obstacle_id}."
                        )

            if door_clearance_m is not None:

                if door_clearance_m < 0:
                    raise ValueError(
                        "Door clearance cannot be negative."
                    )

                for door_id, opening in context["doors"].items():

                    clearance_zone = opening.buffer(
                        door_clearance_m
                    ).intersection(room_polygon)

                    if footprint.intersects(clearance_zone):

                        rejected_reasons.append(
                            f"Furniture conflicts with door clearance: "
                            f"{door_id}."
                        )

            elif context["doors"]:

                review_reasons.append(
                    "Door clearance was not evaluated because "
                    "no clearance requirement was supplied."
                )

            if wall_clearance_m is not None:

                if wall_clearance_m < 0:
                    raise ValueError(
                        "Wall clearance cannot be negative."
                    )

                wall_distance = footprint.distance(
                    room_polygon.boundary
                )

                if wall_distance < wall_clearance_m:

                    rejected_reasons.append(
                        "Furniture violates the required wall clearance."
                    )

            if not context["windows_detected"]:

                warnings.append(
                    "No window geometry was detected; "
                    "window-related placement constraints are unverified."
                )

        if rejected_reasons:
            status = "rejected"

        elif review_reasons:
            status = "requires_review"

        else:
            status = "accepted"

        return {
            "room_id": room_id,
            "status": status,
            "reasons": rejected_reasons,
            "review_required": review_reasons,
            "warnings": warnings
        }

    # --------------------------------------------------
    # FURNITURE-TO-FURNITURE COLLISION VALIDATION
    # --------------------------------------------------

    @staticmethod
    def validate_furniture_collisions(
        furniture_placements,
        minimum_clearance_m=0
    ):

        if minimum_clearance_m < 0:
            raise ValueError(
                "Furniture clearance cannot be negative."
            )

        collisions = []
        clearance_violations = []

        for i, first in enumerate(furniture_placements):

            for second in furniture_placements[i + 1:]:

                first_id = first["id"]
                second_id = second["id"]

                first_footprint = first["footprint"]
                second_footprint = second["footprint"]

                if first_footprint.intersects(second_footprint):

                    overlap = first_footprint.intersection(
                        second_footprint
                    )

                    collisions.append({
                        "furniture_1": first_id,
                        "furniture_2": second_id,
                        "overlap_area_m2": round(
                            overlap.area,
                            4
                        )
                    })

                elif (
                    first_footprint.distance(second_footprint)
                    < minimum_clearance_m
                ):

                    clearance_violations.append({
                        "furniture_1": first_id,
                        "furniture_2": second_id,
                        "actual_clearance_m": round(
                            first_footprint.distance(second_footprint),
                            4
                        ),
                        "required_clearance_m": minimum_clearance_m
                    })

        if collisions:
            status = "rejected"

        elif clearance_violations:
            status = "requires_adjustment"

        else:
            status = "accepted"

        return {
            "status": status,
            "collisions": collisions,
            "clearance_violations": clearance_violations
        }

    # --------------------------------------------------
    # COMPLETE LAYOUT VALIDATION
    # --------------------------------------------------

    def validate_layout(
        self,
        room_id,
        furniture_placements,
        door_clearance_m=None,
        obstacle_clearance_m=None,
        wall_clearance_m=None,
        furniture_clearance_m=None
    ):

        placement_results = []
        reasons = []
        review_required = []
        warnings = []

        for item in furniture_placements:

            result = self.validate_placement(
                room_id=room_id,
                footprint=item["footprint"],
                door_clearance_m=door_clearance_m,
                obstacle_clearance_m=obstacle_clearance_m,
                wall_clearance_m=wall_clearance_m
            )

            result["furniture_id"] = item["id"]
            placement_results.append(result)

            reasons.extend(result["reasons"])
            review_required.extend(result["review_required"])
            warnings.extend(result["warnings"])

        collision_result = self.validate_furniture_collisions(
            furniture_placements=furniture_placements,
            minimum_clearance_m=(
                furniture_clearance_m
                if furniture_clearance_m is not None
                else 0
            )
        )

        if collision_result["status"] == "rejected":
            status = "rejected"

        elif any(
            result["status"] == "rejected"
            for result in placement_results
        ):
            status = "rejected"

        elif review_required:
            status = "requires_review"

        elif collision_result["status"] == "requires_adjustment":
            status = "requires_adjustment"

        else:
            status = "accepted"

        return {
            "room_id": room_id,
            "status": status,
            "placement_results": placement_results,
            "reasons": reasons,
            "review_required": review_required,
            "warnings": warnings,
            "furniture_collisions": collision_result["collisions"],
            "clearance_violations": collision_result[
                "clearance_violations"
            ]
        }
