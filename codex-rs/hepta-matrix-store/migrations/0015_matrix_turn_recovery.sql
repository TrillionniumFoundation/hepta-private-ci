-- Owner-local observation progress. History cannot create or change admission.
CREATE TABLE matrix_turn_recovery (
    event_id TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL CHECK (length(thread_id) > 0),
    turn_id TEXT NOT NULL CHECK (length(turn_id) > 0),
    cursor TEXT NOT NULL CHECK (length(cursor) > 0 AND length(cursor) <= 4096),
    cycle_anchor_sha256 TEXT NOT NULL CHECK (length(cycle_anchor_sha256) = 64),
    cycle_power INTEGER NOT NULL CHECK (cycle_power > 0),
    cycle_distance INTEGER NOT NULL CHECK (cycle_distance > 0 AND cycle_distance <= cycle_power),
    FOREIGN KEY (event_id) REFERENCES inbox_dispatches(event_id) ON DELETE RESTRICT
) STRICT;
