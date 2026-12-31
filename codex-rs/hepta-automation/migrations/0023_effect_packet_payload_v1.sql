-- Explicit public-packet recovery material in the original TaskFlow owner.
-- Existing digest-only attempts remain unchanged; no legacy bytes are invented.
CREATE TABLE taskflow_effect_packet_payload_v1 (
    owner_agent_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    step_id TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    payload_digest TEXT NOT NULL CHECK (
        length(payload_digest) = 64 AND payload_digest NOT GLOB '*[^0-9a-f]*'
    ),
    payload BLOB NOT NULL CHECK (
        typeof(payload) = 'blob' AND length(payload) BETWEEN 1 AND 1048576
    ),
    PRIMARY KEY(owner_agent_id, run_id, step_id, attempt),
    FOREIGN KEY(owner_agent_id, run_id, step_id, attempt)
        REFERENCES taskflow_effect_dispatch_attempts(owner_agent_id, run_id, step_id, attempt)
);
CREATE TRIGGER taskflow_effect_packet_payload_v1_no_update
BEFORE UPDATE ON taskflow_effect_packet_payload_v1
BEGIN
    SELECT RAISE(ABORT, 'TaskFlow exact packet recovery bytes are immutable');
END;
CREATE TRIGGER taskflow_effect_packet_payload_v1_no_delete
BEFORE DELETE ON taskflow_effect_packet_payload_v1
BEGIN
    SELECT RAISE(ABORT, 'TaskFlow exact packet recovery bytes are immutable');
END;
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 23 WHERE singleton = 1 AND schema_version = 22;
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
