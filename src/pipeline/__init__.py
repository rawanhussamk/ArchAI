
from pathlib import Path

from src.prompt.understanding import interpret_design_prompt
from src.catalogue.retrieval import CatalogueRetriever
from src.catalogue.brief_retrieval import DesignBriefRetriever
from src.geometry.validator import GeometryValidator
from src.geometry.furniture_footprint import FurnitureFootprintBuilder
from src.layout.placement_generator import PlacementGenerator


class ArchAIPipeline:

    def __init__(
        self,
        project_root=None,
        catalogue_path=None,
        geometry_validator=None
    ):

        # 1. Locate project
        if project_root is None:
            project_root = Path(__file__).resolve().parents[2]

        self.project_root = Path(project_root).resolve()

        data_path = self.project_root / "data" / "processed"

        # 2. Set catalogue path
        if catalogue_path is None:
            catalogue_path = (
                data_path / "furniture_catalogue_candidate.json"
            )

        self.catalogue_path = Path(catalogue_path)

        if not self.catalogue_path.exists():
            raise FileNotFoundError(
                f"Catalogue not found: {self.catalogue_path}"
            )

        # 3. Initialize catalogue retrieval
        self.catalogue_retriever = CatalogueRetriever(
            catalogue_path=self.catalogue_path
        )

        self.brief_retriever = DesignBriefRetriever(
            retriever=self.catalogue_retriever
        )

        # 4. Initialize geometry validator
        self.validator = geometry_validator or GeometryValidator(
            normalized_geometry_path=data_path / "normalized_geometry.json",
            original_geometry_path=(
                self.project_root
                / "data"
                / "geometry"
                / "sample_floorplan.json"
            ),
            spatial_geometry_path=data_path / "spatial_geometry.json"
        )

        # 5. Initialize footprint builder
        self.footprint_builder = FurnitureFootprintBuilder()

        # 6. Initialize placement generator
        self.placement_generator = PlacementGenerator(
            validator=self.validator,
            footprint_builder=self.footprint_builder
        )

    # --------------------------------------------------
    # STAGE 1: UNDERSTAND REQUEST AND RETRIEVE PRODUCTS
    # --------------------------------------------------

    def analyze_request(self, user_prompt, room_id):

        room_context = self.validator.get_room_geometry(room_id)

        design_brief = interpret_design_prompt(user_prompt)

        retrieval_result = self.brief_retriever.retrieve(
            design_brief
        )

        return {
            "project": "ArchAI",
            "room_id": room_id,
            "room_area_m2": round(
                room_context["polygon"].area, 2
            ),
            "design_brief": design_brief,
            "retrieval": retrieval_result,
            "status": "analysis_completed"
        }

    # --------------------------------------------------
    # STAGE 2: GENERATE SEATING LAYOUT
    # --------------------------------------------------

    def generate_seating_layout(
        self,
        room_id,
        design_brief,
        retrieval_result,
        minimum_clearance_m=0.2
    ):

        seating_count = design_brief.get("seating_capacity")
        seating_capacity_defaulted = seating_count is None
        if seating_capacity_defaulted:
            seating_count = 4

        if (
            not isinstance(seating_count, int)
            or isinstance(seating_count, bool)
            or seating_count <= 0
        ):
            return {
                "room_id": room_id,
                "status": "requires_review",
                "reason": "A valid seating capacity was not provided.",
                "selected_placements": [],
                "selected_count": 0,
                "seating_capacity_defaulted": False
            }

        # Current MVP arrangement supports four seats.
        if seating_count != 4:
            return {
                "room_id": room_id,
                "status": "requires_review",
                "reason": (
                    "The current seating arrangement supports "
                    "four seats only."
                ),
                "selected_placements": [],
                "selected_count": 0,
                "seating_capacity_defaulted": False
            }

        # Collect distinct products from the Chair category.
        chair_products = {}
        retrieved_products = retrieval_result.get("retrieved_products", {})

        for data in retrieved_products.values():

            if data.get("matched_category") != "Chair":
                continue

            for product in data.get("products", []):

                product_id = product.get("product_id")

                if product_id:
                    chair_products[product_id] = product

        if not chair_products:
            fallback_products = self.catalogue_retriever.retrieve(
                product_type="Chair",
                max_results=self.brief_retriever.max_results,
            )
            for product in fallback_products:
                product_id = product.get("product_id")
                if product_id:
                    chair_products[product_id] = product
            if chair_products:
                retrieval_result.setdefault("retrieved_products", {})[
                    "ArchAI four-chair MVP fallback"
                ] = {
                    "matched_category": "Chair",
                    "products": list(chair_products.values()),
                }

        if not chair_products:
            return {
                "room_id": room_id,
                "status": "requires_review",
                "reason": "No chair candidates were found.",
                "selected_placements": [],
                "selected_count": 0,
                "seating_capacity_defaulted": seating_capacity_defaulted
            }

        # Generate valid candidates for each product.
        product_candidates = {}
        candidate_summary = {}

        for product_id, product in chair_products.items():

            candidate_result = (
                self.placement_generator.generate_candidates(
                    room_id=room_id,
                    product=product
                )
            )

            candidates = candidate_result.get("candidates", [])

            product_candidates[product_id] = candidates

            candidate_summary[product_id] = {
                "product_name": product.get("name"),
                "candidate_count": len(candidates),
                "status": candidate_result.get("status")
            }

        # Calculate balanced target positions.
        room_context = self.validator.get_room_geometry(room_id)

        min_x, min_y, max_x, max_y = (
            room_context["polygon"].bounds
        )

        center_x = (min_x + max_x) / 2
        center_y = (min_y + max_y) / 2

        offset_x = (max_x - min_x) * 0.17
        offset_y = (max_y - min_y) * 0.13

        targets = [
            (center_x - offset_x, center_y - offset_y),
            (center_x + offset_x, center_y - offset_y),
            (center_x - offset_x, center_y + offset_y),
            (center_x + offset_x, center_y + offset_y)
        ]

        selected_placements = []
        used_products = set()

        # Select the closest valid candidate for each target.
        for target_x, target_y in targets:

            best_candidate = None
            best_product_id = None
            best_distance = float("inf")

            for product_id, candidates in product_candidates.items():

                if product_id in used_products:
                    continue

                for candidate in candidates:

                    x, y = candidate["center"]

                    distance = (
                        (x - target_x) ** 2
                        + (y - target_y) ** 2
                    ) ** 0.5

                    proposed_placements = (
                        selected_placements + [{
                            "id": product_id,
                            "footprint": candidate["footprint"]
                        }]
                    )

                    collision_result = (
                        self.validator.validate_furniture_collisions(
                            proposed_placements,
                            minimum_clearance_m=minimum_clearance_m
                        )
                    )

                    if collision_result["status"] != "accepted":
                        continue

                    if distance < best_distance:
                        best_distance = distance
                        best_candidate = candidate
                        best_product_id = product_id

            if best_candidate is None:
                continue

            used_products.add(best_product_id)

            selected_placements.append({
                "id": best_product_id,
                "product_id": best_product_id,
                "name": best_candidate["name"],
                "article_code": best_candidate["article_code"],
                "size_index": best_candidate["size_index"],
                "center": best_candidate["center"],
                "rotation_deg": best_candidate["rotation_deg"],
                "footprint": best_candidate["footprint"]
            })

        # Validate the complete layout.
        final_validation = self.validator.validate_layout(
            room_id=room_id,
            furniture_placements=selected_placements,
            door_clearance_m=(
                self.placement_generator.door_clearance_m
            ),
            obstacle_clearance_m=(
                self.placement_generator.obstacle_clearance_m
            ),
            wall_clearance_m=(
                self.placement_generator.wall_clearance_m
            ),
            furniture_clearance_m=minimum_clearance_m
        )

        # Determine final status.
        if len(selected_placements) != seating_count:
            status = "requires_review"
            reason = (
                f"Only {len(selected_placements)} of "
                f"{seating_count} requested seats could be placed."
            )
        else:
            status = final_validation["status"]
            reason = None

        return {
            "room_id": room_id,
            "status": status,
            "reason": reason,
            "selected_placements": selected_placements,
            "selected_count": len(selected_placements),
            "requested_count": seating_count,
            "seating_capacity_defaulted": seating_capacity_defaulted,
            "candidate_summary": candidate_summary,
            "final_validation": final_validation
        }
    
    def export_layout(
        self,
        layout_result,
        design_brief,
        output_path=None
    ):

        import json
        from shapely.geometry import mapping

        if layout_result.get("status") != "accepted":
            raise ValueError(
                "Cannot export a layout that has not been accepted."
            )

        if output_path is None:
            output_path = (
                self.project_root
                / "data"
                / "processed"
                / f"generated_layout_{layout_result['room_id']}.json"
            )

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        exported_furniture = []

        for item in layout_result["selected_placements"]:

            footprint = item["footprint"]

            exported_furniture.append({
                "product_id": item["product_id"],
                "name": item["name"],
                "article_code": item["article_code"],
                "size_index": item["size_index"],
                "center_m": {
                    "x": item["center"][0],
                    "y": item["center"][1]
                },
                "rotation_deg": item["rotation_deg"],
                "footprint": mapping(footprint)
            })

        export_data = {
            "project": "ArchAI",
            "room_id": layout_result["room_id"],
            "layout_status": layout_result["status"],
            "design_brief": design_brief,
            "requested_seating_capacity": (
                layout_result["requested_count"]
            ),
            "seating_capacity_defaulted": layout_result.get(
                "seating_capacity_defaulted",
                False
            ),
            "selected_furniture_count": (
                layout_result["selected_count"]
            ),
            "furniture": exported_furniture,
            "validation": {
                "status": layout_result["final_validation"]["status"],
                "reasons": layout_result["final_validation"]["reasons"],
                "review_required": (
                    layout_result["final_validation"]["review_required"]
                ),
                "warnings": layout_result["final_validation"]["warnings"],
                "furniture_collisions": (
                    layout_result["final_validation"]["furniture_collisions"]
                ),
                "clearance_violations": (
                    layout_result["final_validation"]["clearance_violations"]
                )
            },
            "limitations": [
                "Window-related placement constraints are unverified.",
                "Furniture orientation and TV viewing direction are not optimized.",
                "This is a geometric MVP layout, not a complete interior design."
            ]
        }

        with open(output_path, "w", encoding="utf-8") as file:
            json.dump(
                export_data,
                file,
                indent=4,
                ensure_ascii=False
            )

        return {
            "status": "exported",
            "file_path": str(output_path),
            "furniture_count": len(exported_furniture)
        }

