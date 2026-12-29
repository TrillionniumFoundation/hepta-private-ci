//! Actual product ingress for one original provider response.
use super::*;

use crate::FinalHoldoutCurrentStoreV1;
use crate::LockedFileProductOriginalResultV1;
use crate::ProductOriginalResultBindingV1;
use crate::ProductOriginalResultErrorV1;
use crate::ProductOriginalResultIdentityV1;
use crate::ProductOriginalResultPolicyV1;
use crate::closure::encode_holdout_plan;
use crate::original_result_types::profile_digest;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProductOriginalResultDispositionV1 {
    Recorded,
    Recovered,
}

/// The original-input identity is stable. Equality of the recomputed temporal
/// receipt additionally requires the same actual comparator implementation,
/// configuration and numeric semantics; a host profile string does not prove it.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductRecoverableTemporalReceiptV1 {
    pub temporal: ProductTemporalEvaluationReceiptV1,
    pub original: ProductOriginalResultIdentityV1,
    pub disposition: ProductOriginalResultDispositionV1,
    pub authority: AuthorityPosture,
}

#[derive(Debug)]
pub enum ProductRecoverableEvaluationErrorV1 {
    Product(ProductEvaluationError),
    Original(ProductOriginalResultErrorV1),
}
impl fmt::Display for ProductRecoverableEvaluationErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for ProductRecoverableEvaluationErrorV1 {}
impl From<ProductEvaluationError> for ProductRecoverableEvaluationErrorV1 {
    fn from(value: ProductEvaluationError) -> Self {
        Self::Product(value)
    }
}
impl From<ProductOriginalResultErrorV1> for ProductRecoverableEvaluationErrorV1 {
    fn from(value: ProductOriginalResultErrorV1) -> Self {
        Self::Original(value)
    }
}

impl<S: FinalHoldoutCurrentStoreV1> ProductEvaluationRunnerV1<S> {
    /// No consume, provider method or storage mutation. Checks complete actual
    /// plan objects rather than trusting copied plan_digest fields.
    pub fn original_result_binding_v1(
        &self,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        policy: &ProductOriginalResultPolicyV1,
    ) -> Result<ProductOriginalResultBindingV1, ProductRecoverableEvaluationErrorV1> {
        product.validate_integrity()?;
        let frozen =
            encode_holdout_plan(&product.frozen_plan).map_err(ProductEvaluationError::from)?;
        if candidate.plan_digest
            != candidate
                .canonical_digest()
                .map_err(ProductEvaluationError::from)?
            || baseline.plan_digest
                != baseline
                    .canonical_digest()
                    .map_err(ProductEvaluationError::from)?
            || candidate.plan_digest != product.candidate_temporal_plan_digest
            || baseline.plan_digest != product.baseline_temporal_plan_digest
            || candidate.objective_digest != product.frozen_plan.objective_digest
            || baseline.objective_digest != product.frozen_plan.objective_digest
        {
            return Err(ProductEvaluationError::Binding("complete temporal execution plan").into());
        }
        let namespace = self.holdout.original_namespace();
        let mut bytes = b"hepta.product-original-result.request.v1".to_vec();
        bytes.extend_from_slice(namespace.as_array());
        bytes.extend_from_slice(&(frozen.len() as u32).to_be_bytes());
        bytes.extend_from_slice(&frozen);
        for digest in [
            product_plan_seal(product)?,
            candidate.plan_digest,
            baseline.plan_digest,
            policy.digest(),
            profile_digest(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        Ok(ProductOriginalResultBindingV1::new(
            namespace,
            Digest32::of_bytes(&bytes),
        )?)
    }

    /// An already consumed plan never invokes any provider method. Missing
    /// original bytes stay pending, including a new empty replacement file.
    /// Only a just-recorded consumption plus synced new claim can release.
    #[allow(clippy::too_many_arguments)]
    pub fn evaluate_temporal_comparison_recoverable_v1<P: FinalHoldoutProviderV1>(
        &mut self,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        policy: &ProductOriginalResultPolicyV1,
        original: &mut LockedFileProductOriginalResultV1,
        provider: &mut P,
    ) -> Result<ProductRecoverableTemporalReceiptV1, ProductRecoverableEvaluationErrorV1> {
        let binding = self.original_result_binding_v1(product, candidate, baseline, policy)?;
        original.validate_binding(&binding)?;
        let recorded = self
            .holdout
            .original_consumption(&product.frozen_plan)
            .map_err(ProductEvaluationError::from)?;
        let (holdout, disposition) = match recorded {
            Some(receipt) => (receipt, ProductOriginalResultDispositionV1::Recovered),
            None => {
                original.require_empty()?;
                let manifest = provider
                    .manifest_digest()
                    .map_err(ProductEvaluationError::from)?;
                if manifest.is_zero() || manifest != product.frozen_plan.final_holdout_digest {
                    return Err(ProductEvaluationError::Binding("final holdout manifest").into());
                }
                let receipt = self
                    .holdout
                    .consume(&product.frozen_plan)
                    .map_err(ProductEvaluationError::from)?;
                original.claim(&receipt, self.holdout.anchor())?;
                let inputs = provider
                    .release_after_consumption(&receipt)
                    .map_err(ProductEvaluationError::from)?;
                // Store every representable original field before semantic
                // validation. An invalid response can never be replaced.
                original.store_original(&inputs)?;
                (receipt, ProductOriginalResultDispositionV1::Recorded)
            }
        };
        let readback = original.read_original()?;
        let claim = readback.identity.consumption;
        if claim.sequence != holdout.sequence
            || claim.record_digest != holdout.record_digest
            || claim.use_digest != holdout.use_receipt.use_digest
        {
            return Err(ProductOriginalResultErrorV1::Binding.into());
        }
        let temporal = comparison::compare_original_inputs(
            product,
            candidate,
            baseline,
            holdout.clone(),
            readback.inputs,
        )?;
        let result = ProductRecoverableTemporalReceiptV1 {
            temporal,
            original: readback.identity,
            disposition,
            authority: AuthorityPosture::DENY_ALL,
        };
        // Must follow the complete comparator and receipt construction. The
        // last successful authoritative read is this return's linearization
        // point; a later takeover does not rewrite this historical result.
        let current = self
            .holdout
            .original_consumption(&product.frozen_plan)
            .map_err(ProductEvaluationError::from)?;
        if current.as_ref() != Some(&holdout) {
            return Err(ProductOriginalResultErrorV1::Binding.into());
        }
        Ok(result)
    }
}
