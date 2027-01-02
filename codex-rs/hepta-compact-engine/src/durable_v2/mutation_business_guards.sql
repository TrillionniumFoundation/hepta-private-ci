-- Every original V3 protected write requires a current, exact transaction context.
CREATE TRIGGER compaction_admission_insert_guard_v4
BEFORE INSERT ON compaction_publication_admissions_v2
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
      JOIN compaction_publication_mutations_v4 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'reserve'
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.idempotency_key = NEW.idempotency_key
       AND publication.request_digest = NEW.request_digest
       AND publication.archive_digest = NEW.archive_digest
       AND publication.checkpoint_digest = NEW.checkpoint_digest
       AND publication.retain_source_until_unix_seconds = NEW.retain_source_until_unix_seconds
       AND guard.root_key_digest = NEW.root_key_digest
       AND guard.operation_manifest_digest = NEW.manifest_digest
       AND NEW.state = 'reserved' AND NEW.publication_digest IS NULL
       AND NEW.committed_at_unix_seconds IS NULL AND NEW.released_at_unix_seconds IS NULL
       AND NEW.reserved_at_unix_seconds = guard.sampled_at_unix_seconds
)
BEGIN
    SELECT RAISE(ABORT, 'publication admission lacks a live exact mutation fence');
END;

CREATE TRIGGER compaction_admission_commit_guard_v4
BEFORE UPDATE OF publication_digest, state ON compaction_publication_admissions_v2
WHEN OLD.state = 'reserved' AND NEW.state = 'committed'
 AND NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
      JOIN compaction_publication_mutations_v4 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase IN ('finalize', 'finalize-historical')
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.idempotency_key = NEW.idempotency_key
       AND publication.checkpoint_digest = NEW.checkpoint_digest
       AND publication.request_digest = NEW.request_digest
       AND publication.archive_digest = NEW.archive_digest
       AND publication.retain_source_until_unix_seconds = NEW.retain_source_until_unix_seconds
       AND guard.root_key_digest = NEW.root_key_digest
       AND guard.operation_manifest_digest = NEW.manifest_digest
       AND NEW.committed_at_unix_seconds = guard.sampled_at_unix_seconds
       AND EXISTS (SELECT 1 FROM compaction_checkpoints AS checkpoint
                    WHERE checkpoint.owner_id = NEW.owner_id
                      AND checkpoint.checkpoint_digest = NEW.checkpoint_digest
                      AND checkpoint.publication_digest = NEW.publication_digest)
)
BEGIN
    SELECT RAISE(ABORT, 'publication finalization lacks a live exact mutation fence');
END;

CREATE TRIGGER compaction_admission_release_guard_v4
BEFORE UPDATE OF released_at_unix_seconds ON compaction_publication_admissions_v2
WHEN OLD.released_at_unix_seconds IS NULL
 AND NEW.released_at_unix_seconds IS NOT NULL
 AND NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'release'
       AND guard.operation_kind = 'release-retention'
       AND guard.target_digest = NEW.checkpoint_digest
       AND NEW.released_at_unix_seconds = guard.sampled_at_unix_seconds
)
BEGIN
    SELECT RAISE(ABORT, 'source retention release lacks a live mutation fence');
END;

CREATE TRIGGER compaction_trust_insert_guard_v4
BEFORE INSERT ON compaction_trust_registry
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
      JOIN compaction_publication_mutations_v4 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'artifact'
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

CREATE TRIGGER compaction_payload_insert_guard_v4
BEFORE INSERT ON compaction_payloads
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
      JOIN compaction_publication_mutations_v4 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'artifact'
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.payload_digest = NEW.payload_digest
)
BEGIN
    SELECT RAISE(ABORT, 'payload write lacks a live exact mutation fence');
END;

CREATE TRIGGER compaction_candidate_insert_guard_v4
BEFORE INSERT ON compaction_candidates
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
      JOIN compaction_publication_mutations_v4 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'artifact'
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

CREATE TRIGGER compaction_evaluation_insert_guard_v4
BEFORE INSERT ON compaction_evaluations
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
      JOIN compaction_publication_mutations_v4 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'artifact'
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.evaluation_digest = NEW.evaluation_digest
       AND publication.candidate_digest = NEW.candidate_digest
       AND publication.evaluator_key_id = NEW.evaluator_key_id
       AND publication.evaluator_trust_epoch = NEW.evaluator_trust_epoch
)
BEGIN
    SELECT RAISE(ABORT, 'evaluation write lacks a live exact mutation fence');
END;

CREATE TRIGGER compaction_proof_insert_guard_v4
BEFORE INSERT ON compaction_proofs
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
      JOIN compaction_publication_mutations_v4 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'artifact'
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.proof_digest = NEW.proof_digest
       AND publication.candidate_digest = NEW.candidate_digest
       AND publication.checkpoint_digest = NEW.checkpoint_digest
       AND publication.evaluation_digest = NEW.evaluation_digest
)
BEGIN
    SELECT RAISE(ABORT, 'proof write lacks a live exact mutation fence');
END;

CREATE TRIGGER compaction_checkpoint_insert_guard_v4
BEFORE INSERT ON compaction_checkpoints
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
      JOIN compaction_publication_mutations_v4 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'artifact'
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

CREATE TRIGGER active_compaction_checkpoint_insert_guard_v4
BEFORE INSERT ON active_compaction_checkpoint
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
      JOIN compaction_publication_mutations_v4 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'artifact'
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.scope_id = NEW.scope_id
       AND publication.purpose_id = NEW.purpose_id
       AND publication.generation = NEW.generation
       AND publication.checkpoint_digest = NEW.checkpoint_digest
)
BEGIN
    SELECT RAISE(ABORT, 'active checkpoint insert lacks a live exact mutation fence');
END;

CREATE TRIGGER active_compaction_checkpoint_update_guard_v4
BEFORE UPDATE ON active_compaction_checkpoint
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
      JOIN compaction_publication_mutations_v4 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'artifact'
       AND guard.operation_kind = 'publish-checkpoint'
       AND publication.scope_id = NEW.scope_id
       AND publication.purpose_id = NEW.purpose_id
       AND publication.generation = NEW.generation
       AND publication.checkpoint_digest = NEW.checkpoint_digest
)
BEGIN
    SELECT RAISE(ABORT, 'active checkpoint update lacks a live exact mutation fence');
END;

CREATE TRIGGER compaction_published_outbox_insert_guard_v4
BEFORE INSERT ON compaction_outbox
WHEN NEW.event_kind = 'checkpoint-published'
 AND NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
      JOIN compaction_publication_mutations_v4 AS publication
        ON publication.owner_id = guard.owner_id
       AND publication.idempotency_key = guard.operation_id
      JOIN compaction_checkpoints AS checkpoint
        ON checkpoint.owner_id = publication.owner_id
       AND checkpoint.checkpoint_digest = publication.checkpoint_digest
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'artifact'
       AND guard.operation_kind = 'publish-checkpoint'
       AND checkpoint.publication_digest = NEW.publication_digest
       AND EXISTS (SELECT 1 FROM compaction_mutation_transaction_outbox_v4 AS expected
                    WHERE expected.owner_id = guard.owner_id
                      AND expected.event_id = NEW.event_id
                      AND expected.event_kind = NEW.event_kind
                      AND expected.publication_digest = NEW.publication_digest
                      AND expected.payload = NEW.payload
                      AND expected.created_at_unix_seconds = NEW.created_at_unix_seconds)
)
BEGIN
    SELECT RAISE(ABORT, 'publication outbox write lacks a live exact mutation fence');
END;

CREATE TRIGGER compaction_revocation_insert_guard_v4
BEFORE INSERT ON compaction_checkpoint_revocations
WHEN NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'revoke'
       AND guard.operation_kind = 'revoke-checkpoint'
       AND guard.target_digest = NEW.checkpoint_digest
       AND guard.auxiliary_digest = NEW.reason_digest
       AND EXISTS (SELECT 1 FROM compaction_mutation_transaction_outbox_v4 AS expected
                    WHERE expected.owner_id = guard.owner_id
                      AND expected.event_kind = 'checkpoint-revoked'
                      AND expected.effect_digest = NEW.revocation_digest
                      AND expected.created_at_unix_seconds = NEW.revoked_at_unix_seconds)
)
BEGIN
    SELECT RAISE(ABORT, 'checkpoint revocation lacks a live exact mutation fence');
END;

CREATE TRIGGER compaction_revocation_outbox_insert_guard_v4
BEFORE INSERT ON compaction_outbox
WHEN NEW.event_kind = 'checkpoint-revoked'
 AND NOT EXISTS (
    SELECT 1
      FROM current_compaction_mutation_transaction_v4 AS guard
      JOIN compaction_checkpoints AS checkpoint
        ON checkpoint.owner_id = guard.owner_id
       AND checkpoint.checkpoint_digest = guard.target_digest
      JOIN compaction_checkpoint_revocations AS revocation
        ON revocation.owner_id = checkpoint.owner_id
       AND revocation.checkpoint_digest = checkpoint.checkpoint_digest
       AND revocation.reason_digest = guard.auxiliary_digest
     WHERE guard.owner_id = NEW.owner_id
       AND guard.phase = 'revoke'
       AND guard.operation_kind = 'revoke-checkpoint'
       AND checkpoint.publication_digest = NEW.publication_digest
       AND EXISTS (SELECT 1 FROM compaction_mutation_transaction_outbox_v4 AS expected
                    WHERE expected.owner_id = guard.owner_id
                      AND expected.event_id = NEW.event_id
                      AND expected.event_kind = NEW.event_kind
                      AND expected.publication_digest = NEW.publication_digest
                      AND expected.payload = NEW.payload
                      AND expected.created_at_unix_seconds = NEW.created_at_unix_seconds)
)
BEGIN
    SELECT RAISE(ABORT, 'revocation outbox write lacks a live exact mutation fence');
END;

CREATE TRIGGER compaction_nonce_insert_guard_v4
BEFORE INSERT ON compaction_nonce_reservations_v2
WHEN NOT EXISTS (
    SELECT 1 FROM current_compaction_mutation_transaction_v4 AS guard
    JOIN compaction_mutation_transaction_nonces_v4 AS expected ON expected.owner_id = guard.owner_id
    WHERE guard.owner_id = NEW.owner_id
      AND guard.operation_kind = 'publish-checkpoint' AND guard.phase = 'reserve'
      AND guard.operation_id = NEW.idempotency_key AND guard.auxiliary_digest = NEW.request_digest
      AND expected.role = NEW.role AND expected.key_id = NEW.key_id
      AND expected.trust_epoch = NEW.trust_epoch AND expected.nonce_digest = NEW.nonce_digest
      AND NEW.reserved_at_unix_seconds = guard.sampled_at_unix_seconds
)
BEGIN
    SELECT RAISE(ABORT, 'nonce reservation lacks its exact signed transaction expectation');
END;
