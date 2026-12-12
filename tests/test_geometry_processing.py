import json
from pathlib import Path

import pytest
from shapely.geometry import Point

from backend.services.geometry import GeometryInputError, process_floorplan
from src.geometry.furniture_footprint import FurnitureFootprintBuilder
from src.geometry.validator import GeometryValidator


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_sample():
    path = PROJECT_ROOT / "data" / "geometry" / "sample_floorplan.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_uploaded_floorplan_is_normalized_and_uses_its_own_geometry():
    uploaded = load_sample()
    uploaded["rooms"] = [uploaded["rooms"][0]]
    uploaded["rooms"][0]["id"] = "uploaded_room"
    uploaded["structural_elements"]["doors"] = [
        uploaded["structural_elements"]["doors"][0]
    ]
    uploaded["structural_elements"]["doors"][0]["connected_rooms"] = [
        "uploaded_room"
    ]

    processed = process_floorplan(uploaded)

    room = processed.normalized["rooms"][0]
    assert room["id"] == "uploaded_room"
    assert room["area_m2"] == pytest.approx(27.0)
    assert room["polygon"][1]["x"] == pytest.approx(4.5)
    assert processed.spatial["rooms"]["uploaded_room"]["doors"] == [
        {"id": "door_1"}
    ]

    validator = GeometryValidator(
        normalized_geometry=processed.normalized,
        original_geometry=processed.original_for_validator,
        spatial_geometry=processed.spatial,
    )
    assert validator.get_room_geometry("uploaded_room")["polygon"].area == pytest.approx(27.0)


def test_floorplan_requires_explicit_supported_units():
    uploaded = load_sample()
    uploaded.pop("units")

    with pytest.raises(GeometryInputError, match="coordinate units"):
        process_floorplan(uploaded)


def test_usable_room_area_unions_overlapping_obstacles():
    uploaded = load_sample()
    uploaded["structural_elements"]["columns"] = [
        {
            "id": "column_a",
            "centroid": {"x": 2250, "y": 3000},
            "radius_m": 0.3,
        },
        {
            "id": "column_b",
            "centroid": {"x": 2250, "y": 3000},
            "radius_m": 0.3,
        },
    ]

    processed = process_floorplan(uploaded)
    expected_obstacle_area = Point(2.25, 3.0).buffer(0.3).area

    assert processed.spatial["rooms"]["room_1"]["usable_area_m2"] == pytest.approx(
        27 - expected_obstacle_area
    )


def test_invalid_room_polygon_is_rejected_without_sample_fallback():
    uploaded = load_sample()
    uploaded["rooms"] = [{
        "id": "bad",
        "name": "Bad room",
        "polygon": [{"x": 0, "y": 0}, {"x": 1, "y": 1}],
    }]

    with pytest.raises(GeometryInputError, match="at least 3 points"):
        process_floorplan(uploaded)


def test_footprint_builder_uses_only_verified_catalogue_dimensions():
    builder = FurnitureFootprintBuilder()
    product = {
        "product_id": "chair-1",
        "name": "Verified chair",
        "article_code": "C-1",
        "size_options": [
            {
                "width": 53,
                "depth": 64,
                "unit": "cm",
                "status": "verified",
                "raw": "W 53 x D 64 cm",
            },
            {
                "width": 50,
                "depth": 60,
                "unit": "cm",
                "status": "requires_review",
            },
        ],
    }

    verified = builder.get_verified_size_options(product)
    built = builder.build(product, center_x_m=2, center_y_m=2)

    assert len(verified) == 1
    assert verified[0]["dimensions"]["width_m"] == pytest.approx(0.53)
    assert built["status"] == "verified"
    assert built["footprint"].area == pytest.approx(0.53 * 0.64)
