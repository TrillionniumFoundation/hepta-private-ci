use super::*;
use codex_hepta_types::Generation;
use std::assert_eq;
// Original signer verification issues these opaque views; the test never
// constructs VerifiedCurrentRegistryViewV1 or bypasses candidate eligibility.
fn signed_view(
    pair: &Pair,
    registry: &ArtifactRegistry,
    name: &str,
) -> VerifiedCurrentRegistryViewV1 {
    let now = owners::now_ms().expect("clock");
    let predecessor = pair.owner.registry().snapshot().head_digest;
    let path = pair.fixture.root.path().join(name);
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(&path).expect("new snapshot"),
        registry,
        pair.config.storage_binding,
    )
    .expect("canonical durable view");
    let signed = sign_head(
        registry,
        predecessor,
        now,
        pair.config.trust.withdrawal_scope_digest,
    );
    ArtifactOwnerVerifierV1::new(pair.config.trust.clone())
        .expect("original authority")
        .verify_current_registry_view(
            File::open(path).expect("actual snapshot"),
            receipt,
            &signed,
            &RegistryHeadRequirementV1 {
                registry_id: pair.config.trust.registry_id.clone(),
                minimum_generation: Generation::new(registry.records().len() as u64)
                    .expect("generation"),
                expected_predecessor_head_digest: predecessor,
                minimum_authority_epoch: 1,
                now,
            },
        )
        .expect("actual signed CURRENT verification")
}
#[test]
fn revocation_of_either_artifact_closes_the_joint_consumer() {
    for artifact_id in [id("candidate:head"), id("terminal-head-provenance")] {
        let pair = Pair::new();
        let mut loaded = pair.load().expect("cold consumer");
        let mut registry = pair.owner.registry().clone();
        registry
            .append(ArtifactEvent::Revoke(StateChange {
                event_id: id("revoke-current-cold-material"),
                artifact_id,
                evaluator_id: id("native-artifact-authority"),
                reason_digest: digest("host-authorized-artifact-revocation"),
            }))
            .expect("original registry state transition");
        let head_view = signed_view(&pair, &registry, "revoked-head-view");
        let descriptor_view = signed_view(&pair, &registry, "revoked-descriptor-view");
        assert!(matches!(
            loaded.consume_current_cohort(head_view, descriptor_view, &warm::batch(&pair.head)),
            Err(TerminalHeadColdErrorV1::Publication(
                TerminalHeadPublicationErrorV1::Pin(PinnedCandidateLoadError::Ineligible)
            ))
        ));
        assert!(matches!(
            loaded.evaluate(
                &pair.owner,
                &pair.fixture.ledger,
                &warm::batch(&pair.head),
                owners::now_ms().expect("clock")
            ),
            Err(TerminalHeadColdErrorV1::Publication(
                TerminalHeadPublicationErrorV1::Pin(PinnedCandidateLoadError::Unavailable)
            ))
        ));
    }
}
#[test]
fn two_different_authenticated_cohorts_cannot_be_combined() {
    let pair = Pair::new();
    let mut loaded = pair.load().expect("cold consumer");
    let current = pair
        .owner
        .current_registry_view(owners::now_ms().expect("clock"))
        .expect("original current view");
    let mut next = pair.owner.registry().clone();
    next.append(ArtifactEvent::Revoke(StateChange {
        event_id: id("new-cohort-revocation"),
        artifact_id: id("terminal-head-provenance"),
        evaluator_id: id("native-artifact-authority"),
        reason_digest: digest("host-authorized-artifact-revocation"),
    }))
    .expect("actual transition");
    let later = signed_view(&pair, &next, "later-cohort");
    assert!(matches!(
        loaded.consume_current_cohort(current, later, &warm::batch(&pair.head)),
        Err(TerminalHeadColdErrorV1::Binding(
            "same current owner cohort required"
        ))
    ));
    assert!(
        loaded
            .evaluate(
                &pair.owner,
                &pair.fixture.ledger,
                &warm::batch(&pair.head),
                owners::now_ms().expect("clock")
            )
            .is_err()
    );
    assert_eq!(pair.owner.registry().records().len(), 2);
}
