-- One durable admission per original Circuit activation. Unknown never resets.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 23 WHERE singleton = 1 AND schema_version = 22;
CREATE TRIGGER automation_meta_no_update BEFORE UPDATE ON automation_meta
BEGIN SELECT RAISE(ABORT, 'automation owner metadata is immutable'); END;

CREATE TABLE circuit_v2_computations (
    owner_agent_id TEXT NOT NULL,
    run_id TEXT NOT NULL CHECK (length(run_id) BETWEEN 1 AND 256),
    activation_id INTEGER NOT NULL CHECK (activation_id BETWEEN 1 AND 65536),
    input_digest TEXT NOT NULL CHECK (length(input_digest) = 64),
    profile_digest TEXT NOT NULL CHECK (length(profile_digest) = 64),
    request_digest TEXT NOT NULL CHECK (length(request_digest) = 64),
    request_bytes BLOB NOT NULL CHECK (
        typeof(request_bytes) = 'blob' AND length(request_bytes) BETWEEN 1 AND 65536
    ),
    response_digest TEXT,
    response_bytes BLOB,
    admitted_at_ms INTEGER NOT NULL CHECK (admitted_at_ms >= 0),
    completed_at_ms INTEGER,
    PRIMARY KEY (owner_agent_id, run_id, activation_id),
    FOREIGN KEY (owner_agent_id, run_id, activation_id)
        REFERENCES circuit_v2_activations(owner_agent_id, run_id, activation_id),
    CHECK (
        (response_digest IS NULL AND response_bytes IS NULL AND completed_at_ms IS NULL)
        OR
        (response_digest IS NOT NULL AND length(response_digest) = 64
         AND response_bytes IS NOT NULL AND typeof(response_bytes) = 'blob'
         AND length(response_bytes) BETWEEN 1 AND 65536
         AND completed_at_ms IS NOT NULL AND completed_at_ms >= admitted_at_ms)
    )
);

CREATE TRIGGER circuit_v2_computations_no_delete BEFORE DELETE ON circuit_v2_computations
BEGIN SELECT RAISE(ABORT, 'Circuit computation admission cannot be deleted'); END;

-- REPLACE must not erase a pending admission even when recursive_triggers is off.
CREATE TRIGGER circuit_v2_computations_no_replace BEFORE INSERT ON circuit_v2_computations
WHEN EXISTS (
    SELECT 1 FROM circuit_v2_computations
    WHERE owner_agent_id = NEW.owner_agent_id AND run_id = NEW.run_id
      AND activation_id = NEW.activation_id
)
BEGIN SELECT RAISE(ABORT, 'Circuit computation admission already exists'); END;

CREATE TRIGGER circuit_v2_computations_immutable BEFORE UPDATE ON circuit_v2_computations
WHEN NEW.owner_agent_id IS NOT OLD.owner_agent_id
  OR NEW.run_id IS NOT OLD.run_id OR NEW.activation_id IS NOT OLD.activation_id
  OR NEW.input_digest IS NOT OLD.input_digest OR NEW.profile_digest IS NOT OLD.profile_digest
  OR NEW.request_digest IS NOT OLD.request_digest OR NEW.request_bytes IS NOT OLD.request_bytes
  OR NEW.admitted_at_ms IS NOT OLD.admitted_at_ms
  OR OLD.response_bytes IS NOT NULL OR NEW.response_bytes IS NULL
BEGIN SELECT RAISE(ABORT, 'Circuit computation identity and completed response are immutable'); END;
