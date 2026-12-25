-- Preserve exact Source16d histories, then migrate actual bounded records into the canonical namespace.
DROP TRIGGER circuit_v2_definition_no_delete;
DROP TRIGGER circuit_v2_definition_no_update;
DROP TRIGGER circuit_v2_definition_owner;
DROP TRIGGER circuit_v2_event_no_delete;
DROP TRIGGER circuit_v2_event_no_update;
DROP TRIGGER circuit_v2_run_identity;
DROP TRIGGER circuit_v2_run_no_delete;
DROP TRIGGER circuit_v2_run_owner;
ALTER TABLE circuit_v2_definitions RENAME TO source16d_circuit_v2_definitions;
ALTER TABLE circuit_v2_runs RENAME TO source16d_circuit_v2_runs;
ALTER TABLE circuit_v2_events RENAME TO source16d_circuit_v2_events;
ALTER TABLE circuit_learning_outbox_v1 RENAME TO source16d_circuit_learning_outbox_v1;

-- Begin unchanged canonical 0021_neural_circuit_v2.sql
-- Neural Circuit V2 is an additive owner-local execution layer.  It does not
-- change TaskFlow V1 rows or permit older decoders to consume V2 records.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 20 WHERE singleton = 1 AND schema_version = 19;
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;

CREATE TABLE circuit_v2_definitions (
    owner_agent_id TEXT NOT NULL,
    circuit_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version > 0),
    definition_digest TEXT NOT NULL,
    definition_json TEXT NOT NULL,
    compatibility_source_digest TEXT,
    registered_at_ms INTEGER NOT NULL CHECK (registered_at_ms >= 0),
    PRIMARY KEY (owner_agent_id, circuit_id, version)
);

CREATE TABLE circuit_v2_runs (
    owner_agent_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    circuit_id TEXT NOT NULL,
    circuit_version INTEGER NOT NULL CHECK (circuit_version > 0),
    definition_digest TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('queued', 'running', 'succeeded', 'failed', 'abstained', 'cancelled')
    ),
    next_activation_id INTEGER NOT NULL CHECK (next_activation_id > 0),
    max_rounds INTEGER NOT NULL CHECK (max_rounds > 0),
    max_activations INTEGER NOT NULL CHECK (max_activations > 0),
    fleet_lease_json TEXT NOT NULL,
    owner_id TEXT,
    owner_epoch INTEGER,
    generation INTEGER,
    fencing_token TEXT,
    lease_expires_at_ms INTEGER,
    created_at_ms INTEGER NOT NULL CHECK (created_at_ms >= 0),
    updated_at_ms INTEGER NOT NULL CHECK (updated_at_ms >= 0),
    PRIMARY KEY (owner_agent_id, run_id),
    FOREIGN KEY (owner_agent_id, circuit_id, circuit_version)
        REFERENCES circuit_v2_definitions(owner_agent_id, circuit_id, version),
    CHECK (
        (owner_id IS NULL AND owner_epoch IS NULL AND generation IS NULL
         AND fencing_token IS NULL AND lease_expires_at_ms IS NULL)
        OR
        (owner_id IS NOT NULL AND owner_epoch IS NOT NULL AND generation IS NOT NULL
         AND fencing_token IS NOT NULL AND lease_expires_at_ms IS NOT NULL)
    )
);

CREATE TABLE circuit_v2_activations (
    owner_agent_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    activation_id INTEGER NOT NULL CHECK (activation_id > 0),
    round INTEGER NOT NULL CHECK (round > 0),
    node_id TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('ready', 'claimed', 'completed')),
    input_digest TEXT NOT NULL,
    predecessor_activation_id INTEGER,
    completion_id TEXT,
    completion_json TEXT,
    created_at_ms INTEGER NOT NULL CHECK (created_at_ms >= 0),
    updated_at_ms INTEGER NOT NULL CHECK (updated_at_ms >= 0),
    PRIMARY KEY (owner_agent_id, run_id, activation_id),
    UNIQUE (owner_agent_id, run_id, round, node_id),
    FOREIGN KEY (owner_agent_id, run_id)
        REFERENCES circuit_v2_runs(owner_agent_id, run_id)
);

CREATE INDEX circuit_v2_ready_idx
    ON circuit_v2_activations(owner_agent_id, run_id, state, round, activation_id);

CREATE INDEX circuit_v2_run_state_idx
    ON circuit_v2_runs(owner_agent_id, state, updated_at_ms, run_id);

-- End unchanged canonical 0021_neural_circuit_v2.sql

-- Begin unchanged canonical 0022_finalize_converged_v20_lineages.sql
-- The provider identity and circuit migrations originally both used v20.
-- Their independent SQL and migration checksums are preserved unchanged.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 22 WHERE singleton = 1 AND schema_version = 20;
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;

-- End unchanged canonical 0022_finalize_converged_v20_lineages.sql

-- Begin unchanged canonical 0023_bounded_circuit.sql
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

-- End unchanged canonical 0023_bounded_circuit.sql

-- Begin unchanged canonical 0024_bounded_task_listing.sql
-- Preserve every historical migration and every task/occurrence. Keyset reads
-- need this creation-order index; no offset or whole-history copy is required.
CREATE INDEX automation_tasks_listing_idx ON automation_tasks(created_at_ms, task_id);
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 20 WHERE singleton = 1;
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;

-- End unchanged canonical 0024_bounded_task_listing.sql

-- Begin unchanged canonical 0025_finalize_bounded_listing_lineage.sql
-- The original listing migration keeps its exact SQL and checksum at version 24.
-- A canonical upgrade runs it after version 23 and emits metadata 20.
-- A remapped listing-v20 owner skips it after completing versions 20 through 23.
-- Both histories converge here without rewriting any earlier migration checksum.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 25
WHERE singleton = 1 AND schema_version IN (20, 23);
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;

-- End unchanged canonical 0025_finalize_bounded_listing_lineage.sql

-- Begin unchanged canonical 0026_exact_effect_wire_recovery.sql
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

-- End unchanged canonical 0026_exact_effect_wire_recovery.sql

-- Begin unchanged canonical 0027_finalize_exact_wire_lineage.sql
-- Preserve both original version-23 migration bodies and every prior checksum.
-- Canonical owners reach 25 before running the original wire SQL at 26.
-- An original wire-v23 owner relocates that exact journal row to 26, then runs
-- the missing bounded-circuit/listing migrations 23..25 in the owner transaction.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 27
WHERE singleton = 1 AND schema_version IN (23, 25);
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;

-- End unchanged canonical 0027_finalize_exact_wire_lineage.sql

CREATE TEMP TABLE source16d_transfer_check (verified INTEGER NOT NULL CHECK (verified = 1));
INSERT INTO bounded_circuit_v2_definitions SELECT * FROM source16d_circuit_v2_definitions;
INSERT INTO source16d_transfer_check SELECT CASE WHEN EXISTS(SELECT * FROM source16d_circuit_v2_definitions EXCEPT SELECT * FROM bounded_circuit_v2_definitions) OR EXISTS(SELECT * FROM bounded_circuit_v2_definitions EXCEPT SELECT * FROM source16d_circuit_v2_definitions) THEN 0 ELSE 1 END;
INSERT INTO bounded_circuit_v2_runs SELECT * FROM source16d_circuit_v2_runs;
INSERT INTO source16d_transfer_check SELECT CASE WHEN EXISTS(SELECT * FROM source16d_circuit_v2_runs EXCEPT SELECT * FROM bounded_circuit_v2_runs) OR EXISTS(SELECT * FROM bounded_circuit_v2_runs EXCEPT SELECT * FROM source16d_circuit_v2_runs) THEN 0 ELSE 1 END;
INSERT INTO bounded_circuit_v2_events SELECT * FROM source16d_circuit_v2_events;
INSERT INTO source16d_transfer_check SELECT CASE WHEN EXISTS(SELECT * FROM source16d_circuit_v2_events EXCEPT SELECT * FROM bounded_circuit_v2_events) OR EXISTS(SELECT * FROM bounded_circuit_v2_events EXCEPT SELECT * FROM source16d_circuit_v2_events) THEN 0 ELSE 1 END;
INSERT INTO bounded_circuit_learning_outbox_v1 SELECT * FROM source16d_circuit_learning_outbox_v1;
INSERT INTO source16d_transfer_check SELECT CASE WHEN EXISTS(SELECT * FROM source16d_circuit_learning_outbox_v1 EXCEPT SELECT * FROM bounded_circuit_learning_outbox_v1) OR EXISTS(SELECT * FROM bounded_circuit_learning_outbox_v1 EXCEPT SELECT * FROM source16d_circuit_learning_outbox_v1) THEN 0 ELSE 1 END;
INSERT INTO taskflow_effect_dispatch_payloads (owner_agent_id, run_id, step_id, attempt, payload_digest, wire_payload) SELECT owner_agent_id, run_id, step_id, attempt, payload_digest, wire_payload FROM taskflow_effect_dispatch_attempts WHERE wire_payload IS NOT NULL;
INSERT INTO source16d_transfer_check SELECT CASE WHEN EXISTS(SELECT owner_agent_id, run_id, step_id, attempt, payload_digest, wire_payload FROM taskflow_effect_dispatch_attempts WHERE wire_payload IS NOT NULL EXCEPT SELECT owner_agent_id, run_id, step_id, attempt, payload_digest, wire_payload FROM taskflow_effect_dispatch_payloads) OR EXISTS(SELECT owner_agent_id, run_id, step_id, attempt, payload_digest, wire_payload FROM taskflow_effect_dispatch_payloads EXCEPT SELECT owner_agent_id, run_id, step_id, attempt, payload_digest, wire_payload FROM taskflow_effect_dispatch_attempts WHERE wire_payload IS NOT NULL) THEN 0 ELSE 1 END;
DROP TABLE source16d_circuit_learning_outbox_v1;
DROP TABLE source16d_circuit_v2_events;
DROP TABLE source16d_circuit_v2_runs;
DROP TABLE source16d_circuit_v2_definitions;
DROP TRIGGER taskflow_effect_dispatch_attempts_require_recovery_material;
ALTER TABLE taskflow_effect_dispatch_attempts DROP COLUMN wire_payload;
DROP TABLE source16d_transfer_check;
