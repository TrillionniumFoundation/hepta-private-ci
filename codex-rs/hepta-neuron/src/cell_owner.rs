//! Bounded in-memory state owner for qualification and embedded runs.
//! Durable hosts can use CellOwnerJournalV1 or implement the same owner contract.

use crate::CellKernelV1;
use crate::SparseConfig;
use crate::cell_binding::inference_request_id;
use crate::cell_inference::feature_request;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::cell_types::*;

#[path = "cell_owner_fence.rs"]
mod fence;
#[path = "cell_owner_gaussian.rs"]
mod gaussian;
#[path = "cell_owner_gaussian_lineage.rs"]
mod gaussian_lineage;
pub(crate) use gaussian_lineage::GaussianOriginV1;
pub(crate) use gaussian_lineage::RetainedGaussianLineageV1;
#[path = "cell_owner_gaussian_failure.rs"]
mod gaussian_failure;
#[path = "cell_owner_gaussian_fence.rs"]
mod gaussian_fence;
#[path = "cell_owner_gaussian_genesis.rs"]
mod gaussian_genesis;
#[path = "cell_owner_gaussian_lineage_fence.rs"]
mod gaussian_lineage_fence;
#[path = "cell_owner_gaussian_origin.rs"]
mod gaussian_origin;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum GaussianWritePostureV1 {
    Original,
    UnissuedGenesis,
}

struct Partition<K: CellKernelV1> {
    snapshot: CellOwnerSnapshotV1<K>,
    receipts: Vec<CellDecisionReceiptV1>,
    pending: Option<CellInferenceAdmissionV1<K>>,
    gaussian_pending: Option<crate::CellGaussianAdmissionV1<K>>,
    gaussian_receipts: Vec<crate::CellGaussianReceiptV1>,
    gaussian_failures: Vec<crate::CellGaussianFailureReceiptV1>,
    external_gaussian: bool,
    gaussian_lineage: Option<gaussian_lineage::RetainedGaussianLineageV1>,
    gaussian_write_posture: GaussianWritePostureV1,
    fence: Option<crate::cell_fence::RetainedSourceFenceV1>,
}

pub struct CellPartitionOwnerV1<K: CellKernelV1 = SparseConfig> {
    partitions: Vec<Partition<K>>,
    max_partitions: usize,
    max_receipts_per_partition: usize,
}

impl<K: CellKernelV1> CellPartitionOwnerV1<K> {
    /// Journal-only, all-or-nothing installation after validation of the exact
    /// genesis frame. This is not a public arbitrary-checkpoint setter.
    pub(crate) fn install_genesis(
        &mut self,
        checkpoints: &[K::Checkpoint],
    ) -> Result<(), CellExecutionError> {
        self.check_fresh_genesis(checkpoints.len())?;
        for (partition, checkpoint) in self.partitions.iter_mut().zip(checkpoints) {
            partition.snapshot.checkpoint = Some(checkpoint.clone());
            partition.snapshot.revision = 1;
        }
        Ok(())
    }

    fn check_fresh_genesis(&self, checkpoint_count: usize) -> Result<(), CellExecutionError> {
        if checkpoint_count != self.partitions.len() {
            return Err(CellExecutionError::ScopeMismatch);
        }
        for partition in &self.partitions {
            if partition.fence.is_some() {
                return Err(CellExecutionError::PartitionFenced);
            }
            if partition.pending.is_some() || partition.gaussian_pending.is_some() {
                return Err(CellExecutionError::InferencePending);
            }
            if partition.snapshot.revision != 0
                || partition.snapshot.checkpoint.is_some()
                || partition.gaussian_lineage.is_some()
                || partition.gaussian_write_posture != GaussianWritePostureV1::Original
                || !partition.receipts.is_empty()
                || !partition.gaussian_receipts.is_empty()
                || !partition.gaussian_failures.is_empty()
            {
                return Err(CellExecutionError::CommitConflict);
            }
        }
        Ok(())
    }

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
        definition: &CellDefinitionV1<K>,
        source_frontier: Digest32,
        writer_epoch: u64,
    ) -> Result<(), CellExecutionError> {
        let definition_digest = definition.semantic_digest()?;
        if let Some(seal) = definition.native.role_seal() {
            seal.check_scope(&scope)?;
        }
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
            gaussian_pending: None,
            gaussian_receipts: Vec::new(),
            gaussian_failures: Vec::new(),
            external_gaussian: definition.native.gaussian_worker_binding().is_some(),
            gaussian_lineage: None,
            gaussian_write_posture: GaussianWritePostureV1::Original,
            fence: None,
        });
        Ok(())
    }

    pub(crate) fn pending_record_reservations(&self) -> usize {
        self.partitions
            .iter()
            .map(|p| {
                p.pending.as_ref().map_or(0, |pending| {
                    1 + usize::from(pending.host_queue_age_micros.is_none())
                }) + usize::from(p.gaussian_pending.is_some())
            })
            .sum()
    }

    pub(crate) fn check_host_queue_age(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        request_digest: Digest32,
        host_queue_age_micros: u64,
    ) -> Result<Option<u64>, CellExecutionError> {
        self.require_writable(scope)?;
        let partition = self
            .partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if partition.gaussian_pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        if partition.external_gaussian {
            return Err(CellExecutionError::IncompatibleBundle);
        }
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
        admission: &CellInferenceAdmissionV1<K>,
    ) -> Result<(), CellExecutionError> {
        self.require_writable(&admission.snapshot.scope)?;
        let partition = self
            .partitions
            .iter()
            .find(|p| p.snapshot.scope == admission.snapshot.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if partition.external_gaussian {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        if let Some(receipt) = partition
            .receipts
            .iter()
            .find(|r| r.operation_id == admission.operation_id)
        {
            return if receipt.semantic_request_digest == admission.semantic_request_digest {
                Err(CellExecutionError::OperationAlreadyCommitted)
            } else {
                Err(CellExecutionError::OperationConflict)
            };
        }
        if partition
            .gaussian_receipts
            .iter()
            .any(|r| r.operation_id == admission.operation_id)
            || partition
                .gaussian_failures
                .iter()
                .any(|r| r.operation_id == admission.operation_id)
        {
            return Err(CellExecutionError::OperationConflict);
        }
        if partition.gaussian_pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        if let Some(pending) = &partition.pending {
            return if pending.operation_id == admission.operation_id
                && pending.semantic_request_digest != admission.semantic_request_digest
            {
                Err(CellExecutionError::OperationConflict)
            } else {
                Err(CellExecutionError::InferencePending)
            };
        }
        if partition.snapshot != admission.snapshot {
            return Err(CellExecutionError::CommitConflict);
        }
        if admission.semantic_request_digest.is_zero()
            || admission.admitted_at_micros == 0
            || admission.admitted_at_micros >= admission.deadline_micros
            || admission.model_request.request_id
                != inference_request_id(&admission.snapshot.scope, &admission.operation_id)?
        {
            return Err(CellExecutionError::InvalidInput);
        }
        if partition.receipts.len()
            + partition.gaussian_receipts.len()
            + partition.gaussian_failures.len()
            >= self.max_receipts_per_partition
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
        proposal: &CellStateProposalV1<K>,
        now_micros: u64,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.require_writable(&proposal.snapshot.scope)?;
        let partition = self
            .partitions
            .iter()
            .find(|p| p.snapshot.scope == proposal.snapshot.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if let Some(receipt) = partition
            .receipts
            .iter()
            .find(|r| r.operation_id == proposal.receipt.operation_id)
        {
            return if receipt == &proposal.receipt {
                Ok(Some(receipt.clone()))
            } else {
                Err(CellExecutionError::OperationConflict)
            };
        }
        if partition.gaussian_pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        if now_micros < proposal.tick.monotonic_micros
            || now_micros < proposal.decided_at_micros
            || now_micros < proposal.settled_at_micros
        {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        if partition.snapshot != proposal.snapshot {
            return Err(CellExecutionError::CommitConflict);
        }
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
        if partition.receipts.len()
            + partition.gaussian_receipts.len()
            + partition.gaussian_failures.len()
            >= self.max_receipts_per_partition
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
        self.require_writable(scope)?;
        let partition = self
            .partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if partition.pending.is_some() || partition.gaussian_pending.is_some() {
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
        partition.gaussian_lineage = None;
        Ok(())
    }
}

impl<K: CellKernelV1> CellStateOwnerV1<K> for CellPartitionOwnerV1<K> {
    fn require_writable(&self, scope: &CellScopeV1) -> Result<(), CellExecutionError> {
        let partition = self
            .partitions
            .iter()
            .find(|partition| &partition.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if partition.fence.is_some() {
            return Err(CellExecutionError::PartitionFenced);
        }
        if partition.gaussian_write_posture == GaussianWritePostureV1::UnissuedGenesis {
            return Err(CellExecutionError::OwnerUnavailable);
        }
        Ok(())
    }

    fn admit_inference(
        &mut self,
        admission: CellInferenceAdmissionV1<K>,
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
    ) -> Result<Option<CellInferenceAdmissionV1<K>>, CellExecutionError> {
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
        match partition
            .receipts
            .iter()
            .find(|r| &r.operation_id == operation_id)
        {
            Some(receipt) if receipt.semantic_request_digest == semantic_request_digest => {
                Ok(Some(receipt.clone()))
            }
            Some(_) => Err(CellExecutionError::OperationConflict),
            None if partition
                .gaussian_receipts
                .iter()
                .any(|r| &r.operation_id == operation_id)
                || partition
                    .gaussian_failures
                    .iter()
                    .any(|r| &r.operation_id == operation_id) =>
            {
                Err(CellExecutionError::OperationConflict)
            }
            None if partition.gaussian_pending.as_ref().is_some_and(|pending| {
                &pending.input.operation_id == operation_id
                    && pending.semantic_digest != semantic_request_digest
            }) =>
            {
                Err(CellExecutionError::OperationConflict)
            }
            None if partition.gaussian_pending.is_some() => {
                Err(CellExecutionError::InferencePending)
            }
            None => match &partition.pending {
                Some(pending)
                    if &pending.operation_id == operation_id
                        && pending.semantic_request_digest != semantic_request_digest =>
                {
                    Err(CellExecutionError::OperationConflict)
                }
                Some(_) => Err(CellExecutionError::InferencePending),
                None => Ok(None),
            },
        }
    }

    fn snapshot(&self, scope: &CellScopeV1) -> Result<CellOwnerSnapshotV1<K>, CellExecutionError> {
        self.partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .map(|p| p.snapshot.clone())
            .ok_or(CellExecutionError::ScopeMismatch)
    }

    fn commit(
        &mut self,
        proposal: CellStateProposalV1<K>,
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
        match partition
            .receipts
            .iter()
            .find(|r| &r.operation_id == operation_id)
        {
            Some(receipt) if receipt.operation_digest == operation_digest => {
                Ok(Some(receipt.clone()))
            }
            Some(_) => Err(CellExecutionError::OperationConflict),
            None if partition
                .gaussian_receipts
                .iter()
                .any(|r| &r.operation_id == operation_id)
                || partition
                    .gaussian_failures
                    .iter()
                    .any(|r| &r.operation_id == operation_id) =>
            {
                Err(CellExecutionError::OperationConflict)
            }
            None if partition.gaussian_pending.as_ref().is_some_and(|pending| {
                &pending.input.operation_id == operation_id
                    && Digest32::of_bytes(pending.request.as_bytes()) != operation_digest
            }) =>
            {
                Err(CellExecutionError::OperationConflict)
            }
            None if partition.gaussian_pending.is_some() => {
                Err(CellExecutionError::InferencePending)
            }
            None => match &partition.pending {
                Some(pending)
                    if &pending.operation_id == operation_id
                        && pending.model_request.input_digest != operation_digest =>
                {
                    Err(CellExecutionError::OperationConflict)
                }
                Some(pending) if &pending.operation_id == operation_id => {
                    Err(CellExecutionError::InferencePending)
                }
                Some(_) | None => Ok(None),
            },
        }
    }
}
