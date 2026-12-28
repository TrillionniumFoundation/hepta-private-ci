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
        include!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../hia/tests/fixtures/prompt_local_shadow/original_validation.rs.txt"
        ));
    }
    use validation::validate_input_structure;

    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/prompt_local_shadow/original_helpers.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/prompt_local_shadow/original_calculate.rs.txt"
    ));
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
    edges
        .interaction_edges
        .push(edges.interaction_edges[0].clone());
    compare(edges);

    let mut constraints = input(/*count*/ 33, /*maximum*/ 1);
    for left in &constraints.factor_candidates {
        for right in &constraints.factor_candidates {
            if left.candidate_id != right.candidate_id {
                constraints
                    .hard_constraints
                    .push(LocalHardConstraint::Requires {
                        candidate_id: left.candidate_id.clone(),
                        prerequisite_candidate_id: right.candidate_id.clone(),
                        support_reference_digest: Digest32::from_array([7; 32]),
                    });
            }
        }
    }
    constraints.hard_constraints.truncate(512);
    compare(constraints.clone());
    constraints
        .hard_constraints
        .push(constraints.hard_constraints[0].clone());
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
    precedence.factor_candidates[1].candidate_id =
        precedence.factor_candidates[0].candidate_id.clone();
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
                let written =
                    codex_utils_hia_native::prompt_local_shadow(source, output, workspace)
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
                    8 => codec::put(
                        output,
                        codec::TRACE + 2 * codec::TRACE_ROW,
                        /*value*/ 1,
                    ),
                    _ => unreachable!(),
                }
                written
            })
        }));
        assert!(
            result.is_err(),
            "corrupted native reply was accepted: {mutation}"
        );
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

fn altered_error_is_rejected(value: &LocalShadowInput, change: impl Fn(&mut [u8])) {
    let result = catch_unwind(AssertUnwindSafe(|| {
        super::execute(value.clone(), |source, output, workspace| {
            let written = codex_utils_hia_native::prompt_local_shadow(source, output, workspace)
                .unwrap_or_else(|error| panic!("actual fixture native call: {error}"));
            change(output);
            written
        })
    }));
    assert!(
        result.is_err(),
        "a forged original-error location was accepted"
    );
}

#[test]
fn correct_error_frames_cannot_skip_an_earlier_original_failure() {
    let mut examples = Vec::new();
    let mut value = input(/*count*/ 0, /*maximum*/ 0);
    value.objective_digest = Digest32::ZERO;
    value.state_digest = Digest32::ZERO;
    examples.push((value, 9, 0, 0));

    let mut value = input(/*count*/ 0, /*maximum*/ 0);
    value.no_intervention.arm_id = id("wrong-baseline");
    value.no_intervention.support_reference_digest = Digest32::ZERO;
    examples.push((value, 13, 0, 0));

    let mut value = input(/*count*/ 2, /*maximum*/ 1);
    value.factor_candidates[0].registry_digest = Digest32::ZERO;
    value.factor_candidates[1].admitted = false;
    examples.push((value, 23, 1, 0));

    let mut value = input(/*count*/ 1, /*maximum*/ 1);
    value.factor_candidates[0].registry_digest = Digest32::ZERO;
    value.factor_candidates[0].support_digest = Digest32::ZERO;
    examples.push((value, 22, 0, 0));

    let mut value = input(/*count*/ 2, /*maximum*/ 1);
    value.factor_candidates[1].candidate_id = value.factor_candidates[0].candidate_id.clone();
    value.factor_candidates[1].factor_id = value.factor_candidates[0].factor_id.clone();
    examples.push((value, 19, 1, 0));

    let mut value = input(/*count*/ 1, /*maximum*/ 1);
    value.factor_candidates[0].legal = false;
    value.factor_candidates[0].cost = 0;
    examples.push((value, 25, 0, 0));

    let mut value = input(/*count*/ 2, /*maximum*/ 1);
    value.factor_candidates.reverse();
    value.factor_candidates[1].admitted = false;
    examples.push((value, 26, 1, 0));

    let mut value = input(/*count*/ 2, /*maximum*/ 2);
    complete_pairs(&mut value);
    value.interaction_edges[0].left_candidate_id = id("unknown:a");
    value.interaction_edges[0].right_candidate_id = id("unknown:b");
    examples.push((value, 28, 0, 1));

    let mut value = input(/*count*/ 3, /*maximum*/ 2);
    complete_pairs(&mut value);
    value.interaction_edges[0].support_reference_digest = Digest32::ZERO;
    value.interaction_edges[1].support_reference_digest = Digest32::ZERO;
    examples.push((value, 29, 1, 0));

    let mut value = input(/*count*/ 2, /*maximum*/ 1);
    value.hard_constraints.push(LocalHardConstraint::Requires {
        candidate_id: id("unknown:a"),
        prerequisite_candidate_id: id("unknown:b"),
        support_reference_digest: Digest32::from_array([7; 32]),
    });
    examples.push((value, 33, 0, 1));

    let mut value = input(/*count*/ 2, /*maximum*/ 1);
    value.hard_constraints.push(LocalHardConstraint::Conflict {
        left_candidate_id: value.factor_candidates[0].candidate_id.clone(),
        right_candidate_id: value.factor_candidates[0].candidate_id.clone(),
        support_reference_digest: Digest32::ZERO,
    });
    examples.push((value, 34, 0, 0));
    examples.push((input(/*count*/ 3, /*maximum*/ 3), 37, 0, 2));

    for (value, status, first, second) in examples {
        let expected = original::calculate_local_shadow(value.clone());
        assert!(expected.is_err());
        assert_eq!(calculate_local_shadow(value.clone()), expected);
        altered_error_is_rejected(&value, |output| {
            // Only the declared location changes. The real frame, complete
            // input echo, and canonical all-zero domain-error body remain.
            codec::put(output, /*offset*/ 16, status);
            codec::put(output, /*offset*/ 24, first);
            codec::put(output, /*offset*/ 32, second);
        });
    }
}

#[test]
fn successful_execution_cannot_be_relabelled_as_an_arithmetic_failure() {
    let mut value = input(/*count*/ 2, /*maximum*/ 2);
    complete_pairs(&mut value);
    let expected = original::calculate_local_shadow(value.clone());
    assert!(expected.is_ok());
    assert_eq!(calculate_local_shadow(value.clone()), expected);
    for status in [38, 39] {
        altered_error_is_rejected(&value, |output| {
            codec::put(output, /*offset*/ 16, status);
            codec::put(output, /*offset*/ 24, /*value*/ 0);
            codec::put(output, /*offset*/ 32, /*value*/ 0);
            output[40..72].fill(0);
            codec::put(output, /*offset*/ 120, /*value*/ 0);
            output[codec::RECORDS..codec::REPLY_BYTES].fill(0);
        });
    }
    altered_error_is_rejected(&value, |output| {
        // Both complete rounds and the actual second winner remain valid.
        // Re-label that winner as pending and claim its gain addition fails.
        codec::put(output, /*offset*/ 16, /*value*/ 39);
        codec::put(output, /*offset*/ 24, /*value*/ 2);
        codec::put(output, /*offset*/ 32, /*value*/ 1);
        codec::put(output, /*offset*/ 40, /*value*/ 1);
        codec::put(output, /*offset*/ 48, /*value*/ 1);
        codec::put(output, /*offset*/ 56, value.token_budget - 1);
        codec::put(output, /*offset*/ 64, /*value*/ 100);
        assert_eq!(codec::word(output, /*offset*/ 120), 2);
    });
}

#[test]
fn actual_overflow_reply_binds_completed_rounds_and_the_first_failed_addition() {
    for kind in [1, 2] {
        let mut value = input(/*count*/ 2, /*maximum*/ 2);
        complete_pairs(&mut value);
        value.factor_candidates[0].expected_gain = FixedQ32::from_raw(i64::MAX);
        value.factor_candidates[1].expected_gain = FixedQ32::from_raw(1);
        if kind == 1 {
            value.interaction_edges[0].caller_supplied_marginal_gain = FixedQ32::from_raw(i64::MAX);
        }
        let expected = Err(LocalShadowError::ArithmeticInvariant(
            ArithmeticInvariant::FixedPointOverflow,
        ));
        assert_eq!(original::calculate_local_shadow(value.clone()), expected);
        assert_eq!(calculate_local_shadow(value.clone()), expected);
        for mutation in 0..8 {
            altered_error_is_rejected(&value, |output| {
                assert_eq!(codec::word(output, /*offset*/ 16), 39);
                assert_eq!(codec::word(output, /*offset*/ 24), kind);
                let failing = codec::TRACE + (127 + 1) * codec::TRACE_ROW;
                match mutation {
                    0 => codec::put(output, /*offset*/ 32, /*value*/ 0),
                    1 => codec::put(output, codec::RECORDS, /*value*/ 1),
                    2 => codec::put(output, codec::TRACE, /*value*/ 0),
                    3 => codec::put(output, /*offset*/ 120, /*value*/ 1),
                    4 if kind == 1 => codec::put(output, failing + 8, /*value*/ 1),
                    4 => codec::put(output, codec::RECORDS + 24, /*value*/ 0),
                    5 if kind == 1 => codec::put(output, failing + 24, /*value*/ 1),
                    5 => codec::put(output, codec::RECORDS + 16, /*value*/ 0),
                    6 if kind == 1 => codec::put(output, failing + 32, /*value*/ 1),
                    6 => codec::put(output, codec::RECORDS + 24, i64::MAX as u64),
                    7 => codec::put(output, failing + codec::TRACE_ROW, /*value*/ 1),
                    _ => unreachable!(),
                }
            });
        }
    }
}
