//! Explicit original StrictSupportV3 profile. The default V1 entry and its
//! evidence domain remain unchanged. This adds the original Q64 SNIPS result
//! and Q80 supplied-propensity support gates; it grants no source authority.

use super::*;
use crate::propensity_support::Accumulator as PropensitySupport;
use crate::propensity_support::SupportError;

/// Compute the versioned strict-support estimate without changing a V1 receipt.
/// All current row validation and exact-ceiling guards remain required.
pub fn estimate_ope_strict_support_v3(
    plan: &OpePlan,
    rows: &[OpeRow],
) -> Result<OpeEstimate, OpeError> {
    if plan.plan_digest.is_zero()
        || plan.minimum_rows == 0
        || plan.minimum_rows > MAX_ROWS
        || plan.minimum_ess <= FixedQ32::ZERO
        || plan.maximum_weight <= FixedQ32::ZERO
        || i128::from(plan.maximum_weight.raw()) > 50 * SCALE
    {
        return Err(OpeError::InvalidPlan);
    }
    if rows.len() > MAX_ROWS {
        return Err(OpeError::RowLimit);
    }
    if rows.len() < plan.minimum_rows {
        return Err(OpeError::InsufficientRows);
    }
    let count = i128::try_from(rows.len()).map_err(|_| OpeError::Arithmetic)?;
    let minimum_ess = i128::from(plan.minimum_ess.raw());
    let requires_uniform_ratios = minimum_ess == count * SCALE;
    let mut first_ratio = None;
    let mut uniform_ratios = true;
    let mut ordered: Vec<_> = rows.iter().collect();
    ordered.sort_by(|left, right| left.decision_id.cmp(&right.decision_id));
    let mut prior = None;
    let mut weight_sum = 0_i128;
    let mut weight_square_sum = 0_i128;
    let mut weighted_outcome_sum = 0_i128;
    let mut weighted_product_sum = 0_i128;
    let mut dr_sum = 0_i128;
    let mut max_weight = 0_i128;
    let mut support = PropensitySupport::new();
    let mut digest_bytes = b"hepta.ope.point-estimate.v3".to_vec();
    digest_bytes.extend_from_slice(plan.plan_digest.as_array());
    digest_bytes.extend_from_slice(&plan.outcome_watermark.to_be_bytes());
    digest_bytes.extend_from_slice(
        &u64::try_from(plan.minimum_rows)
            .map_err(|_| OpeError::Arithmetic)?
            .to_be_bytes(),
    );
    digest_bytes.extend_from_slice(&plan.minimum_ess.raw().to_be_bytes());
    digest_bytes.extend_from_slice(&plan.maximum_weight.raw().to_be_bytes());
    // Hash each row separately so retained receipt input is O(n), not O(n*k).
    for row in ordered {
        if prior == Some(&row.decision_id) {
            return Err(OpeError::DuplicateDecision);
        }
        prior = Some(&row.decision_id);
        let estimate = estimate_row(plan, row)?;
        if requires_uniform_ratios {
            let first = first_ratio.get_or_insert(estimate.propensity);
            uniform_ratios &= estimate.propensity.same_positive_ratio(*first);
        }
        let weight = estimate.weight;
        let weighted_product = weight
            .checked_mul(i128::from(
                row.finalized_outcome.ok_or(OpeError::PendingOutcome)?.raw(),
            ))
            .ok_or(OpeError::Arithmetic)?;
        let dr = estimate.doubly_robust;
        let row_digest = estimate.digest;
        let chosen = row
            .actions
            .iter()
            .find(|action| action.action_id == row.chosen_action)
            .ok_or(OpeError::UnknownChosenAction)?;
        support
            .add_one_step(
                chosen.behavior_probability.raw(),
                chosen.evaluation_probability.raw(),
                plan.maximum_weight.raw(),
            )
            .map_err(map_propensity_error)?;
        weight_sum = checked_add(weight_sum, weight)?;
        weight_square_sum = checked_add(
            weight_square_sum,
            weight.checked_mul(weight).ok_or(OpeError::Arithmetic)?,
        )?;
        // Preserve the existing per-row IPS rounding; SNIPS rounds only once.
        weighted_outcome_sum =
            checked_add(weighted_outcome_sum, round_ratio(weighted_product, SCALE)?)?;
        weighted_product_sum = checked_add(weighted_product_sum, weighted_product)?;
        dr_sum = checked_add(dr_sum, dr)?;
        max_weight = max_weight.max(weight);
        digest_bytes.extend_from_slice(row_digest.as_array());
    }
    if weight_sum == 0 || weight_square_sum == 0 {
        return Err(OpeError::InsufficientSupport);
    }
    let ess = scaled_ratio(
        weight_sum
            .checked_mul(weight_sum)
            .ok_or(OpeError::Arithmetic)?,
        weight_square_sum,
    )?;
    // A rounded report must not admit an exact ratio below the support floor.
    if ess.floor < minimum_ess || !uniform_ratios {
        return Err(OpeError::InsufficientSupport);
    }
    if !support
        .certifies(i128::from(plan.minimum_ess.raw()))
        .map_err(map_propensity_error)?
    {
        return Err(OpeError::InsufficientSupport);
    }
    let ips = fixed(round_ratio(weighted_outcome_sum, count)?)?;
    let snips = fixed(round_ratio(weighted_product_sum, weight_sum)?)?;
    let doubly_robust = fixed(round_ratio(dr_sum, count)?)?;
    let effective_sample_size = fixed(ess.rounded)?;
    let maximum_observed_weight = fixed(max_weight)?;
    for value in [
        ips,
        snips,
        doubly_robust,
        effective_sample_size,
        maximum_observed_weight,
    ] {
        digest_bytes.extend_from_slice(&value.raw().to_be_bytes());
    }
    Ok(OpeEstimate {
        rows: rows.len(),
        ips,
        snips,
        doubly_robust,
        effective_sample_size,
        maximum_observed_weight,
        evidence_digest: Digest32::of_bytes(&digest_bytes),
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn map_propensity_error(error: SupportError) -> OpeError {
    match error {
        SupportError::Arithmetic => OpeError::Arithmetic,
        SupportError::WeightLimit => OpeError::WeightLimit,
        SupportError::NumericResolution => OpeError::InsufficientSupport,
    }
}
