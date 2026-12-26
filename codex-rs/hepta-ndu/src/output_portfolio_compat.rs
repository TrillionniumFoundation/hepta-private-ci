//! Original replay entry points retained for source compatibility.
//! Both use the current canonical selector and its complete receipt digest.
//! Local replay grants no external execution or publication authority.

use crate::NduError;
use crate::output_portfolio::select_output_portfolio_v1;
use crate::output_portfolio_types::OutputPortfolioBudgetV1;
use crate::output_portfolio_types::OutputPortfolioCandidateV1;
use crate::output_portfolio_types::OutputPortfolioContextV1;
use crate::output_portfolio_types::OutputPortfolioSelectionReceiptV1;

/// Verifies that an advisory selection exactly replays from its bound inputs.
/// This rejects altered allocations, frontier data, budgets, and receipt
/// digests. It does not authenticate candidate signatures or future-window
/// observations, and never grants permission to perform external effects.
pub fn verify_output_portfolio_selection_v1(
    context: &OutputPortfolioContextV1,
    budget: &OutputPortfolioBudgetV1,
    candidates: &[OutputPortfolioCandidateV1],
    receipt: &OutputPortfolioSelectionReceiptV1,
) -> Result<(), NduError> {
    let expected = select_output_portfolio_v1(context, budget, candidates)?;
    if &expected != receipt {
        return Err(NduError::InvalidSolverReceipt(
            "portfolio selection receipt mismatch",
        ));
    }
    Ok(())
}

/// Replays the complete portfolio receipt against the exact proposed inputs.
/// This detects local receipt tampering. It is not independent window evidence,
/// signature authentication, Final-use authorization, or a production gate.
pub fn replay_verify_output_portfolio_selection_v1(
    context: &OutputPortfolioContextV1,
    budget: &OutputPortfolioBudgetV1,
    candidates: &[OutputPortfolioCandidateV1],
    receipt: &OutputPortfolioSelectionReceiptV1,
) -> Result<(), NduError> {
    let replayed = select_output_portfolio_v1(context, budget, candidates)?;
    if &replayed != receipt {
        return Err(NduError::InvalidSolverReceipt(
            "portfolio receipt replay mismatch",
        ));
    }
    Ok(())
}
