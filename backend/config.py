import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

RESULTS_DIR = PROJECT_ROOT / "data" / "processed" / "generated_results"
VISUALIZATIONS_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "generated_visualizations"
)
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def cors_origins() -> list[str]:
    configured = os.getenv("ARCHAI_CORS_ORIGINS")
    if configured:
        return [
            origin.strip()
            for origin in configured.split(",")
            if origin.strip()
        ]
    return [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4174",
        "http://127.0.0.1:4174",
    ]
