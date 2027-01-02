//! The same bounded fence transition is checked before append and during replay.

use super::CellPartitionOwnerV1;
use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellKernelV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::JournalAnchor;
use crate::cell_fence::ParentFenceRecordV1;
use crate::cell_fence::RetainedParentFenceV1;
use crate::cell_fence::RetainedSourceFenceV1;

impl<K: CellKernelV1> CellPartitionOwnerV1<K> {
    pub(crate) fn retained_parent_fence(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<&RetainedParentFenceV1>, CellExecutionError> {
        self.partitions
            .iter()
            .find(|partition| &partition.snapshot.scope == scope)
            .map(|partition| match &partition.fence {
                Some(RetainedSourceFenceV1::Parent(fence)) => Some(fence),
                Some(
                    RetainedSourceFenceV1::Gaussian(_) | RetainedSourceFenceV1::GaussianLineage(_),
                )
                | None => None,
            })
            .ok_or(CellExecutionError::ScopeMismatch)
    }

    pub(crate) fn check_parent_fence(
        &self,
        scope: &CellScopeV1,
        record: &ParentFenceRecordV1,
        frame_anchor: JournalAnchor,
    ) -> Result<(), CellExecutionError> {
        self.require_writable(scope)?;
        if self.pending_inference(scope)?.is_some() || self.pending_gaussian(scope)?.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        let snapshot = self.snapshot(scope)?;
        let checkpoint = snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        if record.migration_operation_id.as_str().len() > 1024
            || record.source_operation_id.as_str().len() > 1024
            || record.source_request_digest.is_zero()
            || record.source_header_digest.is_zero()
            || record.source_observed_anchor.sequence == 0
            || record.source_observed_anchor.checkpoint_digest.is_zero()
            || record.source_observed_anchor.sequence.checked_add(1) != Some(frame_anchor.sequence)
            || frame_anchor.checkpoint_digest.is_zero()
            || record.genesis_digest.is_zero()
            || record.scope_digest != scope.digest()
            || record.definition_digest != snapshot.definition_digest
            || record.source_frontier != snapshot.source_frontier
            || record.writer_epoch != snapshot.writer_epoch
            || record.revision != snapshot.revision
            || record.revision == 0
            || record.checkpoint_digest != checkpoint.digest()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        let receipt = self
            .lookup(
                scope,
                &record.source_operation_id,
                record.source_request_digest,
            )?
            .ok_or(CellExecutionError::OperationConflict)?;
        if receipt.scope != snapshot.scope
            || receipt.source_frontier != snapshot.source_frontier
            || receipt.checkpoint_after != checkpoint.digest()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(())
    }

    pub(crate) fn install_parent_fence(
        &mut self,
        scope: &CellScopeV1,
        record: ParentFenceRecordV1,
        frame_anchor: JournalAnchor,
    ) -> Result<(), CellExecutionError> {
        self.check_parent_fence(scope, &record, frame_anchor)?;
        let partition = self
            .partitions
            .iter_mut()
            .find(|partition| &partition.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        partition.fence = Some(RetainedSourceFenceV1::Parent(RetainedParentFenceV1 {
            record,
            frame_anchor,
        }));
        Ok(())
    }
}
