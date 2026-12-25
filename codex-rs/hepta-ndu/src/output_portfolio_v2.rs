//! Opt-in V2 output portfolios bind each proposal to its source and composition
//! domain. Receipts remain advisory and carry no execution authority. The V1
//! API, its digest contract, and its callers remain unchanged.

#[path = "output_portfolio_v2_digest.rs"]
mod digest;
#[path = "output_portfolio_v2_math.rs"]
mod math;
#[path = "output_portfolio_v2_objective.rs"]
mod objective;
#[path = "output_portfolio_v2_types.rs"]
mod types;
#[path = "output_portfolio_v2_validation.rs"]
mod validation;

use crate::error::NduError;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use digest::digest_selection;
use math::adjusted_score;
use math::covariance_positive_gain_weight;
use math::efficient_frontier_from_canonical;
use math::min_q32;
use math::quadratic_risk;
use math::respects_portfolio_budgets;
use math::scalar_risk;
use math::scalar_risk_unweighted;
use math::standalone_risks;
use math::weighted_sum;
use validation::canonical_candidates;
use validation::canonical_covariance;
use validation::ensure_no_change_covariance;
use validation::validate_budget;
use validation::validate_covariance;

pub use objective::OutputPortfolioObjectiveCandidateV2;
pub use objective::output_objective_bound_efficient_frontier_v2;
pub use objective::select_objective_bound_portfolio_v2;
pub use objective::verify_objective_bound_portfolio_receipt_v2;

pub use types::OutputPortfolioAllocationV2;
pub use types::OutputPortfolioBudgetV2;
pub use types::OutputPortfolioCandidateV2;
pub use types::OutputPortfolioContextV2;
pub use types::OutputPortfolioDispositionV2;
pub use types::OutputPortfolioFrontierPointV2;
pub use types::OutputPortfolioSelectionReceiptV2;
pub use types::OutputProtocolV2;
pub use types::SemanticRiskEstimateV2;

const MAX_PORTFOLIO_CANDIDATES: usize = 128;
const MAX_FRONTIER_POINTS: usize = 128;

/// Deterministically selects a bounded, covariance-aware advisory portfolio.
/// Greedy ordering and one-dimensional quadratic steps are not a global
/// QP/MPC optimum or a closed-form Merton solution. The hard quadratic risk
/// uses the current exact i128 accumulation with one ties-even rounding.
pub fn select_output_portfolio_v2(
    context: &OutputPortfolioContextV2,
    budget: &OutputPortfolioBudgetV2,
    candidates: &[OutputPortfolioCandidateV2],
) -> Result<OutputPortfolioSelectionReceiptV2, NduError> {
    let original_candidates = candidates;
    let candidates = canonical_candidates(context, original_candidates)?;
    let covariance = canonical_covariance(context, original_candidates, &candidates)?;
    validate_budget(budget)?;
    let count = candidates.len();
    validate_covariance(&covariance, count)?;
    let baseline = candidates
        .iter()
        .position(|candidate| candidate.is_no_change)
        .ok_or(NduError::MissingAbstainCandidate)?;
    ensure_no_change_covariance(&covariance, count, baseline)?;
    let mut risks = Vec::with_capacity(count);
    let mut scores = Vec::with_capacity(count);
    for candidate in &candidates {
        // Hard semantic risk is not an optimization preference: callers can
        // lower risk_aversion (or an individual loss price) to zero, but must
        // not thereby disable the independently specified risk_budget.
        // Keep the receipt, frontier, and hard bound in the same raw units.
        let hard_risk = scalar_risk_unweighted(&candidate.risk)?;
        let priced_risk = scalar_risk(&candidate.risk, budget)?;
        let score = adjusted_score(candidate, priced_risk, budget)?;
        risks.push(hard_risk);
        scores.push(score);
    }
    let mut order: Vec<usize> = (0..count).filter(|index| *index != baseline).collect();
    order.sort_by(|left, right| {
        scores[*right].cmp(&scores[*left]).then_with(|| {
            candidates[*left]
                .candidate_id
                .cmp(&candidates[*right].candidate_id)
        })
    });
    let mut weights = vec![FixedQ32::ZERO; count];
    let mut remaining = FixedQ32::ONE;
    let mut selected = 0_usize;
    // One advisory allocation can only describe one output protocol. A
    // shared FeatureSnapshot does not make logits, flow velocities, audio,
    // video, and discrete unmask plans composable with one another.
    let mut selected_protocol: Option<OutputProtocolV2> = None;
    let mut selected_domain: Option<Digest32> = None;
    for index in order {
        if selected >= budget.max_selected || remaining == FixedQ32::ZERO {
            break;
        }
        // A negative standalone score can still be a useful hedge against an
        // already admitted direction with negative semantic covariance. Let
        // covariance_positive_gain_weight decide the actual marginal gain;
        // an isolated negative-score direction still returns zero weight.
        // A hard-zero risk budget must admit only genuinely zero-risk
        // directions. Q32 ties-to-even rounding can otherwise truncate a
        // positive linear or quadratic loss to zero at a fractional weight,
        // allowing a risk-bearing Cell while claiming zero total risk.
        // Be conservative even when two directions might hedge each other:
        // this advisory selector has no authenticated hedge proof.
        if budget.risk_budget == FixedQ32::ZERO
            && (risks[index] > FixedQ32::ZERO || covariance[index * count + index] > FixedQ32::ZERO)
        {
            continue;
        }
        // Hard-zero resource/latency budgets also require exact zero cost.
        // Multiplication by a fractional Q32 weight can round one positive
        // least-significant cost unit to zero, despite real resource use.
        if (budget.resource_budget == FixedQ32::ZERO
            && candidates[index].resource_cost > FixedQ32::ZERO)
            || (budget.latency_budget == FixedQ32::ZERO
                && candidates[index].latency_cost > FixedQ32::ZERO)
        {
            continue;
        }
        if selected_protocol.is_some_and(|protocol| protocol != candidates[index].protocol)
            || selected_domain
                .is_some_and(|domain| domain != candidates[index].composition_domain_digest)
        {
            continue;
        }
        if candidates[index].protocol.requires_whole_candidate()
            && (remaining != FixedQ32::ONE || selected != 0)
        {
            continue;
        }
        let mut weight = if candidates[index].protocol.requires_whole_candidate() {
            remaining
        } else {
            min_q32(candidates[index].weight_cap, remaining)
        };
        if weight <= FixedQ32::ZERO {
            continue;
        }
        // A fractional Cell direction leaves a nonzero NoChange remainder.
        // It must be represented explicitly within max_selected.
        if selected + 1 + usize::from(weight < remaining) > budget.max_selected {
            continue;
        }
        weights[index] = weight;
        if !respects_portfolio_budgets(&weights, &candidates, &risks, &covariance, budget)? {
            if candidates[index].protocol.requires_whole_candidate() {
                // Tool actions and discrete unmask plans are atomic.
                weights[index] = FixedQ32::ZERO;
                continue;
            }
            // The previously admitted portfolio (without this direction) is
            // feasible. With nonnegative costs and PSD covariance, feasible
            // nonnegative weights form an interval starting at zero. A Q32
            // binary search finds its greatest representable endpoint.
            let mut low = 0_i64;
            let mut high = weight.raw();
            while low < high {
                let midpoint = low + (high - low + 1) / 2;
                weights[index] = FixedQ32::from_raw(midpoint);
                if respects_portfolio_budgets(&weights, &candidates, &risks, &covariance, budget)? {
                    low = midpoint;
                } else {
                    high = midpoint - 1;
                }
            }
            weight = FixedQ32::from_raw(low);
            weights[index] = weight;
            if weight == FixedQ32::ZERO
                || selected + 1 + usize::from(weight < remaining) > budget.max_selected
            {
                weights[index] = FixedQ32::ZERO;
                continue;
            }
        }
        // Static candidate scores omit the correlation between previously
        // accepted directions.  Only admit a step when its covariance-priced
        // *marginal* gain is positive. Continuous directions may shrink to
        // their one-dimensional optimum; discrete tool/unmask plans are atomic.
        weight = covariance_positive_gain_weight(
            index,
            weight,
            &weights,
            &scores,
            &covariance,
            budget.risk_aversion,
            budget.switch_penalty,
            candidates[index].protocol.requires_whole_candidate(),
        )?;
        weights[index] = weight;
        if weight == FixedQ32::ZERO
            || selected + 1 + usize::from(weight < remaining) > budget.max_selected
        {
            weights[index] = FixedQ32::ZERO;
            continue;
        }
        // Reducing a coordinate from a feasible endpoint must retain the
        // hard limits, including the separately enforced unweighted risk cap.
        if !respects_portfolio_budgets(&weights, &candidates, &risks, &covariance, budget)? {
            return Err(NduError::InvalidSolverReceipt(
                "covariance-aware selection budget",
            ));
        }
        remaining = remaining
            .checked_sub(weight)
            .map_err(|_| NduError::Arithmetic)?;
        selected += 1;
        selected_protocol = Some(candidates[index].protocol);
        selected_domain = Some(candidates[index].composition_domain_digest);
        if candidates[index].protocol.requires_whole_candidate() {
            break;
        }
    }
    weights[baseline] = remaining;
    let total_risk = quadratic_risk(&weights, &risks, &covariance)?;
    let total_resource = weighted_sum(&weights, &candidates, |candidate| candidate.resource_cost)?;
    let total_latency = weighted_sum(&weights, &candidates, |candidate| candidate.latency_cost)?;
    let total_utility = weighted_sum(&weights, &candidates, |candidate| candidate.utility_delta)?;
    let allocations = candidates
        .iter()
        .enumerate()
        .filter(|(index, _)| weights[*index] > FixedQ32::ZERO)
        .map(|(index, candidate)| OutputPortfolioAllocationV2 {
            candidate_id: candidate.candidate_id.clone(),
            protocol: candidate.protocol,
            weight: weights[index],
            adjusted_score: scores[index],
        })
        .collect::<Vec<_>>();
    let disposition = if allocations.len() == 1
        && allocations[0].candidate_id == candidates[baseline].candidate_id
    {
        OutputPortfolioDispositionV2::NoChange
    } else {
        OutputPortfolioDispositionV2::AdvisorySelection
    };
    // A full-weight single candidate carries its covariance diagonal as
    // well as its linear semantic loss. Do not display an understated frontier.
    let frontier_risks = standalone_risks(&risks, &covariance)?;
    let frontier = efficient_frontier_from_canonical(&candidates, &frontier_risks);
    // Hash exactly the fields emitted to independent observers. A digest of
    // internal solver variables alone cannot attest an altered public receipt.
    let mut receipt = OutputPortfolioSelectionReceiptV2 {
        objective_digest: context.objective_digest,
        generation: context.generation,
        encoder_digest: context.encoder_digest,
        snapshot_digest: context.snapshot_digest,
        disposition,
        allocations,
        frontier,
        total_utility,
        total_risk,
        total_resource,
        total_latency,
        selection_digest: Digest32::ZERO,
    };
    receipt.selection_digest =
        digest_selection(context, budget, &candidates, &covariance, &receipt);
    Ok(receipt)
}

/// Replays a portfolio decision from its exact immutable inputs and rejects
/// mutated or detached advisory receipts. This is a local consistency check,
/// NOT a signature verifier, fresh future-window attestation, or an execution
/// grant. Control must still enforce independent authority and final-use.
pub fn verify_output_portfolio_receipt_v2(
    context: &OutputPortfolioContextV2,
    budget: &OutputPortfolioBudgetV2,
    candidates: &[OutputPortfolioCandidateV2],
    receipt: &OutputPortfolioSelectionReceiptV2,
) -> Result<(), NduError> {
    let expected = select_output_portfolio_v2(context, budget, candidates)?;
    if &expected != receipt {
        return Err(NduError::InvalidSolverReceipt("portfolio receipt replay"));
    }
    Ok(())
}

/// Returns nondominated *single-candidate* points using utility↑, risk↓ and
/// resource↓. The standalone risk includes covariance on the diagonal; these
/// points are not a mixed-portfolio efficient frontier.
pub fn output_efficient_frontier_v2(
    context: &OutputPortfolioContextV2,
    candidates: &[OutputPortfolioCandidateV2],
) -> Result<Vec<OutputPortfolioFrontierPointV2>, NduError> {
    let original_candidates = candidates;
    let canonical = canonical_candidates(context, original_candidates)?;
    let covariance = canonical_covariance(context, original_candidates, &canonical)?;
    let risks = canonical
        .iter()
        .map(|candidate| scalar_risk_unweighted(&candidate.risk))
        .collect::<Result<Vec<_>, _>>()?;
    validate_covariance(&covariance, canonical.len())?;
    let baseline = canonical
        .iter()
        .position(|candidate| candidate.is_no_change)
        .ok_or(NduError::MissingAbstainCandidate)?;
    ensure_no_change_covariance(&covariance, canonical.len(), baseline)?;
    let standalone = standalone_risks(&risks, &covariance)?;
    Ok(efficient_frontier_from_canonical(&canonical, &standalone))
}

#[cfg(test)]
#[path = "output_portfolio_v2_tests.rs"]
mod tests;
