//! Failed original Child observations use the same partition, revision and
//! receipt capacity as normal Gaussian returns. A failure never changes state.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellPartitionOwnerV1;
use crate::CellCheckpointV1;
use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellGaussianAdmissionV1;
use crate::CellGaussianFailureReceiptV1;
use crate::CellKernelV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::cell_gaussian_failure_types::ReturnedGaussianFailureV1;

impl<K: CellKernelV1> CellPartitionOwnerV1<K> {
    pub(crate) fn gaussian_failure_receipt(
        &self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic: Digest32,
    ) -> Result<Option<CellGaussianFailureReceiptV1>, CellExecutionError> {
        let p = self
            .partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if p.receipts.iter().any(|r| &r.operation_id == operation)
            || p.gaussian_receipts
                .iter()
                .any(|r| &r.operation_id == operation && r.semantic_digest != semantic)
        {
            return Err(CellExecutionError::OperationConflict);
        }
        match p
            .gaussian_failures
            .iter()
            .find(|r| &r.operation_id == operation)
        {
            Some(r) if r.semantic_digest == semantic => Ok(Some(r.clone())),
            Some(_) => Err(CellExecutionError::OperationConflict),
            None => Ok(None),
        }
    }

    pub(crate) fn check_gaussian_failure(
        &self,
        definition: &CellDefinitionV1<K>,
        admission: &CellGaussianAdmissionV1<K>,
        returned: &ReturnedGaussianFailureV1,
        now_micros: u64,
    ) -> Result<CellGaussianFailureReceiptV1, CellExecutionError> {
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
        let facts = &returned.observation;
        facts.validate()?;
        if facts.invocation_digest != admission.invocation_digest
            || facts.request_digest != Digest32::of_bytes(admission.request.as_bytes())
            || facts.worker_digest != expected.worker_digest
            || facts.archive_digest != expected.archive_digest
        {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        if facts.completed_at_micros < admission.admitted_at_micros
            || now_micros < facts.completed_at_micros
            || facts.cost.elapsed_micros > facts.completed_at_micros - admission.admitted_at_micros
        {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        if p.receipts.len() + p.gaussian_receipts.len() + p.gaussian_failures.len()
            >= self.max_receipts_per_partition
            || p.snapshot.revision == u64::MAX
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        // D and cancellation do not erase a proven failed computation or cost.
        // This receipt has no checkpoint update or final-use authorization.
        Ok(CellGaussianFailureReceiptV1 {
            operation_id: admission.input.operation_id.clone(),
            semantic_digest: admission.semantic_digest,
            scope: admission.input.scope.clone(),
            checkpoint_before: admission
                .snapshot
                .checkpoint
                .as_ref()
                .map_or(Digest32::ZERO, CellCheckpointV1::digest),
            returned: returned.clone(),
            settled_at_micros: now_micros,
        })
    }

    pub(crate) fn install_gaussian_failure(
        &mut self,
        admission: &CellGaussianAdmissionV1<K>,
        receipt: CellGaussianFailureReceiptV1,
    ) -> Result<(), CellExecutionError> {
        receipt.returned.observation.validate()?;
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
            || receipt.returned.observation.invocation_digest != admission.invocation_digest
            || receipt.checkpoint_before
                != admission
                    .snapshot
                    .checkpoint
                    .as_ref()
                    .map_or(Digest32::ZERO, CellCheckpointV1::digest)
        {
            return Err(CellExecutionError::CommitConflict);
        }
        // Preserve complete checkpoint bytes and all old receipts. No fallible
        // validation follows this original partition's publication.
        p.snapshot.revision += 1;
        p.gaussian_failures.push(receipt);
        p.gaussian_pending = None;
        Ok(())
    }
}
