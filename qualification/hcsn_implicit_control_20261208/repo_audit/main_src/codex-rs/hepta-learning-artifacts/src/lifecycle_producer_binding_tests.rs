use super::*;
use crate::test_support::FixtureValue;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).fixture("valid identity")
}

fn actor(name: &str, role: LifecycleActorRoleV2) -> LifecycleActorEvidenceV2 {
    LifecycleActorEvidenceV2 {
        actor_id: id(name),
        credential_digest: Digest32::of_bytes(name.as_bytes()),
        role,
        authority_epoch: 1,
        verified_at: 10,
        expires_at: 100,
    }
}

fn event(
    name: &str,
    artifact: &str,
    actor: &LifecycleActorEvidenceV2,
    prior_state: ArtifactLifecycleStateV1,
    next_state: ArtifactLifecycleStateV1,
) -> ArtifactLifecycleEventV1 {
    ArtifactLifecycleEventV1 {
        event_id: id(name),
        artifact_id: id(artifact),
        prior_state,
        next_state,
        actor_id: actor.actor_id.clone(),
        actor_credential_digest: actor.credential_digest,
        evidence_digest: Digest32::of_bytes(name.as_bytes()),
        authority_epoch: actor.authority_epoch,
        occurred_at: 20,
    }
}

fn trained_journal() -> ArtifactLifecycleJournalV2 {
    let mut journal = ArtifactLifecycleJournalV2::new();
    let producer = actor("producer-a", LifecycleActorRoleV2::Producer);
    let trained = event(
        "trained-a",
        "artifact-a",
        &producer,
        ArtifactLifecycleStateV1::Proposed,
        ArtifactLifecycleStateV1::Trained,
    );
    journal
        .append(
            Digest32::ZERO,
            &id("producer-a"),
            producer,
            trained,
            /*now*/ 20,
        )
        .fixture("initial training event");
    journal
}

#[test]
fn changing_declared_producer_cannot_authorize_self_evaluation() {
    let mut journal = trained_journal();
    let before = journal.snapshot();
    let evaluator = actor("producer-a", LifecycleActorRoleV2::Evaluator);
    let evaluated = event(
        "self-evaluation",
        "artifact-a",
        &evaluator,
        ArtifactLifecycleStateV1::Trained,
        ArtifactLifecycleStateV1::Evaluated,
    );
    assert!(
        journal
            .append(
                journal.head_digest(),
                &id("different-producer"),
                evaluator,
                evaluated,
                /*now*/ 20,
            )
            .is_err()
    );
    assert_eq!(journal.snapshot(), before);
}

#[test]
fn snapshot_recovery_rejects_changed_historical_producer() {
    let mut journal = trained_journal();
    let evaluator = actor("independent-evaluator", LifecycleActorRoleV2::Evaluator);
    let evaluated = event(
        "evaluated-a",
        "artifact-a",
        &evaluator,
        ArtifactLifecycleStateV1::Trained,
        ArtifactLifecycleStateV1::Evaluated,
    );
    journal
        .append(
            journal.head_digest(),
            &id("producer-a"),
            evaluator,
            evaluated,
            /*now*/ 20,
        )
        .fixture("independent evaluation");
    let mut snapshot = journal.snapshot();
    // Producer is currently outside the event/chain digest. The state machine
    // must still reject a changed origin when replaying internally valid events.
    snapshot.records[1].producer_id = id("different-producer");
    assert!(ArtifactLifecycleJournalV2::from_snapshot(snapshot, /*_now*/ 101).is_err());
}

#[test]
fn producer_binding_is_per_artifact_and_survives_credential_rotation() {
    let mut journal = trained_journal();
    let second = actor("producer-b", LifecycleActorRoleV2::Producer);
    let trained = event(
        "trained-b",
        "artifact-b",
        &second,
        ArtifactLifecycleStateV1::Proposed,
        ArtifactLifecycleStateV1::Trained,
    );
    journal
        .append(
            journal.head_digest(),
            &id("producer-b"),
            second,
            trained,
            /*now*/ 20,
        )
        .fixture("another artifact has an independent producer");
    let evaluator = actor("independent-evaluator", LifecycleActorRoleV2::Evaluator);
    let evaluated = event(
        "evaluated-a",
        "artifact-a",
        &evaluator,
        ArtifactLifecycleStateV1::Trained,
        ArtifactLifecycleStateV1::Evaluated,
    );
    journal
        .append(
            journal.head_digest(),
            &id("producer-a"),
            evaluator.clone(),
            evaluated,
            /*now*/ 20,
        )
        .fixture("independent evaluation retains original producer");
    let mut rotated = evaluator;
    rotated.role = LifecycleActorRoleV2::ShadowOperator;
    rotated.authority_epoch = 2;
    rotated.credential_digest = Digest32::of_bytes(b"rotated-evaluator-credential");
    let shadow = event(
        "shadow-a",
        "artifact-a",
        &rotated,
        ArtifactLifecycleStateV1::Evaluated,
        ArtifactLifecycleStateV1::Shadow,
    );
    journal
        .append(
            journal.head_digest(),
            &id("producer-a"),
            rotated.clone(),
            shadow.clone(),
            /*now*/ 20,
        )
        .fixture("same actor's fresh role and credential retain original producer");
    let replay = journal
        .append(
            journal.head_digest(),
            &id("producer-a"),
            rotated,
            shadow,
            /*now*/ 20,
        )
        .fixture("existing exact-replay contract");
    assert_eq!(
        replay.disposition,
        LifecycleAppendDispositionV2::IdempotentReplay
    );
    let restored = ArtifactLifecycleJournalV2::from_snapshot(journal.snapshot(), /*_now*/ 101)
        .fixture("historical origin remains after credential expiry");
    assert_eq!(restored.snapshot(), journal.snapshot());
}
