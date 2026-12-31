//! Exact successor bootstrap through the original journal, fence and witness.

use super::*;
use crate::CellCheckpointV1;
use crate::CellHcsnReadoutFenceRequestV1;
use crate::CellHcsnReadoutGenesisV1;
use crate::CellHcsnReadoutPlanV1;
use crate::CellHcsnReadoutReceiptV1;
use crate::HcsnReadoutKernelV1;
use crate::cell_fence::ParentFenceRecordV1;

impl<W: AnchorWitnessStore, K: HcsnReadoutKernelV1> CellOwnerJournalV1<W, K> {
    /// Validate against this owner's current committed source. Preparation is
    /// read-only and grants no installation, route or publication capability.
    pub fn prepare_readout_genesis(
        &self,
        scope: &CellScopeV1,
        source_operation: &StableId,
        source_request_digest: Digest32,
        migration_operation: StableId,
        target: CellJournalPartitionV1<K>,
    ) -> Result<CellHcsnReadoutPlanV1<K>, CellExecutionError> {
        self.require_writable(scope)?;
        let observed = self.witnessed_checkpoint(scope, source_operation, source_request_digest)?;
        CellHcsnReadoutPlanV1::prepare(self.specs[self.partition_index(scope)?].clone(), observed,
            migration_operation, target)
    }

    /// Fence the exact parent through its existing durable owner. Only success
    /// constructs installable genesis. Exact cold retries read the original
    /// fence, while a changed target/source/operation cannot mint another one.
    pub fn fence_readout_genesis(
        &mut self,
        request: CellHcsnReadoutFenceRequestV1<K>,
    ) -> Result<CellHcsnReadoutGenesisV1<K>, CellExecutionError> {
        self.require_healthy()?;
        if request.expected_genesis_digest.is_zero() { return Err(CellExecutionError::InvalidInput); }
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
        let mut observed = self.witnessed_checkpoint(&request.scope, &request.source_operation_id,
            request.source_request_digest)?;
        if let Some(fence) = &retained {
            // Historical anchor comes only from authenticated source replay.
            observed.shared_frame_anchor = fence.record.source_observed_anchor;
        }
        let plan = CellHcsnReadoutPlanV1::prepare(self.specs[index].clone(), observed,
            request.migration_operation_id.clone(), request.target)?;
        if plan.identity() != request.expected_genesis_digest { return Err(CellExecutionError::CommitConflict); }
        let decoded = plan.validate()?;
        let record = ParentFenceRecordV1 {
            migration_operation_id: request.migration_operation_id,
            source_operation_id: request.source_operation_id,
            source_request_digest: request.source_request_digest,
            source_header_digest: decoded.source_header_digest,
            source_observed_anchor: decoded.source_anchor,
            scope_digest: request.scope.digest(),
            definition_digest: self.specs[index].definition.semantic_digest()?,
            source_frontier: decoded.frontier,
            writer_epoch: decoded.epoch,
            revision: decoded.revision,
            checkpoint_digest: decoded.parent.digest(),
            genesis_digest: plan.identity(),
        };
        if let Some(fence) = retained {
            if fence.record != record { return Err(CellExecutionError::CommitConflict); }
        } else {
            if Some(record.source_observed_anchor) != self.head { return Err(CellExecutionError::CommitConflict); }
            let payload = super::fence_codec::encode(index, &record)?;
            let anchor = next_anchor(&self.header, self.head, &payload)?;
            self.owner.check_parent_fence(&request.scope, &record, anchor)?;
            self.check_reserved_capacity(payload.len(), self.owner.pending_record_reservations())?;
            self.persist(payload)?;
            if let Err(error) = self.owner.install_parent_fence(&request.scope, record, anchor) {
                self.healthy = false;
                return Err(error);
            }
        }
        let result = (|| {
            let fence = self.parent_fence_receipt(&request.scope)?.ok_or(CellExecutionError::JournalCorrupt)?;
            let genesis = CellHcsnReadoutGenesisV1 { plan, fence };
            genesis.validate()?;
            Ok(genesis)
        })();
        if result.is_err() { self.healthy = false; }
        result
    }

    /// Install one complete successor state only from an actual fenced parent.
    /// Opening the same retained files/witness/material also performs cold
    /// recovery. No target inference or external model invocation occurs here.
    pub fn open_with_readout_genesis(
        file: File,
        witness: W,
        genesis: CellHcsnReadoutGenesisV1<K>,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        let decoded = genesis.validate()?;
        let identity = genesis.identity();
        let targets = vec![genesis.plan.target.clone()];
        check_journal_limits(&targets, max_records)?;
        let header = super::genesis::header(&targets, identity)?;
        let anchor = next_anchor(&header, None, &genesis.plan.payload)?;
        let receipt = CellHcsnReadoutReceiptV1 {
            genesis_digest: identity,
            operation_id: decoded.operation_id,
            source_checkpoint_digest: decoded.parent.digest(),
            source_definition_digest: genesis.plan.source.definition.semantic_digest()?,
            target_definition_digest: genesis.plan.target.definition.semantic_digest()?,
            parent_fence: genesis.fence,
            genesis_frame_anchor: anchor,
            target_checkpoint_digest: decoded.carried.digest(),
            numeric_sequence: decoded.carried.sequence(),
            monotonic_micros: decoded.carried.monotonic_micros(),
            origin_micros: decoded.carried.origin_micros(),
        };
        let bootstrap = super::genesis::JournalGenesis {
            payload: genesis.plan.payload,
            checkpoints: vec![decoded.carried],
            receipt: super::genesis::GenesisReceiptV1::HcsnReadout(receipt),
        };
        Self::open_with_bootstrap(JournalFile::Unlocked(file), witness, targets, max_records, Some(bootstrap))
    }

    /// Observe the original genesis after checking the current independent
    /// witness. This is not a decision receipt or a route/effect authority.
    pub fn readout_genesis_receipt(&self) -> Result<CellHcsnReadoutReceiptV1, CellExecutionError> {
        self.require_healthy()?;
        if self.witness.current().map_err(|_| CellExecutionError::OwnerUnavailable)? != self.head {
            return Err(CellExecutionError::CommitUncertain);
        }
        match self.genesis.as_ref().map(|g| &g.receipt) {
            Some(super::genesis::GenesisReceiptV1::HcsnReadout(receipt)) => Ok(receipt.clone()),
            Some(super::genesis::GenesisReceiptV1::TemporalSplit(_)) | None => Err(CellExecutionError::OperationConflict),
        }
    }
}
