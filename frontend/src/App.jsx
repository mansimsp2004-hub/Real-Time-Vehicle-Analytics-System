import { useCallback, useEffect, useState } from "react";
import HlsPlayer from "./HlsPlayer";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:5000";
const DEFAULT_HLS_URL =
  import.meta.env.VITE_HLS_URL || "http://localhost:8888/annotated/index.m3u8";

const COLOR_SWATCH = {
  white: "#f3f4f6",
  black: "#1f2937",
  silver: "#9ca3af",
  grey: "#6b7280",
  gray: "#6b7280",
  red: "#dc2626",
  blue: "#2563eb",
  green: "#16a34a",
  yellow: "#eab308",
  brown: "#78350f",
  gold: "#d97706",
};

export default function App() {
  const [stats, setStats] = useState({ total_vehicles: 0, by_color: [], by_direction: [] });
  const [events, setEvents] = useState([]);
  const [selectedColor, setSelectedColor] = useState("");
  const [hlsUrl, setHlsUrl] = useState(DEFAULT_HLS_URL);
  const [streamInput, setStreamInput] = useState(DEFAULT_HLS_URL);
  const [apiError, setApiError] = useState("");

  const fetchData = useCallback(async () => {
    try {
      const eventsPath = selectedColor
        ? `${API_URL}/api/events?limit=25&color=${encodeURIComponent(selectedColor)}`
        : `${API_URL}/api/events?limit=25`;

      const [statsRes, eventsRes] = await Promise.all([
        fetch(`${API_URL}/api/stats`),
        fetch(eventsPath),
      ]);

      if (!statsRes.ok || !eventsRes.ok) {
        const errBody = await (!statsRes.ok ? statsRes : eventsRes).json().catch(() => ({}));
        throw new Error(errBody.error || "Backend API returned an error");
      }

      const statsJson = await statsRes.json();
      const eventsJson = await eventsRes.json();

      setStats(statsJson);
      setEvents(eventsJson.events || []);
      setApiError("");
    } catch (err) {
      setApiError(err.message || "Unable to reach backend API");
    }
  }, [selectedColor]);

  useEffect(() => {
    fetchData();
    const timer = setInterval(fetchData, 2000);
    return () => clearInterval(timer);
  }, [fetchData]);

  const handleClear = async () => {
    try {
      await fetch(`${API_URL}/api/events`, { method: "DELETE" });
      fetchData();
    } catch (err) {
      setApiError(err.message);
    }
  };

  const handleStreamSubmit = (e) => {
    e.preventDefault();
    setHlsUrl(streamInput.trim());
  };

  const inboundCount =
    stats.by_direction.find((d) => d.direction === "inbound")?.count || 0;
  const outboundCount =
    stats.by_direction.find((d) => d.direction === "outbound")?.count || 0;

  return (
    <div className="page">
      <header className="header">
        <div>
          <h1>Vehicle Analytics Dashboard</h1>
          <p className="subtitle">Live RTSP / DeepStream detection &amp; line-crossing counts</p>
        </div>
        <div className="header-actions">
          <span className={`status-badge ${apiError ? "offline" : "online"}`}>
            {apiError ? "API Disconnected" : "Live (2s poll)"}
          </span>
          <button className="btn-secondary" onClick={fetchData}>
            Refresh
          </button>
          <button className="btn-danger" onClick={handleClear}>
            Clear Data
          </button>
        </div>
      </header>

      {apiError && <div className="error-banner">{apiError}</div>}

      <section className="cards-grid">
        <div className="card">
          <span className="card-label">Total Vehicles</span>
          <strong className="card-value">{stats.total_vehicles}</strong>
        </div>
        <div className="card">
          <span className="card-label">Inbound</span>
          <strong className="card-value">{inboundCount}</strong>
        </div>
        <div className="card">
          <span className="card-label">Outbound</span>
          <strong className="card-value">{outboundCount}</strong>
        </div>
        <div className="card">
          <span className="card-label">Distinct Colors</span>
          <strong className="card-value">{stats.by_color.length}</strong>
        </div>
      </section>

      <div className="main-grid">
        <section className="panel">
          <div className="panel-header">
            <h2>Color Breakdown</h2>
            {selectedColor && (
              <button className="link-btn" onClick={() => setSelectedColor("")}>
                Clear filter ({selectedColor})
              </button>
            )}
          </div>

          {stats.by_color.length === 0 ? (
            <p className="empty-text">No vehicle crossings recorded yet.</p>
          ) : (
            <div className="color-list">
              {stats.by_color.map((item) => {
                const pct =
                  stats.total_vehicles > 0
                    ? Math.round((item.count / stats.total_vehicles) * 100)
                    : 0;
                const isActive = selectedColor === item.color.toLowerCase();

                return (
                  <button
                    key={item.color}
                    className={`color-row ${isActive ? "active" : ""}`}
                    onClick={() =>
                      setSelectedColor(isActive ? "" : item.color.toLowerCase())
                    }
                  >
                    <div className="color-meta">
                      <span
                        className="swatch"
                        style={{
                          backgroundColor:
                            COLOR_SWATCH[item.color.toLowerCase()] || "#cbd5e1",
                        }}
                      />
                      <span className="color-name">{item.color}</span>
                    </div>
                    <div className="bar-track">
                      <div className="bar-fill" style={{ width: `${pct}%` }} />
                    </div>
                    <span className="color-count">
                      {item.count} ({pct}%)
                    </span>
                  </button>
                );
              })}
            </div>
          )}
        </section>

        <section className="panel">
          <div className="panel-header">
            <h2>Live Annotated Stream (HLS)</h2>
          </div>
          <form className="stream-form" onSubmit={handleStreamSubmit}>
            <input
              type="text"
              value={streamInput}
              onChange={(e) => setStreamInput(e.target.value)}
              placeholder="http://localhost:8888/annotated/index.m3u8"
            />
            <button type="submit" className="btn-secondary">
              Load
            </button>
          </form>
          <HlsPlayer url={hlsUrl} />
        </section>
      </div>

      <section className="panel">
        <div className="panel-header">
          <h2>Recent Vehicle Crossings</h2>
          <span className="muted">Showing latest {events.length} entries</span>
        </div>

        {events.length === 0 ? (
          <p className="empty-text">Waiting for crossing events from the pipeline...</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Event ID</th>
                  <th>Tracker Vehicle ID</th>
                  <th>Color</th>
                  <th>Direction</th>
                  <th>Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {events.map((ev) => (
                  <tr key={ev.id}>
                    <td>#{ev.id}</td>
                    <td>{ev.vehicle_id}</td>
                    <td>
                      <span className="color-cell">
                        <span
                          className="swatch"
                          style={{
                            backgroundColor:
                              COLOR_SWATCH[ev.color.toLowerCase()] || "#cbd5e1",
                          }}
                        />
                        {ev.color}
                      </span>
                    </td>
                    <td>
                      <span className={`dir-badge ${ev.direction}`}>{ev.direction}</span>
                    </td>
                    <td>{new Date(ev.timestamp).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
