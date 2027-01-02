-- Preserve previously recorded cursors and immutable migration history.
-- Earlier rows have no cycle history. Seed the same checkpoint as the first
-- observed cursor; subsequent advances persist Brent's bounded detector.
ALTER TABLE matrix_turn_recovery RENAME TO matrix_turn_recovery_before_cycle;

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

-- SHA-256 of the existing cursor domain followed by the None discriminator.
INSERT INTO matrix_turn_recovery (
    event_id, thread_id, turn_id, cursor,
    cycle_anchor_sha256, cycle_power, cycle_distance
)
SELECT event_id, thread_id, turn_id, cursor,
       'fde3d4b6734352f11ee295c7f5dcfaf78ded628f801acd0ac040ce727e3bcd22', 1, 1
FROM matrix_turn_recovery_before_cycle;

DROP TABLE matrix_turn_recovery_before_cycle;
