use super::MAX_PORTFOLIO_CANDIDATES;
use super::math::zero_risk;
use super::types::OutputPortfolioBudgetV2;
use super::types::OutputPortfolioCandidateV2;
use super::types::OutputPortfolioContextV2;
use super::types::OutputProtocolV2;
use super::types::SemanticRiskEstimateV2;
use crate::error::NduError;
use codex_hepta_types::FixedQ32;

pub(super) fn canonical_candidates(
    context: &OutputPortfolioContextV2,
    candidates: &[OutputPortfolioCandidateV2],
) -> Result<Vec<OutputPortfolioCandidateV2>, NduError> {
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
    for window in canonical.windows(/*size*/ 2) {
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
        if candidate.protocol == OutputProtocolV2::NoChange && !candidate.is_no_change {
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
            if candidate.protocol != OutputProtocolV2::NoChange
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
    // One immutable proposal cannot be represented as two independently
    // diversified assets by changing candidate_id. Otherwise a repeated
    // candidate_digest could receive an invented uncorrelated covariance
    // row and double-count its future-window utility. At most 128 proposals
    // are admitted, so deterministic quadratic uniqueness is bounded.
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

pub(super) fn canonical_covariance(
    context: &OutputPortfolioContextV2,
    original: &[OutputPortfolioCandidateV2],
    canonical: &[OutputPortfolioCandidateV2],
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

pub(super) fn validate_budget(budget: &OutputPortfolioBudgetV2) -> Result<(), NduError> {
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

pub(super) fn validate_risk(risk: &SemanticRiskEstimateV2) -> Result<(), NduError> {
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

pub(super) fn validate_covariance(covariance: &[FixedQ32], count: usize) -> Result<(), NduError> {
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

/// NoChange is a zero-relative-risk fallback: its entire covariance row and
/// column must be zero in both advisory selection and frontier inspection.
pub(super) fn ensure_no_change_covariance(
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
