//! Two separately signed runs of one identical objective in one actual owner.
//! This tests coverage/order, not new users or distinct state discrimination.

use super::*;
use std::assert_eq;

async fn two_run_relation(
    replay: &AgentdObjectiveReplayInputV1,
    store: &CognitiveStore,
    learning: &DecisionFixture,
    projection: &OwnerLearningDecisionProjectionV1,
    event: Digest32,
) -> SignedDecisionSupervisionReplayBindingV1 {
    let binding = replay
        .prepare_decision_supervision_relation(store, &learning.writer, projection, event)
        .await
        .unwrap();
    let evidence = learning.sign(
        0,
        &decision_supervision_replay_binding_payload_v1(&binding).unwrap(),
    );
    SignedDecisionSupervisionReplayBindingV1 { binding, evidence }
}

#[tokio::test]
async fn objective_decision_join_statistics_two_signed_runs_are_order_independent() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity();
    let capture = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            1,
            ObjectiveInputCapacityV1 {
                maximum_records: 2,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let (client, cancellation, task) =
        attach_with_profile(&fixture, Arc::clone(&capture), profile_json()).await;
    let first = request(&fixture, 1, &["read"]);
    let mut second = request(&fixture, 2, &["read"]);
    // The native objective digest includes the source requestId. Reuse the
    // exact admitted source envelope, but sign the second transport sequence,
    // message ID and distinct run ID as a fresh run through the real ingress.
    second.body.source_envelope_json = first.body.source_envelope_json.clone();
    sign_request(&fixture, &mut second);
    assert_ne!(first.sequence, second.sequence);
    assert_ne!(first.message_id, second.message_id);
    assert_ne!(first.body.run_id, second.body.run_id);
    client.objective_start(first).await.unwrap();
    client.objective_start(second).await.unwrap();
    let observed_a = capture.get(&id("run.capture.1")).unwrap().unwrap();
    let observed_b = capture.get(&id("run.capture.2")).unwrap().unwrap();
    assert_eq!(
        observed_a.record().snapshot.objective_digest,
        observed_b.record().snapshot.objective_digest
    );
    assert_eq!(
        observed_a.record().objective_semantic_bytes,
        observed_b.record().objective_semantic_bytes
    );
    assert_ne!(
        observed_a.observation_digest(),
        observed_b.observation_digest()
    );

    let store = CognitiveStore::open(&identity.layout).await.unwrap();
    let access = CognitiveAccess::agent_private(identity.agent_id.clone());
    let profile = encoder_profile();
    let mut encoder = fixture_encoder(&profile);
    let mut learning = DecisionFixture::new(observed_a.record().snapshot.objective_digest);
    let mut inputs = Vec::new();
    for (index, observed) in [observed_a, observed_b].into_iter().enumerate() {
        let saved = observed
            .save_for_replay(&store, &access, now_seconds())
            .await
            .unwrap();
        let source = grant(&store, &access, saved.memory(), purpose()).await;
        let replay = saved
            .admit_replay(&store, &consumer(), source.policy_id(), &purpose())
            .await
            .unwrap();
        let witness = replay
            .encode_semantic_body_for_cells(
                &store,
                ObjectiveSemanticEncodeRequestV1 {
                    request_id: id(&format!("two-run-encode-{index}")),
                    observation_digest: observed.observation_digest(),
                    source_authority_epoch: observed.record().snapshot.authority_epoch,
                    source_generation: observed.record().snapshot.generation,
                },
                &profile,
                &mut encoder,
            )
            .await
            .unwrap();
        let event = learning.append(
            witness.run_id().clone(),
            id(&format!("two-run-decision-{index}")),
        );
        inputs.push((replay, witness, event));
    }
    let [
        (replay_a, witness_a, event_a),
        (replay_b, witness_b, event_b),
    ] = inputs.as_slice()
    else {
        panic!("both owner records are required");
    };
    assert_ne!(event_a, event_b);
    assert_ne!(
        replay_a.source_support_digest(),
        replay_b.source_support_digest()
    );
    assert_eq!(witness_a.input_digest(), witness_b.input_digest());
    assert_eq!(witness_a.feature_digest(), witness_b.feature_digest());
    let projection = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    let signed_a = two_run_relation(replay_a, &store, &learning, &projection, *event_a).await;
    let signed_b = two_run_relation(replay_b, &store, &learning, &projection, *event_b).await;
    let row_a = witness_a
        .join_learning_decision(
            &store,
            &learning.writer,
            &projection,
            &profile,
            *event_a,
            &signed_a,
        )
        .await
        .unwrap();
    let row_b = witness_b
        .join_learning_decision(
            &store,
            &learning.writer,
            &projection,
            &profile,
            *event_b,
            &signed_b,
        )
        .await
        .unwrap();
    assert_ne!(row_a.source_member_digest(), row_b.source_member_digest());
    let roster = [id("abstain"), id("read")];
    let profile_digest = profile.digest().unwrap();
    let direct = crate::ObjectiveDecisionStatisticsV1::rebuild(
        &store,
        &learning.writer,
        &projection,
        profile_digest,
        &[0, 1],
        &roster,
        &[&row_a, &row_b],
    )
    .await
    .unwrap();
    let reversed = crate::ObjectiveDecisionStatisticsV1::rebuild(
        &store,
        &learning.writer,
        &projection,
        profile_digest,
        &[0, 1],
        &roster,
        &[&row_b, &row_a],
    )
    .await
    .unwrap();
    assert_eq!(direct, reversed);
    assert_eq!(direct.n(), 2);
    assert_eq!(direct.gram_q48()[2][2], 2_i128 << 48);
    assert_eq!(direct.cross_q48()[2], vec![0, 2_i128 << 48]);
    assert_eq!(direct.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(learning.writer.records().unwrap().len(), 2);
    cancellation.cancel();
    task.await.unwrap().unwrap();
}
