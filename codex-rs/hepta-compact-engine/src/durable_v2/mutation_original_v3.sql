
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS compaction_mutation_fences_v3 (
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
    PRIMARY KEY (owner_id, operation_id)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS compaction_publication_mutations_v3 (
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
      REFERENCES compaction_mutation_fences_v3(owner_id, operation_id)
      ON DELETE RESTRICT
) WITHOUT ROWID;

CREATE VIEW IF NOT EXISTS current_compaction_mutation_fences_v3 AS
SELECT mutation.owner_id,
       mutation.operation_id,
       mutation.operation_kind,
       mutation.target_digest,
       mutation.auxiliary_digest,
       mutation.root_key_digest,
       mutation.manifest_digest,
       mutation.lease_token_digest,
       mutation.lease_epoch,
       mutation.execution_now_unix_seconds,
       mutation.guard_revision,
       mutation.state
  FROM compaction_mutation_fences_v3 AS mutation
  JOIN compaction_owner_fence_v2 AS owner
    ON owner.owner_id = mutation.owner_id
   AND owner.root_key_digest = mutation.root_key_digest
   AND owner.lease_token_digest = mutation.lease_token_digest
   AND owner.lease_epoch = mutation.lease_epoch
  JOIN active_compaction_manifest_v2 AS active
    ON active.owner_id = mutation.owner_id
   AND active.manifest_digest = mutation.manifest_digest
 WHERE mutation.state IN ('prepared', 'committed')
   AND owner.lease_expires_at_unix_seconds > CAST(strftime('%s', 'now') AS INTEGER);

CREATE TRIGGER IF NOT EXISTS compaction_mutation_fence_identity_v3
BEFORE UPDATE ON compaction_mutation_fences_v3
WHEN NEW.owner_id != OLD.owner_id
 OR NEW.operation_id != OLD.operation_id
 OR NEW.operation_kind != OLD.operation_kind
 OR NEW.target_digest != OLD.target_digest
 OR NEW.auxiliary_digest != OLD.auxiliary_digest
 OR NEW.root_key_digest != OLD.root_key_digest
 OR NEW.manifest_digest != OLD.manifest_digest
 OR NEW.guard_revision <= OLD.guard_revision
 OR (OLD.state = 'committed' AND NEW.state != 'committed')
 OR (OLD.state = 'quarantined' AND NEW.state != 'quarantined')
BEGIN
    SELECT RAISE(ABORT, 'compaction mutation identity or revision drift');
END;

CREATE TRIGGER IF NOT EXISTS compaction_mutation_fence_no_delete_v3
BEFORE DELETE ON compaction_mutation_fences_v3 BEGIN
    SELECT RAISE(ABORT, 'compaction mutation fences are append-only');
END;

CREATE TRIGGER IF NOT EXISTS compaction_publication_mutation_no_update_v3
BEFORE UPDATE ON compaction_publication_mutations_v3 BEGIN
    SELECT RAISE(ABORT, 'compaction publication mutation identity is immutable');
END;

CREATE TRIGGER IF NOT EXISTS compaction_publication_mutation_no_delete_v3
BEFORE DELETE ON compaction_publication_mutations_v3 BEGIN
    SELECT RAISE(ABORT, 'compaction publication mutations are append-only');
END;

CREATE TRIGGER IF NOT EXISTS compaction_admission_insert_guard_v3
BEFORE INSERT ON compaction_publication_admissions_v2
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
      JOIN compaction_publication_mutations_v3 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.idempotency_key = NEW.idempotency_key
       AND publication.request_digest = NEW.request_digest
       AND publication.archive_digest = NEW.archive_digest
       AND publication.checkpoint_digest = NEW.checkpoint_digest
       AND publication.retain_source_until_unix_seconds = NEW.retain_source_until_unix_seconds
       AND guard.root_key_digest = NEW.root_key_digest
       AND guard.manifest_digest = NEW.manifest_digest
)
BEGIN
    SELECT RAISE(ABORT, 'publication admission lacks a live exact mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS compaction_admission_commit_guard_v3
BEFORE UPDATE OF publication_digest, state ON compaction_publication_admissions_v2
WHEN OLD.state = 'reserved' AND NEW.state = 'committed'
 AND NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
      JOIN compaction_publication_mutations_v3 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.idempotency_key = NEW.idempotency_key
       AND publication.checkpoint_digest = NEW.checkpoint_digest
)
BEGIN
    SELECT RAISE(ABORT, 'publication finalization lacks a live exact mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS compaction_admission_release_guard_v3
BEFORE UPDATE OF released_at_unix_seconds ON compaction_publication_admissions_v2
WHEN OLD.released_at_unix_seconds IS NULL
 AND NEW.released_at_unix_seconds IS NOT NULL
 AND NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'release-retention'
       AND guard.target_digest = NEW.checkpoint_digest
)
BEGIN
    SELECT RAISE(ABORT, 'source retention release lacks a live mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS compaction_trust_insert_guard_v3
BEFORE INSERT ON compaction_trust_registry
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
      JOIN compaction_publication_mutations_v3 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'publish-checkpoint'
       AND (
            (NEW.role = 'retention-selector'
             AND publication.selector_key_id = NEW.key_id
             AND publication.selector_trust_epoch = NEW.trust_epoch)
         OR (NEW.role = 'semantic-generator'
             AND publication.generator_key_id = NEW.key_id
             AND publication.generator_trust_epoch = NEW.trust_epoch)
         OR (NEW.role = 'tokenizer'
             AND publication.tokenizer_key_id = NEW.key_id
             AND publication.tokenizer_trust_epoch = NEW.trust_epoch)
         OR (NEW.role = 'evaluator'
             AND publication.evaluator_key_id = NEW.key_id
             AND publication.evaluator_trust_epoch = NEW.trust_epoch)
       )
)
BEGIN
    SELECT RAISE(ABORT, 'trust enrollment lacks a live publication mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS compaction_payload_insert_guard_v3
BEFORE INSERT ON compaction_payloads
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
      JOIN compaction_publication_mutations_v3 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.payload_digest = NEW.payload_digest
)
BEGIN
    SELECT RAISE(ABORT, 'payload write lacks a live exact mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS compaction_candidate_insert_guard_v3
BEFORE INSERT ON compaction_candidates
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
      JOIN compaction_publication_mutations_v3 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.idempotency_key = NEW.idempotency_key
       AND publication.scope_id = NEW.scope_id
       AND publication.purpose_id = NEW.purpose_id
       AND publication.generation = NEW.generation
       AND publication.candidate_digest = NEW.candidate_digest
       AND publication.payload_digest = NEW.payload_digest
)
BEGIN
    SELECT RAISE(ABORT, 'candidate write lacks a live exact mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS compaction_evaluation_insert_guard_v3
BEFORE INSERT ON compaction_evaluations
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
      JOIN compaction_publication_mutations_v3 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.evaluation_digest = NEW.evaluation_digest
       AND publication.candidate_digest = NEW.candidate_digest
       AND publication.evaluator_key_id = NEW.evaluator_key_id
       AND publication.evaluator_trust_epoch = NEW.evaluator_trust_epoch
)
BEGIN
    SELECT RAISE(ABORT, 'evaluation write lacks a live exact mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS compaction_proof_insert_guard_v3
BEFORE INSERT ON compaction_proofs
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
      JOIN compaction_publication_mutations_v3 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.proof_digest = NEW.proof_digest
       AND publication.candidate_digest = NEW.candidate_digest
       AND publication.checkpoint_digest = NEW.checkpoint_digest
       AND publication.evaluation_digest = NEW.evaluation_digest
)
BEGIN
    SELECT RAISE(ABORT, 'proof write lacks a live exact mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS compaction_checkpoint_insert_guard_v3
BEFORE INSERT ON compaction_checkpoints
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
      JOIN compaction_publication_mutations_v3 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.scope_id = NEW.scope_id
       AND publication.purpose_id = NEW.purpose_id
       AND publication.generation = NEW.generation
       AND publication.checkpoint_digest = NEW.checkpoint_digest
       AND publication.candidate_digest = NEW.candidate_digest
       AND publication.payload_digest = NEW.payload_digest
       AND publication.proof_digest = NEW.proof_digest
)
BEGIN
    SELECT RAISE(ABORT, 'checkpoint write lacks a live exact mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS active_compaction_checkpoint_insert_guard_v3
BEFORE INSERT ON active_compaction_checkpoint
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
      JOIN compaction_publication_mutations_v3 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.scope_id = NEW.scope_id
       AND publication.purpose_id = NEW.purpose_id
       AND publication.generation = NEW.generation
       AND publication.checkpoint_digest = NEW.checkpoint_digest
)
BEGIN
    SELECT RAISE(ABORT, 'active checkpoint insert lacks a live exact mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS active_compaction_checkpoint_update_guard_v3
BEFORE UPDATE ON active_compaction_checkpoint
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
      JOIN compaction_publication_mutations_v3 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.scope_id = NEW.scope_id
       AND publication.purpose_id = NEW.purpose_id
       AND publication.generation = NEW.generation
       AND publication.checkpoint_digest = NEW.checkpoint_digest
)
BEGIN
    SELECT RAISE(ABORT, 'active checkpoint update lacks a live exact mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS compaction_published_outbox_insert_guard_v3
BEFORE INSERT ON compaction_outbox
WHEN NEW.event_kind = 'checkpoint-published'
 AND NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
      JOIN compaction_publication_mutations_v3 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
      JOIN compaction_checkpoints AS checkpoint
        ON checkpoint.owner_id = publication.owner_id
       AND checkpoint.checkpoint_digest = publication.checkpoint_digest
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'publish-checkpoint'
       AND checkpoint.publication_digest = NEW.publication_digest
)
BEGIN
    SELECT RAISE(ABORT, 'publication outbox write lacks a live exact mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS compaction_revocation_insert_guard_v3
BEFORE INSERT ON compaction_checkpoint_revocations
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'revoke-checkpoint'
       AND guard.target_digest = NEW.checkpoint_digest
       AND guard.auxiliary_digest = NEW.reason_digest
)
BEGIN
    SELECT RAISE(ABORT, 'checkpoint revocation lacks a live exact mutation fence');
END;

CREATE TRIGGER IF NOT EXISTS compaction_revocation_outbox_insert_guard_v3
BEFORE INSERT ON compaction_outbox
WHEN NEW.event_kind = 'checkpoint-revoked'
 AND NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_fences_v3 AS guard
      JOIN compaction_checkpoints AS checkpoint
        ON checkpoint.owner_id = guard.owner_id
       AND checkpoint.checkpoint_digest = guard.target_digest
      JOIN compaction_checkpoint_revocations AS revocation
        ON revocation.owner_id = checkpoint.owner_id
       AND revocation.checkpoint_digest = checkpoint.checkpoint_digest
       AND revocation.reason_digest = guard.auxiliary_digest
     WHERE guard.owner_id = NEW.owner_id
       AND guard.operation_kind = 'revoke-checkpoint'
       AND checkpoint.publication_digest = NEW.publication_digest
)
BEGIN
    SELECT RAISE(ABORT, 'revocation outbox write lacks a live exact mutation fence');
END;
