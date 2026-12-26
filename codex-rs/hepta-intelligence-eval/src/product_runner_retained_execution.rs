//! Explicit strict numerical computation after current owner consumption.
//! The existing receipt format and current cohort/owner checks stay in force.
//! Its point evidence identifies the strict numerical profile. This is never
//! an old receipt decoder and cannot manufacture a signed execution evaluator.

use super::*;
use crate::fenced_holdout::ConfirmedHoldoutConsumptionV1;

pub(super) fn compute_from_owner_inputs(
    product_plan: &ProductFrozenEvaluationPlanV1,
    candidate_plan: &TemporalEvaluationPlan,
    baseline_plan: &TemporalEvaluationPlan,
    consumed: ConfirmedHoldoutConsumptionV1,
    mut inputs: TemporalComparisonInputsV1,
) -> Result<ProductTemporalEvaluationReceiptV1, ProductEvaluationError> {
    // Recheck the complete frozen plan before any future retained-input use.
    require_current_shared_plan(product_plan)?;
    if candidate_plan.plan_digest != product_plan.candidate_temporal_plan_digest
        || baseline_plan.plan_digest != product_plan.baseline_temporal_plan_digest
        || candidate_plan.plan_digest != candidate_plan.canonical_digest()?
        || baseline_plan.plan_digest != baseline_plan.canonical_digest()?
        || candidate_plan.objective_digest != product_plan.frozen_plan.objective_digest
        || baseline_plan.objective_digest != product_plan.frozen_plan.objective_digest
    {
        return Err(ProductEvaluationError::Binding("temporal execution plan"));
    }
    let holdout = consumed.into_receipt_for(&product_plan.frozen_plan)?;
    validate_released_inputs(product_plan, &inputs)?;
    validate_comparable_observations(
        &inputs.candidate_observations,
        &inputs.baseline_observations,
    )?;
    normalize_unique_ids(&mut inputs.snapshot_ids)?;
    normalize_unique_ids(&mut inputs.future_window_ids)?;

    let candidate = crate::temporal_evaluation::evaluate_temporal_holdout_strict_support_v3(
        candidate_plan,
        &inputs.training,
        &inputs.targets,
        &inputs.candidate_observations,
        &inputs.assignments,
    )?;
    let baseline = crate::temporal_evaluation::evaluate_temporal_holdout_strict_support_v3(
        baseline_plan,
        &inputs.training,
        &inputs.targets,
        &inputs.baseline_observations,
        &inputs.assignments,
    )?;
    candidate.validate_integrity()?;
    baseline.validate_integrity()?;

    let metrics = derive_metric_gates(product_plan, &candidate.estimate, &baseline.estimate)?;
    let (estimate_receipt_digest, support_audit_digest, confidence_receipt_digest) =
        comparison_digests(&candidate, &baseline, &metrics);
    let execution_digest = execution_digest(
        &holdout,
        product_plan,
        &candidate,
        &baseline,
        &metrics,
        &inputs.snapshot_ids,
        &inputs.future_window_ids,
        estimate_receipt_digest,
        support_audit_digest,
        confidence_receipt_digest,
    );
    let mut receipt = ProductTemporalEvaluationReceiptV1 {
        holdout,
        product_plan: product_plan.clone(),
        candidate,
        baseline,
        metrics,
        estimate_receipt_digest,
        support_audit_digest,
        confidence_receipt_digest,
        snapshot_ids: inputs.snapshot_ids,
        future_window_ids: inputs.future_window_ids,
        execution_digest,
        authority: AuthorityPosture::DENY_ALL,
        receipt_seal: Digest32::ZERO,
        execution_evaluator: None,
        paired_input_digest: None,
        resource_metrics: None,
    };
    receipt.receipt_seal = product_evaluation_seal(&receipt)?;
    Ok(receipt)
}

pub(super) fn require_current_shared_plan(
    product_plan: &ProductFrozenEvaluationPlanV1,
) -> Result<(), ProductEvaluationError> {
    product_plan.validate_integrity()?;
    if resources::has_resource_sources(product_plan) {
        return Err(ProductEvaluationError::Binding(
            "resource-aware producer required",
        ));
    }
    if !matches!(
        product_plan.comparison_mode(),
        ProductComparisonModeV1::SharedBehavior
    ) {
        return Err(ProductEvaluationError::Binding(
            "strict retained shared-behavior plan required",
        ));
    }
    Ok(())
}

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    /// Explicit strict-support computation through this current holdout owner.
    /// V1's default path and evidence remain unchanged. Resource and paired
    /// profiles require their existing distinct owner entries.
    pub fn evaluate_temporal_comparison_strict_support_v3<P: FinalHoldoutProviderV1>(
        &mut self,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        provider: &mut P,
    ) -> Result<ProductTemporalEvaluationReceiptV1, ProductEvaluationError> {
        require_current_shared_plan(product_plan)?;
        if candidate_plan.plan_digest != product_plan.candidate_temporal_plan_digest
            || baseline_plan.plan_digest != product_plan.baseline_temporal_plan_digest
            || candidate_plan.plan_digest != candidate_plan.canonical_digest()?
            || baseline_plan.plan_digest != baseline_plan.canonical_digest()?
            || candidate_plan.objective_digest != product_plan.frozen_plan.objective_digest
            || baseline_plan.objective_digest != product_plan.frozen_plan.objective_digest
        {
            return Err(ProductEvaluationError::Binding("temporal execution plan"));
        }
        let manifest = provider.manifest_digest()?;
        if manifest.is_zero() || manifest != product_plan.frozen_plan.final_holdout_digest {
            return Err(ProductEvaluationError::Binding("final holdout manifest"));
        }
        let consumed = self
            .holdout
            .consume_for_evaluation(&product_plan.frozen_plan)?
            .ok_or(ProductEvaluationError::Binding(
                "final holdout already consumed",
            ))?;
        let inputs = holdout_release::release_original_holdout(
            &mut self.holdout,
            &product_plan.frozen_plan,
            consumed.receipt(),
            provider,
        )?;
        compute_from_owner_inputs(
            product_plan,
            candidate_plan,
            baseline_plan,
            consumed,
            inputs,
        )
    }
}
