-- Worker-claim metadata is part of the same private, FULL-durability database.
-- The protocol column is added and existing rows classified by migrate() before
-- this script runs, inside the caller's BEGIN IMMEDIATE transaction.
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
    -- Tokens are scoped by this event key; full lease identity is checked on completion.
    FOREIGN KEY (owner_id, event_id)
      REFERENCES compaction_outbox(owner_id, event_id) ON DELETE RESTRICT
) WITHOUT ROWID;

CREATE INDEX IF NOT EXISTS compaction_outbox_claim_deadline_v3
    ON compaction_outbox_claim_leases_v3(owner_id, state, claim_deadline_unix_seconds, event_id);

-- One immutable record per actual quarantined event. Repeated reconciliation
-- reports its continued presence, but does not count it as another quarantine.
CREATE TABLE IF NOT EXISTS compaction_outbox_claim_quarantine_v3 (
    owner_id TEXT NOT NULL,
    event_id TEXT NOT NULL CHECK (length(event_id) = 64),
    reason TEXT NOT NULL CHECK (reason IN (
        'invalid-event', 'missing-lease', 'mismatched-lease',
        'unexpected-legacy-lease', 'invalid-pending-lease'
    )),
    reason_digest TEXT NOT NULL CHECK (length(reason_digest) = 64),
    observed_at_unix_seconds INTEGER NOT NULL CHECK (observed_at_unix_seconds >= 0),
    PRIMARY KEY (owner_id, event_id),
    FOREIGN KEY (owner_id, event_id)
      REFERENCES compaction_outbox(owner_id, event_id) ON DELETE RESTRICT
) WITHOUT ROWID;

-- A bounded scan advances over live leases as well as expired ones. A live
-- first page therefore cannot permanently hide a later malformed claim.
CREATE TABLE IF NOT EXISTS compaction_outbox_claim_scan_v3 (
    owner_id TEXT NOT NULL PRIMARY KEY,
    last_event_id TEXT NOT NULL CHECK (length(last_event_id) = 64)
) WITHOUT ROWID;

CREATE TRIGGER IF NOT EXISTS compaction_outbox_claim_protocol_guard_v3
BEFORE UPDATE OF claim_protocol_version ON compaction_outbox
WHEN NEW.claim_protocol_version < OLD.claim_protocol_version
BEGIN
    SELECT RAISE(ABORT, 'compaction claim protocol cannot be downgraded');
END;

-- Replace the original V3 trigger: a silent ignored legacy reset is not a
-- successful mutation, and delivered transitions need protection as well.
DROP TRIGGER IF EXISTS compaction_outbox_active_claim_guard_v3;
CREATE TRIGGER compaction_outbox_active_claim_guard_v3
BEFORE UPDATE OF state, claim_token ON compaction_outbox
WHEN OLD.claim_protocol_version = 3 AND OLD.state = 'claimed' AND (
    (NEW.state = 'claimed' AND NEW.claim_token IS NOT OLD.claim_token)
    OR (NEW.state = 'pending' AND NOT EXISTS (
        SELECT 1 FROM compaction_outbox_claim_leases_v3 AS lease
        WHERE lease.owner_id = OLD.owner_id AND lease.event_id = OLD.event_id
          AND lease.state = 'abandoned'
    ))
    OR (NEW.state = 'delivered' AND NOT EXISTS (
        SELECT 1 FROM compaction_outbox_claim_leases_v3 AS lease
        WHERE lease.owner_id = OLD.owner_id AND lease.event_id = OLD.event_id
          AND lease.state = 'completed'
    ))
    OR (NEW.state = 'terminal-failure' AND NOT EXISTS (
        SELECT 1 FROM compaction_outbox_claim_quarantine_v3 AS quarantine
        WHERE quarantine.owner_id = OLD.owner_id AND quarantine.event_id = OLD.event_id
    ))
)
BEGIN
    SELECT RAISE(ABORT, 'compaction claim requires its worker-lease transition');
END;

CREATE TRIGGER IF NOT EXISTS compaction_outbox_new_claim_guard_v3
BEFORE UPDATE OF state ON compaction_outbox
WHEN NEW.state = 'claimed' AND OLD.state != 'claimed' AND (
    NEW.claim_protocol_version != 3
    OR NOT EXISTS (
        SELECT 1 FROM compaction_outbox_claim_leases_v3 AS lease
        WHERE lease.owner_id = NEW.owner_id AND lease.event_id = NEW.event_id
          AND lease.state = 'claimed'
    )
)
BEGIN
    SELECT RAISE(ABORT, 'new compaction claims require durable worker leases');
END;

CREATE TRIGGER IF NOT EXISTS compaction_outbox_claim_quarantine_no_update_v3
BEFORE UPDATE ON compaction_outbox_claim_quarantine_v3 BEGIN
    SELECT RAISE(ABORT, 'compaction claim quarantine history is immutable');
END;
CREATE TRIGGER IF NOT EXISTS compaction_outbox_claim_quarantine_no_delete_v3
BEFORE DELETE ON compaction_outbox_claim_quarantine_v3 BEGIN
    SELECT RAISE(ABORT, 'compaction claim quarantine history is immutable');
END;
