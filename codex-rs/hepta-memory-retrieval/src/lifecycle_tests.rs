use super::*;

fn identity() -> RetrievalExecutionIdentityV1 {
    RetrievalExecutionIdentityV1::new(RetrievalExecutionIdentityPartsV1 {
        tenant: "tenant-a".to_string(),
        principal: "principal-a".to_string(),
        request: "request-a".to_string(),
        query_digest: "query-digest-a".to_string(),
        policy_generation: "policy-7".to_string(),
        encoder_identity: "encoder-a".to_string(),
        snapshot_identity: "snapshot-a".to_string(),
        decision_identity: "decision-a".to_string(),
    })
    .expect("valid identity")
}

#[test]
fn full_lifecycle_preserves_exact_identity() {
    let acknowledged = ValidatedRequestV1::new(identity())
        .bind_tenant()
        .seal_snapshot("snapshot-a")
        .expect("snapshot identity")
        .qualify_decision("decision-a")
        .expect("decision identity")
        .publish("publication-a".to_string())
        .expect("publication")
        .consume("publication-a", "effect-a".to_string())
        .expect("consumption")
        .acknowledge("effect-a", "ack-a".to_string())
        .expect("acknowledgement");

    assert_eq!(acknowledged.identity(), &identity());
    assert_eq!(acknowledged.publication_digest(), "publication-a");
    assert_eq!(acknowledged.downstream_effect_digest(), "effect-a");
    assert_eq!(acknowledged.acknowledgement_digest(), "ack-a");
}

#[test]
fn lifecycle_rejects_cross_identity_transition() {
    let error = ValidatedRequestV1::new(identity())
        .bind_tenant()
        .seal_snapshot("snapshot-b")
        .expect_err("mismatched snapshot must fail");

    assert_eq!(
        error,
        LifecycleErrorV1::IdentityMismatch("snapshot_identity")
    );
}

#[test]
fn unknown_outcome_requires_bounded_reason() {
    let error = QuarantinedUnknownOutcomeV1::new(identity(), String::new())
        .expect_err("empty quarantine reason must fail");
    assert_eq!(error, LifecycleErrorV1::InvalidQuarantineReason);
}
