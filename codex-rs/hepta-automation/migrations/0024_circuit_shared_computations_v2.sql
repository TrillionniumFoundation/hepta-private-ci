-- One shared physical attempt, distinct from each member's fenced adoption.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 24 WHERE singleton = 1 AND schema_version = 23;
CREATE TRIGGER automation_meta_no_update BEFORE UPDATE ON automation_meta
BEGIN SELECT RAISE(ABORT, 'automation owner metadata is immutable'); END;

CREATE TABLE circuit_v2_shared_computations (
    owner_agent_id TEXT NOT NULL,
    shared_work_digest TEXT NOT NULL CHECK (length(shared_work_digest) = 64),
    admission_digest TEXT NOT NULL CHECK (length(admission_digest) = 64),
    profile_digest TEXT NOT NULL CHECK (length(profile_digest) = 64),
    request_bytes BLOB NOT NULL CHECK (
        typeof(request_bytes) = 'blob' AND length(request_bytes) BETWEEN 1 AND 262144
    ),
    member_count INTEGER NOT NULL CHECK (member_count BETWEEN 1 AND 32),
    admitted_at_ms INTEGER NOT NULL CHECK (admitted_at_ms >= 0),
    response_digest TEXT,
    response_bytes BLOB,
    completed_at_ms INTEGER,
    PRIMARY KEY (owner_agent_id, shared_work_digest),
    CHECK (
        (response_digest IS NULL AND response_bytes IS NULL AND completed_at_ms IS NULL)
        OR
        (response_digest IS NOT NULL AND length(response_digest) = 64
         AND typeof(response_bytes) = 'blob' AND length(response_bytes) BETWEEN 1 AND 262144
         AND completed_at_ms IS NOT NULL AND completed_at_ms >= admitted_at_ms)
    )
);

CREATE TABLE circuit_v2_shared_members (
    owner_agent_id TEXT NOT NULL,
    shared_work_digest TEXT NOT NULL,
    ordinal INTEGER NOT NULL CHECK (ordinal BETWEEN 0 AND 31),
    run_id TEXT NOT NULL,
    activation_id INTEGER NOT NULL,
    fence_bytes BLOB NOT NULL CHECK (
        typeof(fence_bytes) = 'blob' AND length(fence_bytes) BETWEEN 1 AND 2048
    ),
    claimed_at_ms INTEGER NOT NULL CHECK (claimed_at_ms >= 0),
    PRIMARY KEY (owner_agent_id, shared_work_digest, ordinal),
    UNIQUE (owner_agent_id, run_id, activation_id),
    FOREIGN KEY (owner_agent_id, shared_work_digest)
        REFERENCES circuit_v2_shared_computations(owner_agent_id, shared_work_digest),
    FOREIGN KEY (owner_agent_id, run_id, activation_id)
        REFERENCES circuit_v2_computations(owner_agent_id, run_id, activation_id)
);

CREATE TRIGGER circuit_v2_shared_no_delete BEFORE DELETE ON circuit_v2_shared_computations
BEGIN SELECT RAISE(ABORT, 'shared computation cannot be deleted'); END;
CREATE TRIGGER circuit_v2_shared_no_replace BEFORE INSERT ON circuit_v2_shared_computations
WHEN EXISTS (SELECT 1 FROM circuit_v2_shared_computations
             WHERE owner_agent_id = NEW.owner_agent_id AND shared_work_digest = NEW.shared_work_digest)
BEGIN SELECT RAISE(ABORT, 'shared computation already exists'); END;
CREATE TRIGGER circuit_v2_shared_immutable BEFORE UPDATE ON circuit_v2_shared_computations
WHEN NEW.owner_agent_id IS NOT OLD.owner_agent_id
  OR NEW.shared_work_digest IS NOT OLD.shared_work_digest
  OR NEW.admission_digest IS NOT OLD.admission_digest
  OR NEW.profile_digest IS NOT OLD.profile_digest OR NEW.request_bytes IS NOT OLD.request_bytes
  OR NEW.member_count IS NOT OLD.member_count OR NEW.admitted_at_ms IS NOT OLD.admitted_at_ms
  OR OLD.response_bytes IS NOT NULL OR NEW.response_bytes IS NULL
BEGIN SELECT RAISE(ABORT, 'shared identity and completed response are immutable'); END;
CREATE TRIGGER circuit_v2_shared_members_no_delete BEFORE DELETE ON circuit_v2_shared_members
BEGIN SELECT RAISE(ABORT, 'shared membership cannot be deleted'); END;
CREATE TRIGGER circuit_v2_shared_members_no_replace BEFORE INSERT ON circuit_v2_shared_members
WHEN EXISTS (SELECT 1 FROM circuit_v2_shared_members
             WHERE owner_agent_id = NEW.owner_agent_id
               AND (run_id = NEW.run_id AND activation_id = NEW.activation_id
                    OR shared_work_digest = NEW.shared_work_digest AND ordinal = NEW.ordinal))
BEGIN SELECT RAISE(ABORT, 'shared membership already exists'); END;
CREATE TRIGGER circuit_v2_shared_members_immutable BEFORE UPDATE ON circuit_v2_shared_members
BEGIN SELECT RAISE(ABORT, 'shared membership is immutable'); END;
