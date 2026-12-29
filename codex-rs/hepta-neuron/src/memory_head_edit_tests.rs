use super::super::head_edit::quantize_head_word;
use super::*;
use pretty_assertions::assert_eq;

use crate::AffineEditConstraintV1;
use crate::AffineEditGoalV1;
use crate::FrozenAffineHeadV1;
use crate::WeightDecoderV1;
use crate::WeightEditBindingV1;
use crate::WeightEditErrorV1;
use crate::WeightOutputGroupV1;
use crate::WeightTargetV1;
use crate::compile_affine_weight_edit_v1;

fn empty_head(first_word: i16) -> MemoryCellArtifactV1 {
    checked(MemoryCellArtifactV1::from_bytes(&encoded(
        1,
        1,
        1,
        &[first_word, 0, 0, 0],
    )))
}

fn request(
    artifact: &MemoryCellArtifactV1,
    constraints: Vec<MemoryCellEditConstraintV1>,
) -> MemoryCellEditRequestV1 {
    MemoryCellEditRequestV1 {
        encoder_digest: Digest32::of_bytes(b"fixture.numeric.encoder"),
        objective_digest: Digest32::of_bytes(b"fixture.integer-head.objective"),
        constraints,
        maximum_delta_l2: 128.0,
        maximum_raw_logit_delta_q24: Q12 * (artifact.hidden_width() as i64 + 1) * 65_535,
        maximum_constraint_residual_q24: 0,
    }
}

fn replace(input: &[i16], logits: &[i64]) -> MemoryCellEditConstraintV1 {
    MemoryCellEditConstraintV1 {
        input_q12: input.to_vec(),
        goal: MemoryCellEditGoalV1::ReplaceLogitsQ24(logits.to_vec()),
    }
}

fn two_head_request(source: &MemoryCellArtifactV1) -> MemoryCellEditRequestV1 {
    request(
        source,
        vec![
            replace(&[4_096, 0], &[8_388_608 + Q12, -16_777_216 - Q12]),
            replace(&[0, 4_096], &[-8_388_608 + 2 * Q12, 16_777_216 + 3 * Q12]),
        ],
    )
}

#[test]
fn quantized_head_multibit_transpose_and_cached_execution_agree() {
    let original_bytes = artifact_bytes();
    let source = checked(MemoryCellArtifactV1::from_bytes(&original_bytes));
    let req = two_head_request(&source);
    let edit = checked(compile_memory_cell_weight_edit_v1(&source, &req));
    let candidate = checked(MemoryCellArtifactV1::from_bytes(&edit.candidate_artifact));
    assert_eq!(&candidate.weights[..6], &source.weights[..6]);
    assert_eq!(
        &candidate.weights[6..],
        &[4_096, -4_098, 1, 4_098, -2_047, 1]
    );
    assert_eq!(edit.float_proposal.rank, 2);
    assert_eq!(edit.maximum_integer_residual_q24, 0);
    assert_eq!(
        edit.head_bound.raw_logit_delta_bound_q24,
        vec![2 * Q12, 5 * Q12]
    );
    assert_eq!(
        edit.head_bound.source_weights_digest,
        Digest32::of_bytes(&original_bytes)
    );
    assert_eq!(edit.head_bound.candidate_weights_digest, candidate.digest());
    assert_eq!(
        edit.edit_profile_digest,
        Digest32::of_bytes(MEMORY_CELL_EDIT_PROFILE_V1)
    );
    assert_eq!(edit.head_bound, checked(source.head_edit_bound(&candidate)));
    for (constraint, row) in req.constraints.iter().zip(&edit.integer_constraints) {
        let old = checked(source.predict_q12(&constraint.input_q12));
        let new = checked(candidate.predict_q12(&constraint.input_q12));
        assert_eq!(row.source_logits_q24, old.logits_q24);
        assert_eq!(row.source_value, old.value);
        assert_eq!(row.candidate_logits_q24, new.logits_q24);
        assert_eq!(row.candidate_value, new.value);
        assert_eq!(row.candidate_logits_q24, row.target_logits_q24);
    }
}

#[test]
fn quantized_head_preservation_is_exact_even_with_replacement_tolerance() {
    let source = empty_head(4_096);
    let preserve = |input| MemoryCellEditConstraintV1 {
        input_q12: vec![input],
        goal: MemoryCellEditGoalV1::PreserveLogits,
    };
    let exact = request(&source, vec![preserve(0), replace(&[4_096], &[-Q12])]);
    let accepted = checked(compile_memory_cell_weight_edit_v1(&source, &exact));
    assert_eq!(
        accepted.integer_constraints[0].candidate_logits_q24,
        vec![0]
    );
    assert_eq!(accepted.integer_constraints[0].candidate_value, 1);
    assert_eq!(
        accepted.integer_constraints[1].candidate_logits_q24,
        vec![-Q12]
    );
    assert_eq!(accepted.integer_constraints[1].candidate_value, 0);

    let mut partial = request(&source, vec![preserve(1_024), replace(&[4_096], &[Q12])]);
    partial.maximum_constraint_residual_q24 = Q12;
    assert_eq!(
        compile_memory_cell_weight_edit_v1(&source, &partial),
        Err(MemoryCellWeightEditErrorV1::IntegerResidual)
    );
    partial.constraints[0].goal = MemoryCellEditGoalV1::ReplaceLogitsQ24(vec![0]);
    let numeric_only = checked(compile_memory_cell_weight_edit_v1(&source, &partial));
    assert_eq!(
        numeric_only.integer_constraints[0].candidate_logits_q24,
        vec![1_024]
    );
    assert_eq!(
        numeric_only.integer_constraints[0].maximum_absolute_residual_q24,
        1_024
    );
}

#[test]
fn quantized_head_half_thresholds_and_integer_unreachability_are_explicit() {
    let below_positive_half = f64::from_bits(0.5_f64.to_bits() - 1);
    let above_positive_half = f64::from_bits(0.5_f64.to_bits() + 1);
    let below_negative_half = f64::from_bits((-0.5_f64).to_bits() + 1);
    let above_negative_half = f64::from_bits((-0.5_f64).to_bits() - 1);
    for (scaled, expected) in [
        (below_positive_half, 0),
        (0.5, 1),
        (above_positive_half, 1),
        (below_negative_half, -1),
        (-0.5, 0),
        (above_negative_half, 0),
        (-32_768.5, i16::MIN),
        (f64::from_bits(32_767.5_f64.to_bits() - 1), i16::MAX),
    ] {
        assert_eq!(checked(quantize_head_word(scaled / Q12 as f64)), expected);
    }
    // Executable counterexample to evaluating floor(scaled + 0.5) in binary64.
    assert_eq!((below_positive_half + 0.5).floor(), 1.0);
    for scaled in [
        f64::from_bits((-32_768.5_f64).to_bits() + 1),
        32_767.5,
        f64::NAN,
        f64::INFINITY,
        f64::NEG_INFINITY,
    ] {
        assert_eq!(
            quantize_head_word(scaled / Q12 as f64),
            Err(MemoryCellWeightEditErrorV1::QuantizationRange)
        );
    }
    let source = empty_head(0);
    let mut req = request(&source, vec![replace(&[0], &[Q12 / 2])]);
    assert_eq!(
        compile_memory_cell_weight_edit_v1(&source, &req),
        Err(MemoryCellWeightEditErrorV1::IntegerResidual)
    );
    req.constraints[0] = replace(&[0], &[-Q12 / 2]);
    req.maximum_constraint_residual_q24 = Q12 / 2;
    let accepted = checked(compile_memory_cell_weight_edit_v1(&source, &req));
    assert_eq!(
        accepted.integer_constraints[0].target_logits_q24,
        vec![-Q12 / 2]
    );
    assert_eq!(
        accepted.integer_constraints[0].candidate_logits_q24,
        vec![0]
    );
    assert_eq!(accepted.integer_constraints[0].candidate_value, 1);
    assert_eq!(accepted.maximum_integer_residual_q24, Q12 / 2);
}

#[test]
fn quantized_head_hidden_collisions_do_not_alias_raw_input_identity() {
    let source = empty_head(0);
    let first = request(&source, vec![replace(&[-4_096], &[0])]);
    let second = request(&source, vec![replace(&[4_096], &[0])]);
    let a = checked(compile_memory_cell_weight_edit_v1(&source, &first));
    let b = checked(compile_memory_cell_weight_edit_v1(&source, &second));
    assert_eq!(a.candidate_artifact, b.candidate_artifact);
    assert_eq!(
        a.float_proposal.request_digest,
        b.float_proposal.request_digest
    );
    assert_ne!(a.request_digest, b.request_digest);
    assert_ne!(
        a.integer_constraints[0].input_digest,
        b.integer_constraints[0].input_digest
    );
    let conflict = request(
        &source,
        vec![replace(&[-4_096], &[0]), replace(&[4_096], &[Q12])],
    );
    assert_eq!(
        compile_memory_cell_weight_edit_v1(&source, &conflict),
        Err(MemoryCellWeightEditErrorV1::Affine(
            WeightEditErrorV1::ConflictingTargets
        ))
    );
}

#[test]
fn quantized_head_refuses_overflow_and_both_trust_region_failures() {
    let source = empty_head(0);
    let overflow = request(&source, vec![replace(&[0], &[32_768 * Q12])]);
    assert_eq!(
        compile_memory_cell_weight_edit_v1(&source, &overflow),
        Err(MemoryCellWeightEditErrorV1::QuantizationRange)
    );
    let mut pre = request(&source, vec![replace(&[0], &[Q12])]);
    pre.maximum_delta_l2 = 0.0;
    assert_eq!(
        compile_memory_cell_weight_edit_v1(&source, &pre),
        Err(MemoryCellWeightEditErrorV1::Affine(
            WeightEditErrorV1::TrustRegion
        ))
    );
    let mut post = request(&source, vec![replace(&[0], &[2_458])]);
    post.maximum_delta_l2 = 0.75 / Q12 as f64;
    post.maximum_constraint_residual_q24 = Q12;
    assert_eq!(
        compile_memory_cell_weight_edit_v1(&source, &post),
        Err(MemoryCellWeightEditErrorV1::QuantizedTrustRegion)
    );
}

#[test]
fn quantized_head_drift_budget_applies_to_the_complete_candidate() {
    let source = empty_head(4_096);
    let mut req = request(&source, vec![replace(&[4_096], &[2 * Q12])]);
    req.maximum_raw_logit_delta_q24 = 2 * Q12 - 1;
    assert_eq!(
        compile_memory_cell_weight_edit_v1(&source, &req),
        Err(MemoryCellWeightEditErrorV1::DriftBudget)
    );
    req.maximum_raw_logit_delta_q24 = 2 * Q12;
    let edit = checked(compile_memory_cell_weight_edit_v1(&source, &req));
    assert_eq!(edit.head_bound.raw_logit_delta_bound_q24, vec![2 * Q12]);
    let candidate = checked(MemoryCellArtifactV1::from_bytes(&edit.candidate_artifact));
    for x in [-4_096, -1, 0, 1, 4_096] {
        let a = checked(source.predict_q12(&[x]));
        let b = checked(candidate.predict_q12(&[x]));
        assert!((a.logits_q24[0] - b.logits_q24[0]).abs() <= 2 * Q12);
    }
    let mut unchanged = request(
        &source,
        vec![MemoryCellEditConstraintV1 {
            input_q12: vec![1_234],
            goal: MemoryCellEditGoalV1::PreserveLogits,
        }],
    );
    unchanged.maximum_delta_l2 = 0.0;
    unchanged.maximum_raw_logit_delta_q24 = 0;
    let zero = checked(compile_memory_cell_weight_edit_v1(&source, &unchanged));
    assert_eq!(zero.candidate_artifact, encoded(1, 1, 1, &[4_096, 0, 0, 0]));
    assert_eq!(zero.quantized_delta_l2, 0.0);
    assert_eq!(zero.head_bound.raw_logit_delta_bound_q24, vec![0]);
}

#[test]
fn quantized_head_limits_and_decoder_family_refuse_invalid_requests() {
    let source = empty_head(0);
    let valid = request(&source, vec![replace(&[0], &[0])]);
    let mut invalid = Vec::new();
    let mut x = valid.clone();
    x.encoder_digest = Digest32::ZERO;
    invalid.push(x);
    let mut x = valid.clone();
    x.objective_digest = Digest32::ZERO;
    invalid.push(x);
    let mut x = valid.clone();
    x.constraints.clear();
    invalid.push(x);
    let mut x = valid.clone();
    x.constraints.resize(513, replace(&[0], &[0]));
    invalid.push(x);
    for delta in [-1.0, f64::INFINITY, f64::NAN] {
        let mut x = valid.clone();
        x.maximum_delta_l2 = delta;
        invalid.push(x);
    }
    for limit in [-1, i64::MAX] {
        let mut x = valid.clone();
        x.maximum_raw_logit_delta_q24 = limit;
        invalid.push(x);
        let mut x = valid.clone();
        x.maximum_constraint_residual_q24 = limit;
        invalid.push(x);
    }
    for target in [vec![], vec![0, 0], vec![i64::MIN], vec![i64::MAX]] {
        let mut x = valid.clone();
        x.constraints[0].goal = MemoryCellEditGoalV1::ReplaceLogitsQ24(target);
        invalid.push(x);
    }
    for x in invalid {
        assert_eq!(
            compile_memory_cell_weight_edit_v1(&source, &x),
            Err(MemoryCellWeightEditErrorV1::InvalidRequest)
        );
    }
    for features in [vec![], vec![0, 0], vec![4_097], vec![-4_097]] {
        let mut x = valid.clone();
        x.constraints[0].input_q12 = features;
        assert_eq!(
            compile_memory_cell_weight_edit_v1(&source, &x),
            Err(MemoryCellWeightEditErrorV1::Input(
                MemoryCellModelError::InvalidInput
            ))
        );
    }
    for (hidden, bits) in [(257_u16, 1_u16), (1, 17)] {
        let count = 2 * usize::from(hidden) + (usize::from(hidden) + 1) * usize::from(bits);
        let wide = checked(MemoryCellArtifactV1::from_bytes(&encoded(
            1,
            hidden,
            bits,
            &vec![0; count],
        )));
        assert_eq!(
            compile_memory_cell_weight_edit_v1(&wide, &valid),
            Err(MemoryCellWeightEditErrorV1::UnsupportedShape)
        );
    }
    let boundary = checked(MemoryCellArtifactV1::from_bytes(&encoded(
        1,
        256,
        16,
        &vec![0; 512 + 257 * 16],
    )));
    let boundary_req = request(&boundary, vec![replace(&[0], &[0; 16])]);
    let accepted = checked(compile_memory_cell_weight_edit_v1(&boundary, &boundary_req));
    assert_eq!(
        accepted.integer_constraints[0].candidate_logits_q24,
        vec![0; 16]
    );
    assert_eq!(accepted.integer_constraints[0].candidate_value, 65_535);
    assert_eq!(WeightTargetV1::NduValue as u8, 4);
    assert_eq!(WeightDecoderV1::Affine as u8, 4);
    assert_eq!(WeightTargetV1::MemoryBitLogit as u8, 5);
    assert_eq!(WeightDecoderV1::NonnegativeBit as u8, 5);
    let binding = WeightEditBindingV1 {
        checkpoint: source.digest(),
        encoder: valid.encoder_digest,
        state_schema: source.head_digest(),
        decoder: source.head_digest(),
        objective: valid.objective_digest,
    };
    let row = AffineEditConstraintV1 {
        binding: binding.clone(),
        features: vec![0.0],
        goal: AffineEditGoalV1::PreserveOutputs,
    };
    for (target, decoder, width) in [
        (WeightTargetV1::MemoryBitLogit, WeightDecoderV1::Affine, 1),
        (WeightTargetV1::NduValue, WeightDecoderV1::NonnegativeBit, 1),
        (
            WeightTargetV1::MemoryBitLogit,
            WeightDecoderV1::NonnegativeBit,
            17,
        ),
    ] {
        let head = FrozenAffineHeadV1 {
            binding: binding.clone(),
            groups: vec![WeightOutputGroupV1 {
                target,
                decoder,
                width,
            }],
            feature_width: 1,
            parameters: vec![0.0; width * 2],
        };
        assert_eq!(
            compile_affine_weight_edit_v1(&head, std::slice::from_ref(&row), 0.0),
            Err(WeightEditErrorV1::Semantics)
        );
    }
}

#[test]
fn quantized_head_actual_model_ports_execute_bound_candidates() {
    let old_bytes = artifact_bytes();
    let source = checked(MemoryCellArtifactV1::from_bytes(&old_bytes));
    let req = two_head_request(&source);
    let edit = checked(compile_memory_cell_weight_edit_v1(&source, &req));
    let candidate = checked(MemoryCellArtifactV1::from_bytes(&edit.candidate_artifact));
    assert_eq!(candidate.output_bits(), 2);
    assert_eq!(candidate.output_width(), 5);
    for (constraint, row) in req.constraints.iter().zip(&edit.integer_constraints) {
        let old = head_edit_actual_port(&old_bytes, &constraint.input_q12);
        let new = head_edit_actual_port(&edit.candidate_artifact, &constraint.input_q12);
        assert_eq!(&old.drive_q24[..2], &row.source_logits_q24);
        assert_eq!(&new.drive_q24[..2], &row.candidate_logits_q24);
        assert_eq!(&old.drive_q24[2..], &[0, 0, 0]);
        assert_eq!(&new.drive_q24[2..], &[0, 0, 0]);
        assert_eq!(old.prediction_q24, vec![0; 5]);
        assert_eq!(new.prediction_q24, vec![0; 5]);
        assert_eq!(old.runtime_receipt.weights_digest, source.digest());
        assert_eq!(new.runtime_receipt.weights_digest, candidate.digest());
        assert_eq!(
            new.runtime_receipt.quantization_digest,
            edit.head_bound.quantization_digest
        );
        for bit in 0..2 {
            assert!(
                (new.drive_q24[bit] - old.drive_q24[bit]).abs()
                    <= edit.head_bound.drive_delta_bound_q24[bit]
            );
        }
    }
}
