//! Explicit objective binding for callers that hold a per-proposal objective.
//! The existing V1 and V2 candidate structures remain unchanged. These entry
//! points never fill a missing binding from the context and do not authenticate
//! the supplied digests or grant execution authority.

use super::MAX_PORTFOLIO_CANDIDATES;
use super::output_efficient_frontier_v2;
use super::select_output_portfolio_v2;
use super::types::OutputPortfolioBudgetV2;
use super::types::OutputPortfolioCandidateV2;
use super::types::OutputPortfolioContextV2;
use super::types::OutputPortfolioFrontierPointV2;
use super::types::OutputPortfolioSelectionReceiptV2;
use super::verify_output_portfolio_receipt_v2;
use crate::error::NduError;
use codex_hepta_types::Digest32;

/// A proposal together with the objective for which its utility and risk were
/// observed. Callers must supply this binding explicitly, including NoChange.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OutputPortfolioObjectiveCandidateV2 {
    pub objective_digest: Digest32,
    pub candidate: OutputPortfolioCandidateV2,
}

fn objective_candidates(
    context: &OutputPortfolioContextV2,
    candidates: &[OutputPortfolioObjectiveCandidateV2],
) -> Result<Vec<OutputPortfolioCandidateV2>, NduError> {
    if context.objective_digest.is_zero() {
        return Err(NduError::InvalidSolverReceipt("portfolio context digest"));
    }
    if candidates.is_empty() || candidates.len() > MAX_PORTFOLIO_CANDIDATES {
        return Err(NduError::CandidateLimitExceeded);
    }
    for candidate in candidates {
        if candidate.objective_digest != context.objective_digest {
            return Err(NduError::InvalidSolverReceipt(
                "portfolio candidate objective",
            ));
        }
    }
    Ok(candidates
        .iter()
        .map(|candidate| candidate.candidate.clone())
        .collect())
}

/// Selects only after every proposal, including NoChange, is bound to the
/// supplied objective. All existing V2 validation and numerical rules apply.
pub fn select_objective_bound_portfolio_v2(
    context: &OutputPortfolioContextV2,
    budget: &OutputPortfolioBudgetV2,
    candidates: &[OutputPortfolioObjectiveCandidateV2],
) -> Result<OutputPortfolioSelectionReceiptV2, NduError> {
    let candidates = objective_candidates(context, candidates)?;
    select_output_portfolio_v2(context, budget, &candidates)
}

/// Computes the existing advisory frontier only from objective-bound inputs.
pub fn output_objective_bound_efficient_frontier_v2(
    context: &OutputPortfolioContextV2,
    candidates: &[OutputPortfolioObjectiveCandidateV2],
) -> Result<Vec<OutputPortfolioFrontierPointV2>, NduError> {
    let candidates = objective_candidates(context, candidates)?;
    output_efficient_frontier_v2(context, &candidates)
}

/// Checks both the explicit per-proposal objective and exact V2 receipt replay.
/// This checks consistency; independent observation and authority remain external.
pub fn verify_objective_bound_portfolio_receipt_v2(
    context: &OutputPortfolioContextV2,
    budget: &OutputPortfolioBudgetV2,
    candidates: &[OutputPortfolioObjectiveCandidateV2],
    receipt: &OutputPortfolioSelectionReceiptV2,
) -> Result<(), NduError> {
    let candidates = objective_candidates(context, candidates)?;
    verify_output_portfolio_receipt_v2(context, budget, &candidates, receipt)
}
