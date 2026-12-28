//! Strict framing, source-domain and result constraints before publication.

use codex_hepta_types::StableId;

use super::super::ArithmeticInvariant;
use super::super::LOCAL_NO_INTERVENTION_ID;
use super::super::LocalHardConstraint;
use super::super::LocalShadowError;
use super::super::LocalShadowInput;
use super::Plan;
use super::codec;
use super::codec::word;

pub(super) fn require(value: bool) {
    assert!(
        value,
        "HIA local shadow reply violates its original-input constraints"
    );
}

pub(super) fn zeros(raw: &[u8], start: usize, end: usize) {
    require(raw[start..end].iter().all(|byte| *byte == 0));
}

pub(super) fn constraint_key(constraint: &LocalHardConstraint) -> (u8, &StableId, &StableId) {
    match constraint {
        LocalHardConstraint::Conflict {
            left_candidate_id,
            right_candidate_id,
            ..
        } => (0, left_candidate_id, right_candidate_id),
        LocalHardConstraint::Requires {
            candidate_id,
            prerequisite_candidate_id,
            ..
        } => (1, candidate_id, prerequisite_candidate_id),
    }
}

/// Success is admitted only inside the original structural domain. These
/// constraints do not choose an error, repair input, sort it or select a plan.
fn success_domain(input: &LocalShadowInput) {
    require(codec::body_present(input));
    require(!input.decision_id.as_str().is_empty());
    require(
        !input.objective_digest.is_zero()
            && !input.state_digest.is_zero()
            && !input.registry_snapshot_digest.is_zero()
            && !input.no_intervention.registry_digest.is_zero()
            && !input.no_intervention.support_reference_digest.is_zero()
            && input.no_intervention.registry_digest == input.registry_snapshot_digest
            && input.no_intervention.arm_id.as_str() == LOCAL_NO_INTERVENTION_ID,
    );
    for (index, candidate) in input.factor_candidates.iter().enumerate() {
        require(
            candidate.admitted
                && candidate.legal
                && candidate.cost > 0
                && !candidate.support_digest.is_zero()
                && candidate.registry_digest == input.registry_snapshot_digest
                && candidate.candidate_id != input.no_intervention.arm_id,
        );
        require(input.factor_candidates[..index].iter().all(|prior| {
            prior.candidate_id != candidate.candidate_id
                && prior.factor_id != candidate.factor_id
                && prior.realization_id != candidate.realization_id
        }));
    }
    require(
        input
            .factor_candidates
            .windows(2)
            .all(|pair| pair[0].candidate_id < pair[1].candidate_id),
    );
    let known = |id: &StableId| {
        input
            .factor_candidates
            .iter()
            .any(|candidate| &candidate.candidate_id == id)
    };
    for edge in &input.interaction_edges {
        require(
            edge.left_candidate_id < edge.right_candidate_id
                && known(&edge.left_candidate_id)
                && known(&edge.right_candidate_id)
                && !edge.support_reference_digest.is_zero(),
        );
    }
    require(input.interaction_edges.windows(2).all(|pair| {
        (&pair[0].left_candidate_id, &pair[0].right_candidate_id)
            < (&pair[1].left_candidate_id, &pair[1].right_candidate_id)
    }));
    for constraint in &input.hard_constraints {
        let (kind, left, right) = constraint_key(constraint);
        let support = match constraint {
            LocalHardConstraint::Conflict {
                support_reference_digest,
                ..
            }
            | LocalHardConstraint::Requires {
                support_reference_digest,
                ..
            } => support_reference_digest,
        };
        require(
            left != right
                && (kind == 1 || left < right)
                && known(left)
                && known(right)
                && !support.is_zero(),
        );
    }
    require(
        input
            .hard_constraints
            .windows(2)
            .all(|pair| constraint_key(&pair[0]) < constraint_key(&pair[1])),
    );
    if input.maximum_selected_factors > 1 {
        for (index, left) in input.factor_candidates.iter().enumerate() {
            for right in input.factor_candidates.iter().skip(index + 1) {
                require(input.interaction_edges.iter().any(|edge| {
                    edge.left_candidate_id == left.candidate_id
                        && edge.right_candidate_id == right.candidate_id
                }));
            }
        }
    }
}

fn plan_prefix(input: &LocalShadowInput, output: &[u8]) -> (Plan, Vec<i64>) {
    let count = usize::try_from(word(output, /*offset*/ 40))
        .unwrap_or_else(|error| panic!("local shadow selected count: {error}"));
    require(
        count <= 16
            && count <= input.maximum_selected_factors
            && count <= input.factor_candidates.len(),
    );
    let mut selected = Vec::with_capacity(count);
    let mut marginals = Vec::with_capacity(count);
    let mut cost = 0_u64;
    let mut gain = 0_i64;
    for position in 0..count {
        let at = codec::RECORDS + position * 16;
        let index = usize::try_from(word(output, at))
            .unwrap_or_else(|error| panic!("local shadow selected index: {error}"));
        require(index < input.factor_candidates.len() && !selected.contains(&index));
        let marginal = word(output, at + 8) as i64;
        require(marginal > 0);
        cost = cost
            .checked_add(input.factor_candidates[index].cost)
            .unwrap_or_else(|| panic!("HIA local shadow cost overflow"));
        gain = gain
            .checked_add(marginal)
            .unwrap_or_else(|| panic!("HIA local shadow gain overflow"));
        selected.push(index);
        marginals.push(marginal);
    }
    let remaining = word(output, /*offset*/ 56);
    require(cost == word(output, /*offset*/ 48) && gain as u64 == word(output, /*offset*/ 64));
    require(cost.checked_add(remaining) == Some(input.token_budget));
    (
        Plan {
            selected,
            total_cost: cost,
            remaining,
            gain,
        },
        marginals,
    )
}

pub(super) fn decode(
    input: &LocalShadowInput,
    source: &[u8],
    written: u32,
    output: &[u8],
) -> Result<Plan, LocalShadowError> {
    require(
        source.len() == codec::SOURCE_BYTES
            && written as usize == codec::REPLY_BYTES
            && output.len() == codec::REPLY_BYTES + 32,
    );
    require(word(output, /*offset*/ 0) == 1 && word(output, /*offset*/ 8) == 1);
    require(&output[128..codec::RECORDS] == source);
    require(
        output[codec::REPLY_BYTES..]
            .iter()
            .all(|byte| *byte == 0xa5),
    );
    for (offset, value) in [
        (72, codec::count(input.factor_candidates.len())),
        (80, codec::count(input.maximum_selected_factors)),
        (88, codec::count(input.interaction_edges.len())),
        (96, codec::count(input.hard_constraints.len())),
        (104, input.token_budget),
        (112, codec::SOURCE_BYTES as u64),
    ] {
        require(word(output, offset) == value);
    }
    let status = word(output, /*offset*/ 16);
    if status == 38 {
        // In the original admitted domain every positive selected cost is at
        // most remaining, and total_cost + remaining equals budget <= 1e6.
        // Neither original token checked_add nor checked_sub can overflow.
        panic!("HIA local shadow claimed an unreachable token-accounting failure");
    }
    if status == 39 {
        success_domain(input);
        let (prefix, marginals) = plan_prefix(input, output);
        let failed_index = usize::try_from(word(output, /*offset*/ 32))
            .unwrap_or_else(|error| panic!("local shadow failing candidate index: {error}"));
        super::trace::admit_arithmetic_failure(
            input,
            output,
            &prefix,
            &marginals,
            word(output, /*offset*/ 24),
            failed_index,
        );
        return Err(LocalShadowError::ArithmeticInvariant(
            ArithmeticInvariant::FixedPointOverflow,
        ));
    }
    if status != 0 {
        zeros(output, /*start*/ 40, /*end*/ 72);
        require(word(output, /*offset*/ 120) == 0);
        zeros(output, codec::RECORDS, codec::REPLY_BYTES);
        return Err(super::reply_errors::decode(
            input,
            status,
            word(output, /*offset*/ 24),
            word(output, /*offset*/ 32),
        ));
    }
    require(word(output, /*offset*/ 24) == 0 && word(output, /*offset*/ 32) == 0);
    success_domain(input);
    let (plan, marginals) = plan_prefix(input, output);
    let count = plan.selected.len();
    zeros(output, codec::RECORDS + count * 16, codec::TRACE);
    let rounds = usize::try_from(word(output, /*offset*/ 120))
        .unwrap_or_else(|error| panic!("local shadow witness round count: {error}"));
    require(rounds == count + usize::from(count < input.maximum_selected_factors) && rounds <= 16);
    super::trace::admit(input, output, &plan, &marginals, rounds);
    Ok(plan)
}
