//! Lossless transport only; validation and selection decisions execute in HIA.

use super::super::LOCAL_MAX_TOKEN_BUDGET;
use super::super::LocalHardConstraint;
use super::super::LocalShadowInput;
use super::super::MAX_FACTOR_CANDIDATES;
use super::super::MAX_HARD_CONSTRAINT_EDGES;
use super::super::MAX_INTERACTION_EDGES;
use super::super::MAX_SELECTED_FACTORS;
use codex_hepta_types::StableId;

pub(super) const SOURCE_BYTES: usize = 384_008;
pub(super) const REPLY_BYTES: usize = 953_352;
pub(super) const WORK_BYTES: usize = 710_920;
pub(super) const FACTORS: usize = 512;
pub(super) const EDGES: usize = 64_520;
pub(super) const CONSTRAINTS: usize = 224_264;
pub(super) const RECORDS: usize = 384_136;
pub(super) const TRACE: usize = 384_392;
pub(super) const TRACE_ROW: usize = 280;

pub(super) fn put(raw: &mut [u8], offset: usize, value: u64) {
    raw[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

pub(super) fn word(raw: &[u8], offset: usize) -> u64 {
    let Some(bytes) = raw.get(offset..offset + 8) else {
        panic!("HIA local shadow word is outside its admitted frame");
    };
    let Ok(bytes) = <[u8; 8]>::try_from(bytes) else {
        panic!("HIA local shadow word has a different width");
    };
    u64::from_le_bytes(bytes)
}

pub(super) fn count(value: usize) -> u64 {
    match u64::try_from(value) {
        Ok(value) => value,
        Err(error) => panic!("local shadow usize exceeds the native u64 profile: {error}"),
    }
}

fn id(raw: &mut [u8], offset: usize, value: &StableId) {
    let bytes = value.as_str().as_bytes();
    assert!((1..=128).contains(&bytes.len()), "original StableId bound");
    put(raw, offset, count(bytes.len()));
    raw[offset + 8..offset + 8 + bytes.len()].copy_from_slice(bytes);
}

/// A transport shape choice. No error or replacement decision is returned here.
/// Oversized scalar headers remain full u64 values and use a canonical zero body.
pub(super) fn body_present(input: &LocalShadowInput) -> bool {
    input.factor_candidates.len() <= MAX_FACTOR_CANDIDATES
        && input.maximum_selected_factors <= MAX_SELECTED_FACTORS
        && input.interaction_edges.len() <= MAX_INTERACTION_EDGES
        && input.hard_constraints.len() <= MAX_HARD_CONSTRAINT_EDGES
        && input.token_budget <= LOCAL_MAX_TOKEN_BUDGET
}

pub(super) fn encode(input: &LocalShadowInput) -> Vec<u8> {
    let mut raw = vec![0; SOURCE_BYTES];
    for (offset, value) in [
        (0, 1),
        (8, 1),
        (16, count(input.factor_candidates.len())),
        (24, count(input.maximum_selected_factors)),
        (32, count(input.interaction_edges.len())),
        (40, count(input.hard_constraints.len())),
        (48, input.token_budget),
    ] {
        put(&mut raw, offset, value);
    }
    id(&mut raw, /*offset*/ 64, &input.decision_id);
    id(&mut raw, /*offset*/ 200, &input.no_intervention.arm_id);
    for (offset, digest) in [
        (336, input.objective_digest),
        (368, input.state_digest),
        (400, input.registry_snapshot_digest),
        (432, input.no_intervention.registry_digest),
        (464, input.no_intervention.support_reference_digest),
    ] {
        raw[offset..offset + 32].copy_from_slice(digest.as_array());
    }
    if !body_present(input) {
        return raw;
    }
    for (index, candidate) in input.factor_candidates.iter().enumerate() {
        let at = FACTORS + index * 504;
        id(&mut raw, at, &candidate.candidate_id);
        id(&mut raw, at + 136, &candidate.factor_id);
        id(&mut raw, at + 272, &candidate.realization_id);
        put(&mut raw, at + 408, u64::from(candidate.admitted));
        put(&mut raw, at + 416, u64::from(candidate.legal));
        put(&mut raw, at + 424, candidate.expected_gain.raw() as u64);
        put(&mut raw, at + 432, candidate.cost);
        raw[at + 440..at + 472].copy_from_slice(candidate.registry_digest.as_array());
        raw[at + 472..at + 504].copy_from_slice(candidate.support_digest.as_array());
    }
    for (index, edge) in input.interaction_edges.iter().enumerate() {
        let at = EDGES + index * 312;
        id(&mut raw, at, &edge.left_candidate_id);
        id(&mut raw, at + 136, &edge.right_candidate_id);
        put(
            &mut raw,
            at + 272,
            edge.caller_supplied_marginal_gain.raw() as u64,
        );
        raw[at + 280..at + 312].copy_from_slice(edge.support_reference_digest.as_array());
    }
    for (index, constraint) in input.hard_constraints.iter().enumerate() {
        let at = CONSTRAINTS + index * 312;
        let (kind, left, right, support) = match constraint {
            LocalHardConstraint::Conflict {
                left_candidate_id,
                right_candidate_id,
                support_reference_digest,
            } => (
                0,
                left_candidate_id,
                right_candidate_id,
                support_reference_digest,
            ),
            LocalHardConstraint::Requires {
                candidate_id,
                prerequisite_candidate_id,
                support_reference_digest,
            } => (
                1,
                candidate_id,
                prerequisite_candidate_id,
                support_reference_digest,
            ),
        };
        put(&mut raw, at, kind);
        id(&mut raw, at + 8, left);
        id(&mut raw, at + 144, right);
        raw[at + 280..at + 312].copy_from_slice(support.as_array());
    }
    raw
}
