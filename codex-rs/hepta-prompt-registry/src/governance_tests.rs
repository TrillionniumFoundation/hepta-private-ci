use super::*;

fn policy() -> RetentionPolicyV1 {
    RetentionPolicyV1 {
        revoked_payload_min_age_ms: 60_000,
        retired_payload_min_age_ms: 120_000,
        audit_metadata_min_age_ms: 300_000,
        tombstone_min_age_ms: 600_000,
        checkpoint_confirmations: 2,
        secure_disposal_required: true,
    }
}

fn fence(owner: &str, epoch: u64, storage: u64, transport: u64) -> AuthorityFenceV1 {
    AuthorityFenceV1 {
        version: AUTHORITY_FENCE_VERSION_V1,
        authority_epoch: epoch,
        owner_instance_id: StableId::new(owner).unwrap_or_else(|error| panic!("owner: {error}")),
        checkpoint_sequence: epoch,
        handoff_nonce: Digest32::of_bytes(format!("nonce:{owner}:{epoch}").as_bytes()),
        storage_generation: storage,
        transport_generation: transport,
    }
}

#[test]
fn retention_policy_digest_and_disposal_evidence_fail_closed() {
    let policy = policy();
    policy
        .validate()
        .unwrap_or_else(|error| panic!("policy: {error}"));
    let mut decision = RetentionDecisionV1 {
        policy_version: RETENTION_POLICY_VERSION_V1,
        policy_digest: policy.compute_digest(),
        decision_wall_time_ms: 700_000,
        decision_monotonic_epoch: 7,
        eligible_since_ms: 600_000,
        last_gc_attempt_ms: Some(650_000),
        last_gc_failure: None,
        physical_disposal_state: PhysicalDisposalStateV1::PayloadExtentReleased,
    };
    assert_eq!(
        decision.validate(&policy),
        Err(GovernanceError::SecureDisposalEvidenceRequired)
    );
    decision.physical_disposal_state = PhysicalDisposalStateV1::CheckpointConfirmed;
    decision
        .validate(&policy)
        .unwrap_or_else(|error| panic!("decision: {error}"));
    assert!(!decision.physical_erasure_independently_verified());
    decision.physical_disposal_state = PhysicalDisposalStateV1::IndependentlyVerified;
    assert!(decision.physical_erasure_independently_verified());
}

#[test]
fn retention_policy_digest_tampering_is_rejected() {
    let policy = policy();
    let decision = RetentionDecisionV1 {
        policy_version: RETENTION_POLICY_VERSION_V1,
        policy_digest: Digest32::of_bytes(b"wrong-policy"),
        decision_wall_time_ms: 700_000,
        decision_monotonic_epoch: 7,
        eligible_since_ms: 600_000,
        last_gc_attempt_ms: None,
        last_gc_failure: None,
        physical_disposal_state: PhysicalDisposalStateV1::IndependentlyVerified,
    };
    assert_eq!(
        decision.validate(&policy),
        Err(GovernanceError::InvalidRetentionDecision)
    );
}

#[test]
fn stale_storage_or_transport_generation_is_rejected() {
    let current = fence(
        "owner:current",
        /*epoch*/ 4,
        /*storage*/ 8,
        /*transport*/ 11,
    );
    current
        .authorize_current(&current)
        .unwrap_or_else(|error| panic!("current: {error}"));
    let stale_storage = fence(
        "owner:current",
        /*epoch*/ 4,
        /*storage*/ 7,
        /*transport*/ 11,
    );
    assert_eq!(
        current.authorize_current(&stale_storage),
        Err(GovernanceError::StaleAuthorityFence)
    );
    let stale_transport = fence(
        "owner:current",
        /*epoch*/ 4,
        /*storage*/ 8,
        /*transport*/ 10,
    );
    assert_eq!(
        current.authorize_current(&stale_transport),
        Err(GovernanceError::StaleAuthorityFence)
    );
}

#[test]
fn handoff_requires_monotonic_new_owner_generations() {
    let current = fence(
        "owner:current",
        /*epoch*/ 4,
        /*storage*/ 8,
        /*transport*/ 11,
    );
    let successor = fence(
        "owner:successor",
        /*epoch*/ 5,
        /*storage*/ 9,
        /*transport*/ 12,
    );
    current
        .validate_successor(&successor)
        .unwrap_or_else(|error| panic!("successor: {error}"));
    let stale = fence(
        "owner:successor",
        /*epoch*/ 5,
        /*storage*/ 8,
        /*transport*/ 12,
    );
    assert_eq!(
        current.validate_successor(&stale),
        Err(GovernanceError::InvalidAuthoritySuccessor)
    );
}

#[test]
fn governance_serialization_preserves_owner_and_policy_identity() {
    let fence = fence(
        "owner:current",
        /*epoch*/ 4,
        /*storage*/ 8,
        /*transport*/ 11,
    );
    assert_eq!(
        serde_json::to_value(&fence).unwrap_or_else(|error| panic!("serialize fence: {error}")),
        serde_json::json!({
            "version": 1,
            "authorityEpoch": 4,
            "ownerInstanceId": "owner:current",
            "checkpointSequence": 4,
            "handoffNonce": fence.handoff_nonce.to_string(),
            "storageGeneration": 8,
            "transportGeneration": 11,
        })
    );
    let policy = policy();
    let decision = RetentionDecisionV1 {
        policy_version: RETENTION_POLICY_VERSION_V1,
        policy_digest: policy.compute_digest(),
        decision_wall_time_ms: 700_000,
        decision_monotonic_epoch: 7,
        eligible_since_ms: 600_000,
        last_gc_attempt_ms: Some(650_000),
        last_gc_failure: Some(
            StableId::new("gc:retry-required")
                .unwrap_or_else(|error| panic!("failure identity: {error}")),
        ),
        physical_disposal_state: PhysicalDisposalStateV1::CheckpointConfirmed,
    };
    assert_eq!(
        serde_json::to_value(&decision)
            .unwrap_or_else(|error| panic!("serialize decision: {error}")),
        serde_json::json!({
            "policyVersion": 1,
            "policyDigest": policy.compute_digest().to_string(),
            "decisionWallTimeMs": 700_000,
            "decisionMonotonicEpoch": 7,
            "eligibleSinceMs": 600_000,
            "lastGcAttemptMs": 650_000,
            "lastGcFailure": "gc:retry-required",
            "physicalDisposalState": "checkpoint_confirmed",
        })
    );
}
