# ArchAI Frontend

The Vite/React studio uploads floorplan JSON to the FastAPI backend, displays
the rooms returned by the geometry processor, and submits a selected room and
design prompt for layout generation.

## Run locally

```powershell
Set-Location C:\Users\DELL\Desktop\ArchAI\frontend
Copy-Item .env.example .env
npm install
npm run dev -- --host 127.0.0.1
```

Set `VITE_API_BASE_URL` in `.env` if the backend is not at
`http://127.0.0.1:8001`. Vite variables are public and must never contain API
credentials.

The backend must be running separately. See [the backend README](../backend/README.md).
