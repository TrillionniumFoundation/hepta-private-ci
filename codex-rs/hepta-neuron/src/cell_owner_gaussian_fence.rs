//! Gaussian fence validation is shared by pre-append and durable replay.

use super::CellPartitionOwnerV1;
use crate::CellCheckpointV1;
use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellGaussianDispositionV1;
use crate::CellKernelV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::JournalAnchor;
use crate::cell_fence::RetainedCellFenceV1;
use crate::cell_gaussian_fence::GaussianSourceFenceRecordV1;
use crate::cell_gaussian_fence::RetainedGaussianSourceFenceV1;

impl<K: CellKernelV1> CellPartitionOwnerV1<K> {
    pub(crate) fn retained_gaussian_source_fence(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<&RetainedGaussianSourceFenceV1>, CellExecutionError> {
        let partition = self
            .partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        match &partition.fence {
            Some(RetainedCellFenceV1::Gaussian(fence)) => Ok(Some(fence)),
            Some(RetainedCellFenceV1::Ordinary(_)) => Err(CellExecutionError::OperationConflict),
            None => Ok(None),
        }
    }

    pub(crate) fn check_gaussian_source_fence(
        &self,
        scope: &CellScopeV1,
        definition: &CellDefinitionV1<K>,
        record: &GaussianSourceFenceRecordV1,
        anchor: JournalAnchor,
    ) -> Result<(), CellExecutionError> {
        self.require_writable(scope)?;
        if self.pending_inference(scope)?.is_some() || self.pending_gaussian(scope)?.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        if definition.native.gaussian_worker_binding().is_none() {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        record.bounded_fields()?;
        let snapshot = self.snapshot(scope)?;
        let checkpoint = snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        let source = &record.source;
        let target = &record.target;
        if source.request_digest.is_zero()
            || source.journal_header_digest.is_zero()
            || source.observed_anchor.sequence == 0
            || source.observed_anchor.checkpoint_digest.is_zero()
            || source.observed_anchor.sequence.checked_add(1) != Some(anchor.sequence)
            || anchor.checkpoint_digest.is_zero()
            || source.scope_digest != scope.digest()
            || source.definition_digest != snapshot.definition_digest
            || source.definition_digest != definition.semantic_digest()?
            || source.source_frontier != snapshot.source_frontier
            || source.writer_epoch != snapshot.writer_epoch
            || source.revision != snapshot.revision
            || source.revision == 0
            || source.checkpoint_digest != checkpoint.digest()
            || source.complete_model_digest != definition.runtime.weights_digest
            || target.scope_digest.is_zero()
            || target.scope_digest == source.scope_digest
            || target.definition_digest.is_zero()
            || target.complete_model_digest.is_zero()
            || target.source_frontier.is_zero()
            || target.writer_epoch == 0
            || target.objective_digest.is_zero()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        let receipt = self
            .gaussian_receipt(scope, &source.operation_id, source.request_digest)?
            .ok_or(CellExecutionError::OperationConflict)?;
        if receipt.disposition() != CellGaussianDispositionV1::Committed
            || receipt.scope != snapshot.scope
            || receipt.checkpoint_after() != checkpoint.digest()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(())
    }

    pub(crate) fn install_gaussian_source_fence(
        &mut self,
        scope: &CellScopeV1,
        definition: &CellDefinitionV1<K>,
        record: GaussianSourceFenceRecordV1,
        anchor: JournalAnchor,
    ) -> Result<(), CellExecutionError> {
        self.check_gaussian_source_fence(scope, definition, &record, anchor)?;
        let partition = self
            .partitions
            .iter_mut()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        partition.fence = Some(RetainedCellFenceV1::Gaussian(
            RetainedGaussianSourceFenceV1 {
                record,
                frame_anchor: anchor,
            },
        ));
        Ok(())
    }
}
