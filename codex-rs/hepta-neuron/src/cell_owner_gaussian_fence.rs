//! The same current-source check runs before append and on original replay.

use super::CellPartitionOwnerV1;
use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellGaussianDispositionV1;
use crate::CellGaussianSourceFenceReceiptV1;
use crate::CellGaussianSourceFenceRequestV1;
use crate::CellKernelV1;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::JournalAnchor;
use crate::cell_fence::RetainedSourceFenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

impl<K: CellKernelV1> CellPartitionOwnerV1<K> {
    pub(crate) fn retained_gaussian_source_fence(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<&CellGaussianSourceFenceReceiptV1>, CellExecutionError> {
        self.partitions
            .iter()
            .find(|partition| &partition.snapshot.scope == scope)
            .map(|partition| match &partition.fence {
                Some(RetainedSourceFenceV1::Gaussian(receipt)) => Some(receipt),
                Some(
                    RetainedSourceFenceV1::Parent(_) | RetainedSourceFenceV1::GaussianLineage(_),
                )
                | None => None,
            })
            .ok_or(CellExecutionError::ScopeMismatch)
    }

    pub(crate) fn gaussian_fence_snapshot(
        &self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic: Digest32,
    ) -> Result<CellOwnerSnapshotV1<K>, CellExecutionError> {
        let partition = self
            .partitions
            .iter()
            .find(|partition| &partition.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if !partition.external_gaussian {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        if partition.pending.is_some() || partition.gaussian_pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        let receipt = self
            .gaussian_receipt(scope, operation, semantic)?
            .ok_or(CellExecutionError::OperationConflict)?;
        let checkpoint = partition
            .snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        if receipt.disposition != CellGaussianDispositionV1::Committed
            || receipt.scope != *scope
            || receipt.checkpoint_after != checkpoint.digest()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(partition.snapshot.clone())
    }

    pub(crate) fn check_gaussian_fence_source(
        &self,
        request: &CellGaussianSourceFenceRequestV1,
    ) -> Result<(), CellExecutionError> {
        request.validate()?;
        let snapshot = self.gaussian_fence_snapshot(
            &request.scope,
            &request.source_operation_id,
            request.source_semantic_digest,
        )?;
        let expected = &request.expected_source;
        if expected.definition_digest != snapshot.definition_digest
            || expected.source_frontier != snapshot.source_frontier
            || expected.writer_epoch != snapshot.writer_epoch
            || expected.revision != snapshot.revision
            || Some(expected.checkpoint_digest)
                != snapshot.checkpoint.as_ref().map(CellCheckpointV1::digest)
        {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(())
    }

    pub(crate) fn check_gaussian_source_fence(
        &self,
        request: &CellGaussianSourceFenceRequestV1,
        frame_anchor: JournalAnchor,
    ) -> Result<(), CellExecutionError> {
        self.require_writable(&request.scope)?;
        self.check_gaussian_fence_source(request)?;
        if request
            .expected_source
            .observed_anchor
            .sequence
            .checked_add(1)
            != Some(frame_anchor.sequence)
            || frame_anchor.checkpoint_digest.is_zero()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(())
    }

    pub(crate) fn install_gaussian_source_fence(
        &mut self,
        request: CellGaussianSourceFenceRequestV1,
        frame_anchor: JournalAnchor,
    ) -> Result<(), CellExecutionError> {
        self.check_gaussian_source_fence(&request, frame_anchor)?;
        let partition = self
            .partitions
            .iter_mut()
            .find(|partition| partition.snapshot.scope == request.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        // No checkpoint, revision, clock, receipt or reservation is replaced.
        partition.fence = Some(RetainedSourceFenceV1::Gaussian(
            CellGaussianSourceFenceReceiptV1 {
                request,
                fence_frame_anchor: frame_anchor,
            },
        ));
        Ok(())
    }
}
