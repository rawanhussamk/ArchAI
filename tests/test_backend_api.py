import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.services import design as design_service
from backend.services.geometry import process_floorplan
from backend.services.store import ProjectStore
from backend.main import create_app


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def client():
    return TestClient(create_app(ProjectStore()))


def sample_floorplan_bytes():
    path = PROJECT_ROOT / "data" / "geometry" / "sample_floorplan.json"
    return path.read_bytes()


def upload_sample(client):
    response = client.post(
        "/api/rooms/detect",
        files={
            "file": (
                "upload.json",
                sample_floorplan_bytes(),
                "application/json",
            )
        },
    )
    assert response.status_code == 200
    return response.json()


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_room_detection_returns_processed_uploaded_rooms(client):
    response = client.post(
        "/api/rooms/detect",
        files={
            "file": (
                "upload.json",
                sample_floorplan_bytes(),
                "application/json",
            )
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["project_id"]) == 36
    assert [room["id"] for room in payload["rooms"]] == [
        "room_1",
        "room_2",
        "room_3",
    ]
    assert payload["rooms"][0]["area_m2"] == pytest.approx(27)
    assert payload["geometry_validation"]["valid"] is True


def test_room_detection_rejects_invalid_json(client):
    response = client.post(
        "/api/rooms/detect",
        files={"file": ("bad.json", b"{bad", "application/json")},
    )
    assert response.status_code == 400
    assert "Invalid JSON" in response.json()["detail"]


def test_room_detection_does_not_replace_missing_units_with_sample(client):
    uploaded = json.loads(sample_floorplan_bytes())
    uploaded.pop("units")
    response = client.post(
        "/api/rooms/detect",
        files={
            "file": (
                "no-units.json",
                json.dumps(uploaded).encode(),
                "application/json",
            )
        },
    )
    assert response.status_code == 422
    assert "coordinate units" in response.json()["detail"]


def test_design_result_is_cached_and_available_by_project_id(client, monkeypatch):
    from backend import routes

    detected = upload_sample(client)
    calls = []
    def fake_generate(project, room_id, prompt):
        calls.append((project.project_id, room_id, prompt))
        result = {
            "project_id": project.project_id,
            "room_id": room_id,
            "status": "accepted",
            "room": {},
            "design_brief": {},
            "retrieval": {},
            "layout": {"status": "accepted"},
            "visualization": {"status": "unavailable"},
            "warnings": [],
            "limitations": [],
        }
        return result, None, None

    monkeypatch.setattr(routes, "generate_design", fake_generate)
    form = {
        "project_id": detected["project_id"],
        "room_id": "room_1",
        "prompt": "Modern room with four seats",
    }

    first = client.post("/api/design", data=form)
    second = client.post("/api/design", data=form)
    fetched = client.get(f"/api/results/{detected['project_id']}")
    other_room_form = {**form, "room_id": "room_2"}
    other_room = client.post("/api/design", data=other_room_form)

    assert first.status_code == 200
    assert second.status_code == 200
    assert fetched.status_code == 200
    assert other_room.status_code == 200
    assert other_room.json()["room_id"] == "room_2"
    assert len(calls) == 2
    assert fetched.json()["layout"]["status"] == "accepted"


def test_design_requires_review_returns_structured_error(client, monkeypatch):
    from backend import routes

    detected = upload_sample(client)
    result = {
        "project_id": detected["project_id"],
        "room_id": "room_1",
        "status": "requires_review",
        "room": {},
        "design_brief": {},
        "retrieval": {},
        "layout": {"status": "requires_review"},
        "visualization": {"status": "not_generated"},
        "warnings": [],
        "limitations": [],
        "error": "Only four seats are supported.",
    }
    monkeypatch.setattr(
        routes,
        "generate_design",
        lambda project, room_id, prompt: (result, None, None),
    )

    response = client.post(
        "/api/design",
        data={
            "project_id": detected["project_id"],
            "room_id": "room_1",
            "prompt": "Create a room",
        },
    )
    fetched = client.get(f"/api/results/{detected['project_id']}")

    assert response.status_code == 422
    assert response.json()["detail"]["result"]["status"] == "requires_review"
    assert fetched.status_code == 200


def test_explicit_unsupported_seating_capacity_remains_a_clear_error(
    monkeypatch,
):
    client = TestClient(create_app(ProjectStore()))
    detected = upload_sample(client)
    brief = {
        "room_type": "living room",
        "design_style": None,
        "color_palette": [],
        "atmosphere": [],
        "materials": [],
        "furniture_requirements": [],
        "functional_requirements": [],
        "seating_capacity": 2,
        "budget": None,
        "constraints": [],
        "additional_preferences": [],
    }
    monkeypatch.setattr("src.pipeline.interpret_design_prompt", lambda prompt: brief)

    response = client.post(
        "/api/design",
        data={
            "project_id": detected["project_id"],
            "room_id": "room_1",
            "prompt": "Make room for two people",
        },
    )

    assert response.status_code == 422
    assert "four seats only" in response.json()["detail"]["message"]


def test_missing_image_returns_explicit_not_found(client):
    detected = upload_sample(client)
    response = client.get(
        f"/api/results/{detected['project_id']}/image"
    )
    assert response.status_code == 404
    assert "No generated visualization" in response.json()["detail"]


def test_generated_image_route_serves_the_stored_file(client, tmp_path):
    detected = upload_sample(client)
    project = client.app.state.project_store.get(detected["project_id"])
    image_path = tmp_path / "visualization.png"
    image_path.write_bytes(b"png-image")
    client.app.state.project_store.save_result(
        project,
        result={"project_id": project.project_id},
        design_prompt="test",
        layout_path=None,
        image_path=image_path,
    )

    response = client.get(
        f"/api/results/{detected['project_id']}/image"
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == b"png-image"


def test_existing_pipeline_generates_and_exports_four_chair_layout(
    monkeypatch,
    tmp_path,
):
    uploaded = json.loads(sample_floorplan_bytes())
    project = ProjectStore().create(process_floorplan(uploaded))
    brief = {
        "room_type": "living room",
        "design_style": "modern",
        "color_palette": ["beige"],
        "atmosphere": ["cozy"],
        "materials": ["wood"],
        "furniture_requirements": ["chair"],
        "functional_requirements": [],
        "seating_capacity": 4,
        "budget": None,
        "constraints": [],
        "additional_preferences": [],
    }

    monkeypatch.setattr("src.pipeline.interpret_design_prompt", lambda prompt: brief)
    monkeypatch.setattr(
        design_service,
        "generate_visualization",
        lambda **kwargs: {
            "status": "unavailable",
            "reason": "Cloudflare not called in tests.",
        },
    )
    monkeypatch.setattr(design_service, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(
        design_service,
        "VISUALIZATIONS_DIR",
        tmp_path / "visualizations",
    )

    result, layout_path, image_path = design_service.generate_design(
        project,
        "room_1",
        "Modern beige living room with seating for four",
    )

    exported = json.loads(layout_path.read_text(encoding="utf-8"))
    assert result["status"] == "accepted"
    assert result["layout"]["selected_count"] == 4
    assert result["layout"]["validation"]["status"] == "accepted"
    assert exported["selected_furniture_count"] == 4
    assert image_path is None


@pytest.mark.parametrize("room_id", ["room_1", "room_2", "room_3"])
def test_prompt_without_seating_capacity_uses_the_mvp_default(
    monkeypatch,
    tmp_path,
    room_id,
):
    client = TestClient(create_app(ProjectStore()))
    detected = upload_sample(client)
    brief = {
        "room_type": "living room",
        "design_style": "modern",
        "color_palette": ["beige"],
        "atmosphere": ["cozy"],
        "materials": ["wood"],
        "furniture_requirements": [],
        "functional_requirements": [],
        "seating_capacity": None,
        "budget": None,
        "constraints": [],
        "additional_preferences": [],
    }

    monkeypatch.setattr("src.pipeline.interpret_design_prompt", lambda prompt: brief)
    monkeypatch.setattr(
        design_service,
        "generate_visualization",
        lambda **kwargs: {
            "status": "unavailable",
            "reason": "Cloudflare not called in tests.",
        },
    )
    monkeypatch.setattr(design_service, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(
        design_service,
        "VISUALIZATIONS_DIR",
        tmp_path / "visualizations",
    )

    response = client.post(
        "/api/design",
        data={
            "project_id": detected["project_id"],
            "room_id": room_id,
            "prompt": "A calm, modern room in warm beige tones",
        },
    )
    result = response.json()

    assert response.status_code == 200
    assert result["room_id"] == room_id
    assert result["status"] == "accepted"
    assert result["layout"]["selected_count"] == 4
    assert result["layout"]["seating_capacity_defaulted"] is True
    assert any("default of four chairs" in warning for warning in result["warnings"])
    assert (tmp_path / "results" / f"{detected['project_id']}.json").is_file()
