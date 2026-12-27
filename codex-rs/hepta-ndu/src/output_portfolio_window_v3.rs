//! Opt-in future-window receipts around the existing objective-bound V2 decision.
//! V1 and V2 types and digest contracts remain unchanged. These receipts establish
//! replay consistency; they neither authenticate evidence nor authorize effects.

use crate::NduError;
use crate::OutputPortfolioBudgetV2;
use crate::OutputPortfolioContextV2;
use crate::OutputPortfolioObjectiveCandidateV2;
use crate::OutputPortfolioSelectionReceiptV2;
use crate::select_objective_bound_portfolio_v2;
use crate::verify_objective_bound_portfolio_receipt_v2;
use codex_hepta_types::Digest32;

/// An explicitly versioned, advisory envelope for a complete V2 decision.
/// Callers opt in through the V3 selector and verifier; existing V1 and V2
/// receipts do not implicitly convert into this contract.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OutputPortfolioWindowReceiptV3 {
    /// The exact nonzero window supplied in the validated V2 context. The caller
    /// must obtain the underlying observation independently.
    pub future_window_digest: Digest32,
    /// The unmodified objective-bound V2 decision, including its complete replay
    /// digest. Verification must replay this decision, not only inspect its hash.
    pub decision: OutputPortfolioSelectionReceiptV2,
    /// A V3 domain-separated fingerprint of the public window and V2 decision
    /// digest. A matching fingerprint alone does not validate this receipt.
    pub window_receipt_digest: Digest32,
}

fn digest_window_receipt(receipt: &OutputPortfolioWindowReceiptV3) -> Digest32 {
    let mut bytes = b"hepta.ndu.output-portfolio.window-receipt.v3\0".to_vec();
    bytes.extend_from_slice(receipt.future_window_digest.as_array());
    bytes.extend_from_slice(receipt.decision.selection_digest.as_array());
    Digest32::of_bytes(&bytes)
}

/// Selects through the existing objective-bound V2 API, then publishes its
/// validated future window explicitly. All V2 candidate, objective, window,
/// numerical, and budget rules apply, including rejection of a zero window.
pub fn select_window_bound_portfolio_v3(
    context: &OutputPortfolioContextV2,
    budget: &OutputPortfolioBudgetV2,
    candidates: &[OutputPortfolioObjectiveCandidateV2],
) -> Result<OutputPortfolioWindowReceiptV3, NduError> {
    let decision = select_objective_bound_portfolio_v2(context, budget, candidates)?;
    let mut receipt = OutputPortfolioWindowReceiptV3 {
        future_window_digest: context.future_window_digest,
        decision,
        window_receipt_digest: Digest32::ZERO,
    };
    receipt.window_receipt_digest = digest_window_receipt(&receipt);
    Ok(receipt)
}

/// Replays the complete objective-bound V2 decision before checking the explicit
/// window and V3 fingerprint. No digest check can substitute for the V2 replay.
/// Success establishes consistency with the supplied inputs, not their external
/// authenticity or permission to execute the advisory allocation.
pub fn verify_window_bound_portfolio_receipt_v3(
    context: &OutputPortfolioContextV2,
    budget: &OutputPortfolioBudgetV2,
    candidates: &[OutputPortfolioObjectiveCandidateV2],
    receipt: &OutputPortfolioWindowReceiptV3,
) -> Result<(), NduError> {
    verify_objective_bound_portfolio_receipt_v2(context, budget, candidates, &receipt.decision)?;
    if receipt.future_window_digest != context.future_window_digest {
        return Err(NduError::InvalidSolverReceipt(
            "portfolio receipt future window",
        ));
    }
    if receipt.window_receipt_digest != digest_window_receipt(receipt) {
        return Err(NduError::InvalidSolverReceipt(
            "portfolio window receipt digest",
        ));
    }
    Ok(())
}

#[cfg(test)]
#[path = "output_portfolio_window_v3_tests.rs"]
mod tests;
