use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::ArtifactClosureError;
use super::ArtifactLifecycleEventV1;
use super::ArtifactLifecycleStateV1 as State;
use super::allowed_transition;
use super::push_id;
use super::validate_artifact_lifecycle_transition;
use crate::test_support::FixtureValue;

fn id(value: &str) -> StableId {
    StableId::new(value).fixture("valid lifecycle identity")
}

fn event(prior: State, next: State, actor: &str) -> ArtifactLifecycleEventV1 {
    ArtifactLifecycleEventV1 {
        event_id: id("transition-event"),
        artifact_id: id("transition-artifact"),
        prior_state: prior,
        next_state: next,
        actor_id: id(actor),
        actor_credential_digest: Digest32::from_array([2; 32]),
        evidence_digest: Digest32::from_array([3; 32]),
        authority_epoch: 1,
        occurred_at: 1,
    }
}

fn original_digest(event: &ArtifactLifecycleEventV1) -> Digest32 {
    let mut bytes = b"hepta.learning-artifacts.lifecycle-event.v1".to_vec();
    push_id(&mut bytes, &event.event_id);
    push_id(&mut bytes, &event.artifact_id);
    bytes.push(event.prior_state.tag());
    bytes.push(event.next_state.tag());
    push_id(&mut bytes, &event.actor_id);
    bytes.extend_from_slice(event.actor_credential_digest.as_array());
    bytes.extend_from_slice(event.evidence_digest.as_array());
    bytes.extend_from_slice(&event.authority_epoch.to_be_bytes());
    bytes.extend_from_slice(&event.occurred_at.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

#[test]
fn lifecycle_native_preserves_every_original_edge_actor_decision_and_digest() {
    let states = [
        State::Proposed,
        State::Trained,
        State::Evaluated,
        State::Shadow,
        State::Canary,
        State::OperatorAccepted,
        State::Selected,
        State::Quarantined,
        State::Revoked,
        State::Retired,
    ];
    for prior in states {
        for next in states {
            for actor in ["producer", "independent"] {
                let request = event(prior, next, actor);
                let expected = if actor == "producer"
                    && matches!(
                        next,
                        State::Evaluated
                            | State::OperatorAccepted
                            | State::Selected
                            | State::Quarantined
                            | State::Revoked
                    ) {
                    Err(ArtifactClosureError::ProducerSelfDecision)
                } else if !allowed_transition(prior, next) {
                    Err(ArtifactClosureError::InvalidLifecycleTransition)
                } else {
                    Ok(original_digest(&request))
                };
                let before = request.clone();
                assert_eq!(
                    validate_artifact_lifecycle_transition(&id("producer"), &request),
                    expected
                );
                assert_eq!(request, before);
            }
        }
    }
}

#[test]
fn lifecycle_native_preserves_digest_authority_and_actor_error_order() {
    let producer = id("producer");
    let mut request = event(State::Retired, State::Selected, "producer");
    request.actor_credential_digest = Digest32::ZERO;
    request.evidence_digest = Digest32::ZERO;
    request.authority_epoch = 0;
    request.occurred_at = 0;
    assert_eq!(
        validate_artifact_lifecycle_transition(&producer, &request),
        Err(ArtifactClosureError::EmptyDigest(
            "lifecycle actor credential"
        ))
    );
    request.actor_credential_digest = Digest32::from_array([2; 32]);
    assert_eq!(
        validate_artifact_lifecycle_transition(&producer, &request),
        Err(ArtifactClosureError::EmptyDigest("lifecycle evidence"))
    );
    request.evidence_digest = Digest32::from_array([3; 32]);
    assert_eq!(
        validate_artifact_lifecycle_transition(&producer, &request),
        Err(ArtifactClosureError::InvalidLifecycleAuthority)
    );
    request.authority_epoch = 1;
    assert_eq!(
        validate_artifact_lifecycle_transition(&producer, &request),
        Err(ArtifactClosureError::InvalidLifecycleAuthority)
    );
    request.occurred_at = u64::MAX;
    assert_eq!(
        validate_artifact_lifecycle_transition(&producer, &request),
        Err(ArtifactClosureError::ProducerSelfDecision)
    );
    request.actor_id = id("independent");
    assert_eq!(
        validate_artifact_lifecycle_transition(&producer, &request),
        Err(ArtifactClosureError::InvalidLifecycleTransition)
    );
}
