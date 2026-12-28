//! Strong reads for original-result recovery; no no-op CAS is substituted.
use super::*;

/// Additional capability needed by the opt-in read-only recovery ingress.
///
/// Every load_current must be an authoritative linearizable read of the same
/// namespace on which CAS linearizes. A stale cache/eventually consistent read
/// cannot implement this contract. This trait grants no provider/source rights.
pub trait FinalHoldoutCurrentStoreV1: FinalHoldoutCasStoreV1 {
    fn load_current(
        &mut self,
        binding: Digest32,
    ) -> Result<Option<FinalHoldoutCasRecordV1>, FinalHoldoutCasStoreError>;
}

impl<S: FinalHoldoutCurrentStoreV1> FencedFinalHoldoutOwnerV1<S> {
    pub(crate) fn original_namespace(&self) -> Digest32 {
        self.binding
    }

    /// Full read/replay, including a comparison with this owner's cached state.
    /// A successful last read after comparison is the return's currentness
    /// linearization point, not a promise that a later takeover cannot happen.
    pub(crate) fn original_consumption(
        &mut self,
        plan: &CrossFoldPlanReceiptV1,
    ) -> Result<Option<FinalHoldoutJournalReceiptV1>, FencedHoldoutError> {
        self.check_current()?;
        // Reuse all existing pure registry admission checks, including frozen
        // receipt integrity. This clone is never published to the CAS store.
        let mut candidate = self.journal.clone();
        let checked = candidate
            .consume(candidate.head_digest(), plan)
            .map_err(FencedHoldoutError::Journal)?;
        if checked.disposition == crate::HoldoutUseDispositionV1::Recorded {
            return Ok(None);
        }
        let record = self
            .journal
            .records()
            .iter()
            .find(|record| record.plan.plan_id == plan.plan_id)
            .ok_or(FencedHoldoutError::Corrupt)?;
        if &record.plan != plan {
            return Err(FencedHoldoutError::Binding);
        }
        Ok(Some(FinalHoldoutJournalReceiptV1 {
            disposition: crate::HoldoutUseDispositionV1::Recorded,
            sequence: record.sequence,
            record_digest: record.record_digest,
            head_digest: record.record_digest,
            use_receipt: record.use_receipt.clone(),
            authority: codex_hepta_types::AuthorityPosture::DENY_ALL,
        }))
    }

    fn check_current(&mut self) -> Result<(), FencedHoldoutError> {
        if self.poisoned {
            return Err(FencedHoldoutError::Poisoned);
        }
        let loaded = self.store.load_current(self.binding);
        let validation = (|| {
            let current = loaded?.ok_or(FencedHoldoutError::Missing)?;
            current.validate(self.binding)?;
            if current.fence != self.fence {
                return Err(FencedHoldoutError::StaleFence);
            }
            let replayed = FinalHoldoutJournalV1::from_snapshot_with_record_limit(
                current.journal,
                MAX_RECORDS,
            )
            .map_err(|_| FencedHoldoutError::Corrupt)?;
            if current.state_digest != self.state_digest
                || replayed.snapshot() != self.journal.snapshot()
            {
                return Err(FencedHoldoutError::Conflict);
            }
            Ok(())
        })();
        if validation.is_err() {
            self.poisoned = true;
        }
        validation
    }
}
