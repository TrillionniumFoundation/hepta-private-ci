CREATE TABLE IF NOT EXISTS compaction_outbox_claim_leases_v3 (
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
    UNIQUE (owner_id, claim_token_digest),
    FOREIGN KEY (owner_id, event_id)
      REFERENCES compaction_outbox(owner_id, event_id) ON DELETE RESTRICT
) WITHOUT ROWID;
