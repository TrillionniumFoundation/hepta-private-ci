//! Typed LocalShadow native boundary. Rust transports input, verifies returned
//! witnesses and binds original objects; it never selects a replacement plan.

use codex_hepta_types::FixedQ32;

use super::LocalCandidateScope;
use super::LocalOptimalityDisclosure;
use super::LocalSelectionMethod;
use super::LocalShadowError;
use super::LocalShadowInput;
use super::LocalShadowProposal;
use super::LocalShadowSelection;
use super::ProposalDigestInput;
use super::digest_candidate_input;
use super::digest_hard_constraints;
use super::digest_interactions;
use super::digest_proposal;

#[path = "local_shadow_codec.rs"]
mod codec;
#[path = "local_shadow_error_precedence.rs"]
mod error_precedence;
#[path = "local_shadow_reply.rs"]
mod reply;
#[path = "local_shadow_reply_errors.rs"]
mod reply_errors;
#[path = "local_shadow_trace.rs"]
mod trace;

struct Plan {
    selected: Vec<usize>,
    total_cost: u64,
    remaining: u64,
    gain: i64,
}

pub(super) fn calculate(input: LocalShadowInput) -> Result<LocalShadowProposal, LocalShadowError> {
    execute(input, |source, output, workspace| {
        codex_utils_hia_native::prompt_local_shadow(source, output, workspace)
            .unwrap_or_else(|error| panic!("HIA local shadow ABI failed: {error}"))
    })
}

fn execute<F>(
    input: LocalShadowInput,
    mut invoke: F,
) -> Result<LocalShadowProposal, LocalShadowError>
where
    F: FnMut(&[u8], &mut [u8], &mut [u8]) -> u32,
{
    let source = codec::encode(&input);
    let expected_source = source.clone();
    let mut output = vec![0xa5; codec::REPLY_BYTES + 32];
    let mut workspace = vec![0x5a; codec::WORK_BYTES];
    let written = invoke(&source, &mut output, &mut workspace);
    assert_eq!(source, expected_source, "HIA local shadow input changed");
    let plan = reply::decode(&input, &expected_source, written, &output)?;
    let selections: Vec<_> = plan
        .selected
        .into_iter()
        .map(|index| {
            let original = &input.factor_candidates[index];
            LocalShadowSelection {
                candidate_id: original.candidate_id.clone(),
                factor_id: original.factor_id.clone(),
            }
        })
        .collect();
    let total_candidate_count = u32::try_from(input.factor_candidates.len() + 1)
        .unwrap_or_else(|error| panic!("admitted local shadow count: {error}"));
    let candidate_input_digest = digest_candidate_input(&input, total_candidate_count);
    let interaction_graph_digest = digest_interactions(&input.interaction_edges);
    let hard_constraint_digest = digest_hard_constraints(&input.hard_constraints);
    let total_caller_supplied_gain = FixedQ32::from_raw(plan.gain);
    let proposal_digest = digest_proposal(ProposalDigestInput {
        input: &input,
        total_candidate_count,
        candidate_input_digest,
        interaction_graph_digest,
        hard_constraint_digest,
        selections: &selections,
        total_token_cost: plan.total_cost,
        unspent_token_budget: plan.remaining,
        total_caller_supplied_gain,
    });
    Ok(LocalShadowProposal {
        no_intervention_arm_id: input.no_intervention.arm_id,
        candidate_scope: LocalCandidateScope::SuppliedCandidatesOnly,
        total_candidate_count,
        selections,
        total_token_cost: plan.total_cost,
        unspent_token_budget: plan.remaining,
        total_caller_supplied_gain,
        candidate_input_digest,
        interaction_graph_digest,
        hard_constraint_digest,
        selection_method: LocalSelectionMethod::GreedyMarginalV1,
        optimality: LocalOptimalityDisclosure::HeuristicNoCertificate,
        proposal_digest,
    })
}

#[cfg(test)]
#[path = "local_shadow_native_tests.rs"]
mod tests;
