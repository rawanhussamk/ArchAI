from dataclasses import dataclass
from pathlib import Path
from threading import RLock
from uuid import uuid4

from backend.services.geometry import ProcessedGeometry


@dataclass
class Project:
    project_id: str
    geometry: ProcessedGeometry
    rooms: list[dict]
    result: dict | None = None
    design_prompt: str | None = None
    layout_path: Path | None = None
    image_path: Path | None = None


class ProjectStore:
    """Single-process MVP storage for uploaded geometry and design results."""

    def __init__(self):
        self._projects: dict[str, Project] = {}
        self._lock = RLock()

    def create(self, geometry: ProcessedGeometry) -> Project:
        project_id = str(uuid4())
        rooms = geometry.normalized["rooms"]
        project = Project(
            project_id=project_id,
            geometry=geometry,
            rooms=rooms,
        )
        with self._lock:
            self._projects[project_id] = project
        return project

    def get(self, project_id: str) -> Project | None:
        with self._lock:
            return self._projects.get(project_id)

    def save_result(
        self,
        project: Project,
        result: dict,
        design_prompt: str,
        layout_path: Path | None,
        image_path: Path | None,
    ) -> None:
        with self._lock:
            project.result = result
            project.design_prompt = design_prompt
            project.layout_path = layout_path
            project.image_path = image_path
