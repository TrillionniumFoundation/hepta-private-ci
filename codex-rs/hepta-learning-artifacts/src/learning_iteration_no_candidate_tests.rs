//! Synthetic receipt protocol tests, not authenticated owner execution.

use pretty_assertions::assert_eq;

use super::*;
use crate::LearningUpdateScopeV2;
use crate::learning_iteration_digest::learning_iteration_receipt_signing_bytes_v1;
use crate::learning_iteration_test_support::digest;
use crate::learning_iteration_test_support::id;
use crate::learning_iteration_test_support::owners;
use crate::learning_iteration_test_support::receipt;
use crate::learning_iteration_test_support::request;
use crate::test_support::FixtureValue;

fn before_training() -> LearningIterationCoordinatorV1 {
    let mut coordinator =
        LearningIterationCoordinatorV1::new(request(), owners()).fixture("coordinator");
    for _ in 0..2 {
        coordinator
            .record(receipt(&coordinator), /*now_unix_seconds*/ 20)
            .fixture("source stage");
    }
    coordinator
}

fn retained_training(coordinator: &LearningIterationCoordinatorV1) -> LearningIterationReceiptV1 {
    let mut observed = receipt(coordinator);
    observed.observation = LearningIterationObservationV1::TrainingRetained {
        retained_bundle: coordinator
            .snapshot()
            .request
            .selected_bundle
            .digest()
            .fixture("selected"),
        dataset: digest("dataset"),
        update_rule: digest("rule"),
        steps: 0,
        milliseconds: 0,
        artifact_bytes: 0,
    };
    observed
}

fn retained_evaluation(coordinator: &LearningIterationCoordinatorV1) -> LearningIterationReceiptV1 {
    let mut observed = receipt(coordinator);
    observed.observation = LearningIterationObservationV1::RetainedModelEvaluation {
        retained_bundle: coordinator
            .snapshot()
            .request
            .selected_bundle
            .digest()
            .fixture("selected"),
        evaluation_profile: coordinator.snapshot().request.evaluation_profile,
    };
    observed
}

#[test]
fn no_candidate_requires_independent_evaluation_selection_and_retained_next_use() {
    let scope = FrozenLearningScopeV2::freeze(
        &request(),
        &owners(),
        LearningUpdateScopeV2::Cell,
        digest("rule"),
    )
    .fixture("scope");
    let mut coordinator = before_training()
        .with_frozen_scope(scope.clone())
        .fixture("attach scope");
    let observed = retained_training(&coordinator);
    coordinator
        .record(observed.clone(), /*now_unix_seconds*/ 20)
        .fixture("training retained");
    let before = coordinator.snapshot().clone();
    assert_eq!(
        (
            coordinator.candidate(),
            coordinator.next_task_bundle(),
            coordinator.disposition(),
            coordinator.next_stage()
        ),
        (
            None,
            None,
            LearningIterationDispositionV1::InProgress,
            Some(LearningIterationStageV1::Evaluation)
        )
    );
    assert_eq!(
        coordinator.record(observed, /*now_unix_seconds*/ 101),
        Ok(before.head_digest)
    );
    assert_eq!(coordinator.snapshot(), &before);
    let mut premature = receipt(&coordinator);
    premature.observation = LearningIterationObservationV1::Selection {
        candidate_bundle: before.request.selected_bundle.digest().fixture("selected"),
        selection_digest: digest("selection"),
    };
    assert_eq!(
        coordinator.record(premature, /*now_unix_seconds*/ 20),
        Err(LearningIterationError::WrongStage)
    );
    assert_eq!(coordinator.snapshot(), &before);
    coordinator
        .record(
            retained_evaluation(&coordinator),
            /*now_unix_seconds*/ 20,
        )
        .fixture("independent evaluation");
    assert_eq!(coordinator.candidate(), None);
    assert_eq!(
        coordinator.disposition(),
        LearningIterationDispositionV1::NoUpdate
    );
    assert_eq!(
        coordinator.next_task_bundle(),
        Some(&before.request.selected_bundle)
    );
    let mut wrong_proposal = receipt(&coordinator);
    wrong_proposal.observation = LearningIterationObservationV1::Proposal {
        candidate_bundle: before.request.selected_bundle.digest().fixture("selected"),
        proposal_id: before.request.operation_id,
        composition_digest: digest("proposal"),
        disposition: LearningProposalDispositionV1::UpdateCandidates,
    };
    let before_selection = coordinator.snapshot().clone();
    assert_eq!(
        coordinator.record(wrong_proposal, /*now_unix_seconds*/ 20),
        Err(LearningIterationError::WrongStage)
    );
    assert_eq!(coordinator.snapshot(), &before_selection);
    coordinator
        .record(receipt(&coordinator), /*now_unix_seconds*/ 20)
        .fixture("independent selection");
    let observed = receipt(&coordinator);
    let mut pending_evaluation = before_training();
    pending_evaluation
        .record(
            retained_training(&pending_evaluation),
            /*now_unix_seconds*/ 20,
        )
        .fixture("pending evaluation");
    let pending_snapshot = pending_evaluation.snapshot().clone();
    assert_eq!(
        pending_evaluation.record(observed.clone(), /*now_unix_seconds*/ 20),
        Err(LearningIterationError::WrongStage)
    );
    assert_eq!(pending_evaluation.snapshot(), &pending_snapshot);
    let mut wrong = observed.clone();
    let LearningIterationObservationV1::RetainedModelNextUse {
        retained_bundle,
        state_partition,
        checkpoint_digest,
        selection_digest,
        committed_step_receipt,
        task_owner_publication,
    } = wrong.observation
    else {
        panic!("retained fixture")
    };
    wrong.observation = LearningIterationObservationV1::NextUse {
        candidate_bundle: retained_bundle,
        state_partition,
        checkpoint_digest,
        selection_digest,
        committed_step_receipt,
        state_cutover_receipt: task_owner_publication,
    };
    let before_use = coordinator.snapshot().clone();
    assert_eq!(
        coordinator.record(wrong, /*now_unix_seconds*/ 20),
        Err(LearningIterationError::ContextMismatch)
    );
    assert_eq!(coordinator.snapshot(), &before_use);
    coordinator
        .record(observed, /*now_unix_seconds*/ 20)
        .fixture("retained next task");
    assert_eq!(
        coordinator.disposition(),
        LearningIterationDispositionV1::UsedByNextTask
    );
    assert_eq!(coordinator.next_stage(), None);
    let restored = LearningIterationCoordinatorV1::from_snapshot(coordinator.snapshot().clone())
        .fixture("restore")
        .with_frozen_scope(scope)
        .fixture("restored scope");
    assert_eq!(restored.snapshot(), coordinator.snapshot());
    assert_eq!(restored.candidate(), None);
    println!(
        "HEPTA_NO_CANDIDATE_LIFECYCLE receipts={} candidate_present=false retained_generation={} completed=true synthetic_receipts=true",
        restored.snapshot().receipts.len(),
        restored.snapshot().request.selected_bundle.generation.get()
    );
}

#[test]
fn retained_training_preserves_dataset_rule_budget_and_failure_atomicity() {
    for change in [
        "bundle",
        "dataset",
        "rule",
        "steps",
        "milliseconds",
        "artifact_bytes",
        "owner",
        "evidence",
    ] {
        let mut coordinator = before_training();
        let before = coordinator.snapshot().clone();
        let mut wrong = retained_training(&coordinator);
        let LearningIterationObservationV1::TrainingRetained {
            retained_bundle,
            dataset,
            update_rule,
            steps,
            milliseconds,
            artifact_bytes,
        } = &mut wrong.observation
        else {
            panic!("training fixture")
        };
        let expected = match change {
            "bundle" => {
                *retained_bundle = digest("other bundle");
                LearningIterationError::ContextMismatch
            }
            "dataset" => {
                *dataset = digest("other dataset");
                LearningIterationError::ContextMismatch
            }
            "rule" => {
                *update_rule = Digest32::ZERO;
                LearningIterationError::ContextMismatch
            }
            "steps" => {
                *steps = before.request.budget.maximum_training_steps + 1;
                LearningIterationError::ContextMismatch
            }
            "milliseconds" => {
                *milliseconds = before.request.budget.maximum_training_milliseconds + 1;
                LearningIterationError::ContextMismatch
            }
            "artifact_bytes" => {
                *artifact_bytes = before.request.budget.maximum_artifact_bytes + 1;
                LearningIterationError::ContextMismatch
            }
            "owner" => {
                wrong.actor_id = id("other-trainer");
                LearningIterationError::WrongOwner
            }
            "evidence" => {
                wrong.evidence_digest = Digest32::ZERO;
                LearningIterationError::EmptyEvidence
            }
            _ => panic!("unknown change"),
        };
        assert_eq!(
            coordinator.record(wrong, /*now_unix_seconds*/ 20),
            Err(expected)
        );
        assert_eq!(coordinator.snapshot(), &before);
    }
    let mut coordinator = before_training();
    let mut observed = retained_training(&coordinator);
    if let LearningIterationObservationV1::TrainingRetained {
        steps,
        milliseconds,
        artifact_bytes,
        ..
    } = &mut observed.observation
    {
        *steps = coordinator.snapshot().request.budget.maximum_training_steps;
        *milliseconds = coordinator
            .snapshot()
            .request
            .budget
            .maximum_training_milliseconds;
        *artifact_bytes = coordinator.snapshot().request.budget.maximum_artifact_bytes;
    }
    coordinator
        .record(observed.clone(), /*now_unix_seconds*/ 20)
        .fixture("exact budget");
    assert_eq!(coordinator.snapshot().receipts.last(), Some(&observed));
}

#[test]
fn candidate_and_retained_evaluations_cannot_substitute_for_each_other() {
    let mut normal = before_training();
    normal
        .record(receipt(&normal), /*now_unix_seconds*/ 20)
        .fixture("candidate training");
    let before = normal.snapshot().clone();
    assert_eq!(
        normal.record(retained_evaluation(&normal), /*now_unix_seconds*/ 20),
        Err(LearningIterationError::ContextMismatch)
    );
    assert_eq!(normal.snapshot(), &before);
    let mut retained = before_training();
    retained
        .record(retained_training(&retained), /*now_unix_seconds*/ 20)
        .fixture("retained training");
    let before = retained.snapshot().clone();
    for disposition in [
        LearningEvaluationDispositionV1::Qualified,
        LearningEvaluationDispositionV1::NoUpdate,
    ] {
        let mut wrong = receipt(&retained);
        if let LearningIterationObservationV1::Evaluation {
            candidate_bundle,
            disposition: observed,
            ..
        } = &mut wrong.observation
        {
            *candidate_bundle = before.request.selected_bundle.digest().fixture("selected");
            *observed = disposition;
        }
        assert_eq!(
            retained.record(wrong, /*now_unix_seconds*/ 20),
            Err(LearningIterationError::ContextMismatch)
        );
        assert_eq!(retained.snapshot(), &before);
    }
    for change in ["bundle", "profile", "owner"] {
        let mut wrong = retained_evaluation(&retained);
        let LearningIterationObservationV1::RetainedModelEvaluation {
            retained_bundle,
            evaluation_profile,
        } = &mut wrong.observation
        else {
            panic!("evaluation fixture")
        };
        let expected = match change {
            "bundle" => {
                *retained_bundle = digest("other bundle");
                LearningIterationError::ContextMismatch
            }
            "profile" => {
                *evaluation_profile = digest("other profile");
                LearningIterationError::ContextMismatch
            }
            "owner" => {
                wrong.actor_id = before.owners.trainer.clone();
                LearningIterationError::WrongOwner
            }
            _ => panic!("unknown change"),
        };
        assert_eq!(
            retained.record(wrong, /*now_unix_seconds*/ 20),
            Err(expected)
        );
        assert_eq!(retained.snapshot(), &before);
    }
}

#[test]
fn frozen_update_rule_is_checked_live_and_after_retained_snapshot_recovery() {
    let scope = FrozenLearningScopeV2::freeze(
        &request(),
        &owners(),
        LearningUpdateScopeV2::Cell,
        digest("rule"),
    )
    .fixture("scope");
    let mut scoped = before_training()
        .with_frozen_scope(scope.clone())
        .fixture("scope attached");
    let mut wrong = retained_training(&scoped);
    if let LearningIterationObservationV1::TrainingRetained { update_rule, .. } =
        &mut wrong.observation
    {
        *update_rule = digest("other rule");
    }
    let before = scoped.snapshot().clone();
    assert_eq!(
        scoped.record(wrong.clone(), /*now_unix_seconds*/ 20),
        Err(LearningIterationError::UpdateScopeMismatch)
    );
    assert_eq!(scoped.snapshot(), &before);
    let mut unscoped = before_training();
    unscoped
        .record(wrong, /*now_unix_seconds*/ 20)
        .fixture("unscoped observation");
    let restored = LearningIterationCoordinatorV1::from_snapshot(unscoped.snapshot().clone())
        .fixture("unscoped restore");
    assert!(matches!(
        restored.with_frozen_scope(scope),
        Err(LearningIterationError::UpdateScopeMismatch)
    ));
}

#[test]
fn every_retained_training_and_evaluation_field_is_in_the_canonical_payload() {
    let mut coordinator = before_training();
    let original = retained_training(&coordinator);
    let bytes = learning_iteration_receipt_signing_bytes_v1(&original).fixture("payload");
    for field in 0..6 {
        let mut changed = original.clone();
        let LearningIterationObservationV1::TrainingRetained {
            retained_bundle,
            dataset,
            update_rule,
            steps,
            milliseconds,
            artifact_bytes,
        } = &mut changed.observation
        else {
            panic!("training fixture")
        };
        match field {
            0 => *retained_bundle = digest("changed bundle"),
            1 => *dataset = digest("changed dataset"),
            2 => *update_rule = digest("changed rule"),
            3 => *steps += 1,
            4 => *milliseconds += 1,
            5 => *artifact_bytes += 1,
            _ => panic!("unknown field"),
        }
        assert_ne!(
            learning_iteration_receipt_signing_bytes_v1(&changed).fixture("changed payload"),
            bytes
        );
    }
    coordinator
        .record(original, /*now_unix_seconds*/ 20)
        .fixture("training");
    let evaluation = retained_evaluation(&coordinator);
    let bytes = learning_iteration_receipt_signing_bytes_v1(&evaluation).fixture("payload");
    for field in 0..2 {
        let mut changed = evaluation.clone();
        let LearningIterationObservationV1::RetainedModelEvaluation {
            retained_bundle,
            evaluation_profile,
        } = &mut changed.observation
        else {
            panic!("evaluation fixture")
        };
        match field {
            0 => *retained_bundle = digest("changed bundle"),
            1 => *evaluation_profile = digest("changed profile"),
            _ => panic!("unknown field"),
        }
        assert_ne!(
            learning_iteration_receipt_signing_bytes_v1(&changed).fixture("changed payload"),
            bytes
        );
    }
}
