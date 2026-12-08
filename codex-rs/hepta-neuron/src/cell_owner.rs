//! Bounded in-memory state owner for qualification and embedded runs.
//! Durable hosts can use CellOwnerJournalV1 or implement the same owner contract.

use crate::cell_binding::inference_request_id;
use crate::cell_inference::feature_request;
use crate::cell_operation_fence::CellPendingOperationV1;
use crate::cell_operation_fence::CellReadbackBindingV1;
use crate::cell_operation_fence::check_cell_snapshot_v1;
use crate::cell_operation_fence::read_cell_operation_v1;
use crate::cell_operation_fence::replay_exact_cell_receipt_v1;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::cell_types::*;

struct Partition {
    snapshot: CellOwnerSnapshotV1,
    receipts: Vec<CellDecisionReceiptV1>,
    pending: Option<CellInferenceAdmissionV1>,
}

pub struct CellPartitionOwnerV1 {
    partitions: Vec<Partition>,
    max_partitions: usize,
    max_receipts_per_partition: usize,
}

impl CellPartitionOwnerV1 {
    pub fn new(
        max_partitions: usize,
        max_receipts_per_partition: usize,
    ) -> Result<Self, CellExecutionError> {
        if !(1..=1024).contains(&max_partitions)
            || !(1..=4096).contains(&max_receipts_per_partition)
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok(Self {
            partitions: Vec::new(),
            max_partitions,
            max_receipts_per_partition,
        })
    }

    pub fn admit(
        &mut self,
        scope: CellScopeV1,
        definition: &CellDefinitionV1,
        source_frontier: Digest32,
        writer_epoch: u64,
    ) -> Result<(), CellExecutionError> {
        let definition_digest = definition.semantic_digest()?;
        if scope.cell_id != definition.cell_id
            || scope.principal_digest.is_zero()
            || source_frontier.is_zero()
            || writer_epoch == 0
        {
            return Err(CellExecutionError::ScopeMismatch);
        }
        if self.partitions.iter().any(|p| p.snapshot.scope == scope) {
            return Err(CellExecutionError::CommitConflict);
        }
        if self.partitions.len() == self.max_partitions {
            return Err(CellExecutionError::CapacityExceeded);
        }
        self.partitions.push(Partition {
            snapshot: CellOwnerSnapshotV1 {
                scope,
                definition_digest,
                source_frontier,
                writer_epoch,
                revision: 0,
                checkpoint: None,
            },
            receipts: Vec::new(),
            pending: None,
        });
        Ok(())
    }

    pub(crate) fn pending_record_reservations(&self) -> usize {
        self.partitions
            .iter()
            .filter_map(|p| p.pending.as_ref())
            .map(|pending| 1 + usize::from(pending.host_queue_age_micros.is_none()))
            .sum()
    }

    pub(crate) fn check_host_queue_age(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        request_digest: Digest32,
        host_queue_age_micros: u64,
    ) -> Result<Option<u64>, CellExecutionError> {
        let partition = self
            .partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        let pending = partition
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        let expected = neuron_feature_request_digest_v1(&feature_request(&pending.model_request))
            .map_err(|_| CellExecutionError::InvalidInput)?;
        if &pending.operation_id != operation_id
            || expected != request_digest
            || pending
                .host_queue_age_micros
                .is_some_and(|age| age != host_queue_age_micros)
        {
            return Err(CellExecutionError::OperationConflict);
        }
        Ok(pending.host_queue_age_micros)
    }

    pub(crate) fn check_admission(
        &self,
        admission: &CellInferenceAdmissionV1,
    ) -> Result<(), CellExecutionError> {
        let partition = self
            .partitions
            .iter()
            .find(|p| p.snapshot.scope == admission.snapshot.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if read_cell_operation_v1(
            &partition.receipts,
            partition.pending.as_ref().map(CellPendingOperationV1::from),
            &admission.operation_id,
            CellReadbackBindingV1::Semantic(admission.semantic_request_digest),
        )?
        .is_some()
        {
            return Err(CellExecutionError::OperationAlreadyCommitted);
        }
        check_cell_snapshot_v1(&partition.snapshot, &admission.snapshot)?;
        if admission.semantic_request_digest.is_zero()
            || admission.admitted_at_micros == 0
            || admission.admitted_at_micros >= admission.deadline_micros
            || admission.model_request.request_id
                != inference_request_id(&admission.snapshot.scope, &admission.operation_id)?
        {
            return Err(CellExecutionError::InvalidInput);
        }
        if partition.receipts.len() == self.max_receipts_per_partition
            || partition.snapshot.revision == u64::MAX
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        neuron_feature_request_digest_v1(&feature_request(&admission.model_request))
            .map_err(|_| CellExecutionError::InvalidInput)?;
        Ok(())
    }

    pub(crate) fn check_commit(
        &self,
        proposal: &CellStateProposalV1,
        now_micros: u64,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        let partition = self
            .partitions
            .iter()
            .find(|p| p.snapshot.scope == proposal.snapshot.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if let Some(receipt) = replay_exact_cell_receipt_v1(&partition.receipts, &proposal.receipt)?
        {
            return Ok(Some(receipt.clone()));
        }
        if now_micros < proposal.tick.monotonic_micros
            || now_micros < proposal.decided_at_micros
            || now_micros < proposal.settled_at_micros
        {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        check_cell_snapshot_v1(&partition.snapshot, &proposal.snapshot)?;
        let pending = partition
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        if now_micros < pending.admitted_at_micros
            || proposal.decided_at_micros < pending.admitted_at_micros
        {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        if pending.operation_id != proposal.receipt.operation_id
            || pending.semantic_request_digest != proposal.receipt.semantic_request_digest
            || pending.snapshot != proposal.snapshot
            || pending.model_request.input_digest != proposal.receipt.operation_digest
            || pending.model_request.input_digest != proposal.tick.input_digest
            || pending.deadline_micros != proposal.deadline_micros
            || proposal.receipt.representation.drive_q24 != proposal.tick.drive_q24
            || proposal.receipt.representation.prediction_q24 != proposal.tick.prediction_q24
        {
            return Err(CellExecutionError::OperationConflict);
        }
        if partition.receipts.len() == self.max_receipts_per_partition
            || partition.snapshot.revision == u64::MAX
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok(None)
    }

    pub(crate) fn check_reset(
        &self,
        scope: &CellScopeV1,
        source_frontier: Digest32,
        writer_epoch: u64,
    ) -> Result<(), CellExecutionError> {
        let partition = self
            .partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if partition.pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        if source_frontier.is_zero() || writer_epoch <= partition.snapshot.writer_epoch {
            return Err(CellExecutionError::CommitConflict);
        }
        if partition.snapshot.revision == u64::MAX {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok(())
    }

    /// Fence all prepared work. Source invalidation resets temporal state
    /// explicitly; it never reuses a checkpoint containing deleted input.
    pub fn reset_at_frontier(
        &mut self,
        scope: &CellScopeV1,
        source_frontier: Digest32,
        writer_epoch: u64,
    ) -> Result<(), CellExecutionError> {
        self.check_reset(scope, source_frontier, writer_epoch)?;
        let partition = self
            .partitions
            .iter_mut()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        let revision = partition.snapshot.revision + 1;
        partition.snapshot.source_frontier = source_frontier;
        partition.snapshot.writer_epoch = writer_epoch;
        partition.snapshot.revision = revision;
        partition.snapshot.checkpoint = None;
        Ok(())
    }
}

impl CellStateOwnerV1 for CellPartitionOwnerV1 {
    fn admit_inference(
        &mut self,
        admission: CellInferenceAdmissionV1,
    ) -> Result<(), CellExecutionError> {
        self.check_admission(&admission)?;
        let partition = self
            .partitions
            .iter_mut()
            .find(|p| p.snapshot.scope == admission.snapshot.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        partition.pending = Some(admission);
        Ok(())
    }

    fn pending_inference(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellInferenceAdmissionV1>, CellExecutionError> {
        self.partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .map(|p| p.pending.clone())
            .ok_or(CellExecutionError::ScopeMismatch)
    }

    fn record_host_queue_age(
        &mut self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        request_digest: Digest32,
        host_queue_age_micros: u64,
    ) -> Result<(), CellExecutionError> {
        self.check_host_queue_age(scope, operation_id, request_digest, host_queue_age_micros)?;
        let pending = self
            .partitions
            .iter_mut()
            .find(|p| &p.snapshot.scope == scope)
            .and_then(|p| p.pending.as_mut())
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        pending.host_queue_age_micros = Some(host_queue_age_micros);
        Ok(())
    }

    fn lookup(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        semantic_request_digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        let partition = self
            .partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        read_cell_operation_v1(
            &partition.receipts,
            partition.pending.as_ref().map(CellPendingOperationV1::from),
            operation_id,
            CellReadbackBindingV1::Semantic(semantic_request_digest),
        )
        .map(Option::<&CellDecisionReceiptV1>::cloned)
    }

    fn snapshot(&self, scope: &CellScopeV1) -> Result<CellOwnerSnapshotV1, CellExecutionError> {
        self.partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .map(|p| p.snapshot.clone())
            .ok_or(CellExecutionError::ScopeMismatch)
    }

    fn commit(
        &mut self,
        proposal: CellStateProposalV1,
        now_micros: u64,
    ) -> Result<CellDecisionReceiptV1, CellExecutionError> {
        if let Some(receipt) = self.check_commit(&proposal, now_micros)? {
            return Ok(receipt);
        }
        let proposal = proposal.settle_at(now_micros)?;
        let partition = self
            .partitions
            .iter_mut()
            .find(|p| p.snapshot.scope == proposal.snapshot.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        let revision = partition.snapshot.revision + 1;
        // No fallible operation follows publication. Exclusive mutable ownership
        // serializes writers; every scope keeps its own checkpoint and receipts.
        partition.snapshot.checkpoint = Some(proposal.checkpoint);
        partition.snapshot.revision = revision;
        partition.receipts.push(proposal.receipt.clone());
        partition.pending = None;
        Ok(proposal.receipt)
    }

    fn reconcile(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        operation_digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        let partition = self
            .partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        read_cell_operation_v1(
            &partition.receipts,
            partition.pending.as_ref().map(CellPendingOperationV1::from),
            operation_id,
            CellReadbackBindingV1::Request(operation_digest),
        )
        .map(Option::<&CellDecisionReceiptV1>::cloned)
    }
}
