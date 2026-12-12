import math

from src.geometry.validator import GeometryValidator


class FurnitureFootprintBuilder:
    """Build 2D footprints only from catalogue dimensions marked verified."""

    @staticmethod
    def _to_meters(value, unit):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            return None

        unit = str(unit or "").strip().lower()
        scale = {
            "m": 1.0,
            "meter": 1.0,
            "meters": 1.0,
            "metre": 1.0,
            "metres": 1.0,
            "cm": 0.01,
            "mm": 0.001,
        }.get(unit)
        if scale is None:
            return None
        return float(value) * scale

    def get_verified_size_options(self, product):
        options = product.get("size_options")
        if not isinstance(options, list):
            options = [product.get("dimensions", {})]

        verified = []
        for size_index, option in enumerate(options):
            if not isinstance(option, dict) or option.get("status") != "verified":
                continue

            unit = option.get("unit")
            diameter_m = self._to_meters(option.get("diameter"), unit)
            width_m = self._to_meters(option.get("width"), unit)
            depth_m = self._to_meters(option.get("depth"), unit)

            if diameter_m is not None:
                dimensions = {
                    "status": "verified",
                    "geometry_type": "circle",
                    "unit": unit,
                    "raw": option.get("raw"),
                    "diameter_m": diameter_m,
                }
            elif width_m is not None and depth_m is not None:
                dimensions = {
                    "status": "verified",
                    "geometry_type": "rectangle",
                    "unit": unit,
                    "raw": option.get("raw"),
                    "width_m": width_m,
                    "depth_m": depth_m,
                }
            else:
                continue

            verified.append({
                "size_index": size_index,
                "raw": option.get("raw"),
                "dimensions": dimensions,
            })
        return verified

    def build(
        self,
        product,
        center_x_m,
        center_y_m,
        size_index=0,
        rotation_deg=0,
    ):
        verified_options = self.get_verified_size_options(product)
        option = next(
            (
                item for item in verified_options
                if item["size_index"] == size_index
            ),
            None,
        )
        if option is None:
            return {
                "status": "requires_review",
                "reason": "No verified size option is available for this product.",
            }

        if (
            isinstance(center_x_m, bool)
            or isinstance(center_y_m, bool)
            or not isinstance(center_x_m, (int, float))
            or not isinstance(center_y_m, (int, float))
            or not math.isfinite(center_x_m)
            or not math.isfinite(center_y_m)
            or isinstance(rotation_deg, bool)
            or not isinstance(rotation_deg, (int, float))
            or not math.isfinite(rotation_deg)
        ):
            raise ValueError("Furniture position and rotation must be finite numbers.")

        dimensions = option["dimensions"]
        if dimensions["geometry_type"] == "circle":
            footprint = GeometryValidator.circular_footprint(
                center_x_m,
                center_y_m,
                dimensions["diameter_m"],
            )
        else:
            footprint = GeometryValidator.rectangular_footprint(
                center_x_m,
                center_y_m,
                dimensions["width_m"],
                dimensions["depth_m"],
                rotation_deg,
            )

        return {
            "status": "verified",
            "product_id": product.get("product_id"),
            "name": product.get("name"),
            "article_code": product.get("article_code"),
            "size_index": size_index,
            "center": (float(center_x_m), float(center_y_m)),
            "rotation_deg": float(rotation_deg),
            "dimensions": dimensions,
            "footprint": footprint,
        }
