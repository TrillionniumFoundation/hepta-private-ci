//! Original deterministic computation after a confirmed owner consumption.
//! Only the parent runner calls this private path. A future durable execution
//! owner must retain the provider's actual inputs; this is not a public API for
//! importing caller-asserted metric intervals or replaying a provider release.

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
    product_plan.validate_integrity()?;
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
    validate_released_inputs(&product_plan.frozen_plan, &inputs)?;
    validate_comparable_observations(
        &inputs.candidate_observations,
        &inputs.baseline_observations,
    )?;
    normalize_unique_ids(&mut inputs.snapshot_ids)?;
    normalize_unique_ids(&mut inputs.future_window_ids)?;

    let candidate = evaluate_temporal_holdout_strict_support(
        candidate_plan,
        &inputs.training,
        &inputs.targets,
        &inputs.candidate_observations,
        &inputs.assignments,
    )?;
    let baseline = evaluate_temporal_holdout_strict_support(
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
    };
    receipt.receipt_seal = product_evaluation_seal(&receipt)?;
    Ok(receipt)
}
