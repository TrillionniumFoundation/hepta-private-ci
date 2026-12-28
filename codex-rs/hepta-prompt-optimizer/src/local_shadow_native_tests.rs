use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::super::*;
use super::codec;

// These exact original blocks are separate from the live native branch. The
// raw gate additionally executes the complete frozen original module and its
// complete original type modules in two independent Rust profiles.
mod original {
    use std::collections::BTreeSet;

    use super::super::super::*;

    mod validation {
        include!(concat!(env!("CARGO_MANIFEST_DIR"), "/../../hia/tests/fixtures/prompt_local_shadow/original_validation.rs.txt"));
    }
    use validation::validate_input_structure;

    include!(concat!(env!("CARGO_MANIFEST_DIR"), "/../../hia/tests/fixtures/prompt_local_shadow/original_helpers.rs.txt"));
    include!(concat!(env!("CARGO_MANIFEST_DIR"), "/../../hia/tests/fixtures/prompt_local_shadow/original_calculate.rs.txt"));
}

fn id(value: impl Into<String>) -> StableId {
    StableId::new(value.into()).unwrap_or_else(|error| panic!("fixture StableId: {error}"))
}

fn input(count: usize, maximum: usize) -> LocalShadowInput {
    let registry = Digest32::from_array([3; 32]);
    LocalShadowInput {
        decision_id: id("local.shadow.native"),
        objective_digest: Digest32::from_array([1; 32]),
        state_digest: Digest32::from_array([2; 32]),
        registry_snapshot_digest: registry,
        token_budget: 1_000_000,
        maximum_selected_factors: maximum,
        no_intervention: LocalNoInterventionBaseline {
            arm_id: id(LOCAL_NO_INTERVENTION_ID),
            registry_digest: registry,
            support_reference_digest: Digest32::from_array([4; 32]),
        },
        factor_candidates: (0..count)
            .map(|index| PromptCandidate {
                candidate_id: id(format!("candidate:{index:03}")),
                factor_id: id(format!("factor:{index:03}")),
                realization_id: id(format!("realization:{index:03}")),
                admitted: true,
                legal: true,
                expected_gain: FixedQ32::from_raw(100 - index as i64),
                cost: 1,
                registry_digest: registry,
                support_digest: Digest32::from_array([5; 32]),
            })
            .collect(),
        interaction_edges: Vec::new(),
        hard_constraints: Vec::new(),
    }
}

fn complete_pairs(value: &mut LocalShadowInput) {
    value.interaction_edges.clear();
    for (index, left) in value.factor_candidates.iter().enumerate() {
        for right in value.factor_candidates.iter().skip(index + 1) {
            value.interaction_edges.push(LocalPairInteraction {
                left_candidate_id: left.candidate_id.clone(),
                right_candidate_id: right.candidate_id.clone(),
                caller_supplied_marginal_gain: FixedQ32::ZERO,
                support_reference_digest: Digest32::from_array([6; 32]),
            });
        }
    }
}

fn compare(value: LocalShadowInput) {
    let expected = original::calculate_local_shadow(value.clone());
    let actual = calculate_local_shadow(value);
    assert_eq!(actual, expected);
}

#[test]
fn complete_original_result_matches_at_all_original_capacity_boundaries() {
    compare(input(/*count*/ 0, /*maximum*/ 0));
    compare(input(/*count*/ 0, /*maximum*/ 16));
    compare(input(/*count*/ 127, /*maximum*/ 1));
    compare(input(/*count*/ 128, /*maximum*/ 1));
    compare(input(/*count*/ 1, /*maximum*/ 17));
    compare(input(/*count*/ 1, /*maximum*/ usize::MAX));

    let mut multi = input(/*count*/ 32, /*maximum*/ 16);
    complete_pairs(&mut multi);
    assert_eq!(multi.interaction_edges.len(), 496);
    compare(multi);

    let mut edges = input(/*count*/ 33, /*maximum*/ 1);
    complete_pairs(&mut edges);
    edges.interaction_edges.truncate(512);
    compare(edges.clone());
    edges.interaction_edges.push(edges.interaction_edges[0].clone());
    compare(edges);

    let mut constraints = input(/*count*/ 33, /*maximum*/ 1);
    for left in &constraints.factor_candidates {
        for right in &constraints.factor_candidates {
            if left.candidate_id != right.candidate_id {
                constraints.hard_constraints.push(LocalHardConstraint::Requires {
                    candidate_id: left.candidate_id.clone(),
                    prerequisite_candidate_id: right.candidate_id.clone(),
                    support_reference_digest: Digest32::from_array([7; 32]),
                });
            }
        }
    }
    constraints.hard_constraints.truncate(512);
    compare(constraints.clone());
    constraints.hard_constraints.push(constraints.hard_constraints[0].clone());
    compare(constraints);
}

#[test]
fn original_signed_extremes_overflow_and_first_error_are_preserved() {
    for gain in [i64::MIN, -1, 0, 1, i64::MAX] {
        let mut value = input(/*count*/ 1, /*maximum*/ 1);
        value.factor_candidates[0].expected_gain = FixedQ32::from_raw(gain);
        compare(value);
    }
    let mut overflow = input(/*count*/ 2, /*maximum*/ 2);
    complete_pairs(&mut overflow);
    overflow.factor_candidates[0].expected_gain = FixedQ32::from_raw(i64::MAX);
    overflow.factor_candidates[1].expected_gain = FixedQ32::from_raw(1);
    compare(overflow.clone());
    overflow.interaction_edges[0].caller_supplied_marginal_gain = FixedQ32::from_raw(i64::MAX);
    compare(overflow);
    let mut malformed = input(/*count*/ 128, /*maximum*/ usize::MAX);
    malformed.token_budget = u64::MAX;
    malformed.objective_digest = Digest32::ZERO;
    malformed.no_intervention.arm_id = id("wrong-baseline");
    compare(malformed);
    let mut precedence = input(/*count*/ 2, /*maximum*/ 2);
    precedence.factor_candidates[1].candidate_id = precedence.factor_candidates[0].candidate_id.clone();
    precedence.factor_candidates[1].admitted = false;
    compare(precedence);
}

#[test]
fn actual_native_reply_rejects_coordinated_selection_and_trace_corruption() {
    let mut value = input(/*count*/ 3, /*maximum*/ 2);
    complete_pairs(&mut value);
    for (candidate, gain) in value.factor_candidates.iter_mut().zip([9, 5, 1]) {
        candidate.expected_gain = FixedQ32::from_raw(gain);
    }
    value.token_budget = 3;
    let expected = original::calculate_local_shadow(value.clone());
    assert_eq!(calculate_local_shadow(value.clone()), expected);
    for mutation in 0..9 {
        let result = catch_unwind(AssertUnwindSafe(|| {
            super::execute(value.clone(), |source, output, workspace| {
                let written = codex_utils_hia_native::prompt_local_shadow(source, output, workspace)
                    .unwrap_or_else(|error| panic!("actual fixture native call: {error}"));
                match mutation {
                    0 => {
                        // Correct echo, counts, cost and total gain, but a worse
                        // candidate has been promoted to the first position.
                        codec::put(output, codec::RECORDS, /*value*/ 1);
                        codec::put(output, codec::RECORDS + 8, /*value*/ 5);
                        codec::put(output, codec::RECORDS + 16, /*value*/ 0);
                        codec::put(output, codec::RECORDS + 24, /*value*/ 9);
                    }
                    1 => {
                        // Coordinately change result and witness gain. The
                        // witness must still bind the original input field.
                        codec::put(output, codec::RECORDS + 8, /*value*/ 100);
                        codec::put(output, /*offset*/ 64, /*value*/ 105);
                        codec::put(output, codec::TRACE + 16, /*value*/ 100);
                    }
                    2 => {
                        let second = codec::TRACE + 127 * codec::TRACE_ROW + codec::TRACE_ROW;
                        codec::put(output, codec::RECORDS + 24, /*value*/ 100);
                        codec::put(output, /*offset*/ 64, /*value*/ 109);
                        codec::put(output, second + 32, /*value*/ 100);
                    }
                    3 => {
                        codec::put(output, /*offset*/ 40, /*value*/ 0);
                        codec::put(output, /*offset*/ 48, /*value*/ 0);
                        codec::put(output, /*offset*/ 56, /*value*/ 3);
                        codec::put(output, /*offset*/ 64, /*value*/ 0);
                        codec::put(output, /*offset*/ 120, /*value*/ 1);
                        output[codec::RECORDS..codec::TRACE].fill(0);
                        output[codec::TRACE + 127 * codec::TRACE_ROW..codec::REPLY_BYTES].fill(0);
                    }
                    4 => {
                        codec::put(output, /*offset*/ 48, /*value*/ 4);
                        codec::put(output, /*offset*/ 56, u64::MAX);
                    }
                    5 => codec::put(output, codec::RECORDS + 16, /*value*/ 0),
                    6 => output[128 + 336] ^= 1,
                    7 => codec::put(output, /*offset*/ 120, /*value*/ 1),
                    8 => codec::put(output, codec::TRACE + 2 * codec::TRACE_ROW, /*value*/ 1),
                    _ => unreachable!(),
                }
                written
            })
        }));
        assert!(result.is_err(), "corrupted native reply was accepted: {mutation}");
    }
}

#[test]
fn success_reply_cannot_publish_an_input_outside_original_domain() {
    let mut valid = input(/*count*/ 0, /*maximum*/ 0);
    let source = codec::encode(&valid);
    let mut reply = vec![0xa5; codec::REPLY_BYTES + 32];
    let mut workspace = vec![0x5a; codec::WORK_BYTES];
    let written = codex_utils_hia_native::prompt_local_shadow(&source, &mut reply, &mut workspace)
        .unwrap_or_else(|error| panic!("actual fixture native call: {error}"));
    valid.no_intervention.registry_digest = Digest32::from_array([9; 32]);
    let rejected = catch_unwind(AssertUnwindSafe(|| {
        super::execute(valid, |new_source, output, _workspace| {
            output.copy_from_slice(&reply);
            output[128..codec::RECORDS].copy_from_slice(new_source);
            written
        })
    }));
    assert!(rejected.is_err());
}
