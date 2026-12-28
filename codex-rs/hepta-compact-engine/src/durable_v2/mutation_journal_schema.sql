-- Private metadata journal. Prepared/terminal metadata is not a write capability.
-- The migrator compares the complete canonical schema before opening an owner.
CREATE TABLE compaction_mutation_schema_v4 (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    schema_version INTEGER NOT NULL CHECK (schema_version = 4)
);
CREATE TRIGGER compaction_mutation_schema_no_update_v4
BEFORE UPDATE ON compaction_mutation_schema_v4 BEGIN
    SELECT RAISE(ABORT, 'mutation protocol is immutable');
END;
CREATE TRIGGER compaction_mutation_schema_no_delete_v4
BEFORE DELETE ON compaction_mutation_schema_v4 BEGIN
    SELECT RAISE(ABORT, 'mutation protocol is permanent');
END;

CREATE TABLE compaction_mutation_owners_v4 (
    owner_id TEXT PRIMARY KEY NOT NULL,
    protocol_version INTEGER NOT NULL CHECK (protocol_version = 4),
    FOREIGN KEY (owner_id) REFERENCES compaction_owner_fence_v2(owner_id)
      ON DELETE RESTRICT
) WITHOUT ROWID;
CREATE TRIGGER compaction_mutation_owner_no_update_v4
BEFORE UPDATE ON compaction_mutation_owners_v4 BEGIN
    SELECT RAISE(ABORT, 'mutation owner protocol is immutable');
END;
CREATE TRIGGER compaction_mutation_owner_no_delete_v4
BEFORE DELETE ON compaction_mutation_owners_v4 BEGIN
    SELECT RAISE(ABORT, 'mutation owner protocol is permanent');
END;

-- This key registry distinguishes a classified pre-upgrade fact from an adopted
-- operation. Missing journal data on management='managed' is always corruption.
CREATE TABLE compaction_mutation_keys_v4 (
    owner_id TEXT NOT NULL,
    operation_id TEXT NOT NULL CHECK (length(trim(operation_id)) BETWEEN 1 AND 256),
    operation_kind TEXT NOT NULL CHECK (
        operation_kind IN ('publish-checkpoint', 'revoke-checkpoint', 'release-retention')
    ),
    target_digest TEXT NOT NULL CHECK (length(target_digest) = 64),
    auxiliary_digest TEXT NOT NULL CHECK (length(auxiliary_digest) = 64),
    origin_version INTEGER NOT NULL CHECK (origin_version IN (2, 3, 4)),
    management TEXT NOT NULL CHECK (management IN ('legacy', 'managed')),
    legacy_terminal_at_unix_seconds INTEGER CHECK (
        legacy_terminal_at_unix_seconds IS NULL OR legacy_terminal_at_unix_seconds >= 0
    ),
    journal_owner_id TEXT,
    journal_operation_id TEXT,
    PRIMARY KEY (owner_id, operation_id),
    FOREIGN KEY (owner_id) REFERENCES compaction_mutation_owners_v4(owner_id)
      ON DELETE RESTRICT,
    FOREIGN KEY (journal_owner_id, journal_operation_id)
      REFERENCES compaction_mutation_fences_v4(owner_id, operation_id)
      DEFERRABLE INITIALLY DEFERRED,
    CHECK (
        (management = 'legacy' AND origin_version = 2
         AND journal_owner_id IS NULL AND journal_operation_id IS NULL)
        OR
        (management = 'managed'
         AND legacy_terminal_at_unix_seconds IS NULL
         AND journal_owner_id IS NOT NULL AND journal_owner_id = owner_id
         AND journal_operation_id IS NOT NULL AND journal_operation_id = operation_id)
    )
) WITHOUT ROWID;
CREATE TRIGGER compaction_mutation_key_identity_v4
BEFORE UPDATE ON compaction_mutation_keys_v4
WHEN NEW.owner_id != OLD.owner_id
 OR NEW.operation_id != OLD.operation_id
 OR NEW.operation_kind != OLD.operation_kind
 OR NEW.target_digest != OLD.target_digest
 OR NEW.auxiliary_digest != OLD.auxiliary_digest
 OR NEW.origin_version != OLD.origin_version
 OR NEW.legacy_terminal_at_unix_seconds IS NOT OLD.legacy_terminal_at_unix_seconds
 OR OLD.management != 'legacy'
 OR NEW.management != 'managed'
 OR OLD.legacy_terminal_at_unix_seconds IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'mutation origin or management transition drift');
END;
CREATE TRIGGER compaction_mutation_key_no_delete_v4
BEFORE DELETE ON compaction_mutation_keys_v4 BEGIN
    SELECT RAISE(ABORT, 'mutation key registry is append-only');
END;

-- The thirteen original V3 fields are retained verbatim in meaning and order.
-- Terminal rows are now wholly immutable, including revision and commit time.
CREATE TABLE compaction_mutation_fences_v4 (
    owner_id TEXT NOT NULL CHECK (length(trim(owner_id)) BETWEEN 1 AND 128),
    operation_id TEXT NOT NULL CHECK (length(trim(operation_id)) BETWEEN 1 AND 256),
    operation_kind TEXT NOT NULL CHECK (
        operation_kind IN ('publish-checkpoint', 'revoke-checkpoint', 'release-retention')
    ),
    target_digest TEXT NOT NULL CHECK (length(target_digest) = 64),
    auxiliary_digest TEXT NOT NULL CHECK (length(auxiliary_digest) = 64),
    root_key_digest TEXT NOT NULL CHECK (length(root_key_digest) = 64),
    manifest_digest TEXT NOT NULL CHECK (length(manifest_digest) = 64),
    lease_token_digest TEXT NOT NULL CHECK (length(lease_token_digest) = 64),
    lease_epoch INTEGER NOT NULL CHECK (lease_epoch > 0),
    execution_now_unix_seconds INTEGER NOT NULL CHECK (execution_now_unix_seconds >= 0),
    guard_revision INTEGER NOT NULL CHECK (guard_revision > 0),
    state TEXT NOT NULL CHECK (state IN ('prepared', 'committed', 'quarantined')),
    committed_at_unix_seconds INTEGER,
    CHECK (
        (state IN ('prepared', 'quarantined') AND committed_at_unix_seconds IS NULL)
        OR (state = 'committed' AND committed_at_unix_seconds IS NOT NULL
            AND committed_at_unix_seconds >= 0)
    ),
    PRIMARY KEY (owner_id, operation_id),
    FOREIGN KEY (owner_id, operation_id)
      REFERENCES compaction_mutation_keys_v4(owner_id, operation_id)
      DEFERRABLE INITIALLY DEFERRED
) WITHOUT ROWID;
CREATE TRIGGER compaction_mutation_fence_identity_v4
BEFORE UPDATE ON compaction_mutation_fences_v4
WHEN OLD.state IN ('committed', 'quarantined')
 OR NEW.owner_id != OLD.owner_id
 OR NEW.operation_id != OLD.operation_id
 OR NEW.operation_kind != OLD.operation_kind
 OR NEW.target_digest != OLD.target_digest
 OR NEW.auxiliary_digest != OLD.auxiliary_digest
 OR NEW.root_key_digest != OLD.root_key_digest
 OR NEW.manifest_digest != OLD.manifest_digest
 OR NEW.guard_revision != OLD.guard_revision + 1
 OR NEW.lease_epoch < OLD.lease_epoch
 OR NEW.execution_now_unix_seconds < OLD.execution_now_unix_seconds
BEGIN
    SELECT RAISE(ABORT, 'mutation identity, terminal state or revision drift');
END;
CREATE TRIGGER compaction_mutation_fence_no_delete_v4
BEFORE DELETE ON compaction_mutation_fences_v4 BEGIN
    SELECT RAISE(ABORT, 'mutation journals are append-only');
END;

-- Exact original twenty-one publication identity fields; the original archive
-- and request digests still bind signed payload/receipt identity.
CREATE TABLE compaction_publication_mutations_v4 (
    owner_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL CHECK (length(trim(idempotency_key)) BETWEEN 1 AND 128),
    request_digest TEXT NOT NULL CHECK (length(request_digest) = 64),
    archive_digest TEXT NOT NULL CHECK (length(archive_digest) = 64),
    scope_id TEXT NOT NULL,
    purpose_id TEXT NOT NULL,
    generation INTEGER NOT NULL CHECK (generation > 0),
    payload_digest TEXT NOT NULL CHECK (length(payload_digest) = 64),
    candidate_digest TEXT NOT NULL CHECK (length(candidate_digest) = 64),
    evaluation_digest TEXT NOT NULL CHECK (length(evaluation_digest) = 64),
    proof_digest TEXT NOT NULL CHECK (length(proof_digest) = 64),
    checkpoint_digest TEXT NOT NULL CHECK (length(checkpoint_digest) = 64),
    selector_key_id TEXT NOT NULL,
    selector_trust_epoch INTEGER NOT NULL CHECK (selector_trust_epoch > 0),
    generator_key_id TEXT NOT NULL,
    generator_trust_epoch INTEGER NOT NULL CHECK (generator_trust_epoch > 0),
    tokenizer_key_id TEXT NOT NULL,
    tokenizer_trust_epoch INTEGER NOT NULL CHECK (tokenizer_trust_epoch > 0),
    evaluator_key_id TEXT NOT NULL,
    evaluator_trust_epoch INTEGER NOT NULL CHECK (evaluator_trust_epoch > 0),
    retain_source_until_unix_seconds INTEGER NOT NULL CHECK (
        retain_source_until_unix_seconds >= 0
    ),
    PRIMARY KEY (owner_id, idempotency_key),
    FOREIGN KEY (owner_id, idempotency_key)
      REFERENCES compaction_mutation_fences_v4(owner_id, operation_id)
      ON DELETE RESTRICT
) WITHOUT ROWID;
CREATE TRIGGER compaction_publication_mutation_no_update_v4
BEFORE UPDATE ON compaction_publication_mutations_v4 BEGIN
    SELECT RAISE(ABORT, 'publication operation identity is immutable');
END;
CREATE TRIGGER compaction_publication_mutation_no_delete_v4
BEFORE DELETE ON compaction_publication_mutations_v4 BEGIN
    SELECT RAISE(ABORT, 'publication operation identity is append-only');
END;
