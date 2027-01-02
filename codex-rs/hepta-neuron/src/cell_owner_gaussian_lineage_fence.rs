//! Complete original private lineage is checked before append and on replay.
//! Freezing a source does not issue a clock, selection or target write permit.

use super::CellPartitionOwnerV1;
use super::GaussianWritePostureV1;
use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellKernelV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::JournalAnchor;
use crate::cell_fence::RetainedSourceFenceV1;
use crate::cell_journal::GaussianLineageFenceReceiptV2;
use crate::cell_journal::GaussianLineageFenceRequestV2;

impl<K: CellKernelV1> CellPartitionOwnerV1<K> {
    pub(crate) fn retained_gaussian_lineage_fence(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<&GaussianLineageFenceReceiptV2>, CellExecutionError> {
        self.partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .map(|partition| match &partition.fence {
                Some(RetainedSourceFenceV1::GaussianLineage(receipt)) => Some(receipt.as_ref()),
                Some(RetainedSourceFenceV1::Parent(_) | RetainedSourceFenceV1::Gaussian(_))
                | None => None,
            })
            .ok_or(CellExecutionError::ScopeMismatch)
    }

    pub(crate) fn check_gaussian_lineage_source(
        &self,
        request: &GaussianLineageFenceRequestV2,
    ) -> Result<(), CellExecutionError> {
        request.validate()?;
        let partition = self
            .partitions
            .iter()
            .find(|p| &p.snapshot.scope == request.scope())
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if !partition.external_gaussian {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        if partition.gaussian_write_posture != GaussianWritePostureV1::Original {
            return Err(CellExecutionError::OwnerUnavailable);
        }
        if partition.pending.is_some() || partition.gaussian_pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        let snapshot = &partition.snapshot;
        let checkpoint = snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        let actual = self
            .gaussian_lineage(request.scope())?
            .ok_or(CellExecutionError::JournalCorrupt)?;
        let expected = request.expected_source();
        if actual != request.lineage()
            || expected.definition_digest != snapshot.definition_digest
            || expected.source_frontier != snapshot.source_frontier
            || expected.writer_epoch != snapshot.writer_epoch
            || expected.revision != snapshot.revision
            || expected.checkpoint_digest != checkpoint.digest()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        actual.checked_next_edits()?;
        Ok(())
    }

    pub(crate) fn check_gaussian_lineage_fence(
        &self,
        request: &GaussianLineageFenceRequestV2,
        frame_anchor: JournalAnchor,
    ) -> Result<(), CellExecutionError> {
        self.require_writable(request.scope())?;
        self.check_gaussian_lineage_source(request)?;
        if request
            .expected_source()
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

    pub(crate) fn install_gaussian_lineage_fence(
        &mut self,
        request: GaussianLineageFenceRequestV2,
        frame_anchor: JournalAnchor,
    ) -> Result<(), CellExecutionError> {
        self.check_gaussian_lineage_fence(&request, frame_anchor)?;
        let receipt = Box::new(GaussianLineageFenceReceiptV2::from_original_install(
            request,
            frame_anchor,
        ));
        let partition = self
            .partitions
            .iter_mut()
            .find(|p| &p.snapshot.scope == receipt.request().scope())
            .ok_or(CellExecutionError::ScopeMismatch)?;
        // Every fallible identity/prefix check precedes this sole mutation.
        // Checkpoint, E, revision, clock, receipts and reservations stay exact.
        partition.fence = Some(RetainedSourceFenceV1::GaussianLineage(receipt));
        Ok(())
    }
}
