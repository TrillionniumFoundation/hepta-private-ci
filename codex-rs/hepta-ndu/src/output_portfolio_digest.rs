use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use crate::output_portfolio_types::OutputPortfolioAllocationV1;
use crate::output_portfolio_types::OutputPortfolioBudgetV1;
use crate::output_portfolio_types::OutputPortfolioCandidateV1;
use crate::output_portfolio_types::OutputPortfolioContextV1;

pub(super) fn digest_selection(
    context: &OutputPortfolioContextV1,
    budget: &OutputPortfolioBudgetV1,
    candidates: &[OutputPortfolioCandidateV1],
    covariance: &[FixedQ32],
    allocations: &[OutputPortfolioAllocationV1],
    total_risk: FixedQ32,
    total_utility: FixedQ32,
) -> Digest32 {
    let mut bytes = b"hepta.ndu.output-portfolio.selection.v1\0".to_vec();
    bytes.extend_from_slice(context.objective_digest.as_array());
    bytes.extend_from_slice(&context.generation.get().to_le_bytes());
    bytes.extend_from_slice(context.encoder_digest.as_array());
    bytes.extend_from_slice(context.snapshot_digest.as_array());
    bytes.extend_from_slice(context.future_window_digest.as_array());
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
        bytes.push(/*value*/ 0);
        bytes.extend_from_slice(candidate.candidate_digest.as_array());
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
    bytes.extend_from_slice(&(allocations.len() as u64).to_le_bytes());
    for allocation in allocations {
        bytes.extend_from_slice(allocation.candidate_id.as_str().as_bytes());
        bytes.push(/*value*/ 0);
        bytes.push(allocation.protocol.tag());
        bytes.extend_from_slice(&allocation.weight.raw().to_le_bytes());
        bytes.extend_from_slice(&allocation.adjusted_score.raw().to_le_bytes());
    }
    bytes.extend_from_slice(&total_risk.raw().to_le_bytes());
    bytes.extend_from_slice(&total_utility.raw().to_le_bytes());
    Digest32::of_bytes(&bytes)
}
