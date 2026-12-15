//! A synchronous borrow of the original consumed holdout owner. The public
//! journal receipt remains data: it cannot construct this borrow, authenticate
//! an Evaluator, admit held-out inputs or establish independent data custody.
//! The runner still accepts a caller-supplied CAS store. Even an exact namespace
//! match does not authenticate a Root-registered physical owner. A production
//! host must privately retain its actual store and independently admitted data;
//! it must not expose the provider to arbitrary runners as a permission oracle.

use codex_hepta_types::Digest32;

use super::FinalHoldoutProviderV1;
use super::OnPolicyPairingContractV1;
use super::OnPolicyTemporalComparisonInputsV1;
use super::ProductEvaluationError;
use super::ProductProviderErrorV1;
use super::TemporalComparisonInputsV1;
use crate::CrossFoldPlanReceiptV1;
use crate::FencedFinalHoldoutOwnerV1;
use crate::FencedHoldoutError;
use crate::FinalHoldoutCasStoreV1;
use crate::FinalHoldoutJournalReceiptV1;
use crate::HoldoutUseDispositionV1;

/// Type erasure keeps the original mutable owner borrowed through a provider
/// call without exposing its store, writer or a constructor to the provider.
trait OriginalHoldoutReadV1 {
    fn observe_consumption(
        &mut self,
        plan: &CrossFoldPlanReceiptV1,
    ) -> Result<(Digest32, Option<FinalHoldoutJournalReceiptV1>), FencedHoldoutError>;
}

impl<S: FinalHoldoutCasStoreV1> OriginalHoldoutReadV1 for FencedFinalHoldoutOwnerV1<S> {
    fn observe_consumption(
        &mut self,
        plan: &CrossFoldPlanReceiptV1,
    ) -> Result<(Digest32, Option<FinalHoldoutJournalReceiptV1>), FencedHoldoutError> {
        FencedFinalHoldoutOwnerV1::read_consumption_for_execution(self, plan)
    }
}

fn require_recorded(
    original: &mut dyn OriginalHoldoutReadV1,
    namespace: Digest32,
    plan: &CrossFoldPlanReceiptV1,
    receipt: &FinalHoldoutJournalReceiptV1,
) -> Result<(), FencedHoldoutError> {
    let (actual_namespace, actual) = original.observe_consumption(plan)?;
    if namespace != actual_namespace
        || receipt.disposition != HoldoutUseDispositionV1::Recorded
        || actual.as_ref() != Some(receipt)
    {
        return Err(FencedHoldoutError::Binding);
    }
    Ok(())
}

/// Non-cloneable, non-serializable borrow supplied only by the runner after a
/// fresh `Recorded` transition and a full original-owner readback. Its lifetime
/// retains the same mutable owner. It is not a role or independent-data grant.
pub struct OriginalFinalHoldoutConsumptionV1<'a> {
    original: &'a mut dyn OriginalHoldoutReadV1,
    namespace: Digest32,
    plan: &'a CrossFoldPlanReceiptV1,
    receipt: &'a FinalHoldoutJournalReceiptV1,
}

impl OriginalFinalHoldoutConsumptionV1<'_> {
    /// Consume this borrow once. Re-read the original store before releasing
    /// data and after the callback, including when the callback failed. A
    /// provider must still validate its own original signed input admission.
    pub fn with_current_consumption(
        self,
        release: impl FnOnce(
            Digest32,
            &CrossFoldPlanReceiptV1,
            &FinalHoldoutJournalReceiptV1,
        ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1>,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        require_recorded(self.original, self.namespace, self.plan, self.receipt)
            .map_err(|_| ProductProviderErrorV1::Indeterminate)?;
        let released = release(self.namespace, self.plan, self.receipt);
        require_recorded(self.original, self.namespace, self.plan, self.receipt)
            .map_err(|_| ProductProviderErrorV1::Indeterminate)?;
        released
    }

    /// Re-read the original consumed owner around a paired release. Pairing is
    /// typed input metadata; it grants no evaluator or data-custody authority.
    pub fn with_current_paired_consumption(
        self,
        release: impl FnOnce(
            Digest32,
            &CrossFoldPlanReceiptV1,
            &FinalHoldoutJournalReceiptV1,
        )
            -> Result<OnPolicyTemporalComparisonInputsV1, ProductProviderErrorV1>,
    ) -> Result<OnPolicyTemporalComparisonInputsV1, ProductProviderErrorV1> {
        require_recorded(self.original, self.namespace, self.plan, self.receipt)
            .map_err(|_| ProductProviderErrorV1::Indeterminate)?;
        let released = release(self.namespace, self.plan, self.receipt);
        require_recorded(self.original, self.namespace, self.plan, self.receipt)
            .map_err(|_| ProductProviderErrorV1::Indeterminate)?;
        released
    }
}

pub(super) fn release_original_holdout<S: FinalHoldoutCasStoreV1, P: FinalHoldoutProviderV1>(
    original: &mut FencedFinalHoldoutOwnerV1<S>,
    plan: &CrossFoldPlanReceiptV1,
    receipt: &FinalHoldoutJournalReceiptV1,
    provider: &mut P,
) -> Result<TemporalComparisonInputsV1, ProductEvaluationError> {
    let (namespace, recorded) =
        FencedFinalHoldoutOwnerV1::read_consumption_for_execution(original, plan)?;
    if receipt.disposition != HoldoutUseDispositionV1::Recorded
        || recorded.as_ref() != Some(receipt)
    {
        return Err(ProductEvaluationError::Binding(
            "original holdout consumption",
        ));
    }
    let released = provider.release_after_original_consumption(OriginalFinalHoldoutConsumptionV1 {
        original,
        namespace,
        plan,
        receipt,
    });
    // Check even a provider that returned without using its borrow. No inputs
    // reach fitting/OPE if the physical owner changed or became uncertain.
    require_recorded(original, namespace, plan, receipt)?;
    released.map_err(ProductEvaluationError::Provider)
}

pub(super) fn release_original_paired_holdout<
    S: FinalHoldoutCasStoreV1,
    P: FinalHoldoutProviderV1,
>(
    original: &mut FencedFinalHoldoutOwnerV1<S>,
    plan: &CrossFoldPlanReceiptV1,
    receipt: &FinalHoldoutJournalReceiptV1,
    pairing: &OnPolicyPairingContractV1,
    provider: &mut P,
) -> Result<OnPolicyTemporalComparisonInputsV1, ProductEvaluationError> {
    let (namespace, recorded) =
        FencedFinalHoldoutOwnerV1::read_consumption_for_execution(original, plan)?;
    if receipt.disposition != HoldoutUseDispositionV1::Recorded
        || recorded.as_ref() != Some(receipt)
    {
        return Err(ProductEvaluationError::Binding(
            "original paired holdout consumption",
        ));
    }
    let released = provider.release_paired_after_original_consumption(
        OriginalFinalHoldoutConsumptionV1 {
            original,
            namespace,
            plan,
            receipt,
        },
        pairing,
    );
    require_recorded(original, namespace, plan, receipt)?;
    released.map_err(ProductEvaluationError::Provider)
}

// Compatibility is restricted to the original artifact V1 adapter. Its public
// receipt may be replayed under that adapter's existing execution contract, but
// is never turned into the fresh-only original-consumption borrow above.
pub(super) fn release_original_artifact_replay<
    S: FinalHoldoutCasStoreV1,
    P: FinalHoldoutProviderV1,
>(
    original: &mut FencedFinalHoldoutOwnerV1<S>,
    plan: &CrossFoldPlanReceiptV1,
    receipt: &FinalHoldoutJournalReceiptV1,
    provider: &mut P,
) -> Result<TemporalComparisonInputsV1, ProductEvaluationError> {
    if receipt.disposition != HoldoutUseDispositionV1::IdempotentReplay {
        return Err(ProductEvaluationError::Binding("original artifact replay"));
    }
    let (namespace, actual) = original.read_artifact_replay_for_execution(plan)?;
    if actual != *receipt {
        return Err(ProductEvaluationError::Binding(
            "original artifact consumption",
        ));
    }
    let released = provider.release_after_consumption(receipt);
    // Reconstruct the sealed replay again even when the callback returned an
    // error. A replay's current journal head can differ from its original record.
    let (current_namespace, current) = original.read_artifact_replay_for_execution(plan)?;
    if current_namespace != namespace || current != *receipt {
        return Err(ProductEvaluationError::Binding(
            "current original artifact consumption",
        ));
    }
    released.map_err(ProductEvaluationError::Provider)
}
