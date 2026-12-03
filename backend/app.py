import os
from flask import Flask, jsonify, request
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

PG_HOST = os.getenv("POSTGRES_HOST", "localhost")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
PG_DB = os.getenv("POSTGRES_DB", "vehicle_analytics")
PG_USER = os.getenv("POSTGRES_USER", "postgres")
PG_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")
API_PORT = int(os.getenv("API_PORT", "5000"))


def get_conn():
    return psycopg2.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DB,
        user=PG_USER,
        password=PG_PASSWORD,
        cursor_factory=RealDictCursor,
    )


def ensure_schema():
    """Create the vehicle_events table if it does not already exist."""
    ddl = """
    CREATE TABLE IF NOT EXISTS vehicle_events (
        id SERIAL PRIMARY KEY,
        vehicle_id INTEGER NOT NULL,
        color VARCHAR(32) NOT NULL DEFAULT 'unknown',
        direction VARCHAR(16) NOT NULL DEFAULT 'inbound',
        timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    CREATE INDEX IF NOT EXISTS idx_vehicle_events_timestamp
        ON vehicle_events (timestamp DESC);
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(ddl)
        conn.commit()


@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


@app.route("/api/health", methods=["GET"])
def health():
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return jsonify({"status": "ok", "database": "connected"})
    except Exception as exc:
        return jsonify({"status": "error", "database": str(exc)}), 500


@app.route("/api/stats", methods=["GET"])
def get_stats():
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS total FROM vehicle_events")
                total = cur.fetchone()["total"]

                cur.execute(
                    """
                    SELECT color, COUNT(*) AS count
                    FROM vehicle_events
                    GROUP BY color
                    ORDER BY count DESC, color ASC
                    """
                )
                by_color = cur.fetchall()

                cur.execute(
                    """
                    SELECT direction, COUNT(*) AS count
                    FROM vehicle_events
                    GROUP BY direction
                    ORDER BY count DESC
                    """
                )
                by_direction = cur.fetchall()

        return jsonify(
            {
                "total_vehicles": total,
                "by_color": by_color,
                "by_direction": by_direction,
            }
        )
    except Exception as exc:
        return jsonify({"error": f"Database error: {exc}"}), 500


@app.route("/api/events", methods=["GET"])
def get_events():
    limit = request.args.get("limit", default=25, type=int)
    limit = max(1, min(limit, 200))
    color_filter = request.args.get("color", default="", type=str).strip().lower()

    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                if color_filter:
                    cur.execute(
                        """
                        SELECT id, vehicle_id, color, direction, timestamp
                        FROM vehicle_events
                        WHERE LOWER(color) = %s
                        ORDER BY timestamp DESC, id DESC
                        LIMIT %s
                        """,
                        (color_filter, limit),
                    )
                else:
                    cur.execute(
                        """
                        SELECT id, vehicle_id, color, direction, timestamp
                        FROM vehicle_events
                        ORDER BY timestamp DESC, id DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                rows = cur.fetchall()

        for row in rows:
            if row.get("timestamp"):
                row["timestamp"] = row["timestamp"].isoformat()

        return jsonify({"events": rows})
    except Exception as exc:
        return jsonify({"error": f"Database error: {exc}"}), 500


@app.route("/api/events", methods=["DELETE"])
def clear_events():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE vehicle_events RESTART IDENTITY")
        conn.commit()
    return jsonify({"status": "cleared"})


if __name__ == "__main__":
    try:
        ensure_schema()
    except Exception as exc:
        print(f"Warning: could not initialize DB schema on startup: {exc}")
    app.run(host="0.0.0.0", port=API_PORT, debug=False)
