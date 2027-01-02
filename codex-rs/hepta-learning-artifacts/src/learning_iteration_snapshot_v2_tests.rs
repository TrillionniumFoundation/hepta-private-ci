//! Cross-branch file recovery for the original versioned learning decisions.
use pretty_assertions::assert_eq;

use super::*;
use crate::LearningIterationDispositionV1;
use crate::LearningIterationObservationV1;
use crate::LearningIterationStageV1;
use crate::LearningLocalDecisionV2;
use crate::LearningLocalDispositionV2;
use crate::LearningTrainingNoUpdateReasonV2;
use crate::LearningTrainingNoUpdateV2;
use crate::LearningUpdateScopeV2;
use crate::learning_iteration_test_support::digest;
use crate::learning_iteration_test_support::owners;
use crate::learning_iteration_test_support::receipt;
use crate::learning_iteration_test_support::request;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

fn scope() -> FrozenLearningScopeV2 {
    FrozenLearningScopeV2::freeze(
        &request(),
        &owners(),
        LearningUpdateScopeV2::Cell,
        digest("rule"),
    )
    .fixture("original frozen scope")
}

fn through(stages: usize) -> LearningIterationCoordinatorV1 {
    let mut iteration = LearningIterationCoordinatorV1::new(request(), owners())
        .fixture("iteration")
        .with_frozen_scope(scope())
        .fixture("original scope");
    for _ in 0..stages {
        iteration
            .record(receipt(&iteration), /*now_unix_seconds*/ 20)
            .fixture("original stage");
    }
    iteration
}

#[test]
fn local_decision_checkpoint_retains_all_eight_observations_and_original_scope() {
    for disposition in [
        LearningLocalDispositionV2::AdoptCandidate,
        LearningLocalDispositionV2::DeferCandidate,
        LearningLocalDispositionV2::RetainParent,
    ] {
        let dir = artifact_test_dir();
        let mut iteration = through(/*stages*/ 5);
        let candidate_bundle = iteration
            .candidate()
            .fixture("qualified candidate")
            .digest()
            .fixture("candidate digest");
        let parent = iteration
            .snapshot()
            .request
            .selected_bundle
            .digest()
            .fixture("parent digest");
        let mut choice = receipt(&iteration);
        choice.observation =
            LearningIterationObservationV1::LocalDecisionV2(LearningLocalDecisionV2 {
                proposal_head: iteration.snapshot().head_digest,
                candidate_bundle,
                selected_bundle: match disposition {
                    LearningLocalDispositionV2::AdoptCandidate => candidate_bundle,
                    LearningLocalDispositionV2::DeferCandidate
                    | LearningLocalDispositionV2::RetainParent => parent,
                },
                policy_digest: digest("original selector policy"),
                reason_digest: digest("original selector reason"),
                disposition,
            });
        iteration
            .record(choice, /*now_unix_seconds*/ 20)
            .fixture("local choice");
        let original = iteration.snapshot().clone();
        let pin =
            write_learning_iteration_snapshot_beneath(dir.path(), "choice", &iteration, &scope())
                .fixture("write choice checkpoint");
        drop(iteration);
        let mut restored = read_learning_iteration_snapshot(
            File::open(dir.path().join("choice")).fixture("read-only checkpoint"),
            pin,
            scope(),
        )
        .fixture("restore local decision");
        assert_eq!(restored.snapshot(), &original);
        assert_eq!(
            restored.next_stage(),
            Some(LearningIterationStageV1::Selection)
        );
        restored
            .record(receipt(&restored), /*now_unix_seconds*/ 20)
            .fixture("original selection");
        restored
            .record(receipt(&restored), /*now_unix_seconds*/ 20)
            .fixture("actual next use");
        assert_eq!(restored.snapshot().receipts.len(), 8);
        assert_eq!(
            restored.disposition(),
            LearningIterationDispositionV1::UsedByNextTask
        );
        let complete = restored.snapshot().clone();
        let pin =
            write_learning_iteration_snapshot_beneath(dir.path(), "complete", &restored, &scope())
                .fixture("write complete eight-observation checkpoint");
        drop(restored);
        let reopened = read_learning_iteration_snapshot(
            File::open(dir.path().join("complete")).fixture("complete file"),
            pin,
            scope(),
        )
        .fixture("restore complete iteration");
        assert_eq!(reopened.snapshot(), &complete);
        assert_eq!(reopened.next_stage(), None);
        let mut excess = complete.clone();
        excess
            .receipts
            .push(complete.receipts.last().fixture("last receipt").clone());
        assert_eq!(
            wire::encode(&excess, scope().binding()),
            Err(ArtifactStorageError::Capacity)
        );
    }
}

#[test]
fn training_no_update_checkpoint_retains_original_outcome_and_next_use_obligation() {
    let dir = artifact_test_dir();
    let mut iteration = through(/*stages*/ 2);
    let mut outcome = receipt(&iteration);
    outcome.observation =
        LearningIterationObservationV1::TrainingNoUpdateV2(LearningTrainingNoUpdateV2 {
            retained_bundle: iteration
                .snapshot()
                .request
                .selected_bundle
                .digest()
                .fixture("parent"),
            dataset: digest("dataset"),
            update_rule: digest("rule"),
            steps: 2,
            milliseconds: 10,
            reason: LearningTrainingNoUpdateReasonV2::QuantizedWeightsUnchanged,
        });
    iteration
        .record(outcome, /*now_unix_seconds*/ 20)
        .fixture("trainer outcome");
    let original = iteration.snapshot().clone();
    let pin =
        write_learning_iteration_snapshot_beneath(dir.path(), "no-update", &iteration, &scope())
            .fixture("write original outcome");
    drop(iteration);
    let mut restored = read_learning_iteration_snapshot(
        File::open(dir.path().join("no-update")).fixture("original checkpoint"),
        pin,
        scope(),
    )
    .fixture("restore original outcome");
    assert_eq!(restored.snapshot(), &original);
    assert_eq!(restored.candidate(), None);
    assert_eq!(
        restored.disposition(),
        LearningIterationDispositionV1::NoUpdate
    );
    assert_eq!(
        restored.next_stage(),
        Some(LearningIterationStageV1::Selection)
    );
    restored
        .record(receipt(&restored), /*now_unix_seconds*/ 20)
        .fixture("original selection");
    restored
        .record(receipt(&restored), /*now_unix_seconds*/ 20)
        .fixture("retained next use");
    let complete = restored.snapshot().clone();
    let pin = write_learning_iteration_snapshot_beneath(dir.path(), "used", &restored, &scope())
        .fixture("persist use");
    drop(restored);
    let reopened = read_learning_iteration_snapshot(
        File::open(dir.path().join("used")).fixture("used checkpoint"),
        pin,
        scope(),
    )
    .fixture("restore completed retained use");
    assert_eq!(reopened.snapshot(), &complete);
    assert_eq!(reopened.next_stage(), None);
    assert_eq!(
        reopened.disposition(),
        LearningIterationDispositionV1::UsedByNextTask
    );
}
