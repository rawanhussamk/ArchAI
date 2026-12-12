import base64
import binascii
import logging
import os
from io import BytesIO
from pathlib import Path
from typing import Any

import requests
from PIL import Image, UnidentifiedImageError

from backend.config import VISUALIZATIONS_DIR


logger = logging.getLogger(__name__)
MODEL_ID = "@cf/black-forest-labs/flux-1-schnell"


def _build_prompt(
    design_brief: dict[str, Any],
    layout_result: dict[str, Any],
    room_polygon: Any,
) -> str:
    min_x, min_y, max_x, max_y = room_polygon.bounds
    furniture_description = []
    for item in layout_result["selected_placements"]:
        min_fx, min_fy, max_fx, max_fy = item["footprint"].bounds
        furniture_description.append(
            f"- {item['name']} at x={item['center'][0]:.2f}m, "
            f"y={item['center'][1]:.2f}m; footprint "
            f"{max_fx - min_fx:.2f}m x {max_fy - min_fy:.2f}m; "
            f"rotation {item['rotation_deg']} degrees."
        )

    return f"""
Create a photorealistic architectural interior visualization.
Room type: {design_brief.get('room_type') or 'interior room'}.
Room bounds: {max_x - min_x:.2f}m x {max_y - min_y:.2f}m.
Style: {design_brief.get('design_style') or 'unspecified'}.
Palette: {', '.join(design_brief.get('color_palette') or []) or 'coherent neutral palette'}.
Atmosphere: {', '.join(design_brief.get('atmosphere') or []) or 'welcoming'}.
Materials: {', '.join(design_brief.get('materials') or []) or 'suitable natural materials'}.
Selected furniture:
{chr(10).join(furniture_description)}
Preserve the room proportions and the furniture's relative arrangement as
guidance. The image is illustrative; do not imply that it guarantees exact
furniture positions. Do not invent doors or windows. No text, labels, or
watermarks. Create a realistic professional interior photograph.
""".strip()[:2048]


def generate_visualization(
    design_brief: dict[str, Any],
    layout_result: dict[str, Any],
    room_polygon: Any,
    output_path: Path,
) -> dict[str, Any]:
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID")
    api_token = os.getenv("CLOUDFLARE_API_TOKEN")
    if not account_id or not api_token:
        logger.warning("Cloudflare visualization is not configured.")
        return {
            "status": "unavailable",
            "reason": "Cloudflare visualization credentials are not configured.",
        }

    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        f"{account_id}/ai/run/{MODEL_ID}"
    )
    try:
        response = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {api_token}",
                "Content-Type": "application/json",
            },
            json={
                "prompt": _build_prompt(
                    design_brief,
                    layout_result,
                    room_polygon,
                ),
                "steps": 8,
            },
            timeout=240,
        )
    except requests.Timeout:
        logger.warning("Cloudflare visualization request timed out.")
        return {
            "status": "unavailable",
            "reason": "Cloudflare visualization request timed out.",
        }
    except requests.RequestException:
        logger.exception("Cloudflare visualization request failed.")
        return {
            "status": "unavailable",
            "reason": "Cloudflare visualization service could not be reached.",
        }

    if response.status_code == 429:
        logger.warning("Cloudflare visualization quota or rate limit reached.")
        return {
            "status": "unavailable",
            "reason": "Cloudflare image quota or rate limit was reached.",
        }
    if not response.ok:
        logger.warning(
            "Cloudflare visualization returned HTTP %s.",
            response.status_code,
        )
        return {
            "status": "unavailable",
            "reason": (
                "Cloudflare visualization failed "
                f"(HTTP {response.status_code})."
            ),
        }

    try:
        payload = response.json()
    except ValueError:
        logger.warning("Cloudflare returned invalid visualization JSON.")
        return {
            "status": "unavailable",
            "reason": "Cloudflare returned an invalid image response.",
        }

    if not isinstance(payload, dict):
        logger.warning("Cloudflare returned an unexpected response shape.")
        return {
            "status": "unavailable",
            "reason": "Cloudflare returned an invalid image response.",
        }
    image_result = payload.get("result")
    encoded_image = (
        image_result.get("image")
        if isinstance(image_result, dict)
        else None
    )
    if payload.get("success") is not True or not isinstance(encoded_image, str):
        logger.warning("Cloudflare did not return an image.")
        return {
            "status": "unavailable",
            "reason": "Cloudflare did not return a generated image.",
        }

    try:
        image_bytes = base64.b64decode(encoded_image, validate=True)
        with Image.open(BytesIO(image_bytes)) as image:
            image.convert("RGB").save(output_path, format="PNG")
    except (binascii.Error, UnidentifiedImageError, OSError):
        logger.exception("Cloudflare returned an invalid image payload.")
        return {
            "status": "unavailable",
            "reason": "Cloudflare returned an invalid image payload.",
        }

    return {
        "status": "generated",
        "image_url": f"/api/results/{output_path.stem}/image",
        "model": MODEL_ID,
        "warning": (
            "This AI visualization is illustrative and does not guarantee "
            "exact furniture positioning."
        ),
    }
