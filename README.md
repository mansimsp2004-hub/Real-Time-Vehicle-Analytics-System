# Real-Time Vehicle Analytics Pipeline

End-to-end computer vision pipeline that ingests a live RTSP video stream via MediaMTX, runs vehicle detection, color classification, tracking, and line-crossing analytics in NVIDIA DeepStream, logs events to PostgreSQL, and displays live counts on a React dashboard.

## Architecture

```
Camera / MP4 (FFmpeg)
   │  RTSP (rtsp://localhost:8554/traffic)
   ▼
MediaMTX
   │
   ▼
NVIDIA DeepStream Pipeline (deepstream/pipeline.py)
   ├─ nvstreammux      (batching / stream muxing)
   ├─ nvinfer (PGIE)   (vehicle detection)
   ├─ nvtracker        (NvDCF multi-object tracking IDs)
   ├─ nvinfer (SGIE)   (secondary vehicle color classification)
   ├─ nvdsanalytics    (line-crossing detection)
   ├─ Pad Probe        (deduplicates by vehicle_id, pushes to DB queue)
   └─ nvdsosd + RTSP   (optional annotated output -> rtsp://localhost:8554/annotated)
   │
   ▼
PostgreSQL (vehicle_events)
   │
   ▼
Flask REST API (backend/app.py) ──▶ React Dashboard (frontend/) + HLS Live Player
```

## Project Layout

- `mediamtx.yml` — MediaMTX configuration for RTSP ingestion and HLS/WebRTC playback.
- `db/init.sql` — PostgreSQL schema (`vehicle_events`).
- `deepstream/pipeline.py` — DeepStream GStreamer Python pipeline with async PostgreSQL writer.
- `deepstream/configs/` — `nvinfer` primary/secondary configs, NvDCF tracker YAML, and `nvdsanalytics` line-crossing config.
- `backend/app.py` — Flask API (`/api/stats`, `/api/events`, `/api/health`).
- `frontend/` — React + Vite dashboard with live metrics, color filter, recent events table, and HLS video player.
- `scripts/stream_video.ps1` — Loops a local MP4 file to MediaMTX using FFmpeg.
- `scripts/test_events.py` — Inserts sample crossing events into PostgreSQL to test the API and UI without running DeepStream.

## Prerequisites

- **Docker & Docker Compose** (with NVIDIA Container Toolkit / `nvidia` runtime if running DeepStream in Docker)
- **NVIDIA DeepStream SDK 9.2** (`ghcr.io/nvidia/deepstream:9.2-samples-multiarch`)
- **PostgreSQL 16/17**
- **Node.js 20+** and **npm**
- **Python 3.10+** (`Flask`, `psycopg2-binary`, `python-dotenv`)
- **FFmpeg** (included via the `streamer` Docker service, or installed locally for custom MP4 files)

## Quick Start (Docker Compose)

1. Copy the environment template if you want custom credentials:
   ```bash
   cp .env.example .env
   ```

2. Start MediaMTX, PostgreSQL, the Flask API, and the React UI:
   ```bash
   docker compose up -d --build
   ```

3. Start the FFmpeg RTSP streamer (`sample_720p.mp4`) and the DeepStream pipeline container (requires NVIDIA GPU):
   ```bash
   docker compose --profile gpu up -d --build
   ```

4. (Optional) To publish your own local MP4 video instead of the built-in sample stream:
   ```powershell
   .\scripts\stream_video.ps1 -VideoPath .\traffic.mp4
   ```

5. Open the dashboard at `http://localhost:5173`. The **Live Annotated Stream (HLS)** player connects to `http://localhost:8888/annotated/index.m3u8`.

## Running Locally (Without Docker for API & UI)

If you already have PostgreSQL, Python, and Node.js installed locally:

1. Create the database `vehicle_analytics` in PostgreSQL and run `db/init.sql` (the backend also creates the table automatically on startup if it is missing).
2. Copy `.env.example` to `.env` and update `POSTGRES_PASSWORD` if needed.
3. Start the Flask backend:
   ```bash
   python backend/app.py
   ```
4. Start the React frontend:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
5. (Optional) Test the dashboard with sample events:
   ```bash
   python scripts/test_events.py
   ```

## Pipeline Configuration Notes

- **Primary Detector (`deepstream/configs/config_infer_primary.txt`)**: Configured with `gie-unique-id=1` using DeepStream's TrafficCamNet / Primary_Detector model (`Car`, `Bicycle`, `Person`, `Roadsign`).
- **Tracker (`deepstream/configs/config_tracker_NvDCF.yml`)**: Uses `libnvds_nvmultiobjecttracker.so` with NvDCF so each vehicle keeps a consistent `object_id` across frames.
- **Secondary Classifier (`deepstream/configs/config_infer_secondary.txt`)**: Runs in secondary mode (`process-mode=2`, `operate-on-gie-id=1`, `operate-on-class-ids=0;1`) on cropped vehicle bounding boxes to classify vehicle color.
- **Line Crossing (`deepstream/configs/config_nvdsanalytics.txt`)**: Defines an `inbound` and `outbound` line across a `1280x720` frame. Adjust the line coordinates under `[line-crossing-stream-0]` to match your camera angle.
- **Async DB Persistence**: Inside `analytics_src_pad_buffer_probe`, each `vehicle_id` is checked against `counted_vehicle_ids` so it is only logged once. Events are placed on an in-memory `queue.Queue` and written to PostgreSQL by a background thread so GStreamer frame processing never blocks on database I/O.
