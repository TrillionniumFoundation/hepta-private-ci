//! Admission of the returned execution witnesses. No alternative winner or
//! replacement plan is constructed by this module.

use codex_hepta_types::StableId;

use super::super::LocalHardConstraint;
use super::super::LocalShadowInput;
use super::Plan;
use super::codec::TRACE;
use super::codec::TRACE_ROW;
use super::codec::word;
use super::reply::require;
use super::reply::zeros;

fn selected_id(input: &LocalShadowInput, previous: &[usize], id: &StableId) -> bool {
    previous
        .iter()
        .any(|index| input.factor_candidates[*index].candidate_id == *id)
}

pub(super) fn blocks(
    input: &LocalShadowInput,
    previous: &[usize],
    index: usize,
    constraint: &LocalHardConstraint,
) -> bool {
    let candidate = &input.factor_candidates[index].candidate_id;
    match constraint {
        LocalHardConstraint::Conflict {
            left_candidate_id,
            right_candidate_id,
            ..
        } => {
            (candidate == left_candidate_id
                && selected_id(input, previous, right_candidate_id))
                || (candidate == right_candidate_id
                    && selected_id(input, previous, left_candidate_id))
        }
        LocalHardConstraint::Requires {
            candidate_id,
            prerequisite_candidate_id,
            ..
        } => {
            candidate == candidate_id
                && !selected_id(input, previous, prerequisite_candidate_id)
        }
    }
}

fn marginal_witness(
    input: &LocalShadowInput,
    previous: &[usize],
    index: usize,
    row: &[u8],
) -> i64 {
    let candidate = &input.factor_candidates[index];
    let mut value = word(row, /*offset*/ 16) as i64;
    require(value == candidate.expected_gain.raw());
    let mut ordinal = 0;
    // The original BTreeSet order is the already admitted input-ID order.
    // Each supplied edge index and intermediate value is checked in that order.
    for (peer_index, peer) in input.factor_candidates.iter().enumerate() {
        if !previous.contains(&peer_index) {
            continue;
        }
        let at = 24 + ordinal * 16;
        let edge_index = usize::try_from(word(row, at))
            .unwrap_or_else(|error| panic!("local shadow edge witness index: {error}"));
        let Some(edge) = input.interaction_edges.get(edge_index) else {
            panic!("HIA local shadow edge witness is outside original input");
        };
        let (left, right) = if index < peer_index {
            (&candidate.candidate_id, &peer.candidate_id)
        } else {
            (&peer.candidate_id, &candidate.candidate_id)
        };
        require(&edge.left_candidate_id == left && &edge.right_candidate_id == right);
        let returned = word(row, at + 8) as i64;
        require(value.checked_add(edge.caller_supplied_marginal_gain.raw()) == Some(returned));
        value = returned;
        ordinal += 1;
    }
    require(ordinal == previous.len() && ordinal < 16);
    zeros(row, 24 + ordinal * 16, TRACE_ROW);
    value
}

pub(super) fn admit(
    input: &LocalShadowInput,
    output: &[u8],
    plan: &Plan,
    marginals: &[i64],
    rounds: usize,
) {
    let mut remaining = input.token_budget;
    for round in 0..16 {
        let start = TRACE + round * 127 * TRACE_ROW;
        if round >= rounds {
            zeros(output, start, start + 127 * TRACE_ROW);
            continue;
        }
        let previous = &plan.selected[..round.min(plan.selected.len())];
        let winner = plan.selected.get(round).copied();
        let winner_gain = marginals.get(round).copied();
        for index in 0..127 {
            let at = start + index * TRACE_ROW;
            let row = &output[at..at + TRACE_ROW];
            let Some(candidate) = input.factor_candidates.get(index) else {
                zeros(row, /*start*/ 0, TRACE_ROW);
                continue;
            };
            let already = previous.contains(&index);
            let affordable = candidate.cost <= remaining;
            match word(row, /*offset*/ 0) {
                1 => {
                    require(already);
                    zeros(row, /*start*/ 8, TRACE_ROW);
                }
                2 => {
                    require(!already && !affordable);
                    zeros(row, /*start*/ 8, TRACE_ROW);
                }
                3 => {
                    require(!already && affordable);
                    let witness = usize::try_from(word(row, /*offset*/ 8))
                        .unwrap_or_else(|error| panic!("local shadow constraint witness: {error}"));
                    let Some(constraint) = input.hard_constraints.get(witness) else {
                        panic!("HIA local shadow constraint witness is outside original input");
                    };
                    require(blocks(input, previous, index, constraint));
                    zeros(row, /*start*/ 16, TRACE_ROW);
                }
                4 => {
                    require(!already && affordable && word(row, /*offset*/ 8) == 0);
                    require(
                        input
                            .hard_constraints
                            .iter()
                            .all(|constraint| !blocks(input, previous, index, constraint)),
                    );
                    let gain = marginal_witness(input, previous, index, row);
                    if winner == Some(index) {
                        require(winner_gain == Some(gain) && gain > 0);
                    }
                    if gain > 0 {
                        let (Some(winner), Some(winner_gain)) = (winner, winner_gain) else {
                            panic!("HIA local shadow stopped with a positive admissible witness");
                        };
                        let selected = &input.factor_candidates[winner];
                        require(
                            winner_gain > gain
                                || (winner_gain == gain
                                    && (selected.cost < candidate.cost
                                        || (selected.cost == candidate.cost
                                            && selected.candidate_id <= candidate.candidate_id))),
                        );
                    }
                }
                _ => panic!("HIA local shadow returned an unknown execution-witness tag"),
            }
        }
        if let Some(index) = winner {
            let at = start + index * TRACE_ROW;
            require(word(output, at) == 4);
            remaining = remaining
                .checked_sub(input.factor_candidates[index].cost)
                .unwrap_or_else(|| panic!("HIA local shadow winner exceeds remaining budget"));
        }
    }
    require(remaining == plan.remaining);
}
