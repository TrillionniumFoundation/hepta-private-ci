-- Add the bounded-feedback profile after the unchanged 22-migration lineage.
-- Its tables and outbox never alias the existing neural Circuit V2 tables.
-- Historical donor databases require a separate exact-history compatibility path.

-- A versioned profile in the existing per-Agent owner, not new V1 semantics.
CREATE TABLE bounded_circuit_v2_definitions (
    owner_agent_id TEXT NOT NULL,
    circuit_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version > 0),
    definition_digest TEXT NOT NULL CHECK (length(definition_digest) = 64),
    definition_json TEXT NOT NULL CHECK (length(definition_json) <= 262144),
    PRIMARY KEY (owner_agent_id, circuit_id, version),
    UNIQUE (owner_agent_id, definition_digest)
);
CREATE TABLE bounded_circuit_v2_runs (
    owner_agent_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    definition_digest TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision >= 0),
    state_json TEXT NOT NULL CHECK (length(state_json) <= 8388608),
    state_digest TEXT NOT NULL CHECK (length(state_digest) = 64),
    last_event_digest TEXT NOT NULL CHECK (length(last_event_digest) = 64),
    PRIMARY KEY (owner_agent_id, run_id),
    FOREIGN KEY (owner_agent_id, definition_digest)
        REFERENCES bounded_circuit_v2_definitions(owner_agent_id, definition_digest)
);
CREATE TABLE bounded_circuit_v2_events (
    owner_agent_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    seq INTEGER NOT NULL CHECK (seq >= 0),
    command_id TEXT NOT NULL,
    command_digest TEXT NOT NULL CHECK (length(command_digest) = 64),
    event_json TEXT NOT NULL CHECK (length(event_json) <= 131072),
    previous_digest TEXT NOT NULL CHECK (length(previous_digest) = 64),
    state_digest TEXT NOT NULL CHECK (length(state_digest) = 64),
    event_digest TEXT NOT NULL CHECK (length(event_digest) = 64),
    PRIMARY KEY (owner_agent_id, run_id, seq),
    UNIQUE (owner_agent_id, run_id, command_id),
    FOREIGN KEY (owner_agent_id, run_id) REFERENCES bounded_circuit_v2_runs(owner_agent_id, run_id)
);
CREATE TRIGGER bounded_circuit_v2_definition_owner BEFORE INSERT ON bounded_circuit_v2_definitions
WHEN NEW.owner_agent_id IS NOT (SELECT owner_agent_id FROM automation_meta WHERE singleton = 1)
BEGIN SELECT RAISE(ABORT, 'circuit owner mismatch'); END;
CREATE TRIGGER bounded_circuit_v2_run_owner BEFORE INSERT ON bounded_circuit_v2_runs
WHEN NEW.owner_agent_id IS NOT (SELECT owner_agent_id FROM automation_meta WHERE singleton = 1)
BEGIN SELECT RAISE(ABORT, 'circuit owner mismatch'); END;
CREATE TRIGGER bounded_circuit_v2_run_identity BEFORE UPDATE OF owner_agent_id, run_id, definition_digest ON bounded_circuit_v2_runs
WHEN NEW.owner_agent_id != OLD.owner_agent_id OR NEW.run_id != OLD.run_id OR NEW.definition_digest != OLD.definition_digest
BEGIN SELECT RAISE(ABORT, 'circuit run identity is immutable'); END;
CREATE TRIGGER bounded_circuit_v2_definition_no_update BEFORE UPDATE ON bounded_circuit_v2_definitions
BEGIN SELECT RAISE(ABORT, 'circuit definitions are immutable'); END;
CREATE TRIGGER bounded_circuit_v2_definition_no_delete BEFORE DELETE ON bounded_circuit_v2_definitions
BEGIN SELECT RAISE(ABORT, 'circuit definitions are immutable'); END;
CREATE TRIGGER bounded_circuit_v2_event_no_update BEFORE UPDATE ON bounded_circuit_v2_events
BEGIN SELECT RAISE(ABORT, 'circuit events are immutable'); END;
CREATE TRIGGER bounded_circuit_v2_event_no_delete BEFORE DELETE ON bounded_circuit_v2_events
BEGIN SELECT RAISE(ABORT, 'circuit events are immutable'); END;
CREATE TRIGGER bounded_circuit_v2_run_no_delete BEFORE DELETE ON bounded_circuit_v2_runs
BEGIN SELECT RAISE(ABORT, 'circuit runs retain unresolved work and history'); END;
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 23 WHERE singleton = 1 AND schema_version = 22;
CREATE TRIGGER automation_meta_no_update BEFORE UPDATE ON automation_meta
BEGIN SELECT RAISE(ABORT, 'automation owner metadata is immutable'); END;

-- Delivery metadata only. Neither this queue nor its ACK grants learning authority.
CREATE TABLE bounded_circuit_learning_outbox_v1 (
    owner_agent_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    intent_json TEXT NOT NULL CHECK(length(intent_json) <= 2048),
    request_digest TEXT,
    acknowledged_head TEXT,
    PRIMARY KEY(owner_agent_id, run_id),
    FOREIGN KEY(owner_agent_id, run_id) REFERENCES bounded_circuit_v2_runs(owner_agent_id, run_id),
    CHECK(request_digest IS NULL OR length(request_digest) = 64),
    CHECK(acknowledged_head IS NULL OR (request_digest IS NOT NULL AND length(acknowledged_head) = 64))
);

-- Retire only delivery capacity. Original identities and exact ACKs remain
-- durable in this same owner database and continue to fence every retry.
ALTER TABLE bounded_circuit_learning_outbox_v1 ADD COLUMN retired INTEGER NOT NULL DEFAULT 0
    CHECK(retired IN (0, 1) AND (retired = 0 OR acknowledged_head IS NOT NULL));

-- Active admission and pending polling must not scan cumulative retired history.
CREATE INDEX bounded_circuit_learning_outbox_active_v1
    ON bounded_circuit_learning_outbox_v1(owner_agent_id, run_id) WHERE retired = 0;
CREATE INDEX bounded_circuit_learning_outbox_pending_v1
    ON bounded_circuit_learning_outbox_v1(owner_agent_id, run_id) WHERE acknowledged_head IS NULL;
