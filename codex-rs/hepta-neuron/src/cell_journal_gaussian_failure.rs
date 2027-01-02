//! A separate failed-Child record in the existing file, witness and reserve.
//! This never treats cancellation, kill-sent or missing output as termination.

use super::*;
use crate::cell_gaussian_failure_types::ReturnedGaussianFailureV1;
use crate::cell_journal_codec::gaussian_failure;

impl<W: AnchorWitnessStore, K: CellKernelV1> CellOwnerJournalV1<W, K> {
    pub fn gaussian_failure_receipt(
        &self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic: Digest32,
    ) -> Result<Option<crate::CellGaussianFailureReceiptV1>, CellExecutionError> {
        self.require_gaussian_current()?;
        self.owner
            .gaussian_failure_receipt(scope, operation, semantic)
    }

    pub(super) fn record_gaussian_failure(
        &mut self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic: Digest32,
        returned: ReturnedGaussianFailureV1,
        now_micros: u64,
    ) -> Result<crate::CellGaussianFailureReceiptV1, CellExecutionError> {
        self.require_gaussian_current()?;
        if let Some(original) = self
            .owner
            .gaussian_failure_receipt(scope, operation, semantic)?
        {
            return if original.returned == returned {
                Ok(original)
            } else {
                Err(CellExecutionError::OperationConflict)
            };
        }
        let index = self.partition_index(scope)?;
        let admission = self
            .owner
            .pending_gaussian(scope)?
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        if &admission.input.operation_id != operation || admission.semantic_digest != semantic {
            return Err(CellExecutionError::OperationConflict);
        }
        let receipt = self.owner.check_gaussian_failure(
            &self.specs[index].definition,
            &admission,
            &returned,
            now_micros,
        )?;
        let payload = gaussian_failure::encode(index, &receipt);
        // The single original Gaussian pending reservation covers exactly one
        // normal OR failed terminal record, not an additional owner or queue.
        self.check_reserved_capacity(payload.len(), self.owner.pending_record_reservations() - 1)?;
        self.persist(payload)?;
        if let Err(error) = self
            .owner
            .install_gaussian_failure(&admission, receipt.clone())
        {
            self.healthy = false;
            return Err(error);
        }
        Ok(receipt)
    }
}
