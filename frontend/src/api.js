const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

async function request(path, options) {
  const response = await fetch(`${API_BASE_URL}${path}`, options);
  const payload = await response.json().catch(() => ({}));

  if (!response.ok) {
    const detail = payload.detail;
    const error = new Error(
      typeof detail === "string"
        ? detail
        : detail?.message || `Request failed with status ${response.status}.`,
    );
    error.result = detail?.result;
    throw error;
  }

  return payload;
}

export function detectRooms(file) {
  const formData = new FormData();
  formData.append("file", file);
  return request("/api/rooms/detect", {
    method: "POST",
    body: formData,
  });
}

export function checkApiHealth() {
  return request("/api/health");
}

export function generateDesign(projectId, roomId, prompt) {
  const formData = new FormData();
  formData.append("project_id", projectId);
  formData.append("room_id", roomId);
  formData.append("prompt", prompt);
  return request("/api/design", {
    method: "POST",
    body: formData,
  });
}

export function resolveApiUrl(path) {
  return path ? `${API_BASE_URL}${path}` : "";
}
