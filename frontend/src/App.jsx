
import { useEffect, useState } from "react";
import {
  Upload,
  FileJson,
  Sofa,
  BedDouble,
  Bath,
  Sparkles,
  ArrowRight,
  CheckCircle2,
  LayoutDashboard,
  Image as ImageIcon,
  WandSparkles,
  X,
} from "lucide-react";
import {
  checkApiHealth,
  detectRooms,
  generateDesign,
  resolveApiUrl,
} from "./api";
import "./App.css";

function roomIcon(roomType, index) {
  const normalizedType = (roomType || "").toLowerCase();
  if (normalizedType.includes("bath")) return Bath;
  if (normalizedType.includes("bed")) return BedDouble;
  return index % 3 === 1 ? BedDouble : Sofa;
}

function App() {
  const [file, setFile] = useState(null);
  const [rooms, setRooms] = useState([]);
  const [selectedRoom, setSelectedRoom] = useState("");
  const [prompt, setPrompt] = useState("");
  const [dragging, setDragging] = useState(false);
  const [projectId, setProjectId] = useState("");
  const [geometryWarnings, setGeometryWarnings] = useState([]);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [backendStatus, setBackendStatus] = useState("checking");
  const visibleWarnings = (result?.warnings || []).filter(
    (warning) =>
      !warning.startsWith("No window geometry was detected;") &&
      !warning.startsWith("Your prompt did not specify a seating capacity;") &&
      !warning.startsWith("This requirement does not identify a specific furniture category."),
  );

  useEffect(() => {
    let active = true;
    checkApiHealth()
      .then(() => {
        if (active) setBackendStatus("online");
      })
      .catch(() => {
        if (active) setBackendStatus("offline");
      });
    return () => {
      active = false;
    };
  }, []);

  const handleFile = async (selectedFile) => {
    if (!selectedFile) return;
    if (!selectedFile.name.toLowerCase().endsWith(".json")) {
      setError("Please upload a valid JSON floorplan.");
      return;
    }

    setUploading(true);
    setError("");
    setResult(null);
    setProjectId("");
    setRooms([]);
    setSelectedRoom("");
    setGeometryWarnings([]);

    try {
      const response = await detectRooms(selectedFile);
      setFile(selectedFile);
      setProjectId(response.project_id);
      setGeometryWarnings(response.geometry_validation?.warnings || []);
      const formattedRooms = response.rooms.map((room, index) => ({
        ...room,
        area: `${Number(room.area_m2).toFixed(2)} m²`,
        icon: roomIcon(room.room_type, index),
      }));
      setRooms(formattedRooms);
      setSelectedRoom(formattedRooms[0]?.id || "");
    } catch (requestError) {
      setError(requestError.message);
      setFile(null);
      setRooms([]);
      setSelectedRoom("");
    } finally {
      setUploading(false);
    }
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setDragging(false);
    handleFile(event.dataTransfer.files[0]);
  };

  const handleGenerate = async () => {
    if (!projectId) {
      setError("Upload a floorplan and wait for room detection first.");
      return;
    }
    if (!selectedRoom) {
      setError("Please select a room.");
      return;
    }
    if (!prompt.trim()) {
      setError("Please enter your design prompt.");
      return;
    }

    setGenerating(true);
    setError("");
    setResult(null);
    try {
      const design = await generateDesign(projectId, selectedRoom, prompt);
      setResult(design);
    } catch (requestError) {
      setError(requestError.message);
      setResult(requestError.result || null);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><LayoutDashboard size={21} /></div>
          <div>
            <h2>archai<span>.</span></h2>
            <p>INTELLIGENT SPACES</p>
          </div>
        </div>

        <div className="sidebar-label">WORKSPACE</div>
        <div className="nav-item active">
          <WandSparkles size={18} />
          <span>Interior Studio</span>
        </div>
        <div className="nav-item">
          <ImageIcon size={18} />
          <span>My Designs</span>
        </div>

        <div className="sidebar-bottom">
          <div className="status-dot" />
          <div>
            <strong>ArchAI Engine</strong>
            <p>{backendStatus === "online" ? "Backend connected" : backendStatus === "offline" ? "Backend offline" : "Checking backend"}</p>
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <span className="breadcrumb">Workspace</span>
            <span className="breadcrumb-divider">/</span>
            <strong>Interior Studio</strong>
          </div>
          <div className="topbar-right">
            <span className={`engine-status ${backendStatus}`}>
              <span />
              {backendStatus === "online" ? "BACKEND ONLINE" : backendStatus === "offline" ? "BACKEND OFFLINE" : "CONNECTING"}
            </span>
            <div className="avatar">A</div>
          </div>
        </header>

        <div className="page-content">
          <section className="hero">
            <div>
              <div className="eyebrow"><Sparkles size={14} /> AI-POWERED INTERIOR DESIGN</div>
              <h1>Design spaces that<br /><span>feel like home.</span></h1>
              <p>Upload your floorplan, choose a room, and let intelligence<br className="desktop-break" /> meet imagination.</p>
            </div>
            <div className="hero-decoration">
              <div className="decor-circle circle-one" />
              <div className="decor-circle circle-two" />
              <div className="decor-caption">SPACE<br />REIMAGINED</div>
            </div>
          </section>

          <div className="workflow-heading">
            <div>
              <h2>Your design workspace</h2>
              <p>Follow the steps to create your interior concept.</p>
            </div>
            <span className="step-count">01 — 04</span>
          </div>

          <div className="workspace-grid">
            <section className="panel upload-panel">
              <div className="section-heading">
                <div className="step-number">01</div>
                <div>
                  <h3>Upload floorplan</h3>
                  <p>Start with your room geometry.</p>
                </div>
              </div>

              <label
                className={`upload-zone ${dragging ? "dragging" : ""}`}
                onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                onDragLeave={() => setDragging(false)}
                onDrop={handleDrop}
              >
                <input
                  type="file"
                  accept=".json,application/json"
                  onChange={(e) => {
                    const selectedFile = e.target.files[0];
                    e.target.value = "";
                    handleFile(selectedFile);
                  }}
                  hidden
                />
                <div className="upload-icon"><Upload size={23} /></div>
                <strong>{uploading ? "Detecting rooms..." : "Drop your JSON file here"}</strong>
                <span>or <u>browse files</u> from your device</span>
                <small><FileJson size={13} /> JSON GEOMETRY FILE</small>
              </label>

              {file && (
                <div className="file-card">
                  <FileJson size={19} />
                  <div className="file-info">
                    <strong>{file.name}</strong>
                    <span>{(file.size / 1024).toFixed(1)} KB</span>
                  </div>
                  <button className="icon-button" onClick={() => {
                    setFile(null);
                    setRooms([]);
                    setSelectedRoom("");
                    setProjectId("");
                    setResult(null);
                    setGeometryWarnings([]);
                    setError("");
                  }}><X size={17} /></button>
                </div>
              )}
              {geometryWarnings.length > 0 && (
                <ul className="warning-list compact-warning-list">
                  {geometryWarnings.map((warning) => <li key={warning}>{warning}</li>)}
                </ul>
              )}
            </section>

            <section className="panel rooms-panel">
              <div className="section-heading">
                <div className="step-number">02</div>
                <div>
                  <h3>Room selection</h3>
                  <p>Choose the space you want to transform.</p>
                </div>
              </div>

              {rooms.length === 0 ? (
                <div className="empty-state">
                  <Sofa size={26} />
                  <strong>No rooms detected yet</strong>
                  <span>Upload a floorplan to see its rooms.</span>
                </div>
              ) : (
                <div className="room-list">
                  {rooms.map((room) => {
                    const Icon = room.icon;
                    return (
                      <button
                        key={room.id}
                        className={`room-option ${selectedRoom === room.id ? "selected" : ""}`}
                        onClick={() => setSelectedRoom(room.id)}
                      >
                        <div className="room-icon"><Icon size={19} /></div>
                        <div className="room-info">
                          <strong>{room.name}</strong>
                          <span>{room.area}</span>
                        </div>
                        {selectedRoom === room.id
                          ? <CheckCircle2 className="selected-check" size={19} />
                          : <div className="radio-circle" />}
                      </button>
                    );
                  })}
                </div>
              )}
            </section>
          </div>

          <section className="panel prompt-panel">
            <div className="section-heading">
              <div className="step-number">03</div>
              <div>
                <h3>Your design brief</h3>
                <p>Tell ArchAI how you imagine your space.</p>
              </div>
              <span className="optional-tag">CUSTOM PROMPT</span>
            </div>

            <div className="prompt-label">
              <label htmlFor="design-prompt">Describe your dream interior</label>
              <span>BE AS CREATIVE AS YOU LIKE</span>
            </div>
            <textarea
              id="design-prompt"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Example: Design a modern, cozy living room with warm beige tones, natural oak furniture, soft ambient lighting and a minimalist aesthetic..."
              rows={5}
            />
            <div className="prompt-footer">
              <span>{prompt.length} characters</span>
              <button className="suggestion-button" onClick={() => setPrompt("Design a modern, cozy living room with warm beige tones, natural oak furniture, soft ambient lighting and a minimalist aesthetic.")}>
                <Sparkles size={14} /> Try an example prompt
              </button>
            </div>
          </section>

          <section className="generate-section">
            <div>
              <div className="generate-title"><Sparkles size={17} /> Ready to reimagine your space?</div>
              <p>Your floorplan, room selection and design brief will guide ArchAI.</p>
            </div>
            <button
              className="generate-button"
              onClick={handleGenerate}
              disabled={uploading || generating}
            >
              {generating ? "Generating..." : "Generate design"} <ArrowRight size={17} />
            </button>
          </section>

          {error && <div className="feedback error-feedback" role="alert">{error}</div>}

          {result && (
            <section className="panel result-panel" aria-live="polite">
              <div className="result-heading">
                <div>
                  <h2>Design result</h2>
                  <p>{result.room?.name || "Selected room"}</p>
                </div>
                <span className={`result-status status-${result.status}`}>
                  {result.status?.replaceAll("_", " ")}
                </span>
              </div>

              {result.visualization?.status === "generated" ? (
                <div className="visualization">
                  <img
                    src={resolveApiUrl(result.visualization.image_url)}
                    alt={`AI visualization for ${result.room?.name || "selected room"}`}
                  />
                  <p>{result.visualization.warning}</p>
                </div>
              ) : (
                <p className="visualization-message">
                  {result.visualization?.reason || "No visualization is available."}
                </p>
              )}

              <div className="result-subheading">
                <h3>Placed furniture</h3>
                <span>{result.layout?.selected_count || 0} items</span>
              </div>
              {result.layout?.furniture?.length ? (
                <ul className="furniture-list">
                  {result.layout.furniture.map((item) => (
                    <li key={item.placement_id || item.product_id}>
                      <strong>{item.name}</strong>
                      <span>
                        {item.article_code ? `${item.article_code} · ` : ""}
                        x {Number(item.center.x).toFixed(2)} m, y {Number(item.center.y).toFixed(2)} m
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="visualization-message">
                  {result.layout?.reason || result.error || "No furniture placement was produced."}
                </p>
              )}

              {result.layout?.validation?.reasons?.length > 0 && (
                <div className="validation-summary">
                  <strong>Layout issues</strong>
                  <ul className="warning-list">
                    {result.layout.validation.reasons.map((item, index) => (
                      <li key={`reason-${index}`}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}

              {visibleWarnings.length > 0 && (
                <div className="validation-summary">
                  <strong>Warnings and unsupported requirements</strong>
                  <ul className="warning-list">
                    {visibleWarnings.map((warning, index) => (
                      <li key={`warning-${index}`}>{warning}</li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          )}

          <footer>
            <span>ARCHAI STUDIO</span>
            <span>Designed for intelligent living.</span>
          </footer>
        </div>
      </main>
    </div>
  );
}

export default App;
