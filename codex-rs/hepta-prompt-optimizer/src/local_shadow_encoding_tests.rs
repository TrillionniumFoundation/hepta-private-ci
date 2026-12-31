use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::super as dispatch;
use super::ProposalDigestInput;
use super::Segment;
use super::transport::BoundaryError;
use super::transport::Frame;
use super::transport::OUTPUT_CAPACITY;
use super::transport::SENTINEL;
use crate::PromptCandidate;
use crate::local_shadow::LocalHardConstraint;
use crate::local_shadow::LocalNoInterventionBaseline;
use crate::local_shadow::LocalPairInteraction;
use crate::local_shadow::LocalShadowInput;
use crate::local_shadow::LocalShadowSelection;

mod frozen {
    include!("../../../hia/oracles/prompt_local_shadow_encoding/optimizer_local_shadow_digest.rs");
}

fn id(index: usize, length: usize) -> StableId {
    let alphabet = b"aZ09._-:";
    let text: String = (0..length)
        .map(|offset| char::from(alphabet[(index + offset) % alphabet.len()]))
        .collect();
    StableId::new(text).unwrap_or_else(|error| panic!("fixture identifier: {error}"))
}

fn fixture(count: usize, id_length: usize) -> (LocalShadowInput, Vec<LocalShadowSelection>) {
    let mut factors = Vec::new();
    let mut interactions = Vec::new();
    let mut constraints = Vec::new();
    let mut selections = Vec::new();
    for index in 0..count {
        let left = id(index, id_length);
        let right = id(index + 1, id_length);
        let digest = Digest32::from_array([u8::try_from(index % 256).unwrap_or_default(); 32]);
        let gain = FixedQ32::from_raw([i64::MIN, -1, 0, i64::MAX][index % 4]);
        factors.push(PromptCandidate {
            candidate_id: left.clone(),
            factor_id: right.clone(),
            realization_id: id(index + 2, id_length),
            admitted: index % 2 == 0,
            legal: index % 3 == 0,
            expected_gain: gain,
            cost: [0, 1, u64::MAX][index % 3],
            registry_digest: digest,
            support_digest: Digest32::ZERO,
        });
        interactions.push(LocalPairInteraction {
            left_candidate_id: left.clone(),
            right_candidate_id: right.clone(),
            caller_supplied_marginal_gain: gain,
            support_reference_digest: digest,
        });
        constraints.push(if index % 2 == 0 {
            LocalHardConstraint::Conflict {
                left_candidate_id: left.clone(),
                right_candidate_id: right.clone(),
                support_reference_digest: digest,
            }
        } else {
            LocalHardConstraint::Requires {
                candidate_id: left.clone(),
                prerequisite_candidate_id: right.clone(),
                support_reference_digest: digest,
            }
        });
        selections.push(LocalShadowSelection {
            candidate_id: left,
            factor_id: right,
        });
    }
    (
        LocalShadowInput {
            decision_id: id(/*index*/ 3, id_length),
            objective_digest: Digest32::ZERO,
            state_digest: Digest32::from_array([0xff; 32]),
            registry_snapshot_digest: Digest32::ZERO,
            token_budget: u64::MAX,
            maximum_selected_factors: usize::MAX,
            no_intervention: LocalNoInterventionBaseline {
                arm_id: id(/*index*/ 4, id_length),
                registry_digest: Digest32::ZERO,
                support_reference_digest: Digest32::ZERO,
            },
            factor_candidates: factors,
            interaction_edges: interactions,
            hard_constraints: constraints,
        },
        selections,
    )
}

fn parts<'a>(
    input: &'a LocalShadowInput,
    selections: &'a [LocalShadowSelection],
) -> ProposalDigestInput<'a> {
    ProposalDigestInput {
        input,
        total_candidate_count: u32::MAX,
        candidate_input_digest: Digest32::ZERO,
        interaction_graph_digest: Digest32::from_array([0x55; 32]),
        hard_constraint_digest: Digest32::from_array([0xaa; 32]),
        selections,
        total_token_cost: u64::MAX,
        unspent_token_budget: 0,
        total_caller_supplied_gain: FixedQ32::from_raw(i64::MIN),
    }
}

fn compare_four(input: &LocalShadowInput, selections: &[LocalShadowSelection]) -> [Digest32; 4] {
    let values = parts(input, selections);
    let original_parts = frozen::ProposalDigestInput {
        input: values.input,
        total_candidate_count: values.total_candidate_count,
        candidate_input_digest: values.candidate_input_digest,
        interaction_graph_digest: values.interaction_graph_digest,
        hard_constraint_digest: values.hard_constraint_digest,
        selections: values.selections,
        total_token_cost: values.total_token_cost,
        unspent_token_budget: values.unspent_token_budget,
        total_caller_supplied_gain: values.total_caller_supplied_gain,
    };
    let expected = [
        frozen::digest_candidate_input(input, u32::MAX),
        frozen::digest_interactions(&input.interaction_edges),
        frozen::digest_hard_constraints(&input.hard_constraints),
        frozen::digest_proposal(original_parts),
    ];
    let actual = [
        dispatch::digest_candidate_input(input, u32::MAX),
        dispatch::digest_interactions(&input.interaction_edges),
        dispatch::digest_hard_constraints(&input.hard_constraints),
        dispatch::digest_proposal(values),
    ];
    assert_eq!(actual, expected);
    actual
}

#[test]
fn all_four_original_helpers_match_across_empty_duplicate_and_chunk_domains() {
    for count in [0, 1, 127, 128, 129, 1_023, 1_024, 1_025, 2_049] {
        for id_length in [1, 128] {
            let (input, selections) = fixture(count, id_length);
            compare_four(&input, &selections);
        }
    }
}

#[test]
fn original_row_order_is_preserved_without_sorting_or_deduplication() {
    let (mut input, mut selections) = fixture(/*count*/ 1_025, /*id_length*/ 8);
    let before = compare_four(&input, &selections);
    input.factor_candidates.swap(/*a*/ 0, /*b*/ 1_024);
    input.interaction_edges.swap(/*a*/ 1, /*b*/ 1_024);
    input.hard_constraints.swap(/*a*/ 0, /*b*/ 1_023);
    selections.swap(/*a*/ 1, /*b*/ 1_024);
    let after = compare_four(&input, &selections);
    for (left, right) in before.into_iter().zip(after) {
        assert_ne!(left, right);
    }
}

fn native_reply(segment: &Segment<'_>) -> (Frame, Vec<u8>, u32) {
    let frame = segment
        .frame()
        .unwrap_or_else(|error| panic!("fixture frame: {error:?}"));
    let before = frame.bytes.clone();
    let mut output = vec![SENTINEL; OUTPUT_CAPACITY];
    let written =
        codex_utils_hia_native::prompt_local_shadow_encoding(&frame.bytes, &mut output, &mut [])
            .unwrap_or_else(|error| panic!("native fixture: {error}"));
    assert_eq!(frame.bytes, before);
    assert!(
        frame
            .admit_reply(&before, &output, written, |payload| {
                segment.admit_payload(payload)
            })
            .is_ok()
    );
    (frame, output, written)
}

#[test]
fn full_candidate_chunk_stays_within_both_original_mebibyte_buffers() {
    let (input, _) = fixture(/*count*/ 1_024, /*id_length*/ 128);
    let segment = Segment::CandidateRows {
        total: 1_024,
        cursor: 0,
        rows: &input.factor_candidates,
    };
    let (frame, output, written) = native_reply(&segment);
    assert_eq!((frame.bytes.len(), written), (516_160, 1_006_720));
    assert!(output[1_006_720..].iter().all(|byte| *byte == SENTINEL));
}

#[test]
fn saturating_prefix_and_stream_coordinates_retain_the_full_u64_domain() {
    let (input, selections) = fixture(/*count*/ 1, /*id_length*/ 8);
    for total in [
        0,
        u64::from(u32::MAX) - 1,
        u64::from(u32::MAX),
        u64::from(u32::MAX) + 1,
        u64::MAX,
    ] {
        native_reply(&Segment::InteractionHeader { total });
        native_reply(&Segment::ConstraintHeader { total });
    }
    for segment in [
        Segment::CandidateRows {
            total: u64::MAX,
            cursor: u64::MAX - 1,
            rows: &input.factor_candidates,
        },
        Segment::InteractionRows {
            total: u64::MAX,
            cursor: u64::MAX - 1,
            rows: &input.interaction_edges,
        },
        Segment::ConstraintRows {
            total: u64::MAX,
            cursor: u64::MAX - 1,
            rows: &input.hard_constraints,
        },
        Segment::SelectionRows {
            total: u64::MAX,
            cursor: u64::MAX - 1,
            rows: &selections,
        },
    ] {
        native_reply(&segment);
    }
}

#[test]
fn all_nine_operations_reject_changed_header_echo_payload_tail_and_input() {
    let (input, selections) = fixture(/*count*/ 2, /*id_length*/ 8);
    let values = parts(&input, &selections);
    let segments = [
        Segment::CandidateHeader {
            input: &input,
            total_candidate_count: u32::MAX,
        },
        Segment::CandidateRows {
            total: 2,
            cursor: 0,
            rows: &input.factor_candidates,
        },
        Segment::InteractionHeader { total: 2 },
        Segment::InteractionRows {
            total: 2,
            cursor: 0,
            rows: &input.interaction_edges,
        },
        Segment::ConstraintHeader { total: 2 },
        Segment::ConstraintRows {
            total: 2,
            cursor: 0,
            rows: &input.hard_constraints,
        },
        Segment::ProposalHeader { parts: &values },
        Segment::SelectionRows {
            total: 2,
            cursor: 0,
            rows: &selections,
        },
        Segment::ProposalFooter { parts: &values },
    ];
    for segment in segments {
        let (mut frame, mut output, written) = native_reply(&segment);
        let before = frame.bytes.clone();
        let size = usize::try_from(written).unwrap_or_else(|error| panic!("{error}"));
        // A compact copy of the admitted reply keeps mutation tests bounded.
        output.truncate(size + 16);
        let pristine = output.clone();
        for offset in 0..size {
            output[offset] ^= 1;
            assert!(
                frame
                    .admit_reply(&before, &output, written, |payload| {
                        segment.admit_payload(payload)
                    })
                    .is_err(),
                "changed byte {offset} admitted"
            );
            output[offset] ^= 1;
        }
        let payload_start = 64 + before.len();
        output[payload_start] ^= 1;
        output[size - 1] ^= 1;
        assert!(
            frame
                .admit_reply(&before, &output, written, |payload| {
                    segment.admit_payload(payload)
                })
                .is_err()
        );
        output.copy_from_slice(&pristine);
        output[size] ^= 1;
        assert!(
            frame
                .admit_reply(&before, &output, written, |payload| {
                    segment.admit_payload(payload)
                })
                .is_err()
        );
        output.copy_from_slice(&pristine);
        let extended_payload =
            u64::try_from(size - payload_start + 1).unwrap_or_else(|error| panic!("{error}"));
        output[24..32].copy_from_slice(&extended_payload.to_le_bytes());
        output[size] = 0;
        assert!(
            frame
                .admit_reply(&before, &output, written + 1, |payload| {
                    segment.admit_payload(payload)
                })
                .is_err()
        );
        output.copy_from_slice(&pristine);
        for reported in [0, written - 1, u32::MAX - 1, u32::MAX] {
            assert!(
                frame
                    .admit_reply(&before, &output, reported, |payload| {
                        segment.admit_payload(payload)
                    })
                    .is_err()
            );
        }
        let last_source = frame.bytes.len() - 1;
        frame.bytes[last_source] ^= 1;
        output[64 + last_source] ^= 1;
        output[payload_start] ^= 1;
        assert_eq!(
            frame.admit_reply(&before, &output, written, |payload| {
                segment.admit_payload(payload)
            }),
            Err(BoundaryError::InputMutation),
        );
    }
}

#[test]
fn coherent_native_reply_for_different_transported_fields_is_not_admitted() {
    let (input, selections) = fixture(/*count*/ 2, /*id_length*/ 8);
    let values = parts(&input, &selections);
    for (segment, offset) in [
        (
            Segment::CandidateHeader {
                input: &input,
                total_candidate_count: u32::MAX,
            },
            64,
        ),
        (
            Segment::CandidateRows {
                total: 2,
                cursor: 0,
                rows: &input.factor_candidates,
            },
            496,
        ),
        (
            Segment::InteractionRows {
                total: 2,
                cursor: 0,
                rows: &input.interaction_edges,
            },
            336,
        ),
        (
            Segment::ConstraintRows {
                total: 2,
                cursor: 0,
                rows: &input.hard_constraints,
            },
            64,
        ),
        (Segment::ProposalHeader { parts: &values }, 304),
        (
            Segment::SelectionRows {
                total: 2,
                cursor: 0,
                rows: &selections,
            },
            72,
        ),
        (Segment::ProposalFooter { parts: &values }, 64),
    ] {
        let mut frame = segment.frame().unwrap_or_else(|error| panic!("{error:?}"));
        if matches!(segment, Segment::SelectionRows { .. }) {
            frame.bytes[offset] = b'B';
        } else {
            frame.bytes[offset] ^= 1;
        }
        let before = frame.bytes.clone();
        let mut output = vec![SENTINEL; OUTPUT_CAPACITY];
        let written = codex_utils_hia_native::prompt_local_shadow_encoding(
            &frame.bytes,
            &mut output,
            &mut [],
        )
        .unwrap_or_else(|error| panic!("valid changed transport: {error}"));
        // The native header and echo are correct for the altered transport.
        assert!(
            frame
                .admit_reply(&before, &output, written, |_| Ok(()))
                .is_ok()
        );
        // Admission must still compare against the unmodified typed arguments.
        assert!(
            frame
                .admit_reply(&before, &output, written, |payload| {
                    segment.admit_payload(payload)
                })
                .is_err()
        );
    }
    for (original, changed) in [
        (
            Segment::InteractionHeader { total: 2 },
            Segment::InteractionHeader { total: 3 },
        ),
        (
            Segment::ConstraintHeader { total: 2 },
            Segment::ConstraintHeader { total: 3 },
        ),
    ] {
        let (frame, output, written) = native_reply(&changed);
        assert!(
            frame
                .admit_reply(&frame.bytes, &output, written, |payload| {
                    original.admit_payload(payload)
                })
                .is_err()
        );
    }
}
