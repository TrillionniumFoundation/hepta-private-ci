//! One witnessed source fence; no target readiness or route transfer is implied.

use super::*;
use crate::CellCheckpointV1;
use crate::CellParentFenceReceiptV1;
use crate::CellTemporalSplitFenceRequestV1;
use crate::CellTemporalSplitGenesisV1;
use crate::CellTemporalSplitKernelV1;
use crate::cell_fence::ParentFenceRecordV1;

impl<W: AnchorWitnessStore, K: CellKernelV1> CellOwnerJournalV1<W, K> {
    /// Observe the original fence under the current independent witness.
    /// Its historical frame anchor is not a target-ready or routing capability.
    pub fn parent_fence_receipt(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellParentFenceReceiptV1>, CellExecutionError> {
        self.require_healthy()?;
        let receipt = self
            .owner
            .retained_parent_fence(scope)?
            .map(|fence| fence.receipt(scope));
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != self.head
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        Ok(receipt)
    }
}

impl<W: AnchorWitnessStore, K: CellTemporalSplitKernelV1> CellOwnerJournalV1<W, K> {
    /// Freeze one current source partition with one witnessed journal record.
    /// No pending admission may exist for that partition. Other partitions keep
    /// working, subject to the original shared storage/witness failure boundary.
    ///
    /// An exact cold retry reconstructs the original genesis using its retained
    /// pre-fence observation anchor and the host's original complete children.
    /// A failed unacknowledged torn append may recover as never committed; the
    /// host must inspect/retry the original source before claiming it is fenced.
    pub fn fence_split_genesis(
        &mut self,
        request: CellTemporalSplitFenceRequestV1<K>,
    ) -> Result<(CellTemporalSplitGenesisV1<K>, CellParentFenceReceiptV1), CellExecutionError> {
        self.require_healthy()?;
        if request.expected_genesis_digest.is_zero() {
            return Err(CellExecutionError::InvalidInput);
        }
        let index = self.partition_index(&request.scope)?;
        let retained = self.owner.retained_parent_fence(&request.scope)?.cloned();
        if let Some(fence) = &retained
            && (fence.record.migration_operation_id != request.migration_operation_id
                || fence.record.source_operation_id != request.source_operation_id
                || fence.record.source_request_digest != request.source_request_digest
                || fence.record.genesis_digest != request.expected_genesis_digest)
        {
            return Err(CellExecutionError::OperationConflict);
        }
        let mut observed = self.witnessed_checkpoint(
            &request.scope,
            &request.source_operation_id,
            request.source_request_digest,
        )?;
        if let Some(fence) = &retained {
            // Only authenticated replay state supplies this historical anchor;
            // a public caller-provided observation is never accepted here.
            observed.shared_frame_anchor = fence.record.source_observed_anchor;
        }
        let snapshot = observed.partition_snapshot.clone();
        let source_header_digest = observed.journal_header_digest;
        let source_observed_anchor = observed.shared_frame_anchor;
        let genesis = CellTemporalSplitGenesisV1::prepare(
            self.specs[index].clone(),
            observed,
            request.migration_operation_id.clone(),
            request.children,
        )?;
        if genesis.identity() != request.expected_genesis_digest {
            return Err(CellExecutionError::CommitConflict);
        }
        let record = ParentFenceRecordV1 {
            migration_operation_id: request.migration_operation_id,
            source_operation_id: request.source_operation_id,
            source_request_digest: request.source_request_digest,
            source_header_digest,
            source_observed_anchor,
            scope_digest: snapshot.scope.digest(),
            definition_digest: snapshot.definition_digest,
            source_frontier: snapshot.source_frontier,
            writer_epoch: snapshot.writer_epoch,
            revision: snapshot.revision,
            checkpoint_digest: snapshot
                .checkpoint
                .as_ref()
                .ok_or(CellExecutionError::CommitConflict)?
                .digest(),
            genesis_digest: genesis.identity(),
        };
        if let Some(fence) = retained {
            if fence.record != record {
                return Err(CellExecutionError::CommitConflict);
            }
        } else {
            if Some(record.source_observed_anchor) != self.head {
                return Err(CellExecutionError::CommitConflict);
            }
            let payload = super::fence_codec::encode(index, &record)?;
            let anchor = next_anchor(&self.header, self.head, &payload)?;
            self.owner
                .check_parent_fence(&request.scope, &record, anchor)?;
            self.check_reserved_capacity(payload.len(), self.owner.pending_record_reservations())?;
            self.persist(payload)?;
            if let Err(error) = self
                .owner
                .install_parent_fence(&request.scope, record, anchor)
            {
                self.healthy = false;
                return Err(error);
            }
        }
        match self.parent_fence_receipt(&request.scope) {
            Ok(Some(receipt)) => Ok((genesis, receipt)),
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
