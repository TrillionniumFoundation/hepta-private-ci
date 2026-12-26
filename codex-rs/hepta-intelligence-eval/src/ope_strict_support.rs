//! Explicit strict-support OPE profile, preserving original Q64 SNIPS and Q80 gates.
//! The default estimator keeps its existing numeric identity.

use std::collections::BTreeSet;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use crate::propensity_support::Accumulator as PropensitySupport;
use crate::propensity_support::SupportError;
use crate::push_id;
use super::MAX_ACTIONS;
use super::MAX_ROWS;
use super::OpeError;
use super::OpeEstimate;
use super::OpePlan;
use super::OpeRow;
use super::SCALE;
use super::checked_add;
use super::fixed;
use super::round_ratio;
use super::scaled_ratio;

/// Compute IPS, SNIPS, DR, ESS and maximum weight without selecting a policy.
///
/// Rewards and predictions are normalized to [0, 1]. All fixed-point division
/// rounds to nearest, ties to even. Weights are not silently clipped. Pending
/// outcomes and unsupported actions are rejected rather than converted to zero.
/// SNIPS retains Q64 weight/outcome products until its final division, so
/// normalizing tiny supported weights cannot amplify per-row reward rounding.
/// An additional Q80 outward bound certifies the supplied probability-ratio ESS.
/// InsufficientSupport also covers a floor unresolved at that fixed precision.
pub fn estimate_ope(plan: &OpePlan, rows: &[OpeRow]) -> Result<OpeEstimate, OpeError> {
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
        let (weight, weighted_product, dr, row_digest) = estimate_row(plan, row)?;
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
    if ess.floor < i128::from(plan.minimum_ess.raw()) {
        return Err(OpeError::InsufficientSupport);
    }
    if !support
        .certifies(i128::from(plan.minimum_ess.raw()))
        .map_err(map_propensity_error)?
    {
        return Err(OpeError::InsufficientSupport);
    }
    let count = i128::try_from(rows.len()).map_err(|_| OpeError::Arithmetic)?;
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

pub(super) fn estimate_row(plan: &OpePlan, row: &OpeRow) -> Result<(i128, i128, i128, Digest32), OpeError> {
    if !row.complete_candidates {
        return Err(OpeError::IncompleteCandidates);
    }
    if row.actions.is_empty() || row.actions.len() > MAX_ACTIONS {
        return Err(OpeError::ActionLimit);
    }
    let outcome = row.finalized_outcome.ok_or(OpeError::PendingOutcome)?;
    if row.outcome_observed_at > plan.outcome_watermark {
        return Err(OpeError::OutcomeAfterWatermark);
    }
    if row.outcome_evidence.is_zero() || row.outcome_model_evidence.is_zero() {
        return Err(OpeError::MissingEvidence);
    }
    if !(FixedQ32::ZERO..=FixedQ32::ONE).contains(&outcome) {
        return Err(OpeError::InvalidOutcome);
    }
    let mut actions: Vec<_> = row.actions.iter().collect();
    actions.sort_by(|left, right| left.action_id.cmp(&right.action_id));
    let mut seen = BTreeSet::new();
    let mut behavior_sum = 0_i128;
    let mut evaluation_sum = 0_i128;
    let mut direct_sum = 0_i128;
    let mut chosen = None;
    let mut bytes = b"hepta.ope.row.v1".to_vec();
    push_id(&mut bytes, &row.decision_id);
    push_id(&mut bytes, &row.chosen_action);
    bytes.extend_from_slice(&outcome.raw().to_be_bytes());
    bytes.extend_from_slice(&row.outcome_observed_at.to_be_bytes());
    bytes.extend_from_slice(row.outcome_evidence.as_array());
    bytes.extend_from_slice(row.outcome_model_evidence.as_array());
    for action in actions {
        if !seen.insert(&action.action_id) {
            return Err(OpeError::DuplicateAction);
        }
        let behavior = i128::from(action.behavior_probability.raw());
        let evaluation = i128::from(action.evaluation_probability.raw());
        if evaluation > 0 && behavior == 0 {
            return Err(OpeError::UnsupportedAction);
        }
        if !(FixedQ32::ZERO..=FixedQ32::ONE).contains(&action.predicted_outcome) {
            return Err(OpeError::InvalidOutcome);
        }
        behavior_sum += behavior;
        evaluation_sum += evaluation;
        direct_sum += evaluation * i128::from(action.predicted_outcome.raw());
        if action.action_id == row.chosen_action {
            chosen = Some(action);
        }
        push_id(&mut bytes, &action.action_id);
        bytes.extend_from_slice(&action.behavior_probability.raw().to_be_bytes());
        bytes.extend_from_slice(&action.evaluation_probability.raw().to_be_bytes());
        bytes.extend_from_slice(&action.predicted_outcome.raw().to_be_bytes());
    }
    if (behavior_sum - SCALE).abs() > 1 || (evaluation_sum - SCALE).abs() > 1 {
        return Err(OpeError::InvalidDistribution);
    }
    let chosen = chosen.ok_or(OpeError::UnknownChosenAction)?;
    let behavior = i128::from(chosen.behavior_probability.raw());
    if behavior == 0 {
        return Err(OpeError::UnsupportedAction);
    }
    let weighted_evaluation = i128::from(chosen.evaluation_probability.raw())
        .checked_mul(SCALE)
        .ok_or(OpeError::Arithmetic)?;
    let weight_limit = behavior
        .checked_mul(i128::from(plan.maximum_weight.raw()))
        .ok_or(OpeError::Arithmetic)?;
    // Compare the exact ratio before Q32 rounding can hide a ceiling breach.
    if weighted_evaluation > weight_limit {
        return Err(OpeError::WeightLimit);
    }
    let weight = round_ratio(weighted_evaluation, behavior)?;
    // Q64 is required by SNIPS; the caller retains the original Q32 IPS rule.
    let weighted_product = weight
        .checked_mul(i128::from(outcome.raw()))
        .ok_or(OpeError::Arithmetic)?;
    let residual = i128::from(outcome.raw()) - i128::from(chosen.predicted_outcome.raw());
    let dr = checked_add(
        round_ratio(direct_sum, SCALE)?,
        round_ratio(weight * residual, SCALE)?,
    )?;
    Ok((weight, weighted_product, dr, Digest32::of_bytes(&bytes)))
}

fn map_propensity_error(error: SupportError) -> OpeError {
    match error {
        SupportError::Arithmetic => OpeError::Arithmetic,
        SupportError::WeightLimit => OpeError::WeightLimit,
        SupportError::NumericResolution => OpeError::InsufficientSupport,
    }
}

