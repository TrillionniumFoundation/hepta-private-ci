-- Explicit exact-wire recovery for providers that require the original packet.
-- Digest-only HTTP/async entry points do not populate this table. Old attempts
-- are never backfilled. A new payload and its attempt commit together.
CREATE TABLE taskflow_effect_dispatch_payloads (
    owner_agent_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    step_id TEXT NOT NULL,
    attempt INTEGER NOT NULL CHECK (attempt > 0 AND attempt <= 1000000),
    payload_digest TEXT NOT NULL CHECK (
        length(payload_digest) = 64 AND payload_digest NOT GLOB '*[^0-9a-f]*'
    ),
    wire_payload BLOB NOT NULL CHECK (
        typeof(wire_payload) = 'blob' AND length(wire_payload) BETWEEN 1 AND 1048576
    ),
    PRIMARY KEY(owner_agent_id, run_id, step_id, attempt),
    FOREIGN KEY(owner_agent_id, run_id, step_id, attempt)
        REFERENCES taskflow_effect_dispatch_attempts(owner_agent_id, run_id, step_id, attempt)
);

CREATE TRIGGER taskflow_effect_dispatch_payloads_no_update
BEFORE UPDATE ON taskflow_effect_dispatch_payloads
BEGIN
    SELECT RAISE(ABORT, 'TaskFlow effect recovery payloads are immutable');
END;

CREATE TRIGGER taskflow_effect_dispatch_payloads_no_delete
BEFORE DELETE ON taskflow_effect_dispatch_payloads
BEGIN
    SELECT RAISE(ABORT, 'TaskFlow effect recovery payloads are immutable');
END;

DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 23 WHERE singleton = 1 AND schema_version = 22;
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
