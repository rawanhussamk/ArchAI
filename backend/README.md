# ArchAI Backend

FastAPI endpoints integrate the uploaded floorplan with the existing geometry
validator, catalogue retriever, prompt interpreter, and four-chair placement
pipeline.

## Run locally (Python 3.12)

From the project root:

```powershell
Set-Location C:\Users\DELL\Desktop\ArchAI
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8001
```

`GET http://127.0.0.1:8001/api/health` reports backend status. API docs are
available at `http://127.0.0.1:8001/docs`.

The backend reads `GROQ_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, and
`CLOUDFLARE_API_TOKEN` from the project-root `.env`. Credentials remain
server-side. Room detection does not require either external service.

## API workflow

1. `POST /api/rooms/detect` with multipart field `file` (JSON floorplan).
2. Use its `project_id` and a returned room ID with
   `POST /api/design` multipart fields `project_id`, `room_id`, and `prompt`.
3. Read `GET /api/results/{project_id}` and, when available,
   `GET /api/results/{project_id}/image`.

Uploads must declare millimeter or meter coordinate units and follow the
`rooms` / `structural_elements` format used by the geometry ingestion
notebook. Uploaded geometry is processed in memory and is never replaced with
the sample floorplan. Projects are kept in process memory, so a server restart
clears uploaded sessions.

## Current MVP limits

- Placement generation supports four chairs only; other furniture categories
  are not placed by the pipeline.
- When a prompt does not specify a seating capacity, the API defaults to four
  chairs and reports that assumption in the result warnings.
- Products without verified dimensions are excluded from placement.
- Image generation uses Cloudflare FLUX.1 Schnell when configured. If image
  generation fails or is rate-limited, the validated layout remains available
  and the result includes a reason.
- Generated images are illustrative and do not guarantee exact placement.
- Run API tests with `python -m pytest -q tests`.
