use super::MAX_FRONTIER_POINTS;
use super::types::OutputPortfolioBudgetV2;
use super::types::OutputPortfolioCandidateV2;
use super::types::OutputPortfolioFrontierPointV2;
use super::types::SemanticRiskEstimateV2;
use crate::error::NduError;
use crate::fixed::mul_q32_ties_even;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;

/// Maximizes the one-dimensional incremental expected gain for one proposed
/// direction while preserving the already accepted weights. The linear score
/// prices the individual semantic risk and resource costs; the covariance
/// penalty belongs to the full portfolio and must not be omitted here.
///
/// A negative or zero marginal gain is rejected in favor of the remaining
/// NoChange allocation. Atomic protocols cannot be resized to manufacture
/// a seemingly feasible fractional tool effect.
pub(super) fn covariance_positive_gain_weight(
    index: usize,
    maximum: FixedQ32,
    weights: &[FixedQ32],
    scores: &[FixedQ32],
    covariance: &[FixedQ32],
    budget: &OutputPortfolioBudgetV2,
    atomic: bool,
) -> Result<FixedQ32, NduError> {
    let risk_aversion = budget.risk_aversion;
    let switch_penalty = budget.switch_penalty;
    let count = weights.len();
    let diagonal = covariance[index * count + index];
    let mut cross = FixedQ32::ZERO;
    for (other, weight) in weights.iter().enumerate() {
        if other != index && *weight != FixedQ32::ZERO {
            cross = cross
                .checked_add(mul_q32_ties_even(
                    *weight,
                    covariance[index * count + other],
                )?)
                .map_err(|_| NduError::Arithmetic)?;
        }
    }
    let twice_cross = cross.checked_add(cross).map_err(|_| NduError::Arithmetic)?;
    // Ranking conservatively subtracts the switch cost, but optimization
    // must price that cost once per admitted direction, not per Q32 weight.
    let gross_score = scores[index]
        .checked_add(switch_penalty)
        .map_err(|_| NduError::Arithmetic)?;
    let slope = gross_score
        .checked_sub(mul_q32_ties_even(twice_cross, risk_aversion)?)
        .map_err(|_| NduError::Arithmetic)?;
    if slope <= FixedQ32::ZERO {
        return Ok(FixedQ32::ZERO);
    }
    let twice_diagonal = diagonal
        .checked_add(diagonal)
        .map_err(|_| NduError::Arithmetic)?;
    let curvature = mul_q32_ties_even(twice_diagonal, risk_aversion)?;
    let mut proposed = maximum;
    if !atomic && curvature > FixedQ32::ZERO && slope < mul_q32_ties_even(curvature, maximum)? {
        proposed = min_q32(
            maximum,
            slope
                .checked_div(curvature)
                .map_err(|_| NduError::Arithmetic)?,
        );
    }
    if proposed == FixedQ32::ZERO {
        return Ok(FixedQ32::ZERO);
    }
    // Rounding in Q32 can change the stationary point by a raw unit. Confirm
    // that the exact proposed weight strictly improves over doing nothing.
    let linear = mul_q32_ties_even(proposed, gross_score)?;
    let squared = mul_q32_ties_even(proposed, proposed)?;
    let quadratic_diagonal = mul_q32_ties_even(squared, diagonal)?;
    let quadratic_cross = mul_q32_ties_even(proposed, twice_cross)?;
    let covariance_delta = quadratic_diagonal
        .checked_add(quadratic_cross)
        .map_err(|_| NduError::Arithmetic)?;
    let priced_covariance = mul_q32_ties_even(covariance_delta, risk_aversion)?;
    let gain = linear
        .checked_sub(priced_covariance)
        .map_err(|_| NduError::Arithmetic)?
        .checked_sub(switch_penalty)
        .map_err(|_| NduError::Arithmetic)?;
    if gain <= FixedQ32::ZERO {
        Ok(FixedQ32::ZERO)
    } else {
        Ok(proposed)
    }
}

pub(super) fn zero_risk(future_window_digest: Digest32) -> SemanticRiskEstimateV2 {
    SemanticRiskEstimateV2 {
        future_window_digest,
        mean_loss: FixedQ32::ZERO,
        cvar_loss: FixedQ32::ZERO,
        failure_probability: ProbabilityQ32::ZERO,
        cross_modal_inconsistency: FixedQ32::ZERO,
    }
}

pub(super) fn scalar_risk(
    risk: &SemanticRiskEstimateV2,
    budget: &OutputPortfolioBudgetV2,
) -> Result<FixedQ32, NduError> {
    let failure = FixedQ32::from_raw(
        i64::try_from(risk.failure_probability.raw()).map_err(|_| NduError::Arithmetic)?,
    );
    let cvar = mul_q32_ties_even(risk.cvar_loss, budget.cvar_aversion)?;
    let failure = mul_q32_ties_even(failure, budget.failure_aversion)?;
    let inconsistency = mul_q32_ties_even(
        risk.cross_modal_inconsistency,
        budget.inconsistency_aversion,
    )?;
    let weighted = risk
        .mean_loss
        .checked_add(cvar)
        .map_err(|_| NduError::Arithmetic)?
        .checked_add(failure)
        .map_err(|_| NduError::Arithmetic)?
        .checked_add(inconsistency)
        .map_err(|_| NduError::Arithmetic)?;
    mul_q32_ties_even(weighted, budget.risk_aversion)
}

pub(super) fn scalar_risk_unweighted(risk: &SemanticRiskEstimateV2) -> Result<FixedQ32, NduError> {
    let failure = FixedQ32::from_raw(
        i64::try_from(risk.failure_probability.raw()).map_err(|_| NduError::Arithmetic)?,
    );
    risk.mean_loss
        .checked_add(risk.cvar_loss)
        .map_err(|_| NduError::Arithmetic)?
        .checked_add(failure)
        .map_err(|_| NduError::Arithmetic)?
        .checked_add(risk.cross_modal_inconsistency)
        .map_err(|_| NduError::Arithmetic)
}

pub(super) fn adjusted_score(
    candidate: &OutputPortfolioCandidateV2,
    risk: FixedQ32,
    budget: &OutputPortfolioBudgetV2,
) -> Result<FixedQ32, NduError> {
    let resource = mul_q32_ties_even(candidate.resource_cost, budget.resource_price)?;
    let latency = mul_q32_ties_even(candidate.latency_cost, budget.latency_price)?;
    candidate
        .utility_delta
        .checked_sub(risk)
        .map_err(|_| NduError::Arithmetic)?
        .checked_sub(resource)
        .map_err(|_| NduError::Arithmetic)?
        .checked_sub(latency)
        .map_err(|_| NduError::Arithmetic)?
        .checked_sub(if candidate.is_no_change {
            FixedQ32::ZERO
        } else {
            budget.switch_penalty
        })
        .map_err(|_| NduError::Arithmetic)
}

pub(super) fn weighted_sum(
    weights: &[FixedQ32],
    candidates: &[OutputPortfolioCandidateV2],
    value: impl Fn(&OutputPortfolioCandidateV2) -> FixedQ32,
) -> Result<FixedQ32, NduError> {
    let mut total = FixedQ32::ZERO;
    for (weight, candidate) in weights.iter().zip(candidates) {
        total = total
            .checked_add(mul_q32_ties_even(*weight, value(candidate))?)
            .map_err(|_| NduError::Arithmetic)?;
    }
    Ok(total)
}

/// Enforces hard limits using the *portfolio* covariance, not a Cell's
/// stand-alone score. All arithmetic is checked and failures deny selection.
pub(super) fn respects_portfolio_budgets(
    weights: &[FixedQ32],
    candidates: &[OutputPortfolioCandidateV2],
    risks: &[FixedQ32],
    covariance: &[FixedQ32],
    budget: &OutputPortfolioBudgetV2,
) -> Result<bool, NduError> {
    let resource = weighted_sum(weights, candidates, |candidate| candidate.resource_cost)?;
    let latency = weighted_sum(weights, candidates, |candidate| candidate.latency_cost)?;
    let risk = quadratic_risk(weights, risks, covariance)?;
    Ok(resource <= budget.resource_budget
        && latency <= budget.latency_budget
        && risk <= budget.risk_budget)
}

// Preserve the current accumulation and rounding body verbatim.
pub(super) fn quadratic_risk(
    weights: &[FixedQ32],
    risks: &[FixedQ32],
    covariance: &[FixedQ32],
) -> Result<FixedQ32, NduError> {
    let count = weights.len();
    let mut linear = FixedQ32::ZERO;
    let mut quadratic = 0_i128;
    for (index, weight) in weights.iter().enumerate() {
        linear = linear
            .checked_add(mul_q32_ties_even(*weight, risks[index])?)
            .map_err(|_| NduError::Arithmetic)?;
        for (other, other_weight) in weights.iter().enumerate() {
            // Weights are nonnegative and sum to at most one, so the sum of
            // their pair products is at most 2^64 in raw units. Even with the
            // largest supported covariance, the full accumulation fits i128.
            let pair = i128::from(weight.raw()) * i128::from(other_weight.raw());
            quadratic += pair * i128::from(covariance[index * count + other].raw());
        }
    }
    // Diagonal dominance makes the exact quadratic term nonnegative. Round
    // once: rounding signed cross terms separately can understate risk.
    const SCALE: u128 = 1 << 64;
    let quadratic = u128::try_from(quadratic).map_err(|_| NduError::Arithmetic)?;
    let quotient = quadratic / SCALE;
    let remainder = quadratic % SCALE;
    let rounded = quotient
        + u128::from(remainder > SCALE / 2 || (remainder == SCALE / 2 && quotient % 2 == 1));
    linear
        .checked_add(FixedQ32::from_raw(
            i64::try_from(rounded).map_err(|_| NduError::Arithmetic)?,
        ))
        .map_err(|_| NduError::Arithmetic)
}

pub(super) fn min_q32(left: FixedQ32, right: FixedQ32) -> FixedQ32 {
    if left < right { left } else { right }
}

/// Standalone exposure has unit weight, so its Q32 quadratic term is the
/// covariance diagonal. Checked arithmetic must deny overflowing risk values.
pub(super) fn standalone_risks(
    risks: &[FixedQ32],
    covariance: &[FixedQ32],
) -> Result<Vec<FixedQ32>, NduError> {
    let count = risks.len();
    (0..count)
        .map(|index| {
            risks[index]
                .checked_add(covariance[index * count + index])
                .map_err(|_| NduError::Arithmetic)
        })
        .collect()
}

pub(super) fn efficient_frontier_from_canonical(
    candidates: &[OutputPortfolioCandidateV2],
    risks: &[FixedQ32],
) -> Vec<OutputPortfolioFrontierPointV2> {
    let mut points = Vec::new();
    for (index, candidate) in candidates.iter().enumerate() {
        let dominated = candidates.iter().enumerate().any(|(other_index, other)| {
            other_index != index
                && other.utility_delta >= candidate.utility_delta
                && risks[other_index] <= risks[index]
                && other.resource_cost <= candidate.resource_cost
                && (other.utility_delta > candidate.utility_delta
                    || risks[other_index] < risks[index]
                    || other.resource_cost < candidate.resource_cost)
        });
        if !dominated {
            points.push(OutputPortfolioFrontierPointV2 {
                candidate_id: candidate.candidate_id.clone(),
                utility_delta: candidate.utility_delta,
                semantic_risk: risks[index],
                resource_cost: candidate.resource_cost,
            });
        }
    }
    points.sort_by(|left, right| {
        left.semantic_risk
            .cmp(&right.semantic_risk)
            .then_with(|| right.utility_delta.cmp(&left.utility_delta))
            .then_with(|| left.candidate_id.cmp(&right.candidate_id))
    });
    points.truncate(MAX_FRONTIER_POINTS);
    points
}
