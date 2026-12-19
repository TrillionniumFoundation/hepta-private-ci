use super::ArtifactEvent;
use super::ArtifactKind;
use super::ArtifactManifest;
use super::ArtifactRegistry;
use super::ArtifactRegistryError;
use super::ArtifactState;
use super::StateChange;
use crate::test_support::FixtureValue;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).fixture("valid registry identity")
}

fn owner(state: ArtifactState) -> ArtifactRegistry {
    let mut registry = ArtifactRegistry::new();
    registry
        .append(ArtifactEvent::Register {
            event_id: id("initial-registration"),
            manifest: ArtifactManifest {
                artifact_id: id("artifact"),
                kind: ArtifactKind::Model,
                generation: Generation::new(1).fixture("initial generation"),
                predecessor_id: None,
                content_digest: Digest32::from_array([1; 32]),
                objective_digest: Digest32::from_array([2; 32]),
                support_digest: Digest32::from_array([3; 32]),
                producer_id: id("producer"),
                compatibility_digest: Digest32::from_array([4; 32]),
                encoded_size_bytes: 1,
            },
        })
        .fixture("initial artifact");
    let change = StateChange {
        event_id: id("initial-state"),
        artifact_id: id("artifact"),
        evaluator_id: id("independent"),
        reason_digest: Digest32::from_array([5; 32]),
    };
    match state {
        ArtifactState::Candidate => {}
        ArtifactState::Quarantined => {
            registry
                .append(ArtifactEvent::Quarantine(change))
                .fixture("initial quarantine");
        }
        ArtifactState::Revoked => {
            registry
                .append(ArtifactEvent::Revoke(change))
                .fixture("initial revocation");
        }
    }
    registry
}

fn original_state_change(
    owner: &ArtifactRegistry,
    change: &StateChange,
    next: ArtifactState,
) -> Result<(), ArtifactRegistryError> {
    if change.reason_digest.is_zero() {
        return Err(ArtifactRegistryError::EmptyDigest("state-change reason"));
    }
    let entry = owner
        .artifacts
        .get(&change.artifact_id)
        .ok_or_else(|| ArtifactRegistryError::ArtifactNotFound(change.artifact_id.to_string()))?;
    if entry.manifest.producer_id == change.evaluator_id {
        return Err(ArtifactRegistryError::ProducerSelfEvaluates(
            change.artifact_id.to_string(),
        ));
    }
    if entry.state == ArtifactState::Revoked {
        return Err(ArtifactRegistryError::RevokedArtifactCannotTransition(
            change.artifact_id.to_string(),
        ));
    }
    if entry.state == next {
        return Err(ArtifactRegistryError::StateAlreadyApplied(
            change.artifact_id.to_string(),
        ));
    }
    Ok(())
}

#[test]
fn registry_native_matches_original_validator_for_every_state_pair() {
    let states = [
        ArtifactState::Candidate,
        ArtifactState::Quarantined,
        ArtifactState::Revoked,
    ];
    for prior in states {
        let registry = owner(prior);
        for next in states {
            for actor in ["producer", "independent"] {
                let change = StateChange {
                    event_id: id("transition"),
                    artifact_id: id("artifact"),
                    evaluator_id: id(actor),
                    reason_digest: Digest32::from_array([7; 32]),
                };
                assert_eq!(
                    registry.validate_state_change(&change, next),
                    original_state_change(&registry, &change, next)
                );
            }
        }
    }
}

#[test]
fn registry_native_preserves_error_priority_and_failed_append_atomicity() {
    let mut registry = owner(ArtifactState::Revoked);
    let before = registry.snapshot();
    let mut change = StateChange {
        event_id: id("transition"),
        artifact_id: id("unknown-artifact"),
        evaluator_id: id("producer"),
        reason_digest: Digest32::ZERO,
    };
    assert_eq!(
        registry.append(ArtifactEvent::Quarantine(change.clone())),
        Err(ArtifactRegistryError::EmptyDigest("state-change reason"))
    );
    assert_eq!(registry.snapshot(), before);
    change.reason_digest = Digest32::from_array([7; 32]);
    assert_eq!(
        registry.append(ArtifactEvent::Quarantine(change.clone())),
        Err(ArtifactRegistryError::ArtifactNotFound(
            "unknown-artifact".to_owned()
        ))
    );
    assert_eq!(registry.snapshot(), before);
    change.artifact_id = id("artifact");
    assert_eq!(
        registry.append(ArtifactEvent::Quarantine(change.clone())),
        Err(ArtifactRegistryError::ProducerSelfEvaluates(
            "artifact".to_owned()
        ))
    );
    assert_eq!(registry.snapshot(), before);
    change.evaluator_id = id("independent");
    assert_eq!(
        registry.append(ArtifactEvent::Revoke(change)),
        Err(ArtifactRegistryError::RevokedArtifactCannotTransition(
            "artifact".to_owned()
        ))
    );
    assert_eq!(registry.snapshot(), before);
    assert_eq!(
        registry.state(&id("artifact")),
        Some(ArtifactState::Revoked)
    );
    assert_eq!(
        ArtifactRegistry::from_snapshot(before.clone())
            .fixture("exact restart snapshot")
            .snapshot(),
        before
    );
}
