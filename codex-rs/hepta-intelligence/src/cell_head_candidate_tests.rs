use std::fmt::Debug;

use codex_hepta_neuron::MAX_CELL_HEAD_Q24_V1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::analyze_cell_head_pair_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::decode_cell_head_canonical_v1;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::*;

const Q24: i64 = 1 << 24;

fn must<T, E: Debug>(value: Result<T, E>) -> T {
    value.unwrap_or_else(|error| panic!("fixture failure: {error:?}"))
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn head() -> CellHeadV1 {
    let cell = id("cell:materializer");
    let generation = must(Generation::new(/*value*/ 7));
    let encoder = Digest32::of_bytes(b"materializer-test-identity-encoder");
    let weights = vec![Q24, 0, 0, Q24, 0, 0];
    let bias = vec![0, 0, Q24 / 2];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, /*input_width*/ 2, /*action_width*/ 1, &weights,
        &bias, Q24,
    );
    must(CellHeadV1::new(
        cell, generation, encoder, digest, /*input_width*/ 2, /*action_width*/ 1,
        weights, bias, Q24,
    ))
}

fn edit(address: CellHeadParameterAddressV1, raw: i64) -> CellHeadParameterEditV1 {
    CellHeadParameterEditV1 {
        address,
        delta: ParameterDeltaV2 {
            layer_id: id("layer:declared"),
            parameter_id: id("parameter:one"),
            delta: FixedQ32::from_raw(raw),
            lower_bound: FixedQ32::from_raw(-(1 << 32)),
            upper_bound: FixedQ32::ONE,
            evidence_digest: Digest32::of_bytes(b"caller-supplied-evidence"),
        },
    }
}

fn weight() -> CellHeadParameterAddressV1 {
    CellHeadParameterAddressV1::Weight {
        row: CellHeadRowV1::Action(0),
        feature: 1,
    }
}

fn candidate(base: &CellHeadV1, edits: &[CellHeadParameterEditV1]) -> CellHeadCandidateV1 {
    must(materialize_cell_head_candidate_v1(
        base,
        base.head_digest(),
        must(base.generation().next()),
        edits,
    ))
}

struct IdentityEncoder;

impl SharedEncoderDriver for IdentityEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

#[test]
fn exact_signed_edits_produce_a_new_head_consumed_by_existing_evaluation() {
    let base = head();
    let frozen = base.clone();
    let old_bytes = base.canonical_bytes();
    let positive = edit(weight(), 1 << 31);
    let mut negative = edit(
        CellHeadParameterAddressV1::Bias {
            row: CellHeadRowV1::Value,
        },
        -(1 << 30),
    );
    negative.delta.parameter_id = id("parameter:two");
    let result = candidate(&base, &[positive.clone(), negative.clone()]);
    assert_eq!(result, candidate(&base, &[negative, positive]));
    assert_eq!(result.base_head_digest(), base.head_digest());
    assert_eq!(
        result.request_digest().to_string(),
        "f00980e920ebba02c36e591b98f0f52f45a2c159ea750fe16882e2250298b162"
    );
    assert_eq!(
        result.head().head_digest().to_string(),
        "9a6ba16af92d60c1c818b7c33911e8f06b1dc7ad66ea26650e9f164cb251c7fe"
    );
    assert_eq!(
        (
            result.head().encoder_digest(),
            result.head().input_width(),
            result.head().action_width(),
            result.head().abstain_threshold_q24()
        ),
        (
            base.encoder_digest(),
            base.input_width(),
            base.action_width(),
            base.abstain_threshold_q24()
        )
    );
    assert_eq!(result.head().weights_q24(), &[Q24, Q24 / 2, 0, Q24, 0, 0]);
    assert_eq!(result.head().bias_q24(), &[0, -Q24 / 4, Q24 / 2]);
    assert_eq!(
        Digest32::of_bytes(&result.head().canonical_bytes()),
        result.head().head_digest()
    );
    let encoded = result.head().canonical_bytes();
    let decoded = must(decode_cell_head_canonical_v1(
        &encoded,
        result.head().head_digest(),
    ));
    assert_eq!(&decoded, result.head());
    let bounds = must(analyze_cell_head_pair_v1(&base, &decoded));
    assert!(bounds.base_outputs_in_range());
    assert!(!bounds.candidate_outputs_in_range());
    let action = bounds.action_rows()[0];
    assert_eq!(
        (
            action.base_min_q24,
            action.base_max_q24,
            action.candidate_min_q24,
            action.candidate_max_q24,
            action.absolute_difference_bound_q24
        ),
        (-8 * Q24, 8 * Q24, -12 * Q24, 12 * Q24, 4 * Q24 as u64)
    );
    assert_eq!(
        bounds.value_row().absolute_difference_bound_q24,
        (Q24 / 4) as u64
    );
    assert_eq!(bounds.uncertainty_row().absolute_difference_bound_q24, 0);

    let features = vec![Q24 / 2, Q24 / 4];
    let mut request = SharedEncoderRequestV1 {
        request_id: id("execution:candidate"),
        generation: base.generation(),
        encoder_digest: base.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(&features),
        input_features_q24: features,
    };
    let mut old_encoder = must(SharedEncoderOwnerV1::new(
        base.encoder_digest(),
        base.generation(),
        IdentityEncoder,
    ));
    let old_batch = must(old_encoder.encode_for_cells(&request, &[base.cell_id().clone()]));
    let before = must(base.evaluate(&old_batch));
    assert_eq!(
        (before.action_logits_q24.as_ref(), before.value_q24),
        (&[Q24 / 2][..], Q24 / 4)
    );
    assert_eq!(
        decoded.evaluate(&old_batch),
        Err(CellHeadError::GenerationMismatch)
    );
    request.generation = result.head().generation();
    let mut new_encoder = must(SharedEncoderOwnerV1::new(
        base.encoder_digest(),
        request.generation,
        IdentityEncoder,
    ));
    let batch = must(new_encoder.encode_for_cells(&request, &[base.cell_id().clone()]));
    let after = must(decoded.evaluate(&batch));
    assert_eq!(
        (
            after.action_logits_q24.as_ref(),
            after.value_q24,
            after.uncertainty_q24,
            after.abstain
        ),
        (&[5 * Q24 / 8][..], 0, Q24 / 2, false)
    );
    assert_eq!(base, frozen);
    assert_eq!(base.canonical_bytes(), old_bytes);
    eprintln!(
        "HEPTA_HEAD_NUMERIC_MATERIALIZER {{\"base_digest\":\"{}\",\"candidate_digest\":\"{}\",\"base_full_domain\":true,\"candidate_full_domain\":false,\"candidate_actual_input_succeeded\":true,\"action_algebraic_min_q24\":{},\"action_algebraic_max_q24\":{},\"action_difference_bound_q24\":{}}}",
        base.head_digest(),
        decoded.head_digest(),
        action.candidate_min_q24,
        action.candidate_max_q24,
        action.absolute_difference_bound_q24
    );
    let encoded_hex: String = encoded.iter().map(|byte| format!("{byte:02x}")).collect();
    eprintln!(
        "HEPTA_HEAD_CODEC_ROUNDTRIP {{\"generation\":{},\"head_digest\":\"{}\",\"bytes_hex\":\"{encoded_hex}\",\"action_logits_q24\":{:?},\"value_q24\":{},\"uncertainty_q24\":{},\"old_batch_rejected\":true}}",
        decoded.generation().get(),
        decoded.head_digest(),
        after.action_logits_q24.as_ref(),
        after.value_q24,
        after.uncertainty_q24,
    );
}

#[test]
fn each_original_delta_field_and_typed_address_changes_the_request_digest() {
    let base = head();
    let original = edit(weight(), 1 << 30);
    let expected = candidate(&base, std::slice::from_ref(&original));
    for field in 0..7 {
        let mut changed = original.clone();
        match field {
            0 => changed.delta.layer_id = id("layer:other"),
            1 => changed.delta.parameter_id = id("parameter:other"),
            2 => changed.delta.delta = FixedQ32::from_raw((1 << 30) + 256),
            3 => changed.delta.lower_bound = FixedQ32::from_raw(-(2 << 32)),
            4 => changed.delta.upper_bound = FixedQ32::from_raw(2 << 32),
            5 => changed.delta.evidence_digest = Digest32::of_bytes(b"other-evidence"),
            6 => {
                changed.address = CellHeadParameterAddressV1::Bias {
                    row: CellHeadRowV1::Action(0),
                }
            }
            _ => unreachable!(),
        }
        assert_ne!(
            candidate(&base, &[changed]).request_digest(),
            expected.request_digest()
        );
    }
}

#[test]
fn wrong_base_wrong_generation_and_exhausted_generation_fail_closed() {
    let base = head();
    let edits = [edit(weight(), /*raw*/ 256)];
    assert_eq!(
        materialize_cell_head_candidate_v1(
            &base,
            Digest32::of_bytes(b"other-base"),
            must(base.generation().next()),
            &edits
        ),
        Err(CellHeadCandidateErrorV1::BaseMismatch)
    );
    for generation in [base.generation(), must(Generation::new(/*value*/ 9))] {
        assert_eq!(
            materialize_cell_head_candidate_v1(&base, base.head_digest(), generation, &edits),
            Err(CellHeadCandidateErrorV1::GenerationMismatch)
        );
    }
    let generation = must(Generation::new(u64::MAX));
    let digest = canonical_cell_head_digest_v1(
        base.cell_id(),
        generation,
        base.encoder_digest(),
        base.input_width(),
        base.action_width(),
        base.weights_q24(),
        base.bias_q24(),
        base.abstain_threshold_q24(),
    );
    let last = must(CellHeadV1::new(
        base.cell_id().clone(),
        generation,
        base.encoder_digest(),
        digest,
        base.input_width(),
        base.action_width(),
        base.weights_q24().to_vec(),
        base.bias_q24().to_vec(),
        base.abstain_threshold_q24(),
    ));
    assert_eq!(
        materialize_cell_head_candidate_v1(&last, digest, generation, &edits),
        Err(CellHeadCandidateErrorV1::GenerationMismatch)
    );
}

#[test]
fn duplicate_global_id_and_duplicate_address_are_independently_rejected() {
    let base = head();
    let first = edit(weight(), /*raw*/ 256);
    let mut same_id = edit(
        CellHeadParameterAddressV1::Bias {
            row: CellHeadRowV1::Value,
        },
        /*raw*/ -256,
    );
    same_id.delta.layer_id = id("layer:different");
    let mut same_address = first.clone();
    same_address.delta.parameter_id = id("parameter:other");
    for (second, error) in [
        (same_id, CellHeadCandidateErrorV1::DuplicateParameterId),
        (same_address, CellHeadCandidateErrorV1::DuplicateAddress),
    ] {
        assert_eq!(
            materialize_cell_head_candidate_v1(
                &base,
                base.head_digest(),
                must(base.generation().next()),
                &[first.clone(), second]
            ),
            Err(error)
        );
    }
}

#[test]
fn count_and_typed_coordinates_are_bounded_before_indexing() {
    let base = head();
    for edits in [vec![], vec![edit(weight(), /*raw*/ 256); 10]] {
        assert_eq!(
            materialize_cell_head_candidate_v1(
                &base,
                base.head_digest(),
                must(base.generation().next()),
                &edits
            ),
            Err(CellHeadCandidateErrorV1::InvalidEditCount)
        );
    }
    for address in [
        CellHeadParameterAddressV1::Weight {
            row: CellHeadRowV1::Action(1),
            feature: 0,
        },
        CellHeadParameterAddressV1::Bias {
            row: CellHeadRowV1::Action(usize::MAX),
        },
        CellHeadParameterAddressV1::Weight {
            row: CellHeadRowV1::Uncertainty,
            feature: 2,
        },
        CellHeadParameterAddressV1::Weight {
            row: CellHeadRowV1::Value,
            feature: usize::MAX,
        },
    ] {
        assert_eq!(
            materialize_cell_head_candidate_v1(
                &base,
                base.head_digest(),
                must(base.generation().next()),
                &[edit(address, /*raw*/ 256)]
            ),
            Err(CellHeadCandidateErrorV1::AddressOutOfBounds)
        );
    }
}

#[test]
fn delta_constraints_and_exact_conversion_are_required() {
    let base = head();
    for raw in [-257, -255, -1, 1, 255, 257] {
        assert_eq!(
            materialize_cell_head_candidate_v1(
                &base,
                base.head_digest(),
                must(base.generation().next()),
                &[edit(weight(), raw)]
            ),
            Err(CellHeadCandidateErrorV1::NonExactDelta)
        );
    }
    for case in 0..4 {
        let mut invalid = edit(weight(), /*raw*/ 256);
        match case {
            0 => invalid.delta.delta = FixedQ32::ZERO,
            1 => invalid.delta.evidence_digest = Digest32::ZERO,
            2 => invalid.delta.lower_bound = FixedQ32::from_raw(2 << 32),
            3 => invalid.delta.upper_bound = FixedQ32::ZERO,
            _ => unreachable!(),
        }
        assert_eq!(
            materialize_cell_head_candidate_v1(
                &base,
                base.head_digest(),
                must(base.generation().next()),
                &[invalid]
            ),
            Err(CellHeadCandidateErrorV1::InvalidDelta)
        );
    }
}

#[test]
fn delta_bounds_do_not_clamp_the_parameter_and_head_range_still_applies() {
    let base = head();
    let address = CellHeadParameterAddressV1::Weight {
        row: CellHeadRowV1::Action(0),
        feature: 0,
    };
    for raw in [-256, 256] {
        let mut exact = edit(address, raw);
        exact.delta.lower_bound = exact.delta.delta;
        exact.delta.upper_bound = exact.delta.delta;
        assert_eq!(
            candidate(&base, &[exact]).head().weights_q24()[0],
            Q24 + raw / 256
        );
    }
    let old_bytes = base.canonical_bytes();
    for raw in [-MAX_CELL_HEAD_Q24_V1 * 256, MAX_CELL_HEAD_Q24_V1 * 256] {
        let mut boundary = edit(weight(), raw);
        boundary.delta.lower_bound = boundary.delta.delta;
        boundary.delta.upper_bound = boundary.delta.delta;
        assert_eq!(
            candidate(&base, &[boundary]).head().weights_q24()[1],
            raw / 256
        );
    }
    for raw in [
        i64::MIN,
        i64::MAX - 255,
        (MAX_CELL_HEAD_Q24_V1 + 1) * 256,
        -(MAX_CELL_HEAD_Q24_V1 + 1) * 256,
    ] {
        let mut excessive = edit(weight(), raw);
        excessive.delta.lower_bound = FixedQ32::from_raw(i64::MIN);
        excessive.delta.upper_bound = FixedQ32::from_raw(i64::MAX);
        assert_eq!(
            materialize_cell_head_candidate_v1(
                &base,
                base.head_digest(),
                must(base.generation().next()),
                &[excessive]
            ),
            Err(CellHeadCandidateErrorV1::Head(
                CellHeadError::ParameterRangeViolation
            ))
        );
    }
    assert_eq!(base.canonical_bytes(), old_bytes);
}

#[test]
fn every_semantic_row_and_parameter_kind_uses_its_declared_coordinate() {
    use CellHeadParameterAddressV1::Bias;
    use CellHeadParameterAddressV1::Weight;
    use CellHeadRowV1::Action;
    use CellHeadRowV1::Uncertainty;
    use CellHeadRowV1::Value;
    let base = head();
    let assignments = [
        (
            Weight {
                row: Action(0),
                feature: 0,
            },
            1,
        ),
        (
            Weight {
                row: Action(0),
                feature: 1,
            },
            -2,
        ),
        (
            Weight {
                row: Value,
                feature: 0,
            },
            3,
        ),
        (
            Weight {
                row: Value,
                feature: 1,
            },
            -4,
        ),
        (
            Weight {
                row: Uncertainty,
                feature: 0,
            },
            5,
        ),
        (
            Weight {
                row: Uncertainty,
                feature: 1,
            },
            -6,
        ),
        (Bias { row: Action(0) }, 7),
        (Bias { row: Value }, -8),
        (Bias { row: Uncertainty }, 9),
    ];
    let edits: Vec<_> = assignments
        .into_iter()
        .enumerate()
        .map(|(index, (address, increment))| {
            let mut value = edit(address, increment * 256);
            value.delta.parameter_id = id(&format!("parameter:{index}"));
            value
        })
        .collect();
    let result = candidate(&base, &edits);
    assert_eq!(
        result.head().weights_q24(),
        &[Q24 + 1, -2, 3, Q24 - 4, 5, -6]
    );
    assert_eq!(result.head().bias_q24(), &[7, -8, Q24 / 2 + 9]);
}
