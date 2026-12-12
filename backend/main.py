import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import cors_origins
from backend.routes import router
from backend.services.store import ProjectStore


def create_app(project_store: ProjectStore | None = None) -> FastAPI:
    logging.basicConfig(level=logging.INFO)
    application = FastAPI(
        title="ArchAI API",
        version="0.1.0",
    )
    application.state.project_store = project_store or ProjectStore()
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    application.include_router(router)
    return application


app = create_app()
