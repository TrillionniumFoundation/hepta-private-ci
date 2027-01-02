//! Complete Gaussian intent and normal output in the original journal/witness.
//! No worker or floating-point calculation is invoked while replaying these tags.

use super::*;
use crate::cell_gaussian_journal_types::*;
use crate::cell_journal_codec::gaussian;

impl<W: AnchorWitnessStore, K: CellKernelV1> CellOwnerJournalV1<W, K> {
    /// Retained intent is an observation, never a replacement dispatch handle.
    pub fn pending_gaussian(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellGaussianAdmissionV1<K>>, CellExecutionError> {
        self.require_gaussian_current()?;
        self.owner.pending_gaussian(scope)
    }

    /// Return an original computational receipt without changing any anchor.
    pub fn gaussian_receipt(
        &self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic: Digest32,
    ) -> Result<Option<CellGaussianReceiptV1>, CellExecutionError> {
        self.require_gaussian_current()?;
        self.owner.gaussian_receipt(scope, operation, semantic)
    }

    // Only the journal's trusted-host entry may dispatch this original handle.
    // Structural unit tests use this crate-private entry; codecs are not permits.
    #[cfg(test)]
    pub(crate) fn admit_gaussian(
        &mut self,
        input: CellGaussianInputV1,
        mut clock: impl FnMut() -> u64,
    ) -> Result<CellGaussianDispatchV1<K>, CellExecutionError> {
        self.admit_gaussian_checked(input, || Ok(clock()))
    }

    pub(super) fn admit_gaussian_checked(
        &mut self,
        input: CellGaussianInputV1,
        mut clock: impl FnMut() -> Result<u64, CellExecutionError>,
    ) -> Result<CellGaussianDispatchV1<K>, CellExecutionError> {
        self.require_gaussian_current()?;
        let index = self.partition_index(&input.scope)?;
        let admission = self.owner.prepare_gaussian_admission(
            &self.specs[index].definition,
            input,
            clock()?,
        )?;
        let payload = gaussian::encode_admission(index, &admission);
        self.check_reserved_capacity(payload.len(), self.owner.pending_record_reservations() + 1)?;
        self.persist(payload)?;
        if let Err(error) = self
            .owner
            .install_gaussian_admission(&self.specs[index].definition, admission.clone())
        {
            self.healthy = false;
            return Err(error);
        }
        self.require_gaussian_current()?;
        let now = clock()?;
        if now < admission.admitted_at_micros || now >= admission.input.deadline_micros {
            // The complete intent remains durable and reserved. An acknowledgement
            // that crossed D cannot authorize a fresh process or an automatic retry.
            return Err(CellExecutionError::DeadlineExceeded);
        }
        let worker_binding = self.specs[index]
            .definition
            .native
            .gaussian_worker_binding()
            .ok_or(CellExecutionError::IncompatibleBundle)?;
        Ok(CellGaussianDispatchV1 {
            admission,
            worker_binding,
        })
    }

    /// Only the original owned-worker adapter may supply this private normal
    /// return. Unknown/crashed children remain pending; no zero-cost substitute.
    /// Settlement time is the pre-append local state boundary, not final-use
    /// authorization. Receipt authority is DENY_ALL, also after fsync.
    #[cfg(test)]
    pub(crate) fn record_gaussian_return(
        &mut self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic: Digest32,
        returned: ReturnedGaussianWorkerV1,
        now_micros: u64,
    ) -> Result<CellGaussianReceiptV1, CellExecutionError> {
        self.record_gaussian_return_with_cancellation(
            scope, operation, semantic, returned, now_micros, /*cancelled*/ false,
        )
    }

    pub(super) fn record_gaussian_return_with_cancellation(
        &mut self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic: Digest32,
        returned: ReturnedGaussianWorkerV1,
        now_micros: u64,
        cancelled: bool,
    ) -> Result<CellGaussianReceiptV1, CellExecutionError> {
        self.require_gaussian_current()?;
        if let Some(original) = self.owner.gaussian_receipt(scope, operation, semantic)? {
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
        let (receipt, checkpoint) = if cancelled {
            self.owner.check_gaussian_return_with_cancellation(
                &self.specs[index].definition,
                &admission,
                &returned,
                now_micros,
                /*cancelled*/ true,
            )
        } else {
            self.owner.check_gaussian_return(
                &self.specs[index].definition,
                &admission,
                &returned,
                now_micros,
            )
        }?;
        let payload = gaussian::encode_return(index, &receipt);
        self.check_reserved_capacity(payload.len(), self.owner.pending_record_reservations() - 1)?;
        self.persist(payload)?;
        if let Err(error) =
            self.owner
                .install_gaussian_return(&admission, receipt.clone(), checkpoint)
        {
            self.healthy = false;
            return Err(error);
        }
        Ok(receipt)
    }

    pub(super) fn require_gaussian_current(&self) -> Result<(), CellExecutionError> {
        self.require_healthy()?;
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != self.head
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        Ok(())
    }
}
