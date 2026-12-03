-- Vehicle crossing events table
CREATE TABLE IF NOT EXISTS vehicle_events (
    id SERIAL PRIMARY KEY,
    vehicle_id INTEGER NOT NULL,
    color VARCHAR(32) NOT NULL DEFAULT 'unknown',
    direction VARCHAR(16) NOT NULL DEFAULT 'inbound',
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_vehicle_events_timestamp
    ON vehicle_events (timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_vehicle_events_color
    ON vehicle_events (color);
