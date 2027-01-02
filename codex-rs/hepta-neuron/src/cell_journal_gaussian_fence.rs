//! Source-only fencing under the original exclusive File and independent witness.
//! The host already owns this journal; none of these DTOs grants lasting rights.

use super::*;
use crate::CellCheckpointV1;
use crate::CellGaussianSourceFenceBindingV1;
use crate::CellGaussianSourceFenceReceiptV1;
use crate::CellGaussianSourceFenceRequestV1;

impl<W: AnchorWitnessStore, K: CellKernelV1> CellOwnerJournalV1<W, K> {
    /// Observe an unfenced current Gaussian source. Pending work, noncommitted
    /// receipts and historical checkpoints are refused. No write or dispatch.
    pub fn gaussian_source_fence_binding(
        &self,
        scope: &CellScopeV1,
        source_operation: &StableId,
        source_semantic_digest: Digest32,
    ) -> Result<CellGaussianSourceFenceBindingV1, CellExecutionError> {
        self.require_gaussian_current()?;
        self.owner.require_writable(scope)?;
        let snapshot =
            self.owner
                .gaussian_fence_snapshot(scope, source_operation, source_semantic_digest)?;
        let definition = &self.specs[self.partition_index(scope)?].definition;
        if snapshot.definition_digest != definition.semantic_digest()? {
            return Err(CellExecutionError::CommitConflict);
        }
        let binding = CellGaussianSourceFenceBindingV1 {
            journal_header_digest: Digest32::of_bytes(&self.header),
            observed_anchor: self.head.ok_or(CellExecutionError::JournalCorrupt)?,
            definition_digest: snapshot.definition_digest,
            source_frontier: snapshot.source_frontier,
            writer_epoch: snapshot.writer_epoch,
            revision: snapshot.revision,
            checkpoint_digest: snapshot
                .checkpoint
                .as_ref()
                .ok_or(CellExecutionError::CommitConflict)?
                .digest(),
        };
        self.require_gaussian_current()?;
        Ok(binding)
    }

    /// Recheck the original fenced source and current shared witness. Returned
    /// historical bytes are not a capability for target admission or routing.
    pub fn gaussian_source_fence_receipt(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellGaussianSourceFenceReceiptV1>, CellExecutionError> {
        self.require_gaussian_current()?;
        let retained = self.owner.retained_gaussian_source_fence(scope)?;
        if let Some(receipt) = retained {
            self.owner.check_gaussian_fence_source(&receipt.request)?;
            if receipt.request.expected_source.journal_header_digest
                != Digest32::of_bytes(&self.header)
            {
                return Err(CellExecutionError::CommitConflict);
            }
        }
        let result = retained.cloned();
        self.require_gaussian_current()?;
        Ok(result)
    }

    /// Persist one exact source fence, then return only after file fsync and
    /// independent witness acknowledgement. All current source fields are
    /// rechecked; a copied observation is never accepted as ongoing authority.
    ///
    /// Exact retries use the original retained pre-fence anchor, even after
    /// other partitions append. Uncertain writes require original recover()
    /// before retry. A torn unwitnessed tail may recover as never committed.
    /// This performs no migration calculation, target genesis or worker call.
    pub fn fence_gaussian_source(
        &mut self,
        request: CellGaussianSourceFenceRequestV1,
    ) -> Result<CellGaussianSourceFenceReceiptV1, CellExecutionError> {
        self.require_gaussian_current()?;
        let scope = request.scope.clone();
        let index = self.partition_index(&scope)?;
        if let Some(retained) = self.owner.retained_gaussian_source_fence(&scope)? {
            if retained.request != request {
                return Err(CellExecutionError::OperationConflict);
            }
            self.owner.check_gaussian_fence_source(&request)?;
        } else {
            self.owner.require_writable(&scope)?;
            if request.expected_source.journal_header_digest != Digest32::of_bytes(&self.header)
                || Some(request.expected_source.observed_anchor) != self.head
                || request.expected_source.definition_digest
                    != self.specs[index].definition.semantic_digest()?
            {
                return Err(CellExecutionError::CommitConflict);
            }
            let payload = super::gaussian_fence_codec::encode(index, &request)?;
            let anchor = next_anchor(&self.header, self.head, &payload)?;
            self.owner.check_gaussian_source_fence(&request, anchor)?;
            self.check_reserved_capacity(payload.len(), self.owner.pending_record_reservations())?;
            self.persist(payload)?;
            if let Err(error) = self.owner.install_gaussian_source_fence(request, anchor) {
                self.healthy = false;
                return Err(error);
            }
        }
        match self.gaussian_source_fence_receipt(&scope) {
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
