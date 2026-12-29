//! Shared original post-release comparison; no storage or provider calls.
use super::*;

pub(super) fn compare_original_inputs(
    product_plan: &ProductFrozenEvaluationPlanV1,
    candidate_plan: &TemporalEvaluationPlan,
    baseline_plan: &TemporalEvaluationPlan,
    holdout: FinalHoldoutJournalReceiptV1,
    mut inputs: TemporalComparisonInputsV1,
) -> Result<ProductTemporalEvaluationReceiptV1, ProductEvaluationError> {
    validate_released_inputs(product_plan, &inputs)?;
    validate_comparable_observations(
        &inputs.candidate_observations,
        &inputs.baseline_observations,
    )?;
    normalize_unique_ids(&mut inputs.snapshot_ids)?;
    normalize_unique_ids(&mut inputs.future_window_ids)?;
    let candidate = evaluate_temporal_holdout(
        candidate_plan,
        &inputs.training,
        &inputs.targets,
        &inputs.candidate_observations,
        &inputs.assignments,
    )?;
    let baseline = evaluate_temporal_holdout(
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
