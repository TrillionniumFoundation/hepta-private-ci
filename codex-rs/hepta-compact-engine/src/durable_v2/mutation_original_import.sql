-- Original tables remain intact. Every column is copied without normalization.
-- The enclosing BEGIN IMMEDIATE either installs the entire new protocol or
-- preserves the old records, schema and guards without a partial migration.
INSERT INTO compaction_mutation_keys_v4
 (owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
  origin_version, management, legacy_terminal_at_unix_seconds, journal_owner_id, journal_operation_id)
SELECT owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
       3, 'managed', NULL, owner_id, operation_id
  FROM compaction_mutation_fences_v3 ORDER BY owner_id, operation_id;

INSERT INTO compaction_mutation_fences_v4
 (owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
  root_key_digest, manifest_digest, lease_token_digest, lease_epoch,
  execution_now_unix_seconds, guard_revision, state, committed_at_unix_seconds)
SELECT owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
       root_key_digest, manifest_digest, lease_token_digest, lease_epoch,
       execution_now_unix_seconds, guard_revision, state, committed_at_unix_seconds
  FROM compaction_mutation_fences_v3 ORDER BY owner_id, operation_id;

INSERT INTO compaction_publication_mutations_v4
 (owner_id, idempotency_key, request_digest, archive_digest, scope_id, purpose_id,
  generation, payload_digest, candidate_digest, evaluation_digest, proof_digest,
  checkpoint_digest, selector_key_id, selector_trust_epoch, generator_key_id,
  generator_trust_epoch, tokenizer_key_id, tokenizer_trust_epoch, evaluator_key_id,
  evaluator_trust_epoch, retain_source_until_unix_seconds)
SELECT owner_id, idempotency_key, request_digest, archive_digest, scope_id, purpose_id,
       generation, payload_digest, candidate_digest, evaluation_digest, proof_digest,
       checkpoint_digest, selector_key_id, selector_trust_epoch, generator_key_id,
       generator_trust_epoch, tokenizer_key_id, tokenizer_trust_epoch, evaluator_key_id,
       evaluator_trust_epoch, retain_source_until_unix_seconds
  FROM compaction_publication_mutations_v3 ORDER BY owner_id, idempotency_key;
