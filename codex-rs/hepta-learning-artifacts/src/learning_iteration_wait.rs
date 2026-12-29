//! Missing inputs for a retained-model use. This is a read-only diagnostic.
//! A local worker completion is not an owner checkpoint or publication.

use codex_hepta_types::Digest32;

use crate::CellStatePartitionV1;
use crate::LearningIterationCoordinatorV1;
use crate::LearningIterationDispositionV1;
use crate::LearningIterationError;
use crate::LearningIterationObservationV1;
use crate::LearningIterationStageV1;

/// Partial owner references for a distinct task, anchored to one Selection.
/// None denotes absent evidence. A present all-zero digest is malformed.
/// These fields do not authenticate the observer or grant any authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetainedUseProgressV1 {
    pub predecessor: Digest32,
    pub retained_bundle: Digest32,
    pub selection_digest: Digest32,
    pub state_partition: CellStatePartitionV1,
    pub checkpoint_digest: Option<Digest32>,
    pub committed_step_receipt: Option<Digest32>,
    pub task_owner_publication: Option<Digest32>,
}

/// Every variant means the caller must wait. There is no success variant.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RetainedUseWaitV1 {
    IterationCheckpoint,
    Selection,
    NextTask,
    CheckpointDigest,
    CommittedStepReceipt,
    TaskOwnerPublication,
    AuthenticatedNextUseReceipt,
}

/// Caller-owned, read-only inputs. There is no implicit recovery from a worker
/// dispatch, fixture selection or local recommendation to retain the baseline.
#[derive(Clone, Copy, Debug, Default)]
pub struct RetainedUseInputsV1<'a> {
    pub iteration: Option<&'a LearningIterationCoordinatorV1>,
    pub progress: Option<&'a RetainedUseProgressV1>,
}

impl RetainedUseInputsV1<'_> {
    /// Report the first missing input without constructing a receipt, advancing a
    /// checkpoint, or relaxing any owner, trust, time, or frozen-scope requirement.
    /// Supply only an owner-authenticated iteration. An external decision to keep a
    /// baseline does not establish the iteration's NoUpdate disposition.
    /// The existing owner must separately authenticate the complete receipt before
    /// calling LearningIterationCoordinatorV1::record.
    pub fn wait(self) -> Result<RetainedUseWaitV1, LearningIterationError> {
        let Self {
            iteration,
            progress,
        } = self;
        let Some(iteration) = iteration else {
            return if progress.is_none() {
                Ok(RetainedUseWaitV1::IterationCheckpoint)
            } else {
                Err(LearningIterationError::WrongStage)
            };
        };
        if iteration.disposition() != LearningIterationDispositionV1::NoUpdate {
            return Err(LearningIterationError::WrongStage);
        }
        match iteration.next_stage() {
            Some(LearningIterationStageV1::Selection) if progress.is_none() => {
                return Ok(RetainedUseWaitV1::Selection);
            }
            Some(LearningIterationStageV1::NextUse) => {}
            _ => return Err(LearningIterationError::WrongStage),
        }
        let Some(progress) = progress else {
            return Ok(RetainedUseWaitV1::NextTask);
        };
        let snapshot = iteration.snapshot();
        if progress.predecessor != snapshot.head_digest {
            return Err(LearningIterationError::StalePredecessor);
        }
        let Some(LearningIterationObservationV1::Selection {
            candidate_bundle,
            selection_digest,
        }) = snapshot.receipts.last().map(|r| &r.observation)
        else {
            return Err(LearningIterationError::WrongStage);
        };
        let request = &snapshot.request;
        let partition = &progress.state_partition;
        if progress.retained_bundle != *candidate_bundle
            || progress.retained_bundle != request.selected_bundle.digest()?
            || progress.selection_digest != *selection_digest
            || partition.principal_id != request.principal_id
            || partition.agent_id != request.agent_id
            || partition.cell_id != request.cell_id
            || partition.run_id == request.source_run_id
        {
            return Err(LearningIterationError::ContextMismatch);
        }
        for present in [
            progress.checkpoint_digest,
            progress.committed_step_receipt,
            progress.task_owner_publication,
        ]
        .into_iter()
        .flatten()
        {
            if present.is_zero() {
                return Err(LearningIterationError::EmptyEvidence);
            }
        }
        if progress.checkpoint_digest.is_none() {
            Ok(RetainedUseWaitV1::CheckpointDigest)
        } else if progress.committed_step_receipt.is_none() {
            Ok(RetainedUseWaitV1::CommittedStepReceipt)
        } else if progress.task_owner_publication.is_none() {
            Ok(RetainedUseWaitV1::TaskOwnerPublication)
        } else {
            Ok(RetainedUseWaitV1::AuthenticatedNextUseReceipt)
        }
    }
}

#[cfg(test)]
#[path = "learning_iteration_wait_tests.rs"]
mod tests;
