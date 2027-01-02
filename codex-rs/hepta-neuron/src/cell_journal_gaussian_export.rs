//! Read the original committed Gaussian domain without fabricating a decision.

use super::*;
use crate::CellCheckpointV1;
use crate::CellGaussianDispositionV1;
use crate::CellGaussianKernelV1;
use crate::CellGaussianReceiptV1;

/// Current witnessed full Gaussian checkpoint and its original typed receipt.
/// Public fields are observations, not target-state or continuing-use authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellWitnessedGaussianCheckpointV1 {
    pub journal_header_digest: Digest32,
    pub shared_frame_anchor: JournalAnchor,
    pub partition_snapshot: CellOwnerSnapshotV1<CellGaussianKernelV1>,
    pub receipt: CellGaussianReceiptV1,
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, CellGaussianKernelV1> {
    /// Export only the current committed Gaussian numerical state. Expired,
    /// cancelled, failed, superseded and reset operations are not source state.
    /// The final independent witness read is the observation point, not a lease.
    pub fn witnessed_gaussian_checkpoint(
        &self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic: Digest32,
    ) -> Result<CellWitnessedGaussianCheckpointV1, CellExecutionError> {
        self.require_healthy()?;
        if self.owner.pending_inference(scope)?.is_some()
            || self.owner.pending_gaussian(scope)?.is_some()
        {
            return Err(CellExecutionError::InferencePending);
        }
        let definition = &self.specs[self.partition_index(scope)?].definition;
        let snapshot = self.owner.snapshot(scope)?;
        let checkpoint = snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        let receipt = self
            .owner
            .gaussian_receipt(scope, operation, semantic)?
            .ok_or(CellExecutionError::OperationConflict)?;
        if receipt.disposition() != CellGaussianDispositionV1::Committed
            || &receipt.scope != scope
            || receipt.checkpoint_after() != checkpoint.digest()
            || snapshot.definition_digest != definition.semantic_digest()?
            || checkpoint.complete_model_digest() != definition.native.complete_model_digest()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        let anchor = self.head.ok_or(CellExecutionError::JournalCorrupt)?;
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != Some(anchor)
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        Ok(CellWitnessedGaussianCheckpointV1 {
            journal_header_digest: Digest32::of_bytes(&self.header),
            shared_frame_anchor: anchor,
            partition_snapshot: snapshot,
            receipt,
        })
    }
}
