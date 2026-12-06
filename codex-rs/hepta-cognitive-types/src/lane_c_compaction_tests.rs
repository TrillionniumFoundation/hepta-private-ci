use super::*;

fn checkpoint_v2() -> CompactCheckpointV2 {
    let mut checkpoint = CompactCheckpointV2 {
        checkpoint_id: id("checkpoint:1"),
        generation: generation(1),
        source_snapshot: snapshot_key(),
        source_memory_snapshot_digest: digest("source-memory-snapshot"),
        support_manifest_digest: digest("support-manifest"),
        algorithm_digest: digest("algorithm"),
        payload_digest: digest("payload"),
        omitted_information_digest: digest("omitted"),
        tombstone_cutoff: 3,
        predecessor_digest: None,
        compatibility_digest: digest("compatibility"),
        checkpoint_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    checkpoint.checkpoint_digest = checkpoint.compute_checkpoint_digest();
    checkpoint
}

#[test]
fn checkpoint_versions_preserve_v1_and_use_distinct_digest_domains() {
    let current = checkpoint_v2();
    let mut legacy = CompactCheckpointV1 {
        checkpoint_id: current.checkpoint_id.clone(),
        generation: current.generation,
        source_snapshot: current.source_snapshot.clone(),
        support_manifest_digest: current.support_manifest_digest,
        algorithm_digest: current.algorithm_digest,
        payload_digest: current.payload_digest,
        omitted_information_digest: current.omitted_information_digest,
        tombstone_cutoff: current.tombstone_cutoff,
        predecessor_digest: current.predecessor_digest,
        compatibility_digest: current.compatibility_digest,
        checkpoint_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    legacy.checkpoint_digest = legacy.compute_checkpoint_digest();
    assert_eq!(legacy.validate(), Ok(()));
    assert_eq!(current.validate(), Ok(()));
    // Independently encoded SHA-256 vectors freeze the legacy field order and
    // distinguish the versioned domain plus the actual memory snapshot binding.
    assert_eq!(
        legacy.checkpoint_digest.to_string(),
        "becd3c78ad3f4021c93181b1d39b167fd218979372607bcb0b424f6d8fcfaf40"
    );
    assert_eq!(
        current.checkpoint_digest.to_string(),
        "8b07191cd6f5fe5d1a0da6dacd0b7fea2842320f106035a889f3e60f490f4e37"
    );
    let mut substituted = current;
    substituted.checkpoint_digest = legacy.checkpoint_digest;
    assert_eq!(
        substituted.validate(),
        Err(LaneCContractError::DigestMismatch("compact_checkpoint"))
    );
}

#[test]
fn versioned_checkpoint_rejects_missing_or_substituted_memory_snapshot() {
    let mut checkpoint = checkpoint_v2();
    checkpoint.source_memory_snapshot_digest = digest("another-memory-snapshot");
    assert_eq!(
        checkpoint.validate(),
        Err(LaneCContractError::DigestMismatch("compact_checkpoint"))
    );
    checkpoint.source_memory_snapshot_digest = Digest32::ZERO;
    checkpoint.checkpoint_digest = checkpoint.compute_checkpoint_digest();
    assert_eq!(
        checkpoint.validate(),
        Err(LaneCContractError::EmptyDigest(
            "compact_source_memory_snapshot"
        ))
    );
}

#[test]
fn versioned_compact_checkpoint_and_proof_are_non_authoritative() {
    let mut checkpoint = CompactCheckpointV2 {
        checkpoint_id: id("checkpoint:1"),
        generation: generation(1),
        source_snapshot: snapshot_key(),
        source_memory_snapshot_digest: digest("source-memory-snapshot"),
        support_manifest_digest: digest("support-manifest"),
        algorithm_digest: digest("algorithm"),
        payload_digest: digest("payload"),
        omitted_information_digest: digest("omitted"),
        tombstone_cutoff: 3,
        predecessor_digest: None,
        compatibility_digest: digest("compatibility"),
        checkpoint_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    checkpoint.checkpoint_digest = checkpoint.compute_checkpoint_digest();
    checkpoint
        .validate()
        .unwrap_or_else(|error| panic!("valid checkpoint: {error}"));

    let mut proof = CompactionProofV1 {
        checkpoint_digest: checkpoint.checkpoint_digest,
        retained_query_suite_digest: digest("queries"),
        reconstruction_obligation_digest: digest("reconstruction"),
        contradiction_holdout_digest: digest("contradictions"),
        deletion_cutoff: 3,
        source_count: 100,
        retained_count: 30,
        proof_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    proof.proof_digest = proof.compute_proof_digest();
    proof
        .validate()
        .unwrap_or_else(|error| panic!("valid proof: {error}"));

    let mut proof_v2 = CompactionProofV2 {
        checkpoint_digest: checkpoint.checkpoint_digest,
        candidate_digest: digest("candidate"),
        tokenizer_implementation_digest: digest("tokenizer-implementation"),
        tokenizer_attestation_digest: digest("tokenizer-attestation"),
        tokenizer_key_digest: digest("tokenizer-key"),
        evaluator_id: id("evaluator:independent"),
        evaluator_implementation_digest: digest("evaluator-implementation"),
        evaluation_artifact_digest: digest("evaluation-artifact"),
        attestation_digest: digest("attestation"),
        attestation_signature_digest: digest("attestation-signature"),
        signature_verification_receipt_digest: digest("signature-verification-receipt"),
        retained_query_suite_digest: digest("queries"),
        reconstruction_obligation_digest: digest("reconstruction"),
        contradiction_holdout_digest: digest("contradictions"),
        deletion_cutoff: 3,
        source_count: 100,
        retained_count: 30,
        proof_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    proof_v2.proof_digest = proof_v2.compute_proof_digest();
    proof_v2
        .validate()
        .unwrap_or_else(|error| panic!("valid proof v2: {error}"));
    let original = proof_v2.proof_digest;
    proof_v2.evaluation_artifact_digest = digest("different-evaluation-artifact");
    assert_ne!(proof_v2.compute_proof_digest(), original);
    assert_eq!(
        proof_v2.validate(),
        Err(LaneCContractError::DigestMismatch("compaction_proof_v2"))
    );

    assert_eq!(
        AuthorityPosture::try_from_flags(AuthorityFlagsV1 {
            runtime: true,
            ..AuthorityFlagsV1::default()
        }),
        Err(AuthorityPostureError::GrantRequested)
    );
}
