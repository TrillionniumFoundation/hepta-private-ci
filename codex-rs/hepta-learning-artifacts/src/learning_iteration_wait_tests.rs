//! Schema-only fixture checks. No NextUse is recorded, signed or dispatched.
use pretty_assertions::assert_eq;

use super::*;
use crate::LearningEvaluationDispositionV1;
use crate::LearningProposalDispositionV1;
use crate::learning_iteration_test_support::digest;
use crate::learning_iteration_test_support::id;
use crate::learning_iteration_test_support::owners;
use crate::learning_iteration_test_support::receipt;
use crate::learning_iteration_test_support::request;
use crate::test_support::FixtureValue;

fn decision(prior_stages: usize) -> LearningIterationCoordinatorV1 {
    let mut c = LearningIterationCoordinatorV1::new(request(), owners()).fixture("iteration");
    for _ in 0..prior_stages {
        c.record(receipt(&c), /*now_unix_seconds*/ 20)
            .fixture("stage");
    }
    let mut next = receipt(&c);
    match &mut next.observation {
        LearningIterationObservationV1::Evaluation { disposition, .. } => {
            *disposition = LearningEvaluationDispositionV1::NoUpdate;
        }
        LearningIterationObservationV1::Proposal { disposition, .. } => {
            *disposition = LearningProposalDispositionV1::NoAdmissibleUpdate;
        }
        _ => panic!("unexpected decision stage"),
    }
    c.record(next, /*now_unix_seconds*/ 20).fixture("decision");
    c
}

fn partial(c: &LearningIterationCoordinatorV1) -> RetainedUseProgressV1 {
    let snap = c.snapshot();
    let request = &snap.request;
    let Some(LearningIterationObservationV1::Selection {
        candidate_bundle,
        selection_digest,
    }) = snap.receipts.last().map(|r| &r.observation)
    else {
        panic!("selection fixture required")
    };
    RetainedUseProgressV1 {
        predecessor: snap.head_digest,
        retained_bundle: *candidate_bundle,
        selection_digest: *selection_digest,
        state_partition: CellStatePartitionV1 {
            principal_id: request.principal_id.clone(),
            agent_id: request.agent_id.clone(),
            cell_id: request.cell_id.clone(),
            run_id: id("run:next"),
        },
        checkpoint_digest: None,
        committed_step_receipt: None,
        task_owner_publication: None,
    }
}

#[test]
fn ordinary_completion_alone_cannot_establish_no_update() {
    assert_eq!(
        RetainedUseInputsV1::default().wait(),
        Ok(RetainedUseWaitV1::IterationCheckpoint)
    );
    let mut c = LearningIterationCoordinatorV1::new(request(), owners()).fixture("iteration");
    for _ in 0..6 {
        c.record(receipt(&c), /*now_unix_seconds*/ 20)
            .fixture("update path");
    }
    let original = c.snapshot().clone();
    assert_eq!(
        RetainedUseInputsV1 {
            iteration: Some(&c),
            progress: None
        }
        .wait(),
        Err(LearningIterationError::WrongStage)
    );
    assert_eq!(c.snapshot(), &original);
}

#[test]
fn missing_publication_stays_pending_after_replay_for_both_retention_paths() {
    for prior_stages in [3, 4] {
        let mut c = decision(prior_stages);
        assert_eq!(
            RetainedUseInputsV1 {
                iteration: Some(&c),
                progress: None
            }
            .wait(),
            Ok(RetainedUseWaitV1::Selection)
        );
        c.record(receipt(&c), /*now_unix_seconds*/ 20)
            .fixture("selection");
        let original = c.snapshot().clone();
        let reopened =
            LearningIterationCoordinatorV1::from_snapshot(original.clone()).fixture("reopen");
        assert_eq!(
            RetainedUseInputsV1 {
                iteration: Some(&reopened),
                progress: None
            }
            .wait(),
            Ok(RetainedUseWaitV1::NextTask)
        );
        let wait = |p: &RetainedUseProgressV1| {
            RetainedUseInputsV1 {
                iteration: Some(&reopened),
                progress: Some(p),
            }
            .wait()
        };
        let mut p = partial(&reopened);
        assert_eq!(wait(&p), Ok(RetainedUseWaitV1::CheckpointDigest));
        p.checkpoint_digest = Some(digest("checkpoint"));
        assert_eq!(wait(&p), Ok(RetainedUseWaitV1::CommittedStepReceipt));
        p.committed_step_receipt = Some(digest("step"));
        assert_eq!(wait(&p), Ok(RetainedUseWaitV1::TaskOwnerPublication));
        // Even a syntactically populated hint cannot cross the owner boundary.
        p.task_owner_publication = Some(digest("unverified-reference-only"));
        assert_eq!(wait(&p), Ok(RetainedUseWaitV1::AuthenticatedNextUseReceipt));
        assert_eq!(reopened.snapshot(), &original);
        assert_eq!(
            reopened.disposition(),
            LearningIterationDispositionV1::NoUpdate
        );
        assert_eq!(
            reopened.next_stage(),
            Some(LearningIterationStageV1::NextUse)
        );
    }
}

#[test]
fn retained_progress_is_bound_to_the_selected_checkpoint() {
    let mut c = decision(/*prior_stages*/ 3);
    c.record(receipt(&c), /*now_unix_seconds*/ 20)
        .fixture("selection");
    let original = c.snapshot().clone();
    let wait = |p: &RetainedUseProgressV1| {
        RetainedUseInputsV1 {
            iteration: Some(&c),
            progress: Some(p),
        }
        .wait()
    };
    let mut p = partial(&c);
    p.predecessor = digest("other-head");
    assert_eq!(wait(&p), Err(LearningIterationError::StalePredecessor));
    let mut p = partial(&c);
    p.task_owner_publication = Some(Digest32::ZERO);
    assert_eq!(wait(&p), Err(LearningIterationError::EmptyEvidence));
    let mut p = partial(&c);
    p.state_partition.run_id = original.request.source_run_id.clone();
    assert_eq!(wait(&p), Err(LearningIterationError::ContextMismatch));
    let mut p = partial(&c);
    p.selection_digest = digest("other-selection");
    assert_eq!(wait(&p), Err(LearningIterationError::ContextMismatch));
    let mut p = partial(&c);
    p.retained_bundle = c
        .candidate()
        .fixture("rejected candidate")
        .digest()
        .fixture("bundle");
    assert_eq!(wait(&p), Err(LearningIterationError::ContextMismatch));
    assert_eq!(c.snapshot(), &original);
}
