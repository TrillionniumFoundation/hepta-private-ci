-- Called only for the exact legacy owner-wide token UNIQUE, within the
-- existing BEGIN IMMEDIATE schema transaction. Every stored value is copied.
-- The following schema install recreates these two known outbox guards and
-- the unchanged deadline index before that same transaction commits.
DROP TRIGGER IF EXISTS compaction_outbox_active_claim_guard_v3;
DROP TRIGGER IF EXISTS compaction_outbox_new_claim_guard_v3;

CREATE TABLE compaction_outbox_claim_leases_v3_event_scoped (
    owner_id TEXT NOT NULL,
    event_id TEXT NOT NULL CHECK (length(event_id) = 64),
    worker_id TEXT NOT NULL CHECK (length(trim(worker_id)) BETWEEN 1 AND 128),
    claim_token_digest TEXT NOT NULL CHECK (length(claim_token_digest) = 64),
    lease_epoch INTEGER NOT NULL CHECK (lease_epoch > 0),
    claim_deadline_unix_seconds INTEGER NOT NULL CHECK (claim_deadline_unix_seconds > 0),
    claimed_at_unix_seconds INTEGER NOT NULL CHECK (claimed_at_unix_seconds >= 0),
    completed_at_unix_seconds INTEGER,
    state TEXT NOT NULL CHECK (state IN ('claimed', 'completed', 'abandoned', 'quarantined')),
    PRIMARY KEY (owner_id, event_id),
    FOREIGN KEY (owner_id, event_id)
      REFERENCES compaction_outbox(owner_id, event_id) ON DELETE RESTRICT
) WITHOUT ROWID;

INSERT INTO compaction_outbox_claim_leases_v3_event_scoped (
    owner_id, event_id, worker_id, claim_token_digest, lease_epoch,
    claim_deadline_unix_seconds, claimed_at_unix_seconds,
    completed_at_unix_seconds, state
)
SELECT owner_id, event_id, worker_id, claim_token_digest, lease_epoch,
       claim_deadline_unix_seconds, claimed_at_unix_seconds,
       completed_at_unix_seconds, state
FROM compaction_outbox_claim_leases_v3;

DROP TABLE compaction_outbox_claim_leases_v3;
ALTER TABLE compaction_outbox_claim_leases_v3_event_scoped
    RENAME TO compaction_outbox_claim_leases_v3;
