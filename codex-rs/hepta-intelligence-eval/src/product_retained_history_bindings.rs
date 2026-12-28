//! Original immutable archive jobs and exact original capacity profiles.

use super::*;
use crate::product_evaluation_journal_v2::ProductEvaluationJournalLimitsV2;
use crate::product_input_codec::InputCodecLimitsV1;
use crate::product_input_journal::ProductInputJournalAnchorV1;
use crate::product_input_journal::ProductInputJournalLimitsV1;
use crate::product_result_codec_io::ResultCodecLimitsV1;

pub(super) fn input_job(
    namespace: Digest32,
    request: &HistoricalProductEvaluationRequestV1<'_>,
    policy: ProductInputRetentionPolicyV1,
) -> Result<Digest32, ProductInputRetentionErrorV1> {
    let product_plan = request.product_plan;
    let candidate_plan = request.candidate_plan;
    let baseline_plan = request.baseline_plan;
    let profile = request.numeric_profile;

    product_plan.validate_integrity()?;
    let candidate_digest = candidate_plan
        .canonical_digest()
        .map_err(ProductEvaluationError::from)?;
    let baseline_digest = baseline_plan
        .canonical_digest()
        .map_err(ProductEvaluationError::from)?;
    if candidate_digest != product_plan.candidate_temporal_plan_digest
        || baseline_digest != product_plan.baseline_temporal_plan_digest
        || candidate_plan.plan_digest != candidate_digest
        || baseline_plan.plan_digest != baseline_digest
        || candidate_plan.objective_digest != product_plan.frozen_plan.objective_digest
        || baseline_plan.objective_digest != product_plan.frozen_plan.objective_digest
        || policy.source_profile.is_zero()
    {
        return Err(ProductInputRetentionErrorV1::Binding(
            "retained execution plan",
        ));
    }
    input_journal_limits(policy.limits)?;
    let frozen = crate::closure::encode_holdout_plan(&product_plan.frozen_plan)
        .map_err(ProductEvaluationError::from)?;
    let mut bytes = b"hepta.intelligence-eval.retained-input-job.v1\0".to_vec();
    bytes.extend_from_slice(profile.input_compute_profile());
    for digest in [
        namespace,
        Digest32::of_bytes(&frozen),
        product_plan.receipt_seal,
        candidate_digest,
        baseline_digest,
        policy.source_profile,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for limit in [
        policy.limits.training_rows,
        policy.limits.evaluation_rows,
        policy.limits.actions_per_row,
        policy.limits.action_cells,
        policy.limits.snapshot_ids,
        policy.limits.future_window_ids,
        policy.limits.encoded_bytes,
    ] {
        let limit =
            u64::try_from(limit).map_err(|_| ProductInputRetentionErrorV1::InvalidPolicy)?;
        bytes.extend_from_slice(&limit.to_be_bytes());
    }
    bytes.extend_from_slice(&policy.limits.max_recorded_compute_attempts.to_be_bytes());
    Ok(Digest32::of_bytes(&bytes))
}

pub(super) fn result_job(
    namespace: Digest32,
    request: &HistoricalProductEvaluationRequestV1<'_>,
    policy: ProductEvaluationRetentionPolicyV2,
) -> Result<Digest32, ProductInputRetentionErrorV1> {
    let product = request.product_plan;
    let candidate = request.candidate_plan;
    let baseline = request.baseline_plan;
    let profile = request.numeric_profile;

    product.validate_integrity()?;
    let candidate_digest = candidate
        .canonical_digest()
        .map_err(ProductEvaluationError::from)?;
    let baseline_digest = baseline
        .canonical_digest()
        .map_err(ProductEvaluationError::from)?;
    if candidate_digest != product.candidate_temporal_plan_digest
        || baseline_digest != product.baseline_temporal_plan_digest
        || candidate.plan_digest != candidate_digest
        || baseline.plan_digest != baseline_digest
        || candidate.objective_digest != product.frozen_plan.objective_digest
        || baseline.objective_digest != product.frozen_plan.objective_digest
        || policy.input.source_profile.is_zero()
    {
        return Err(ProductInputRetentionErrorV1::Binding(
            "retained execution plan",
        ));
    }
    result_journal_limits(policy, product)?;
    let result_limits = result_codec_limits(policy, product)?;
    let frozen = crate::closure::encode_holdout_plan(&product.frozen_plan)
        .map_err(ProductEvaluationError::from)?;
    let mut bytes = b"hepta.intelligence-eval.retained-evaluation-job.v2\0".to_vec();
    bytes.extend_from_slice(profile.result_compute_profile());
    for digest in [
        namespace,
        Digest32::of_bytes(&frozen),
        product.receipt_seal,
        candidate_digest,
        baseline_digest,
        policy.input.source_profile,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    let input = policy.input.limits;
    for limit in [
        input.training_rows,
        input.evaluation_rows,
        input.actions_per_row,
        input.action_cells,
        input.snapshot_ids,
        input.future_window_ids,
        input.encoded_bytes,
        result_limits.max_bytes,
        result_limits.metrics,
        result_limits.evaluation_rows,
        result_limits.snapshot_ids,
        result_limits.future_window_ids,
    ] {
        let limit =
            u64::try_from(limit).map_err(|_| ProductInputRetentionErrorV1::InvalidPolicy)?;
        bytes.extend_from_slice(&limit.to_be_bytes());
    }
    bytes.extend_from_slice(&input.max_recorded_compute_attempts.to_be_bytes());
    Ok(Digest32::of_bytes(&bytes))
}

pub(super) fn input_codec_limits(limits: ProductInputRetentionLimitsV1) -> InputCodecLimitsV1 {
    InputCodecLimitsV1 {
        training_rows: limits.training_rows,
        evaluation_rows: limits.evaluation_rows,
        actions_per_row: limits.actions_per_row,
        action_cells: limits.action_cells,
        snapshot_ids: limits.snapshot_ids,
        future_window_ids: limits.future_window_ids,
        encoded_bytes: limits.encoded_bytes,
    }
}

pub(super) fn input_journal_limits(
    limits: ProductInputRetentionLimitsV1,
) -> Result<ProductInputJournalLimitsV1, ProductInputRetentionErrorV1> {
    let max_input_bytes = input_codec_limits(limits).maximum_encoded_len()?;
    if max_input_bytes > 256 * 1024 * 1024
        || !(1..=1024).contains(&limits.max_recorded_compute_attempts)
    {
        return Err(ProductInputRetentionErrorV1::InvalidPolicy);
    }
    Ok(ProductInputJournalLimitsV1 {
        max_input_bytes,
        max_attempts: limits.max_recorded_compute_attempts,
    })
}

pub(super) fn result_codec_limits(
    policy: ProductEvaluationRetentionPolicyV2,
    product: &LegacyProductEvaluationPlanV1,
) -> Result<ResultCodecLimitsV1, ProductInputRetentionErrorV1> {
    let counts = [
        product.metric_roles.len(),
        product.metric_contracts.len(),
        product.metric_sources.len(),
    ];
    if counts.iter().any(|count| !(1..=128).contains(count)) {
        return Err(ProductInputRetentionErrorV1::InvalidPolicy);
    }
    let limits = ResultCodecLimitsV1 {
        max_bytes: policy.max_result_bytes,
        metrics: counts.into_iter().max().unwrap_or(0),
        evaluation_rows: 16_384,
        snapshot_ids: policy.input.limits.snapshot_ids,
        future_window_ids: policy.input.limits.future_window_ids,
    };
    limits.validate()?;
    // Every final metric is derived from one frozen metric source.
    let mut bound = 3072_usize;
    for (count, width) in [
        (counts[0], 139_usize),
        (counts[1], 140),
        (counts[2], 131),
        (counts[2], 204),
        (limits.snapshot_ids, 130),
        (limits.future_window_ids, 130),
    ] {
        bound = count
            .checked_mul(width)
            .and_then(|part| bound.checked_add(part))
            .ok_or(ProductInputRetentionErrorV1::Capacity)?;
    }
    if bound > limits.max_bytes {
        return Err(ProductInputRetentionErrorV1::Capacity);
    }
    Ok(limits)
}

pub(super) fn result_journal_limits(
    policy: ProductEvaluationRetentionPolicyV2,
    product: &LegacyProductEvaluationPlanV1,
) -> Result<ProductEvaluationJournalLimitsV2, ProductInputRetentionErrorV1> {
    result_codec_limits(policy, product)?;
    let max_input_bytes = input_codec_limits(policy.input.limits).maximum_encoded_len()?;
    let max_attempts = policy.input.limits.max_recorded_compute_attempts;
    if max_input_bytes > 256 * 1024 * 1024 || !(1..=1024).contains(&max_attempts) {
        return Err(ProductInputRetentionErrorV1::InvalidPolicy);
    }
    Ok(ProductEvaluationJournalLimitsV2 {
        max_input_bytes,
        max_result_bytes: policy.max_result_bytes,
        max_attempts,
    })
}

pub(super) fn exact_anchor<A: HoldoutAnchorAuthorityV1>(
    authority: &mut A,
    job: Digest32,
    missing: &'static str,
    invalid: &'static str,
) -> Result<(HoldoutAnchorV1, ProductInputJournalAnchorV1), ProductInputRetentionErrorV1> {
    let acknowledged = authority
        .current_anchor(job)
        .map_err(ProductInputRetentionErrorV1::Authority)?;
    let sequence = acknowledged
        .sequence
        .checked_sub(1)
        .ok_or(ProductInputRetentionErrorV1::Binding(missing))?;
    if acknowledged.head.is_zero() {
        return Err(ProductInputRetentionErrorV1::Binding(invalid));
    }
    Ok((
        acknowledged,
        ProductInputJournalAnchorV1 {
            sequence,
            head: acknowledged.head,
        },
    ))
}
