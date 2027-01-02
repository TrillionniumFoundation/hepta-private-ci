//! A distinct lineage-aware source fence in the original File/witness chain.
//! Complete replay is rechecked for both first append and exact retry.
//! No target, route, clock-domain or numerical adoption issuer is created.

use super::*;
use crate::CellCheckpointV1;
use crate::CellGaussianKernelV1;
use crate::CellGaussianSourceFenceBindingV1;

#[path = "cell_gaussian_lineage_fence_types.rs"]
mod types;
pub(crate) use types::GaussianLineageFenceReceiptV2;
pub(crate) use types::GaussianLineageFenceRequestV2;
#[path = "cell_journal_gaussian_lineage_fence_codec.rs"]
mod codec;
pub(super) use codec::apply_record;
pub(super) const TAG: u8 = 11;

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, CellGaussianKernelV1> {
    /// Observe through the original live owner and complete original replay.
    /// The resulting private request is still only a claim, rechecked on use.
    pub(crate) fn prepare_gaussian_lineage_fence_v2(
        &mut self,
        scope: &CellScopeV1,
        expected_checkpoint: Digest32,
        migration_operation_id: StableId,
        proposal_digest: Digest32,
    ) -> Result<GaussianLineageFenceRequestV2, CellExecutionError> {
        self.require_gaussian_current()?;
        self.owner.require_writable(scope)?;
        if migration_operation_id.as_str().len() > 1024 || proposal_digest.is_zero() {
            return Err(CellExecutionError::InvalidInput);
        }
        let view = self.observe_gaussian_origin_v2(scope, expected_checkpoint)?;
        let snapshot = &view.current_snapshot;
        let request = GaussianLineageFenceRequestV2::capture(
            scope.clone(),
            migration_operation_id,
            CellGaussianSourceFenceBindingV1 {
                journal_header_digest: view.header_digest,
                observed_anchor: view.current_head,
                definition_digest: snapshot.definition_digest,
                source_frontier: snapshot.source_frontier,
                writer_epoch: snapshot.writer_epoch,
                revision: snapshot.revision,
                checkpoint_digest: snapshot
                    .checkpoint
                    .as_ref()
                    .ok_or(CellExecutionError::JournalCorrupt)?
                    .digest(),
            },
            proposal_digest,
            view.current.lineage,
        )?;
        self.owner.check_gaussian_lineage_source(&request)?;
        self.require_gaussian_current()?;
        Ok(request)
    }

    fn check_lineage_source_replay(
        &mut self,
        request: &GaussianLineageFenceRequestV2,
    ) -> Result<(), CellExecutionError> {
        self.owner.check_gaussian_lineage_source(request)?;
        let view = self.observe_gaussian_origin_v2(
            request.scope(),
            request.expected_source().checkpoint_digest,
        )?;
        if view.header_digest != request.expected_source().journal_header_digest
            || &view.current.lineage != request.lineage()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        self.require_gaussian_current()
    }

    /// Read the same durable fence through original replay and current witness.
    /// The observed pre-fence anchor is retained, even if other scopes progress.
    pub(crate) fn gaussian_lineage_fence_receipt_v2(
        &mut self,
        scope: &CellScopeV1,
    ) -> Result<Option<GaussianLineageFenceReceiptV2>, CellExecutionError> {
        self.require_gaussian_current()?;
        let result = self.owner.retained_gaussian_lineage_fence(scope)?.cloned();
        if let Some(receipt) = &result {
            self.check_lineage_source_replay(receipt.request())?;
        }
        self.require_gaussian_current()?;
        Ok(result)
    }

    /// One source-only append, fsync and independent witness acknowledgement.
    /// No field of the source checkpoint, lineage or event revision is changed.
    /// An ambiguous append uses original recover(); this never releases a fence
    /// or treats rollback as permission to use an old source again.
    pub(crate) fn fence_gaussian_lineage_v2(
        &mut self,
        request: GaussianLineageFenceRequestV2,
    ) -> Result<GaussianLineageFenceReceiptV2, CellExecutionError> {
        self.require_gaussian_current()?;
        let scope = request.scope().clone();
        let index = self.partition_index(&scope)?;
        if let Some(retained) = self.owner.retained_gaussian_lineage_fence(&scope)? {
            if retained.request() != &request {
                return Err(CellExecutionError::OperationConflict);
            }
            self.check_lineage_source_replay(&request)?;
        } else {
            self.owner.require_writable(&scope)?;
            if request.expected_source().journal_header_digest != Digest32::of_bytes(&self.header)
                || Some(request.expected_source().observed_anchor) != self.head
                || request.expected_source().definition_digest
                    != self.specs[index].definition.semantic_digest()?
            {
                return Err(CellExecutionError::CommitConflict);
            }
            self.check_lineage_source_replay(&request)?;
            let payload = codec::encode(index, &request)?;
            let anchor = next_anchor(&self.header, self.head, &payload)?;
            self.owner.check_gaussian_lineage_fence(&request, anchor)?;
            self.check_reserved_capacity(payload.len(), self.owner.pending_record_reservations())?;
            self.persist(payload)?;
            if let Err(error) = self.owner.install_gaussian_lineage_fence(request, anchor) {
                self.healthy = false;
                return Err(error);
            }
        }
        match self.gaussian_lineage_fence_receipt_v2(&scope) {
            Ok(Some(receipt)) => Ok(receipt),
            Ok(None) => {
                self.healthy = false;
                Err(CellExecutionError::JournalCorrupt)
            }
            Err(error) => {
                self.healthy = false;
                Err(error)
            }
        }
    }
}
