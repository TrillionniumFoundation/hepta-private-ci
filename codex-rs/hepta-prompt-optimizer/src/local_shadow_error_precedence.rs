//! Check constraints preceding the exact error location supplied by HIA.
//! No error, sorted input, winner, or replacement plan is produced here.

use codex_hepta_types::StableId;

use super::super::LOCAL_NO_INTERVENTION_ID;
use super::super::LocalHardConstraint;
use super::super::LocalShadowInput;
use super::codec;
use super::reply::constraint_key;
use super::reply::require;

struct Location {
    status: u64,
    first: u64,
    second: u64,
}

impl Location {
    // Reaching this exact supplied location ends only the predecessor proof.
    // The existing error decoder separately requires its own condition to fail.
    fn reached(&self, status: u64, first: usize, second: Option<u64>, valid: bool) -> bool {
        if self.status == status
            && self.first == codec::count(first)
            && second.is_none_or(|value| self.second == value)
        {
            return true;
        }
        require(valid);
        false
    }
}

fn known(input: &LocalShadowInput, id: &StableId) -> bool {
    input
        .factor_candidates
        .iter()
        .any(|candidate| &candidate.candidate_id == id)
}

pub(super) fn admit(input: &LocalShadowInput, status: u64, first: u64, second: u64) {
    require(codec::body_present(input) && (7..=37).contains(&status));
    let location = Location {
        status,
        first,
        second,
    };
    for (code, valid) in [
        (7, !input.decision_id.as_str().is_empty()),
        (8, !input.objective_digest.is_zero()),
        (9, !input.state_digest.is_zero()),
        (10, !input.registry_snapshot_digest.is_zero()),
        (11, !input.no_intervention.registry_digest.is_zero()),
        (
            12,
            input.no_intervention.arm_id.as_str() == LOCAL_NO_INTERVENTION_ID,
        ),
        (
            13,
            !input.no_intervention.support_reference_digest.is_zero(),
        ),
        (
            14,
            input.no_intervention.registry_digest == input.registry_snapshot_digest,
        ),
    ] {
        if location.reached(code, /*first*/ 0, /*second*/ Some(0), valid) {
            return;
        }
    }
    for (index, candidate) in input.factor_candidates.iter().enumerate() {
        let prior = &input.factor_candidates[..index];
        let checks = [
            (15, Some(0), !candidate.candidate_id.as_str().is_empty()),
            (16, Some(0), !candidate.factor_id.as_str().is_empty()),
            (17, Some(0), !candidate.realization_id.as_str().is_empty()),
            (
                18,
                Some(u64::MAX),
                candidate.candidate_id != input.no_intervention.arm_id,
            ),
            (
                18,
                None,
                prior
                    .iter()
                    .all(|row| row.candidate_id != candidate.candidate_id),
            ),
            (
                19,
                None,
                prior.iter().all(|row| row.factor_id != candidate.factor_id),
            ),
            (
                20,
                None,
                prior
                    .iter()
                    .all(|row| row.realization_id != candidate.realization_id),
            ),
            (
                21,
                Some(0),
                candidate.registry_digest == input.registry_snapshot_digest,
            ),
            (22, Some(0), !candidate.support_digest.is_zero()),
            (23, Some(0), candidate.admitted),
            (24, Some(0), candidate.legal),
            (25, Some(0), candidate.cost > 0),
        ];
        for (code, witness, valid) in checks {
            if location.reached(code, index, witness, valid) {
                return;
            }
        }
    }
    // The original checks every row before checking adjacent ordering.
    for (index, pair) in input.factor_candidates.windows(2).enumerate() {
        if location.reached(
            26,
            index + 1,
            /*second*/ Some(0),
            pair[0].candidate_id < pair[1].candidate_id,
        ) {
            return;
        }
    }
    for (index, edge) in input.interaction_edges.iter().enumerate() {
        let checks = [
            (
                27,
                Some(0),
                edge.left_candidate_id < edge.right_candidate_id,
            ),
            (28, Some(0), known(input, &edge.left_candidate_id)),
            (28, Some(1), known(input, &edge.right_candidate_id)),
            (29, Some(0), !edge.support_reference_digest.is_zero()),
            (
                30,
                None,
                input.interaction_edges[..index].iter().all(|prior| {
                    (&prior.left_candidate_id, &prior.right_candidate_id)
                        != (&edge.left_candidate_id, &edge.right_candidate_id)
                }),
            ),
        ];
        for (code, witness, valid) in checks {
            if location.reached(code, index, witness, valid) {
                return;
            }
        }
    }
    for (index, pair) in input.interaction_edges.windows(2).enumerate() {
        if location.reached(
            31,
            index + 1,
            /*second*/ Some(0),
            (&pair[0].left_candidate_id, &pair[0].right_candidate_id)
                < (&pair[1].left_candidate_id, &pair[1].right_candidate_id),
        ) {
            return;
        }
    }
    for (index, constraint) in input.hard_constraints.iter().enumerate() {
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
        let checks = [
            (32, Some(0), left != right && (kind == 1 || left < right)),
            (33, Some(0), known(input, left)),
            (33, Some(1), known(input, right)),
            (34, Some(0), !support.is_zero()),
            (
                35,
                None,
                input.hard_constraints[..index]
                    .iter()
                    .all(|prior| constraint_key(prior) != (kind, left, right)),
            ),
        ];
        for (code, witness, valid) in checks {
            if location.reached(code, index, witness, valid) {
                return;
            }
        }
    }
    for (index, pair) in input.hard_constraints.windows(2).enumerate() {
        if location.reached(
            36,
            index + 1,
            /*second*/ Some(0),
            constraint_key(&pair[0]) < constraint_key(&pair[1]),
        ) {
            return;
        }
    }
    if input.maximum_selected_factors > 1 {
        for (left, a) in input.factor_candidates.iter().enumerate() {
            for (right, b) in input.factor_candidates.iter().enumerate().skip(left + 1) {
                let present = input.interaction_edges.iter().any(|edge| {
                    edge.left_candidate_id == a.candidate_id
                        && edge.right_candidate_id == b.candidate_id
                });
                if location.reached(37, left, Some(codec::count(right)), present) {
                    return;
                }
            }
        }
    }
    panic!("HIA local shadow error location is outside the original validation order");
}
