use crate::error::NduError;
use crate::fixed::mul_q32_ties_even;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
const MAX_PORTFOLIO_CANDIDATES: usize = 128;
const MAX_FRONTIER_POINTS: usize = 128;
const Q32_SCALE: u128 = 1 << 32;
const Q64_SCALE: u128 = Q32_SCALE * Q32_SCALE;
use crate::output_portfolio_types::*;
/// Deterministically selects a bounded, covariance-aware advisory portfolio.
/// Greedy ordering and one-dimensional quadratic steps are not a global
/// QP/MPC optimum or a closed-form Merton solution.
pub fn select_output_portfolio_v1(
    context: &OutputPortfolioContextV1,
    budget: &OutputPortfolioBudgetV1,
    candidates: &[OutputPortfolioCandidateV1],
) -> Result<OutputPortfolioSelectionReceiptV1, NduError> {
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
    let mut selected_protocol: Option<OutputProtocolV1> = None;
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
            CovariancePortfolioState {
                weights: &weights,
                scores: &scores,
                covariance: &covariance,
            },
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
    let total_resource = round_portfolio_metric(
        weighted_cost_raw(&weights, candidates.iter().map(|c| c.resource_cost)),
        Q32_SCALE,
    )?;
    let total_latency = round_portfolio_metric(
        weighted_cost_raw(&weights, candidates.iter().map(|c| c.latency_cost)),
        Q32_SCALE,
    )?;
    let total_utility = weighted_sum(&weights, &candidates, |candidate| candidate.utility_delta)?;
    let allocations = candidates
        .iter()
        .enumerate()
        .filter(|(index, _)| weights[*index] > FixedQ32::ZERO)
        .map(|(index, candidate)| OutputPortfolioAllocationV1 {
            candidate_id: candidate.candidate_id.clone(),
            protocol: candidate.protocol,
            weight: weights[index],
            adjusted_score: scores[index],
        })
        .collect::<Vec<_>>();
    let disposition = if allocations.len() == 1
        && allocations[0].candidate_id == candidates[baseline].candidate_id
    {
        OutputPortfolioDispositionV1::NoChange
    } else {
        OutputPortfolioDispositionV1::AdvisorySelection
    };
    // A full-weight single candidate carries its covariance diagonal as
    // well as its linear semantic loss. Do not display an understated frontier.
    let frontier_risks = standalone_risks(&risks, &covariance)?;
    let frontier = efficient_frontier_from_canonical(&candidates, &frontier_risks);
    // Hash exactly the fields emitted to independent observers. A digest of
    // internal solver variables alone cannot attest an altered public receipt.
    let mut receipt = OutputPortfolioSelectionReceiptV1 {
        objective_digest: context.objective_digest,
        generation: context.generation,
        encoder_digest: context.encoder_digest,
        snapshot_digest: context.snapshot_digest,
        future_window_digest: context.future_window_digest,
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
pub fn verify_output_portfolio_receipt_v1(
    context: &OutputPortfolioContextV1,
    budget: &OutputPortfolioBudgetV1,
    candidates: &[OutputPortfolioCandidateV1],
    receipt: &OutputPortfolioSelectionReceiptV1,
) -> Result<(), NduError> {
    let expected = select_output_portfolio_v1(context, budget, candidates)?;
    if &expected != receipt {
        return Err(NduError::InvalidSolverReceipt("portfolio receipt replay"));
    }
    Ok(())
}

/// Returns nondominated *single-candidate* points using utility↑, risk↓ and
/// resource↓. The standalone risk includes covariance on the diagonal; these
/// points are not a mixed-portfolio efficient frontier.
pub fn output_efficient_frontier_v1(
    context: &OutputPortfolioContextV1,
    candidates: &[OutputPortfolioCandidateV1],
) -> Result<Vec<OutputPortfolioFrontierPointV1>, NduError> {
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
fn canonical_candidates(
    context: &OutputPortfolioContextV1,
    candidates: &[OutputPortfolioCandidateV1],
) -> Result<Vec<OutputPortfolioCandidateV1>, NduError> {
    if context.objective_digest.is_zero()
        || context.encoder_digest.is_zero()
        || context.snapshot_digest.is_zero()
        || context.future_window_digest.is_zero()
    {
        return Err(NduError::InvalidSolverReceipt("portfolio context digest"));
    }
    if candidates.is_empty() || candidates.len() > MAX_PORTFOLIO_CANDIDATES {
        return Err(NduError::CandidateLimitExceeded);
    }
    let mut canonical = candidates.to_vec();
    canonical.sort_by(|left, right| left.candidate_id.cmp(&right.candidate_id));
    for window in canonical.windows(2) {
        if window[0].candidate_id == window[1].candidate_id {
            return Err(NduError::InvalidSolverReceipt(
                "duplicate portfolio candidate",
            ));
        }
    }
    let mut baseline_count = 0;
    for candidate in &canonical {
        if candidate.candidate_digest.is_zero()
            || candidate.snapshot_digest != context.snapshot_digest
        {
            return Err(NduError::StateDigestMismatch);
        }
        // Equal feature bytes do not make an evaluator's utility or risk
        // transferable to another objective. NoChange alone has no utility
        // delta; every non-baseline proposal is objective-specific.
        if candidate.objective_digest != context.objective_digest {
            return Err(NduError::InvalidSolverReceipt(
                "portfolio candidate objective",
            ));
        }
        // Snapshot content equality is not equivalent to authority equality:
        // a byte-identical feature must not smuggle a stale Cell proposal
        // through a newer Supervisor generation or different encoder.
        if candidate.generation != context.generation {
            return Err(NduError::InvalidSolverReceipt(
                "portfolio candidate generation",
            ));
        }
        if candidate.encoder_digest != context.encoder_digest {
            return Err(NduError::InvalidSolverReceipt(
                "portfolio candidate encoder",
            ));
        }
        if !candidate.is_no_change && candidate.composition_domain_digest.is_zero() {
            return Err(NduError::InvalidSolverReceipt("composition domain digest"));
        }
        if candidate.weight_cap < FixedQ32::ZERO || candidate.weight_cap > FixedQ32::ONE {
            return Err(NduError::InvalidSolverReceipt("portfolio weight cap"));
        }
        if candidate.protocol.requires_whole_candidate() && candidate.weight_cap != FixedQ32::ONE {
            return Err(NduError::InvalidSolverReceipt("whole-candidate weight cap"));
        }
        // Costs are resource consumption, not signed credits. A negative
        // candidate cost could otherwise bypass the aggregate budget and
        // artificially increase its adjusted score.
        if candidate.resource_cost < FixedQ32::ZERO || candidate.latency_cost < FixedQ32::ZERO {
            return Err(NduError::InvalidSolverReceipt("negative portfolio cost"));
        }
        // NoChange is a unique explicit baseline; an unmarked second
        // NoChange candidate must not claim positive utility or be selected.
        if candidate.protocol == OutputProtocolV1::NoChange && !candidate.is_no_change {
            return Err(NduError::InvalidSolverReceipt("unmarked no-change asset"));
        }
        validate_risk(&candidate.risk)?;
        if candidate.risk.future_window_digest != context.future_window_digest {
            return Err(NduError::InvalidSolverReceipt("future-window digest"));
        }
        if candidate.is_no_change {
            baseline_count += 1;
            if candidate.weight_cap != FixedQ32::ONE {
                return Err(NduError::InvalidSolverReceipt("no-change weight cap"));
            }
            if candidate.protocol != OutputProtocolV1::NoChange
                || candidate.utility_delta != FixedQ32::ZERO
                || candidate.resource_cost != FixedQ32::ZERO
                || candidate.latency_cost != FixedQ32::ZERO
                || !candidate.composition_domain_digest.is_zero()
                || candidate.risk != zero_risk(context.future_window_digest)
            {
                return Err(NduError::InvalidSolverReceipt("invalid no-change asset"));
            }
        }
    }
    if baseline_count != 1 {
        return Err(NduError::MissingAbstainCandidate);
    }
    // Relabeling one signed proposal must not manufacture a second
    // independent Cell asset with different claimed covariance/utility.
    // Bounded to 128 candidates; maintain deterministic input ordering.
    for (index, candidate) in canonical.iter().enumerate() {
        if canonical[..index]
            .iter()
            .any(|earlier| earlier.candidate_digest == candidate.candidate_digest)
        {
            return Err(NduError::InvalidSolverReceipt(
                "duplicate portfolio candidate digest",
            ));
        }
    }
    Ok(canonical)
}
fn canonical_covariance(
    context: &OutputPortfolioContextV1,
    original: &[OutputPortfolioCandidateV1],
    canonical: &[OutputPortfolioCandidateV1],
) -> Result<Vec<FixedQ32>, NduError> {
    let count = canonical.len();
    let expected = count.checked_mul(count).ok_or(NduError::Arithmetic)?;
    if context.semantic_covariance.len() != expected || original.len() != count {
        return Err(NduError::DimensionMismatch);
    }
    let mut permutation = Vec::with_capacity(count);
    for candidate in canonical {
        let original_index = original
            .iter()
            .position(|source| source.candidate_id == candidate.candidate_id)
            .ok_or(NduError::StateDigestMismatch)?;
        permutation.push(original_index);
    }
    let mut covariance = vec![FixedQ32::ZERO; expected];
    for row in 0..count {
        for column in 0..count {
            covariance[row * count + column] =
                context.semantic_covariance[permutation[row] * count + permutation[column]];
        }
    }
    Ok(covariance)
}

struct CovariancePortfolioState<'a> {
    weights: &'a [FixedQ32],
    scores: &'a [FixedQ32],
    covariance: &'a [FixedQ32],
}

/// Maximizes the one-dimensional incremental expected gain for one proposed
/// direction while preserving the already accepted weights. The linear score
/// prices the individual semantic risk and resource costs; the covariance
/// penalty belongs to the full portfolio and must not be omitted here.
///
/// A negative or zero marginal gain is rejected in favor of the remaining
/// NoChange allocation. Atomic protocols cannot be resized to manufacture
/// a seemingly feasible fractional tool effect.
fn covariance_positive_gain_weight(
    index: usize,
    maximum: FixedQ32,
    state: CovariancePortfolioState<'_>,
    risk_aversion: FixedQ32,
    switch_penalty: FixedQ32,
    atomic: bool,
) -> Result<FixedQ32, NduError> {
    let CovariancePortfolioState {
        weights,
        scores,
        covariance,
    } = state;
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

fn validate_budget(budget: &OutputPortfolioBudgetV1) -> Result<(), NduError> {
    if budget.max_selected == 0 || budget.max_selected > MAX_PORTFOLIO_CANDIDATES {
        return Err(NduError::InvalidSolverReceipt("portfolio max selected"));
    }
    for value in [
        budget.risk_budget,
        budget.resource_budget,
        budget.latency_budget,
        budget.risk_aversion,
        budget.cvar_aversion,
        budget.failure_aversion,
        budget.inconsistency_aversion,
        budget.resource_price,
        budget.latency_price,
        budget.switch_penalty,
    ] {
        if value < FixedQ32::ZERO {
            return Err(NduError::InvalidSolverReceipt("negative portfolio budget"));
        }
    }
    Ok(())
}
fn validate_risk(risk: &SemanticRiskEstimateV1) -> Result<(), NduError> {
    if risk.future_window_digest.is_zero() {
        return Err(NduError::InvalidSolverReceipt("future-window digest"));
    }
    if risk.mean_loss < FixedQ32::ZERO
        || risk.cvar_loss < FixedQ32::ZERO
        || risk.cross_modal_inconsistency < FixedQ32::ZERO
    {
        return Err(NduError::InvalidSolverReceipt("negative semantic risk"));
    }
    Ok(())
}
fn validate_covariance(covariance: &[FixedQ32], count: usize) -> Result<(), NduError> {
    let expected = count.checked_mul(count).ok_or(NduError::Arithmetic)?;
    if covariance.len() != expected {
        return Err(NduError::DimensionMismatch);
    }
    for row in 0..count {
        let diagonal = covariance[row * count + row];
        if diagonal < FixedQ32::ZERO {
            return Err(NduError::InvalidSolverReceipt(
                "negative covariance diagonal",
            ));
        }
        let mut off_diagonal_abs = FixedQ32::ZERO;
        for column in 0..count {
            if row != column {
                let value = covariance[row * count + column];
                let magnitude = value.raw().checked_abs().ok_or(NduError::Arithmetic)?;
                off_diagonal_abs = off_diagonal_abs
                    .checked_add(FixedQ32::from_raw(magnitude))
                    .map_err(|_| NduError::Arithmetic)?;
            }
            if covariance[row * count + column] != covariance[column * count + row] {
                return Err(NduError::InvalidSolverReceipt(
                    "asymmetric semantic covariance",
                ));
            }
        }
        if diagonal < off_diagonal_abs {
            return Err(NduError::InvalidSolverReceipt(
                "indefinite semantic covariance",
            ));
        }
    }
    Ok(())
}
fn zero_risk(future_window_digest: Digest32) -> SemanticRiskEstimateV1 {
    SemanticRiskEstimateV1 {
        future_window_digest,
        mean_loss: FixedQ32::ZERO,
        cvar_loss: FixedQ32::ZERO,
        failure_probability: ProbabilityQ32::ZERO,
        cross_modal_inconsistency: FixedQ32::ZERO,
    }
}
fn scalar_risk(
    risk: &SemanticRiskEstimateV1,
    budget: &OutputPortfolioBudgetV1,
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
fn scalar_risk_unweighted(risk: &SemanticRiskEstimateV1) -> Result<FixedQ32, NduError> {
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
fn adjusted_score(
    candidate: &OutputPortfolioCandidateV1,
    risk: FixedQ32,
    budget: &OutputPortfolioBudgetV1,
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
fn weighted_sum(
    weights: &[FixedQ32],
    candidates: &[OutputPortfolioCandidateV1],
    value: impl Fn(&OutputPortfolioCandidateV1) -> FixedQ32,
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
fn respects_portfolio_budgets(
    weights: &[FixedQ32],
    candidates: &[OutputPortfolioCandidateV1],
    risks: &[FixedQ32],
    covariance: &[FixedQ32],
    budget: &OutputPortfolioBudgetV1,
) -> Result<bool, NduError> {
    // Keep hard ceilings in exact accumulator units. Display rounding must
    // not erase a positive sub-unit cost at either zero or nonzero limits.
    let resource = weighted_cost_raw(
        weights,
        candidates.iter().map(|candidate| candidate.resource_cost),
    );
    let latency = weighted_cost_raw(
        weights,
        candidates.iter().map(|candidate| candidate.latency_cost),
    );
    let risk = portfolio_risk_raw(weights, risks, covariance)?;
    Ok(resource <= budget.resource_budget.raw() as u128 * Q32_SCALE
        && latency <= budget.latency_budget.raw() as u128 * Q32_SCALE
        && risk <= budget.risk_budget.raw() as u128 * Q64_SCALE)
}
fn quadratic_risk(
    weights: &[FixedQ32],
    risks: &[FixedQ32],
    covariance: &[FixedQ32],
) -> Result<FixedQ32, NduError> {
    // Sum signed covariance products before the single ties-to-even rounding.
    // The existing covariance validation and nonnegative simplex weights make
    // the exact quadratic contribution nonnegative.
    round_portfolio_metric(portfolio_risk_raw(weights, risks, covariance)?, Q64_SCALE)
}
fn weighted_cost_raw(weights: &[FixedQ32], costs: impl Iterator<Item = FixedQ32>) -> u128 {
    // The validated costs and weights are nonnegative, and the weights sum to
    // at most one. The accumulator is at most i64::MAX * 2^32.
    weights
        .iter()
        .zip(costs)
        .map(|(weight, cost)| weight.raw() as u128 * cost.raw() as u128)
        .sum()
}

fn portfolio_risk_raw(
    weights: &[FixedQ32],
    risks: &[FixedQ32],
    covariance: &[FixedQ32],
) -> Result<u128, NduError> {
    let count = weights.len();
    let mut quadratic = 0_i128;
    for (index, weight) in weights.iter().enumerate() {
        for (other, other_weight) in weights.iter().enumerate() {
            // The total of the nonnegative pair products is at most 2^64.
            // Therefore the absolute accumulation fits i128.
            let pair = i128::from(weight.raw()) * i128::from(other_weight.raw());
            quadratic += pair * i128::from(covariance[index * count + other].raw());
        }
    }
    // Validated covariance makes the exact quadratic term nonnegative.
    let quadratic = u128::try_from(quadratic).map_err(|_| NduError::Arithmetic)?;
    let linear = weighted_cost_raw(weights, risks.iter().copied()) * Q32_SCALE;
    // Each term is bounded by i64::MAX * 2^64; their sum fits u128.
    Ok(linear + quadratic)
}

fn round_portfolio_metric(raw: u128, scale: u128) -> Result<FixedQ32, NduError> {
    let quotient = raw / scale;
    let remainder = raw % scale;
    let rounded = quotient
        + u128::from(remainder > scale / 2 || (remainder == scale / 2 && quotient % 2 == 1));
    Ok(FixedQ32::from_raw(
        i64::try_from(rounded).map_err(|_| NduError::Arithmetic)?,
    ))
}

fn min_q32(left: FixedQ32, right: FixedQ32) -> FixedQ32 {
    if left < right { left } else { right }
}
/// NoChange is a zero-relative-risk fallback: its entire covariance row and
/// column must be zero in both advisory selection and frontier inspection.
fn ensure_no_change_covariance(
    covariance: &[FixedQ32],
    count: usize,
    baseline: usize,
) -> Result<(), NduError> {
    for index in 0..count {
        if covariance[baseline * count + index] != FixedQ32::ZERO
            || covariance[index * count + baseline] != FixedQ32::ZERO
        {
            return Err(NduError::InvalidSolverReceipt("no-change covariance"));
        }
    }
    Ok(())
}
/// Standalone exposure has unit weight, so its Q32 quadratic term is the
/// covariance diagonal. Checked arithmetic must deny overflowing risk values.
fn standalone_risks(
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
fn efficient_frontier_from_canonical(
    candidates: &[OutputPortfolioCandidateV1],
    risks: &[FixedQ32],
) -> Vec<OutputPortfolioFrontierPointV1> {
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
            points.push(OutputPortfolioFrontierPointV1 {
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
fn digest_selection(
    context: &OutputPortfolioContextV1,
    budget: &OutputPortfolioBudgetV1,
    candidates: &[OutputPortfolioCandidateV1],
    covariance: &[FixedQ32],
    receipt: &OutputPortfolioSelectionReceiptV1,
) -> Digest32 {
    // Domain-separated hash of the full published advisory receipt. Exclude
    // selection_digest itself to avoid a self-reference. Not a signature.
    let mut bytes = b"hepta.ndu.portfolio.complete-receipt.v2".to_vec();
    bytes.extend_from_slice(receipt.objective_digest.as_array());
    bytes.extend_from_slice(&receipt.generation.get().to_le_bytes());
    bytes.extend_from_slice(receipt.encoder_digest.as_array());
    bytes.extend_from_slice(receipt.snapshot_digest.as_array());
    bytes.extend_from_slice(receipt.future_window_digest.as_array());
    bytes.extend_from_slice(context.objective_digest.as_array());
    bytes.extend_from_slice(&context.generation.get().to_le_bytes());
    bytes.extend_from_slice(context.encoder_digest.as_array());
    bytes.extend_from_slice(context.snapshot_digest.as_array());
    bytes.extend_from_slice(context.future_window_digest.as_array());
    // A receipt must replay identically on 32-bit and 64-bit hosts.
    bytes.extend_from_slice(&(budget.max_selected as u64).to_le_bytes());
    for value in [
        budget.risk_budget,
        budget.resource_budget,
        budget.latency_budget,
        budget.risk_aversion,
        budget.cvar_aversion,
        budget.failure_aversion,
        budget.inconsistency_aversion,
        budget.resource_price,
        budget.latency_price,
        budget.switch_penalty,
    ] {
        bytes.extend_from_slice(&value.raw().to_le_bytes());
    }
    bytes.extend_from_slice(&(covariance.len() as u64).to_le_bytes());
    for value in covariance {
        bytes.extend_from_slice(&value.raw().to_le_bytes());
    }
    bytes.extend_from_slice(&(candidates.len() as u64).to_le_bytes());
    for candidate in candidates {
        bytes.extend_from_slice(candidate.candidate_id.as_str().as_bytes());
        bytes.push(0);
        bytes.extend_from_slice(candidate.candidate_digest.as_array());
        bytes.extend_from_slice(candidate.objective_digest.as_array());
        bytes.extend_from_slice(candidate.snapshot_digest.as_array());
        bytes.extend_from_slice(&candidate.generation.get().to_le_bytes());
        bytes.extend_from_slice(candidate.encoder_digest.as_array());
        bytes.extend_from_slice(candidate.composition_domain_digest.as_array());
        bytes.push(candidate.protocol.tag());
        bytes.extend_from_slice(candidate.risk.future_window_digest.as_array());
        bytes.extend_from_slice(&candidate.utility_delta.raw().to_le_bytes());
        bytes.extend_from_slice(&candidate.risk.mean_loss.raw().to_le_bytes());
        bytes.extend_from_slice(&candidate.risk.cvar_loss.raw().to_le_bytes());
        bytes.extend_from_slice(&candidate.risk.failure_probability.raw().to_le_bytes());
        bytes.extend_from_slice(&candidate.risk.cross_modal_inconsistency.raw().to_le_bytes());
        bytes.extend_from_slice(&candidate.resource_cost.raw().to_le_bytes());
        bytes.extend_from_slice(&candidate.latency_cost.raw().to_le_bytes());
        bytes.extend_from_slice(&candidate.weight_cap.raw().to_le_bytes());
        bytes.push(u8::from(candidate.is_no_change));
    }
    bytes.extend_from_slice(&(receipt.allocations.len() as u64).to_le_bytes());
    for allocation in &receipt.allocations {
        bytes.extend_from_slice(allocation.candidate_id.as_str().as_bytes());
        bytes.push(0);
        bytes.push(allocation.protocol.tag());
        bytes.extend_from_slice(&allocation.weight.raw().to_le_bytes());
        bytes.extend_from_slice(&allocation.adjusted_score.raw().to_le_bytes());
    }
    bytes.push(match receipt.disposition {
        OutputPortfolioDispositionV1::NoChange => 0,
        OutputPortfolioDispositionV1::AdvisorySelection => 1,
    });
    bytes.extend_from_slice(&(receipt.frontier.len() as u64).to_le_bytes());
    for point in &receipt.frontier {
        bytes.extend_from_slice(point.candidate_id.as_str().as_bytes());
        bytes.push(0);
        bytes.extend_from_slice(&point.utility_delta.raw().to_le_bytes());
        bytes.extend_from_slice(&point.semantic_risk.raw().to_le_bytes());
        bytes.extend_from_slice(&point.resource_cost.raw().to_le_bytes());
    }
    bytes.extend_from_slice(&receipt.total_risk.raw().to_le_bytes());
    bytes.extend_from_slice(&receipt.total_utility.raw().to_le_bytes());
    bytes.extend_from_slice(&receipt.total_resource.raw().to_le_bytes());
    bytes.extend_from_slice(&receipt.total_latency.raw().to_le_bytes());
    Digest32::of_bytes(&bytes)
}
#[cfg(test)]
#[path = "output_portfolio_tests.rs"]
mod tests;
