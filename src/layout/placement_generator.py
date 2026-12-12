
from shapely import affinity


class PlacementGenerator:

    def __init__(
        self,
        validator,
        footprint_builder,
        grid_step_m=0.25,
        door_clearance_m=0.8,
        obstacle_clearance_m=0.15,
        wall_clearance_m=0.10
    ):
        if grid_step_m <= 0:
            raise ValueError("Grid step must be positive.")

        self.validator = validator
        self.builder = footprint_builder
        self.grid_step_m = grid_step_m
        self.door_clearance_m = door_clearance_m
        self.obstacle_clearance_m = obstacle_clearance_m
        self.wall_clearance_m = wall_clearance_m

    def generate_candidates(
        self,
        room_id,
        product,
        rotations=(0, 90)
    ):
        context = self.validator.get_room_geometry(room_id)
        min_x, min_y, max_x, max_y = context["polygon"].bounds

        candidates = []
        rejected = []

        verified_options = self.builder.get_verified_size_options(
            product
        )

        if not verified_options:
            return {
                "status": "requires_review",
                "candidates": [],
                "rejected_count": 0,
                "reason": "No verified product dimensions."
            }

        for option in verified_options:

            for x in self._positions(min_x, max_x):
                for y in self._positions(min_y, max_y):

                    for rotation in rotations:

                        result = self.builder.build(
                            product,
                            center_x_m=x,
                            center_y_m=y,
                            size_index=option["size_index"],
                            rotation_deg=rotation
                        )

                        if result.get("status") != "verified":
                            continue

                        footprint = result["footprint"]

                        validation = self.validator.validate_placement(
                            room_id=room_id,
                            footprint=footprint,
                            door_clearance_m=self.door_clearance_m,
                            obstacle_clearance_m=self.obstacle_clearance_m,
                            wall_clearance_m=self.wall_clearance_m
                        )

                        if validation["status"] == "accepted":
                            candidates.append({
                                "id": product.get("product_id"),
                                "name": product.get("name"),
                                "article_code": product.get("article_code"),
                                "size_index": option["size_index"],
                                "center": (x, y),
                                "rotation_deg": rotation,
                                "footprint": footprint,
                                "validation": validation
                            })
                        else:
                            rejected.append({
                                "center": (x, y),
                                "rotation_deg": rotation,
                                "reasons": (
                                    validation["reasons"]
                                    + validation["review_required"]
                                )
                            })

        return {
            "status": "completed",
            "candidates": candidates,
            "rejected_count": len(rejected),
            "reason": None
        }

    def _positions(self, minimum, maximum):
        count = int((maximum - minimum) / self.grid_step_m)

        return [
            round(minimum + i * self.grid_step_m, 4)
            for i in range(count + 1)
        ]
