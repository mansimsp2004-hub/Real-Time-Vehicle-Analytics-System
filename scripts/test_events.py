"""Quick helper to push sample crossing events into PostgreSQL for testing the API and UI."""
import os
import random
import time
from datetime import datetime, timezone

import psycopg2
from dotenv import load_dotenv

load_dotenv()

COLORS = ["white", "black", "silver", "blue", "red", "grey"]
DIRECTIONS = ["inbound", "outbound"]


def main():
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "vehicle_analytics"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "postgres"),
    )
    conn.autocommit = True

    vehicle_id = 100
    print("Inserting sample vehicle events every 2 seconds (Ctrl+C to stop)...")
    try:
        while True:
            vehicle_id += 1
            color = random.choice(COLORS)
            direction = random.choice(DIRECTIONS)
            ts = datetime.now(timezone.utc)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO vehicle_events (vehicle_id, color, direction, timestamp)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (vehicle_id, color, direction, ts),
                )
            print(f"Inserted vehicle_id={vehicle_id}, color={color}, direction={direction}")
            time.sleep(2)
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
