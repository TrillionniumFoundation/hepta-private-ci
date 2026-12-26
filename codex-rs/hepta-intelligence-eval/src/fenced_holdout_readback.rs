//! Read-only confirmation through the original, still-current holdout owner.
//! This observation cannot authorize another provider release. The ordinary
//! runner continues to reject IdempotentReplay before calling its provider.

use super::*;

/// Private construction preserves custody of the actual owner observation.
/// This is neither a release token nor an evaluator attestation.
pub(crate) struct ConfirmedHoldoutConsumptionV1 {
    plan: CrossFoldPlanReceiptV1,
    receipt: FinalHoldoutJournalReceiptV1,
}

impl ConfirmedHoldoutConsumptionV1 {
    /// Borrow the original ACK. A historical ACK is not a new release permit.
    pub(crate) fn receipt(&self) -> &FinalHoldoutJournalReceiptV1 {
        &self.receipt
    }

    pub(crate) fn into_receipt_for(
        self,
        plan: &CrossFoldPlanReceiptV1,
    ) -> Result<FinalHoldoutJournalReceiptV1, FencedHoldoutError> {
        if self.plan != *plan {
            return Err(FencedHoldoutError::Binding);
        }
        Ok(self.receipt)
    }
}

impl<S: FinalHoldoutCasStoreV1> FencedFinalHoldoutOwnerV1<S> {
    /// The immutable CAS namespace, not the current writer fence or journal head.
    /// Retained evaluation inputs must not cross this ownership boundary.
    pub(crate) fn immutable_binding(&self) -> Digest32 {
        self.binding
    }

    /// Preserve the original successful CAS acknowledgement for a fresh
    /// evaluation. Provider access still requires the current original-owner borrow.
    /// An ordinary retry never produces another release-capable observation.
    pub(crate) fn consume_for_evaluation(
        &mut self,
        plan: &CrossFoldPlanReceiptV1,
    ) -> Result<Option<ConfirmedHoldoutConsumptionV1>, FencedHoldoutError> {
        let receipt = self.consume(plan)?;
        match receipt.disposition {
            crate::HoldoutUseDispositionV1::Recorded => Ok(Some(ConfirmedHoldoutConsumptionV1 {
                plan: plan.clone(),
                receipt,
            })),
            crate::HoldoutUseDispositionV1::IdempotentReplay => Ok(None),
        }
    }

    /// Confirm a historical consumption without append, CAS, provider access
    /// or renewed authorization. Stale/uncertain ownership must be recovered
    /// through the original store; this read never performs takeover itself.
    pub(crate) fn confirm_consumption(
        &mut self,
        plan: &CrossFoldPlanReceiptV1,
    ) -> Result<Option<ConfirmedHoldoutConsumptionV1>, FencedHoldoutError> {
        let (_, receipt) = self.read_consumption_for_execution(plan)?;
        Ok(receipt.map(|receipt| ConfirmedHoldoutConsumptionV1 {
            plan: plan.clone(),
            receipt,
        }))
    }
}
