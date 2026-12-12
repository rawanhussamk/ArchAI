
import os
import json
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq


# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

def get_project_root():

    current = Path(__file__).resolve()

    for path in current.parents:

        if (path / ".env").exists():
            return path

    raise FileNotFoundError(
        "Could not locate ArchAI project root or .env file."
    )


PROJECT_ROOT = get_project_root()

load_dotenv(PROJECT_ROOT / ".env")


# --------------------------------------------------
# 2. GROQ CLIENT
# --------------------------------------------------

def get_groq_client():

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError(
            "GROQ_API_KEY is missing. Check your .env file."
        )

    return Groq(api_key=api_key)


# --------------------------------------------------
# 3. DESIGN BRIEF SCHEMA
# --------------------------------------------------

DESIGN_BRIEF_SCHEMA = {
    "type": "object",
    "properties": {
        "room_type": {"type": ["string", "null"]},
        "design_style": {"type": ["string", "null"]},
        "color_palette": {
            "type": "array",
            "items": {"type": "string"}
        },
        "atmosphere": {
            "type": "array",
            "items": {"type": "string"}
        },
        "materials": {
            "type": "array",
            "items": {"type": "string"}
        },
        "furniture_requirements": {
            "type": "array",
            "items": {"type": "string"}
        },
        "functional_requirements": {
            "type": "array",
            "items": {"type": "string"}
        },
        "seating_capacity": {"type": ["integer", "null"]},
        "budget": {"type": ["string", "null"]},
        "constraints": {
            "type": "array",
            "items": {"type": "string"}
        },
        "additional_preferences": {
            "type": "array",
            "items": {"type": "string"}
        }
    },
    "required": [
        "room_type",
        "design_style",
        "color_palette",
        "atmosphere",
        "materials",
        "furniture_requirements",
        "functional_requirements",
        "seating_capacity",
        "budget",
        "constraints",
        "additional_preferences"
    ],
    "additionalProperties": False
}


# --------------------------------------------------
# 4. PROMPT UNDERSTANDING
# --------------------------------------------------

def interpret_design_prompt(user_prompt):

    if not isinstance(user_prompt, str) or not user_prompt.strip():
        raise ValueError(
            "Please provide a valid interior design prompt."
        )

    client = get_groq_client()

    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",

        messages=[
            {
                "role": "system",
                "content": """
You are ArchAI, an AI interior design requirements analyst.

Your task is to understand the user's interior design request
and extract its requirements into the provided JSON structure.

Rules:
1. Extract only information supported by the user's request.
2. Never invent dimensions, budgets, materials, or preferences.
3. Use null when a single value is not provided.
4. Use empty arrays when no items are specified.
5. Distinguish aesthetic preferences from functional requirements.
6. Preserve important constraints accurately.
7. Do not generate a room design or select furniture yet.
"""
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],

        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "design_brief",
                "strict": True,
                "schema": DESIGN_BRIEF_SCHEMA
            }
        },

        temperature=0
    )

    content = response.choices[0].message.content

    if not content:
        raise ValueError(
            "The AI returned an empty response."
        )

    return json.loads(content)
