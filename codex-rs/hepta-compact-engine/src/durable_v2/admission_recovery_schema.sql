CREATE TABLE IF NOT EXISTS compaction_admission_recovery_v3 (
    owner_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    checkpoint_digest TEXT NOT NULL CHECK (length(checkpoint_digest) = 64),
    recovery_state TEXT NOT NULL CHECK (
        recovery_state IN (
            'no-artifact',
            'committed-unfinalized',
            'indeterminate',
            'terminal-failure',
            'quarantined',
            'committed'
        )
    ),
    observed_publication_digest TEXT CHECK (
        observed_publication_digest IS NULL OR length(observed_publication_digest) = 64
    ),
    detail_digest TEXT NOT NULL CHECK (length(detail_digest) = 64),
    observation_revision INTEGER NOT NULL CHECK (observation_revision > 0),
    observed_at_unix_seconds INTEGER NOT NULL CHECK (observed_at_unix_seconds >= 0),
    PRIMARY KEY (owner_id, idempotency_key),
    FOREIGN KEY (owner_id, idempotency_key)
      REFERENCES compaction_publication_admissions_v2(owner_id, idempotency_key)
      ON DELETE RESTRICT
) WITHOUT ROWID;

CREATE INDEX IF NOT EXISTS compaction_admission_recovery_state_v3
  ON compaction_admission_recovery_v3(
      owner_id, recovery_state, observed_at_unix_seconds, idempotency_key
  );

CREATE TRIGGER IF NOT EXISTS compaction_admission_recovery_identity_v3
BEFORE UPDATE ON compaction_admission_recovery_v3
WHEN NEW.owner_id != OLD.owner_id
 OR NEW.idempotency_key != OLD.idempotency_key
 OR NEW.checkpoint_digest != OLD.checkpoint_digest
 OR NEW.observation_revision <= OLD.observation_revision
BEGIN
    SELECT RAISE(ABORT, 'compaction admission recovery identity/revision is invalid');
END;

CREATE TRIGGER IF NOT EXISTS compaction_admission_recovery_no_delete_v3
BEFORE DELETE ON compaction_admission_recovery_v3 BEGIN
    SELECT RAISE(ABORT, 'compaction admission recovery history is append-only');
END;

-- Stable insertion order is metadata only. Original admissions and every
-- existing commit timestamp remain unchanged. AUTOINCREMENT fails at exhaustion
-- rather than choosing a new arbitrary row id.
CREATE TABLE IF NOT EXISTS compaction_admission_sequence_v4 (
    sequence INTEGER PRIMARY KEY AUTOINCREMENT CHECK (sequence > 0),
    owner_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    UNIQUE (owner_id, idempotency_key),
    FOREIGN KEY (owner_id, idempotency_key)
      REFERENCES compaction_publication_admissions_v2(owner_id, idempotency_key)
      ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS compaction_admission_sequence_owner_v4
    ON compaction_admission_sequence_v4(owner_id, sequence);
CREATE TRIGGER IF NOT EXISTS compaction_admission_sequence_no_update_v4
BEFORE UPDATE ON compaction_admission_sequence_v4 BEGIN
    SELECT RAISE(ABORT, 'compaction admission scan identity is immutable');
END;
CREATE TRIGGER IF NOT EXISTS compaction_admission_sequence_no_delete_v4
BEFORE DELETE ON compaction_admission_sequence_v4 BEGIN
    SELECT RAISE(ABORT, 'compaction admission scan order is append-only');
END;
CREATE TRIGGER IF NOT EXISTS compaction_admission_register_sequence_v4
AFTER INSERT ON compaction_publication_admissions_v2 BEGIN
    INSERT INTO compaction_admission_sequence_v4(owner_id, idempotency_key)
    VALUES (NEW.owner_id, NEW.idempotency_key);
END;

CREATE TABLE IF NOT EXISTS compaction_admission_scan_v4 (
    owner_id TEXT PRIMARY KEY NOT NULL,
    round INTEGER NOT NULL CHECK (round > 0),
    last_sequence INTEGER NOT NULL CHECK (last_sequence >= 0),
    high_sequence INTEGER NOT NULL CHECK (high_sequence >= last_sequence),
    observed_at_unix_seconds INTEGER NOT NULL CHECK (observed_at_unix_seconds >= 0)
) WITHOUT ROWID;
CREATE TRIGGER IF NOT EXISTS compaction_admission_scan_no_delete_v4
BEFORE DELETE ON compaction_admission_scan_v4 BEGIN
    SELECT RAISE(ABORT, 'compaction admission scan progress cannot be deleted');
END;
CREATE TRIGGER IF NOT EXISTS compaction_admission_scan_forward_v4
BEFORE UPDATE ON compaction_admission_scan_v4
WHEN NEW.owner_id != OLD.owner_id OR NOT (
    (NEW.round = OLD.round AND NEW.high_sequence = OLD.high_sequence
      AND NEW.last_sequence > OLD.last_sequence)
    OR
    (NEW.round = OLD.round + 1 AND OLD.last_sequence = OLD.high_sequence
      AND NEW.high_sequence >= OLD.high_sequence)
)
BEGIN
    SELECT RAISE(ABORT, 'compaction admission scan progress is not monotonic');
END;
