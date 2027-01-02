-- Exact original V3 schema was verified before this atomic replacement.
DROP VIEW current_compaction_mutation_fences_v3;
DROP TRIGGER compaction_mutation_fence_identity_v3;
DROP TRIGGER compaction_mutation_fence_no_delete_v3;
DROP TRIGGER compaction_publication_mutation_no_update_v3;
DROP TRIGGER compaction_publication_mutation_no_delete_v3;
DROP TRIGGER compaction_admission_insert_guard_v3;
DROP TRIGGER compaction_admission_commit_guard_v3;
DROP TRIGGER compaction_admission_release_guard_v3;
DROP TRIGGER compaction_trust_insert_guard_v3;
DROP TRIGGER compaction_payload_insert_guard_v3;
DROP TRIGGER compaction_candidate_insert_guard_v3;
DROP TRIGGER compaction_evaluation_insert_guard_v3;
DROP TRIGGER compaction_proof_insert_guard_v3;
DROP TRIGGER compaction_checkpoint_insert_guard_v3;
DROP TRIGGER active_compaction_checkpoint_insert_guard_v3;
DROP TRIGGER active_compaction_checkpoint_update_guard_v3;
DROP TRIGGER compaction_published_outbox_insert_guard_v3;
DROP TRIGGER compaction_revocation_insert_guard_v3;
DROP TRIGGER compaction_revocation_outbox_insert_guard_v3;
CREATE TRIGGER compaction_mutation_v3_archive_no_insert
BEFORE INSERT ON compaction_mutation_fences_v3 BEGIN
    SELECT RAISE(ABORT, 'original mutation V3 history is immutable');
END;
CREATE TRIGGER compaction_mutation_v3_archive_no_update
BEFORE UPDATE ON compaction_mutation_fences_v3 BEGIN
    SELECT RAISE(ABORT, 'original mutation V3 history is immutable');
END;
CREATE TRIGGER compaction_mutation_v3_archive_no_delete
BEFORE DELETE ON compaction_mutation_fences_v3 BEGIN
    SELECT RAISE(ABORT, 'original mutation V3 history is immutable');
END;
CREATE TRIGGER compaction_publication_mutation_v3_archive_no_insert
BEFORE INSERT ON compaction_publication_mutations_v3 BEGIN
    SELECT RAISE(ABORT, 'original mutation V3 history is immutable');
END;
CREATE TRIGGER compaction_publication_mutation_v3_archive_no_update
BEFORE UPDATE ON compaction_publication_mutations_v3 BEGIN
    SELECT RAISE(ABORT, 'original mutation V3 history is immutable');
END;
CREATE TRIGGER compaction_publication_mutation_v3_archive_no_delete
BEFORE DELETE ON compaction_publication_mutations_v3 BEGIN
    SELECT RAISE(ABORT, 'original mutation V3 history is immutable');
END;
