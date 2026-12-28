//! Real owner/socket/SQLite fixtures; no external teacher or learned Encoder.
//! This module deliberately creates no Observer Outcome or watermark.

use super::*;
use crate::ObjectiveDecisionFeatureErrorV1;
use crate::SignedDecisionSupervisionReplayBindingV1;
use crate::decision_supervision_replay_binding_payload_v1;
use codex_hepta_learning_ledger::*;
use std::assert_eq;

#[path = "objective_input_decision_test_support.rs"]
mod support;
use support::DecisionFixture;

#[path = "objective_input_decision_statistics_tests.rs"]
mod statistics;

#[path = "objective_input_decision_numeric_tests.rs"]
mod numeric;

#[path = "objective_input_decision_two_run_tests.rs"]
mod two_run;

async fn relation(
    source: &FeatureFixture,
    learning: &DecisionFixture,
    projection: &OwnerLearningDecisionProjectionV1,
    event: Digest32,
    generator: usize,
) -> SignedDecisionSupervisionReplayBindingV1 {
    let binding = source
        .replay
        .prepare_decision_supervision_relation(&source.store, &learning.writer, projection, event)
        .await
        .unwrap();
    let evidence = learning.sign(
        generator,
        &decision_supervision_replay_binding_payload_v1(&binding).unwrap(),
    );
    SignedDecisionSupervisionReplayBindingV1 { binding, evidence }
}

#[tokio::test]
async fn objective_decision_join_without_outcome_preserves_member_across_invocations() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let mut encoder = fixture_encoder(&profile);
    let first = source
        .replay
        .encode_semantic_body_for_cells(&source.store, source.request(), &profile, &mut encoder)
        .await
        .unwrap();
    let mut second_request = source.request();
    second_request.request_id = id("decision-feature-second-request");
    let second = source
        .replay
        .encode_semantic_body_for_cells(&source.store, second_request, &profile, &mut encoder)
        .await
        .unwrap();
    let mut learning = DecisionFixture::new(first.objective_digest());
    let event = learning.append(first.run_id().clone(), id("pure-supervision-decision"));
    let projection = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    let signed = relation(&source, &learning, &projection, event, 0).await;
    let first_joined = first
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &projection,
            &profile,
            event,
            &signed,
        )
        .await
        .unwrap();
    let second_joined = second
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &projection,
            &profile,
            event,
            &signed,
        )
        .await
        .unwrap();
    first_joined
        .revalidate(&source.store, &learning.writer)
        .await
        .unwrap();
    assert_eq!(
        first_joined.source_member_digest(),
        second_joined.source_member_digest()
    );
    assert_ne!(
        first_joined.binding_digest(),
        second_joined.binding_digest()
    );
    assert_eq!(
        first_joined.features().feature_digest(),
        first.feature_digest()
    );
    assert_eq!(first_joined.profile_digest(), profile.digest().unwrap());
    assert_eq!(
        first_joined
            .decision()
            .teacher_decision()
            .selected_propensity
            .raw(),
        17
    );
    assert_eq!(first_joined.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(learning.writer.records().unwrap().len(), 1);
    assert!(
        learning
            .writer
            .records()
            .unwrap()
            .iter()
            .all(|record| matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_)))
    );
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("still-no-reward-dataset"),
        objective_digest: first.objective_digest(),
        inclusion_policy_digest: digest("fixture-policy"),
    };
    // The original reward owner refuses the unsigned freeze payload itself,
    // before an Evaluator can sign or a dataset receipt can be produced.
    assert!(matches!(
        dataset_freeze_signing_payload_v2(&learning.writer.snapshot().unwrap(), &plan),
        Err(ProductionLedgerError::OutcomeWatermarkRequired)
    ));
    assert_eq!(learning.writer.records().unwrap().len(), 1);
    source.finish().await;
}

#[tokio::test]
async fn objective_decision_join_requires_original_generator_and_separate_domain() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let witness = source
        .replay
        .encode_semantic_body_for_cells(
            &source.store,
            source.request(),
            &profile,
            &mut fixture_encoder(&profile),
        )
        .await
        .unwrap();
    let mut learning = DecisionFixture::new(witness.objective_digest());
    let event = learning.append(witness.run_id().clone(), id("pure-supervision-decision"));
    let projection = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    let other = relation(&source, &learning, &projection, event, 3).await;
    assert!(matches!(
        witness
            .join_learning_decision(
                &source.store,
                &learning.writer,
                &projection,
                &profile,
                event,
                &other,
            )
            .await,
        Err(ObjectiveDecisionFeatureErrorV1::Binding(
            "original Generator identity"
        ))
    ));
    let mut signed = relation(&source, &learning, &projection, event, 0).await;
    let payload = decision_supervision_replay_binding_payload_v1(&signed.binding).unwrap();
    let new_domain = b"hepta.agentd.decision-supervision-replay-binding.v1\0";
    assert!(payload.starts_with(new_domain));
    let mut wrong_domain = b"hepta.agentd.decision-replay-binding.v1\0".to_vec();
    wrong_domain.extend_from_slice(&payload[new_domain.len()..]);
    signed.evidence = learning.sign(0, &wrong_domain);
    assert!(matches!(
        witness
            .join_learning_decision(
                &source.store,
                &learning.writer,
                &projection,
                &profile,
                event,
                &signed,
            )
            .await,
        Err(ObjectiveDecisionFeatureErrorV1::Evidence(_))
    ));
    source.finish().await;
}

#[tokio::test]
async fn objective_decision_join_rejects_stale_cut_and_reuses_only_stable_member_identity() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let witness = source
        .replay
        .encode_semantic_body_for_cells(
            &source.store,
            source.request(),
            &profile,
            &mut fixture_encoder(&profile),
        )
        .await
        .unwrap();
    let mut learning = DecisionFixture::new(witness.objective_digest());
    let event = learning.append(witness.run_id().clone(), id("pure-supervision-decision"));
    let old = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    let old_signed = relation(&source, &learning, &old, event, 0).await;
    let old_joined = witness
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &old,
            &profile,
            event,
            &old_signed,
        )
        .await
        .unwrap();
    learning.append(id("another-run"), id("another-decision"));
    assert!(matches!(
        old_joined.revalidate(&source.store, &learning.writer).await,
        Err(ObjectiveDecisionFeatureErrorV1::Ledger(_))
    ));
    let current = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    assert_eq!(old.ledger_binding_digest(), current.ledger_binding_digest());
    assert_ne!(old.binding_digest(), current.binding_digest());
    assert!(matches!(
        witness
            .join_learning_decision(
                &source.store,
                &learning.writer,
                &current,
                &profile,
                event,
                &old_signed,
            )
            .await,
        Err(ObjectiveDecisionFeatureErrorV1::Binding(
            "Decision/source relation"
        ))
    ));
    let current_signed = relation(&source, &learning, &current, event, 0).await;
    let current_joined = witness
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &current,
            &profile,
            event,
            &current_signed,
        )
        .await
        .unwrap();
    assert_eq!(
        old_joined.source_member_digest(),
        current_joined.source_member_digest()
    );
    assert_ne!(old_joined.binding_digest(), current_joined.binding_digest());
    source.finish().await;
}

#[tokio::test]
async fn objective_decision_join_revalidates_current_replay_and_exact_source_run() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let witness = source
        .replay
        .encode_semantic_body_for_cells(
            &source.store,
            source.request(),
            &profile,
            &mut fixture_encoder(&profile),
        )
        .await
        .unwrap();
    let mut learning = DecisionFixture::new(witness.objective_digest());
    let event = learning.append(witness.run_id().clone(), id("pure-supervision-decision"));
    let other = learning.append(id("another-run"), id("another-decision"));
    let projection = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    assert!(matches!(
        source
            .replay
            .prepare_decision_supervision_relation(
                &source.store,
                &learning.writer,
                &projection,
                other,
            )
            .await,
        Err(ObjectiveDecisionFeatureErrorV1::Binding(
            "captured run Decision"
        ))
    ));
    let mut different_objective = DecisionFixture::new(digest("different-objective"));
    let different_event =
        different_objective.append(witness.run_id().clone(), id("different-objective-decision"));
    let different_projection = different_objective
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    assert!(matches!(
        source
            .replay
            .prepare_decision_supervision_relation(
                &source.store,
                &different_objective.writer,
                &different_projection,
                different_event,
            )
            .await,
        Err(ObjectiveDecisionFeatureErrorV1::Binding(
            "captured objective"
        ))
    ));
    let signed = relation(&source, &learning, &projection, event, 0).await;
    let joined = witness
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &projection,
            &profile,
            event,
            &signed,
        )
        .await
        .unwrap();
    source
        .store
        .revoke_shared_experience(&source.access, &source.source)
        .await
        .unwrap();
    assert!(matches!(
        joined.revalidate(&source.store, &learning.writer).await,
        Err(ObjectiveDecisionFeatureErrorV1::Source(_))
    ));
    assert!(
        witness
            .join_learning_decision(
                &source.store,
                &learning.writer,
                &projection,
                &profile,
                event,
                &signed,
            )
            .await
            .is_err()
    );
    source.finish().await;
}

#[tokio::test]
async fn objective_decision_join_json_profile_is_separate_for_the_same_source_member() {
    let source = FeatureFixture::new(0).await;
    let semantic_profile = encoder_profile();
    let profile = crate::ObjectiveJsonEncoderProfileV1 {
        encoder_digest: semantic_profile.encoder_digest,
        encoder_generation: semantic_profile.encoder_generation,
        output_width: semantic_profile.output_width,
        parameter_scope: semantic_profile.parameter_scope.clone(),
        ordered_cell_ids: semantic_profile.ordered_cell_ids.clone(),
    };
    let request = source.request();
    let json_request = crate::ObjectiveJsonEncodeRequestV1 {
        request_id: id("objective-json-decision-request"),
        observation_digest: request.observation_digest,
        source_authority_epoch: request.source_authority_epoch,
        source_generation: request.source_generation,
    };
    let mut encoder = fixture_encoder(&semantic_profile);
    let semantic = source
        .replay
        .encode_semantic_body_for_cells(&source.store, request, &semantic_profile, &mut encoder)
        .await
        .unwrap();
    let json = source
        .replay
        .encode_json_body_for_cells(&source.store, json_request, &profile, &mut encoder)
        .await
        .unwrap();
    let mut learning = DecisionFixture::new(json.objective_digest());
    let event = learning.append(json.run_id().clone(), id("pure-supervision-decision"));
    let projection = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    let signed = relation(&source, &learning, &projection, event, 0).await;
    let semantic_joined = semantic
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &projection,
            &semantic_profile,
            event,
            &signed,
        )
        .await
        .unwrap();
    let json_joined = json
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &projection,
            &profile,
            event,
            &signed,
        )
        .await
        .unwrap();
    json_joined
        .revalidate(&source.store, &learning.writer)
        .await
        .unwrap();
    assert_eq!(
        semantic_joined.source_member_digest(),
        json_joined.source_member_digest()
    );
    assert_ne!(
        semantic_joined.profile_digest(),
        json_joined.profile_digest()
    );
    assert_ne!(
        semantic_joined.binding_digest(),
        json_joined.binding_digest()
    );
    assert_ne!(semantic.input_digest(), json.input_digest());
    assert_eq!(learning.writer.records().unwrap().len(), 1);
    assert_eq!(json_joined.authority(), AuthorityPosture::DENY_ALL);
    let mut wrong_profile = profile;
    wrong_profile.ordered_cell_ids.reverse();
    assert!(
        json.join_learning_decision(
            &source.store,
            &learning.writer,
            &projection,
            &wrong_profile,
            event,
            &signed,
        )
        .await
        .is_err()
    );
    source.finish().await;
}
