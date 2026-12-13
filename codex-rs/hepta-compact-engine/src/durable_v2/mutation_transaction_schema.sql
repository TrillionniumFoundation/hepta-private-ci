-- Installed atomically with the complete protected-write trigger set.
-- A context is an in-transaction capability. It cannot survive COMMIT.
CREATE TABLE compaction_mutation_write_schema_v4 (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    schema_version INTEGER NOT NULL CHECK (schema_version = 1)
);
CREATE TRIGGER compaction_mutation_write_schema_no_update_v4
BEFORE UPDATE ON compaction_mutation_write_schema_v4 BEGIN
    SELECT RAISE(ABORT, 'mutation write protocol is immutable');
END;
CREATE TRIGGER compaction_mutation_write_schema_no_delete_v4
BEFORE DELETE ON compaction_mutation_write_schema_v4 BEGIN
    SELECT RAISE(ABORT, 'mutation write protocol is permanent');
END;
CREATE TABLE compaction_mutation_commit_barrier_v4 (
    barrier_id INTEGER PRIMARY KEY CHECK (barrier_id = 0)
);
CREATE TRIGGER compaction_mutation_commit_barrier_empty_v4
BEFORE INSERT ON compaction_mutation_commit_barrier_v4 BEGIN
    SELECT RAISE(ABORT, 'transaction authorization cannot become durable');
END;
CREATE TABLE compaction_mutation_transaction_v4 (
    owner_id TEXT PRIMARY KEY NOT NULL,
    operation_id TEXT NOT NULL,
    operation_kind TEXT NOT NULL CHECK (
        operation_kind IN ('publish-checkpoint', 'revoke-checkpoint', 'release-retention')
    ),
    target_digest TEXT NOT NULL CHECK (length(target_digest) = 64),
    auxiliary_digest TEXT NOT NULL CHECK (length(auxiliary_digest) = 64),
    root_key_digest TEXT NOT NULL CHECK (length(root_key_digest) = 64),
    operation_manifest_digest TEXT NOT NULL CHECK (length(operation_manifest_digest) = 64),
    authority_manifest_digest TEXT NOT NULL CHECK (length(authority_manifest_digest) = 64),
    lease_token_digest TEXT NOT NULL CHECK (length(lease_token_digest) = 64),
    lease_epoch INTEGER NOT NULL CHECK (lease_epoch > 0),
    guard_revision INTEGER NOT NULL CHECK (guard_revision > 0),
    phase TEXT NOT NULL CHECK (
        phase IN ('reserve', 'artifact', 'finalize', 'finalize-historical', 'revoke', 'release')
    ),
    sampled_at_unix_seconds INTEGER NOT NULL CHECK (sampled_at_unix_seconds >= 0),
    commit_barrier INTEGER NOT NULL CHECK (commit_barrier = 0),
    FOREIGN KEY (owner_id, operation_id)
      REFERENCES compaction_mutation_fences_v4(owner_id, operation_id)
      ON DELETE RESTRICT,
    FOREIGN KEY (commit_barrier)
      REFERENCES compaction_mutation_commit_barrier_v4(barrier_id)
      DEFERRABLE INITIALLY DEFERRED
) WITHOUT ROWID;
CREATE TRIGGER compaction_mutation_transaction_no_update_v4
BEFORE UPDATE ON compaction_mutation_transaction_v4 BEGIN
    SELECT RAISE(ABORT, 'transaction authorization is not renewable');
END;
CREATE VIEW current_compaction_mutation_transaction_v4 AS
SELECT context.*
  FROM compaction_mutation_transaction_v4 AS context
  JOIN compaction_mutation_keys_v4 AS registry
    ON registry.owner_id = context.owner_id
   AND registry.operation_id = context.operation_id
   AND registry.management = 'managed'
   AND registry.operation_kind = context.operation_kind
   AND registry.target_digest = context.target_digest
   AND registry.auxiliary_digest = context.auxiliary_digest
  JOIN compaction_mutation_fences_v4 AS mutation
    ON mutation.owner_id = context.owner_id
   AND mutation.operation_id = context.operation_id
   AND mutation.operation_kind = context.operation_kind
   AND mutation.target_digest = context.target_digest
   AND mutation.auxiliary_digest = context.auxiliary_digest
   AND mutation.root_key_digest = context.root_key_digest
   AND mutation.manifest_digest = context.operation_manifest_digest
   AND mutation.lease_token_digest = context.lease_token_digest
   AND mutation.lease_epoch = context.lease_epoch
   AND mutation.guard_revision = context.guard_revision
   AND mutation.state = 'prepared'
  JOIN compaction_owner_fence_v2 AS owner
    ON owner.owner_id = context.owner_id
   AND owner.root_key_digest = context.root_key_digest
   AND owner.lease_token_digest = context.lease_token_digest
   AND owner.lease_epoch = context.lease_epoch
   AND owner.lease_expires_at_unix_seconds > context.sampled_at_unix_seconds
  JOIN active_compaction_manifest_v2 AS active
    ON active.owner_id = context.owner_id
   AND active.manifest_digest = context.authority_manifest_digest
  JOIN compaction_manifest_log_v2 AS current_manifest
    ON current_manifest.owner_id = active.owner_id
   AND current_manifest.manifest_digest = active.manifest_digest
   AND current_manifest.root_key_digest = context.root_key_digest
  JOIN compaction_manifest_log_v2 AS historical_manifest
    ON historical_manifest.owner_id = context.owner_id
   AND historical_manifest.manifest_digest = context.operation_manifest_digest
   AND historical_manifest.root_key_digest = context.root_key_digest
 WHERE (context.operation_kind = 'publish-checkpoint'
        AND context.phase IN ('reserve', 'artifact', 'finalize', 'finalize-historical'))
    OR (context.operation_kind = 'revoke-checkpoint' AND context.phase = 'revoke')
    OR (context.operation_kind = 'release-retention' AND context.phase = 'release');
CREATE TRIGGER compaction_mutation_transaction_exact_insert_v4
AFTER INSERT ON compaction_mutation_transaction_v4
WHEN NOT EXISTS (
    SELECT 1 FROM current_compaction_mutation_transaction_v4 AS valid
     WHERE valid.owner_id = NEW.owner_id
       AND valid.operation_id = NEW.operation_id
       AND valid.guard_revision = NEW.guard_revision
       AND valid.phase = NEW.phase
) OR (NEW.phase != 'finalize-historical'
      AND NEW.operation_manifest_digest != NEW.authority_manifest_digest)
BEGIN
    SELECT RAISE(ABORT, 'transaction authorization lacks exact current authority');
END;
CREATE TABLE compaction_mutation_transaction_nonces_v4 (
    owner_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('retention-selector', 'semantic-generator', 'tokenizer', 'evaluator')),
    key_id TEXT NOT NULL,
    trust_epoch INTEGER NOT NULL CHECK (trust_epoch > 0),
    nonce_digest TEXT NOT NULL CHECK (length(nonce_digest) = 64),
    PRIMARY KEY (owner_id, role),
    FOREIGN KEY (owner_id) REFERENCES compaction_mutation_transaction_v4(owner_id) ON DELETE CASCADE
) WITHOUT ROWID;
CREATE TRIGGER compaction_mutation_transaction_nonce_no_update_v4
BEFORE UPDATE ON compaction_mutation_transaction_nonces_v4 BEGIN
    SELECT RAISE(ABORT, 'transaction nonce expectation is immutable');
END;
CREATE TABLE compaction_mutation_transaction_outbox_v4 (
    owner_id TEXT PRIMARY KEY NOT NULL,
    event_id TEXT NOT NULL CHECK (length(event_id) = 64),
    event_kind TEXT NOT NULL CHECK (event_kind IN ('checkpoint-published', 'checkpoint-revoked')),
    publication_digest TEXT NOT NULL CHECK (length(publication_digest) = 64),
    effect_digest TEXT NOT NULL CHECK (length(effect_digest) = 64),
    payload BLOB NOT NULL CHECK (length(payload) <= 1048576),
    created_at_unix_seconds INTEGER NOT NULL CHECK (created_at_unix_seconds >= 0),
    FOREIGN KEY (owner_id) REFERENCES compaction_mutation_transaction_v4(owner_id) ON DELETE CASCADE
) WITHOUT ROWID;
CREATE TRIGGER compaction_mutation_transaction_outbox_no_update_v4
BEFORE UPDATE ON compaction_mutation_transaction_outbox_v4 BEGIN
    SELECT RAISE(ABORT, 'transaction outbox expectation is immutable');
END;
