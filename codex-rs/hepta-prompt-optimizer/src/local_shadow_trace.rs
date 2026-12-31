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
            (candidate == left_candidate_id && selected_id(input, previous, right_candidate_id))
                || (candidate == right_candidate_id
                    && selected_id(input, previous, left_candidate_id))
        }
        LocalHardConstraint::Requires {
            candidate_id,
            prerequisite_candidate_id,
            ..
        } => candidate == candidate_id && !selected_id(input, previous, prerequisite_candidate_id),
    }
}

fn marginal_witness(input: &LocalShadowInput, previous: &[usize], index: usize, row: &[u8]) -> i64 {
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

#[derive(Clone, Copy)]
enum Outcome {
    Selected { index: usize, gain: i64 },
    Exhausted,
    Interrupted,
}

fn row(output: &[u8], round: usize, index: usize) -> &[u8] {
    let at = TRACE + (round * 127 + index) * TRACE_ROW;
    &output[at..at + TRACE_ROW]
}

fn admit_row(
    input: &LocalShadowInput,
    previous: &[usize],
    index: usize,
    row: &[u8],
    remaining: u64,
    outcome: Outcome,
) {
    let Some(candidate) = input.factor_candidates.get(index) else {
        zeros(row, /*start*/ 0, TRACE_ROW);
        return;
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
            match outcome {
                Outcome::Selected {
                    index: winner,
                    gain: winner_gain,
                } => {
                    if winner == index {
                        require(winner_gain == gain && gain > 0);
                    }
                    if gain > 0 {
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
                Outcome::Exhausted => require(gain <= 0),
                // This prefix stops at the supplied arithmetic failure before
                // the original scan can finish; it claims no winner.
                Outcome::Interrupted => {}
            }
        }
        _ => panic!("HIA local shadow returned an unknown execution-witness tag"),
    }
}

fn completed_round(
    input: &LocalShadowInput,
    output: &[u8],
    round: usize,
    previous: &[usize],
    winner: Option<(usize, i64)>,
    remaining: u64,
) -> u64 {
    let outcome = match winner {
        Some((index, gain)) => Outcome::Selected { index, gain },
        None => Outcome::Exhausted,
    };
    for index in 0..127 {
        admit_row(
            input,
            previous,
            index,
            row(output, round, index),
            remaining,
            outcome,
        );
    }
    if let Some((index, _)) = winner {
        require(word(row(output, round, index), /*offset*/ 0) == 4);
        remaining
            .checked_sub(input.factor_candidates[index].cost)
            .unwrap_or_else(|| panic!("HIA local shadow winner exceeds remaining budget"))
    } else {
        remaining
    }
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
        let winner = plan
            .selected
            .get(round)
            .copied()
            .zip(marginals.get(round).copied());
        remaining = completed_round(input, output, round, previous, winner, remaining);
    }
    require(remaining == plan.remaining);
}

fn failed_marginal(
    input: &LocalShadowInput,
    previous: &[usize],
    index: usize,
    row: &[u8],
    remaining: u64,
) {
    let candidate = &input.factor_candidates[index];
    require(
        word(row, /*offset*/ 0) == 5 && !previous.contains(&index) && candidate.cost <= remaining,
    );
    require(
        input
            .hard_constraints
            .iter()
            .all(|constraint| !blocks(input, previous, index, constraint)),
    );
    let failed = usize::try_from(word(row, /*offset*/ 8))
        .unwrap_or_else(|error| panic!("local shadow failed addition ordinal: {error}"));
    require(failed < previous.len());
    let mut value = word(row, /*offset*/ 16) as i64;
    require(value == candidate.expected_gain.raw());
    let mut ordinal = 0;
    for (peer_index, peer) in input.factor_candidates.iter().enumerate() {
        if !previous.contains(&peer_index) {
            continue;
        }
        let at = 24 + ordinal * 16;
        let edge_index = usize::try_from(word(row, at))
            .unwrap_or_else(|error| panic!("local shadow failed edge witness: {error}"));
        let Some(edge) = input.interaction_edges.get(edge_index) else {
            panic!("HIA local shadow failed edge is outside original input");
        };
        let (left, right) = if index < peer_index {
            (&candidate.candidate_id, &peer.candidate_id)
        } else {
            (&peer.candidate_id, &candidate.candidate_id)
        };
        require(&edge.left_candidate_id == left && &edge.right_candidate_id == right);
        let returned = word(row, at + 8);
        let sum = value.checked_add(edge.caller_supplied_marginal_gain.raw());
        if ordinal == failed {
            require(sum.is_none() && returned == 0);
            zeros(row, at + 16, TRACE_ROW);
            return;
        }
        require(sum == Some(returned as i64));
        value = returned as i64;
        ordinal += 1;
    }
    panic!("HIA local shadow arithmetic witness does not reach an overflowing operation");
}

pub(super) fn admit_arithmetic_failure(
    input: &LocalShadowInput,
    output: &[u8],
    plan: &Plan,
    marginals: &[i64],
    kind: u64,
    failed_index: usize,
) {
    let count = plan.selected.len();
    require(count < 16 && count < input.maximum_selected_factors);
    require(failed_index < input.factor_candidates.len() && !plan.selected.contains(&failed_index));
    require(word(output, /*offset*/ 120) == (count + 1) as u64);
    let mut remaining = input.token_budget;
    for round in 0..count {
        remaining = completed_round(
            input,
            output,
            round,
            &plan.selected[..round],
            Some((plan.selected[round], marginals[round])),
            remaining,
        );
    }
    require(remaining == plan.remaining);
    let records = super::codec::RECORDS;
    match kind {
        1 => {
            zeros(output, records + count * 16, TRACE);
            for index in 0..127 {
                let witness = row(output, count, index);
                if index < failed_index {
                    admit_row(
                        input,
                        &plan.selected,
                        index,
                        witness,
                        remaining,
                        Outcome::Interrupted,
                    );
                } else if index == failed_index {
                    failed_marginal(input, &plan.selected, index, witness, remaining);
                } else {
                    zeros(witness, /*start*/ 0, TRACE_ROW);
                }
            }
        }
        2 => {
            require(word(output, records + count * 16) == failed_index as u64);
            let marginal = word(output, records + count * 16 + 8) as i64;
            require(marginal > 0);
            zeros(output, records + (count + 1) * 16, TRACE);
            // The returned pending winner is validated against every row;
            // Rust neither searches for nor constructs a replacement winner.
            let _ = completed_round(
                input,
                output,
                count,
                &plan.selected,
                Some((failed_index, marginal)),
                remaining,
            );
            require(plan.gain.checked_add(marginal).is_none());
        }
        _ => panic!("HIA local shadow arithmetic witness has an unknown operation"),
    }
    zeros(
        output,
        TRACE + (count + 1) * 127 * TRACE_ROW,
        super::codec::REPLY_BYTES,
    );
}
