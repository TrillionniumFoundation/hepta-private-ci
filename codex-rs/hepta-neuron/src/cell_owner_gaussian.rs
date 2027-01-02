//! Gaussian lifecycle in the original bounded Partition, not a second owner.
//! A retained intent never mints a recovery dispatch handle.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellPartitionOwnerV1;
use crate::CellCheckpointV1;
use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellKernelV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::cell_gaussian_checkpoint::CellGaussianTransitionV1;
use crate::cell_gaussian_journal_types::*;

impl<K: CellKernelV1> CellPartitionOwnerV1<K> {
    pub(crate) fn pending_gaussian(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellGaussianAdmissionV1<K>>, CellExecutionError> {
        self.partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .map(|p| p.gaussian_pending.clone())
            .ok_or(CellExecutionError::ScopeMismatch)
    }

    pub(crate) fn gaussian_receipt(
        &self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic: Digest32,
    ) -> Result<Option<CellGaussianReceiptV1>, CellExecutionError> {
        let p = self
            .partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if p.receipts.iter().any(|r| &r.operation_id == operation) {
            return Err(CellExecutionError::OperationConflict);
        }
        if p.gaussian_failures
            .iter()
            .any(|r| &r.operation_id == operation && r.semantic_digest != semantic)
        {
            return Err(CellExecutionError::OperationConflict);
        }
        match p
            .gaussian_receipts
            .iter()
            .find(|r| &r.operation_id == operation)
        {
            Some(r) if r.semantic_digest == semantic => Ok(Some(r.clone())),
            Some(_) => Err(CellExecutionError::OperationConflict),
            None => Ok(None),
        }
    }

    pub(crate) fn prepare_gaussian_admission(
        &self,
        definition: &CellDefinitionV1<K>,
        input: CellGaussianInputV1,
        now_micros: u64,
    ) -> Result<CellGaussianAdmissionV1<K>, CellExecutionError> {
        self.require_writable(&input.scope)?;
        let snapshot = self.snapshot(&input.scope)?;
        let sequence = snapshot
            .checkpoint
            .as_ref()
            .map_or(0, CellCheckpointV1::sequence)
            .checked_add(1)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        let frontier = crate::CellKernelFrontierV1 {
            scope: input.scope.digest(),
            objective: input.objective_digest,
            body: definition.bundle_digest,
            sequence,
            monotonic_micros: input.monotonic_micros,
        };
        let semantic_digest = semantic_digest(definition.semantic_digest()?, &input)?;
        if self
            .gaussian_receipt(&input.scope, &input.operation_id, semantic_digest)?
            .is_some()
            || self
                .gaussian_failure_receipt(&input.scope, &input.operation_id, semantic_digest)?
                .is_some()
        {
            return Err(CellExecutionError::OperationAlreadyCommitted);
        }
        if let Some(pending) = self.pending_gaussian(&input.scope)? {
            return if pending.input.operation_id == input.operation_id
                && pending.semantic_digest != semantic_digest
            {
                Err(CellExecutionError::OperationConflict)
            } else {
                Err(CellExecutionError::InferencePending)
            };
        }
        if self.pending_inference(&input.scope)?.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        let request = definition.native.gaussian_request(
            &frontier,
            input.transition,
            snapshot.checkpoint.as_ref(),
        )?;
        let mut admission = CellGaussianAdmissionV1 {
            snapshot,
            input,
            semantic_digest,
            invocation_digest: Digest32::ZERO,
            request,
            sequence,
            admitted_at_micros: now_micros,
        };
        admission.invocation_digest = invocation_digest(&admission);
        self.check_gaussian_admission(definition, &admission)?;
        Ok(admission)
    }

    pub(crate) fn check_gaussian_admission(
        &self,
        definition: &CellDefinitionV1<K>,
        admission: &CellGaussianAdmissionV1<K>,
    ) -> Result<(), CellExecutionError> {
        self.require_writable(&admission.input.scope)?;
        let p = self
            .partitions
            .iter()
            .find(|p| p.snapshot.scope == admission.input.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if p.receipts
            .iter()
            .any(|r| r.operation_id == admission.input.operation_id)
        {
            return Err(CellExecutionError::OperationConflict);
        }
        if let Some(r) = p
            .gaussian_receipts
            .iter()
            .find(|r| r.operation_id == admission.input.operation_id)
        {
            return if r.semantic_digest == admission.semantic_digest {
                Err(CellExecutionError::OperationAlreadyCommitted)
            } else {
                Err(CellExecutionError::OperationConflict)
            };
        }
        if let Some(r) = p
            .gaussian_failures
            .iter()
            .find(|r| r.operation_id == admission.input.operation_id)
        {
            return if r.semantic_digest == admission.semantic_digest {
                Err(CellExecutionError::OperationAlreadyCommitted)
            } else {
                Err(CellExecutionError::OperationConflict)
            };
        }
        if p.pending.is_some() || p.gaussian_pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        if p.snapshot != admission.snapshot
            || admission.snapshot.scope != admission.input.scope
            || admission.snapshot.definition_digest != definition.semantic_digest()?
            || admission.snapshot.source_frontier != admission.input.source_frontier
            || admission.snapshot.writer_epoch == 0
        {
            return Err(CellExecutionError::CommitConflict);
        }
        self.gaussian_lineage(&admission.input.scope)?;
        if admission.input.monotonic_micros == 0
            || admission.input.monotonic_micros > admission.admitted_at_micros
            || admission.admitted_at_micros >= admission.input.deadline_micros
            || admission.input.source_frontier.is_zero()
            || admission.input.objective_digest.is_zero()
            || admission.input.ndu_digest.is_zero()
            || admission.input.operation_id.as_str().len() > 1024
            || admission.sequence
                != p.snapshot
                    .checkpoint
                    .as_ref()
                    .map_or(0, CellCheckpointV1::sequence)
                    .checked_add(1)
                    .ok_or(CellExecutionError::CapacityExceeded)?
        {
            return Err(CellExecutionError::InvalidInput);
        }
        if p.receipts.len() + p.gaussian_receipts.len() + p.gaussian_failures.len()
            >= self.max_receipts_per_partition
            || p.snapshot.revision == u64::MAX
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        if definition.native.gaussian_worker_binding().is_none()
            || admission.semantic_digest
                != semantic_digest(definition.semantic_digest()?, &admission.input)?
            || admission.invocation_digest != invocation_digest(admission)
            || definition.native.gaussian_request(
                &admission.frontier(definition.bundle_digest),
                admission.input.transition,
                p.snapshot.checkpoint.as_ref(),
            )? != admission.request
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        Ok(())
    }

    pub(crate) fn install_gaussian_admission(
        &mut self,
        definition: &CellDefinitionV1<K>,
        admission: CellGaussianAdmissionV1<K>,
    ) -> Result<(), CellExecutionError> {
        self.check_gaussian_admission(definition, &admission)?;
        let p = self
            .partitions
            .iter_mut()
            .find(|p| p.snapshot.scope == admission.input.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        p.gaussian_pending = Some(admission);
        Ok(())
    }
}

fn semantic_digest(
    definition: Digest32,
    input: &CellGaussianInputV1,
) -> Result<Digest32, CellExecutionError> {
    if input.operation_id.as_str().len() > 1024 {
        return Err(CellExecutionError::CapacityExceeded);
    }
    let mut bytes = b"hepta.cell.gaussian.semantic-request.v1".to_vec();
    for value in [
        definition,
        input.scope.digest(),
        input.source_frontier,
        input.objective_digest,
        input.ndu_digest,
    ] {
        bytes.extend_from_slice(value.as_array());
    }
    bytes.extend_from_slice(&(input.operation_id.as_str().len() as u64).to_be_bytes());
    bytes.extend_from_slice(input.operation_id.as_str().as_bytes());
    bytes.push(match input.transition {
        CellGaussianTransitionV1::Seed => 0,
        CellGaussianTransitionV1::Observe(crate::GaussianPairwiseObservationV1::Negative) => 1,
        CellGaussianTransitionV1::Observe(crate::GaussianPairwiseObservationV1::Positive) => 2,
    });
    bytes.extend_from_slice(&input.monotonic_micros.to_be_bytes());
    bytes.extend_from_slice(&input.deadline_micros.to_be_bytes());
    Ok(Digest32::of_bytes(&bytes))
}

fn invocation_digest<K: CellKernelV1>(admission: &CellGaussianAdmissionV1<K>) -> Digest32 {
    let mut bytes = b"hepta.cell.gaussian.invocation.v1".to_vec();
    for value in [
        admission.semantic_digest,
        admission.snapshot.definition_digest,
        admission.snapshot.source_frontier,
        admission
            .snapshot
            .checkpoint
            .as_ref()
            .map_or(Digest32::ZERO, CellCheckpointV1::digest),
        Digest32::of_bytes(admission.request.as_bytes()),
    ] {
        bytes.extend_from_slice(value.as_array());
    }
    for value in [
        admission.snapshot.writer_epoch,
        admission.snapshot.revision,
        admission.sequence,
        admission.admitted_at_micros,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Digest32::of_bytes(&bytes)
}

impl<K: CellKernelV1> CellPartitionOwnerV1<K> {
    pub(crate) fn check_gaussian_return(
        &self,
        definition: &CellDefinitionV1<K>,
        admission: &CellGaussianAdmissionV1<K>,
        returned: &ReturnedGaussianWorkerV1,
        now_micros: u64,
    ) -> Result<(CellGaussianReceiptV1, Option<K::Checkpoint>), CellExecutionError> {
        self.check_gaussian_return_with_cancellation(
            definition, admission, returned, now_micros, /*cancelled*/ false,
        )
    }

    pub(crate) fn check_gaussian_return_with_cancellation(
        &self,
        definition: &CellDefinitionV1<K>,
        admission: &CellGaussianAdmissionV1<K>,
        returned: &ReturnedGaussianWorkerV1,
        now_micros: u64,
        cancelled: bool,
    ) -> Result<(CellGaussianReceiptV1, Option<K::Checkpoint>), CellExecutionError> {
        self.require_writable(&admission.input.scope)?;
        let p = self
            .partitions
            .iter()
            .find(|p| p.snapshot.scope == admission.input.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if p.snapshot != admission.snapshot
            || p.gaussian_pending.as_ref() != Some(admission)
            || p.pending.is_some()
            || definition.semantic_digest()? != admission.snapshot.definition_digest
        {
            return Err(CellExecutionError::CommitConflict);
        }
        let expected = definition
            .native
            .gaussian_worker_binding()
            .ok_or(CellExecutionError::IncompatibleBundle)?;
        if returned.invocation_digest != admission.invocation_digest
            || returned.request_digest != Digest32::of_bytes(admission.request.as_bytes())
            || returned.worker_digest != expected.worker_digest
            || returned.archive_digest != expected.archive_digest
            || returned.output.len() != crate::GAUSSIAN_PAIRWISE_FRAME_BYTES_V1
        {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        if returned.completed_at_micros < admission.admitted_at_micros
            || now_micros < returned.completed_at_micros
            || returned.cost.elapsed_micros
                > returned.completed_at_micros - admission.admitted_at_micros
        {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        let next = definition.native.gaussian_checkpoint(
            &admission.frontier(definition.bundle_digest),
            admission.semantic_digest,
            admission.input.transition,
            admission.snapshot.checkpoint.as_ref(),
            &returned.output,
        )?;
        let before = admission
            .snapshot
            .checkpoint
            .as_ref()
            .map_or(Digest32::ZERO, CellCheckpointV1::digest);
        let expired = now_micros >= admission.input.deadline_micros;
        let rejected = cancelled || expired;
        let receipt = CellGaussianReceiptV1 {
            operation_id: admission.input.operation_id.clone(),
            semantic_digest: admission.semantic_digest,
            scope: admission.input.scope.clone(),
            request_digest: returned.request_digest,
            checkpoint_before: before,
            checkpoint_after: if rejected { before } else { next.digest() },
            disposition: if cancelled {
                CellGaussianDispositionV1::Cancelled
            } else if expired {
                CellGaussianDispositionV1::Expired
            } else {
                CellGaussianDispositionV1::Committed
            },
            returned: returned.clone(),
            settled_at_micros: now_micros,
        };
        let checkpoint = if rejected { None } else { Some(next) };
        super::gaussian_lineage::checked_return(
            p.gaussian_lineage.as_ref(),
            admission.snapshot.checkpoint.as_ref(),
            admission.input.transition,
            &receipt,
            checkpoint.as_ref(),
        )?;
        Ok((receipt, checkpoint))
    }

    pub(crate) fn install_gaussian_return(
        &mut self,
        admission: &CellGaussianAdmissionV1<K>,
        receipt: CellGaussianReceiptV1,
        checkpoint: Option<K::Checkpoint>,
    ) -> Result<(), CellExecutionError> {
        let p = self
            .partitions
            .iter_mut()
            .find(|p| p.snapshot.scope == admission.input.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if p.snapshot != admission.snapshot
            || p.gaussian_pending.as_ref() != Some(admission)
            || p.pending.is_some()
            || p.fence.is_some()
            || p.snapshot.revision == u64::MAX
            || p.receipts.len() + p.gaussian_receipts.len() + p.gaussian_failures.len()
                >= self.max_receipts_per_partition
            || receipt.scope != admission.input.scope
            || receipt.operation_id != admission.input.operation_id
            || receipt.semantic_digest != admission.semantic_digest
            || receipt.returned.invocation_digest != admission.invocation_digest
        {
            return Err(CellExecutionError::CommitConflict);
        }
        match (&checkpoint, receipt.disposition) {
            (Some(checkpoint), CellGaussianDispositionV1::Committed)
                if checkpoint.digest() == receipt.checkpoint_after => {}
            (None, CellGaussianDispositionV1::Expired | CellGaussianDispositionV1::Cancelled)
                if receipt.checkpoint_after == receipt.checkpoint_before => {}
            (Some(_), CellGaussianDispositionV1::Committed)
            | (Some(_), CellGaussianDispositionV1::Expired)
            | (None, CellGaussianDispositionV1::Committed)
            | (None, CellGaussianDispositionV1::Expired)
            | (Some(_), CellGaussianDispositionV1::Cancelled)
            | (None, CellGaussianDispositionV1::Cancelled) => {
                return Err(CellExecutionError::InvalidInput);
            }
        }
        let lineage = super::gaussian_lineage::checked_return(
            p.gaussian_lineage.as_ref(),
            admission.snapshot.checkpoint.as_ref(),
            admission.input.transition,
            &receipt,
            checkpoint.as_ref(),
        )?;
        // No fallible validation after this original partition's publication.
        if let Some(checkpoint) = checkpoint {
            p.snapshot.checkpoint = Some(checkpoint);
        }
        p.gaussian_lineage = lineage;
        p.snapshot.revision += 1;
        p.gaussian_receipts.push(receipt);
        p.gaussian_pending = None;
        Ok(())
    }
}
