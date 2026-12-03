import os
import time
import queue
import threading
from datetime import datetime, timezone

import psycopg2
from dotenv import load_dotenv
from pyservicemaker import Pipeline, Flow, BatchMetadataOperator, Probe, RenderMode

load_dotenv()

RTSP_URL = os.getenv("RTSP_URL", "rtsp://mediamtx:8554/traffic")
RTSP_OUT_PORT = int(os.getenv("RTSP_OUT_PORT", "8554"))
RTSP_OUT_MOUNT = os.getenv("RTSP_OUT_MOUNT", "/annotated")

PG_HOST = os.getenv("POSTGRES_HOST", "postgres")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
PG_DB = os.getenv("POSTGRES_DB", "vehicle_analytics")
PG_USER = os.getenv("POSTGRES_USER", "postgres")
PG_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")

CONFIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "configs")
PGIE_CONFIG = os.getenv("PGIE_CONFIG", os.path.join(CONFIG_DIR, "config_infer_primary.txt"))
SGIE_CONFIG = os.getenv("SGIE_CONFIG", os.path.join(CONFIG_DIR, "config_infer_secondary.txt"))
TRACKER_CONFIG = os.getenv("TRACKER_CONFIG", os.path.join(CONFIG_DIR, "config_tracker_NvDCF.yml"))
ANALYTICS_CONFIG = os.getenv("ANALYTICS_CONFIG", os.path.join(CONFIG_DIR, "config_nvdsanalytics.txt"))
TRACKER_LIB = "/opt/nvidia/deepstream/deepstream/lib/libnvds_nvmultiobjecttracker.so"

# Primary_Detector classes: 0 = Car, 1 = Bicycle/Two-wheeler
VEHICLE_CLASS_IDS = {0, 1}

# Shared queue so frame callbacks never block on PostgreSQL I/O
event_queue = queue.Queue(maxsize=1000)


def db_writer_worker(stop_event: threading.Event):
    """Background worker that drains crossing events and inserts them into PostgreSQL."""
    conn = None
    while not stop_event.is_set():
        try:
            event = event_queue.get(timeout=0.5)
        except queue.Empty:
            continue

        try:
            if conn is None or conn.closed:
                conn = psycopg2.connect(
                    host=PG_HOST,
                    port=PG_PORT,
                    dbname=PG_DB,
                    user=PG_USER,
                    password=PG_PASSWORD,
                )
                conn.autocommit = True

            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO vehicle_events (vehicle_id, color, direction, timestamp)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (event["vehicle_id"], event["color"], event["direction"], event["timestamp"]),
                )
            print(
                f"[DB] Logged vehicle_id={event['vehicle_id']} "
                f"color={event['color']} direction={event['direction']}"
            )
        except Exception as exc:
            print(f"[DB] Insert failed: {exc}")
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass
                conn = None
            time.sleep(1.0)
        finally:
            event_queue.task_done()

    if conn and not conn.closed:
        conn.close()


def extract_vehicle_color(obj_meta) -> str:
    """Read the secondary classifier color label attached to a tracked vehicle."""
    for cls_meta in obj_meta.classifier_items:
        if cls_meta.n_labels > 0:
            label = cls_meta.get_n_label(0)
            if label:
                return label.strip().lower()
    return "unknown"


class VehicleCrossingExtractor(BatchMetadataOperator):
    """Inspects tracker IDs, SGIE color labels, and nvdsanalytics line-crossings."""

    def __init__(self):
        super().__init__()
        self.counted_ids = set()

    def handle_metadata(self, batch_meta):
        for frame_meta in batch_meta.frame_items:
            for obj_meta in frame_meta.object_items:
                if obj_meta.class_id not in VEHICLE_CLASS_IDS:
                    continue

                vehicle_id = int(obj_meta.object_id)
                color = extract_vehicle_color(obj_meta)

                for user_meta in obj_meta.nvdsanalytics_obj_items:
                    analytics_info = user_meta.as_nvdsanalytics_obj()
                    if analytics_info.lc_status and vehicle_id not in self.counted_ids:
                        self.counted_ids.add(vehicle_id)
                        direction = analytics_info.lc_status[0]
                        try:
                            event_queue.put_nowait({
                                "vehicle_id": vehicle_id,
                                "color": color,
                                "direction": direction,
                                "timestamp": datetime.now(timezone.utc),
                            })
                        except queue.Full:
                            print("[WARN] Event queue full, dropping crossing event")


def main():
    stop_event = threading.Event()
    writer_thread = threading.Thread(target=db_writer_worker, args=(stop_event,), daemon=True)
    writer_thread.start()

    # Wait briefly for MediaMTX + streamer to publish the RTSP input stream
    time.sleep(3)

    pipeline = Pipeline("vehicle-analytics-pipeline")
    extractor = VehicleCrossingExtractor()

    print(f"[PIPE] Reading RTSP stream: {RTSP_URL}")
    print(f"[PIPE] Publishing annotated RTSP on port {RTSP_OUT_PORT}{RTSP_OUT_MOUNT}")

    try:
        (
            Flow(pipeline)
            .batch_capture([RTSP_URL], width=1280, height=720, batch_size=1, live_source=True)
            .infer(PGIE_CONFIG)
            .track(ll_config_file=TRACKER_CONFIG, ll_lib_file=TRACKER_LIB)
            .infer(SGIE_CONFIG)
            .analyze(ANALYTICS_CONFIG)
            .attach(what=Probe("crossing_extractor", extractor))
            .render(
                mode=RenderMode.STREAM,
                enable_osd=True,
                rtsp_mount_point=RTSP_OUT_MOUNT,
                rtsp_port=RTSP_OUT_PORT,
            )()
        )
    except KeyboardInterrupt:
        print("[PIPE] Stopped by user")
    finally:
        stop_event.set()
        writer_thread.join(timeout=3.0)


if __name__ == "__main__":
    main()
