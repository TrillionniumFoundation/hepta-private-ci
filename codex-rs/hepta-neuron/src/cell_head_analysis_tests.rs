use std::fmt::Debug;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::*;
use crate::CellHeadError;
use crate::CellHeadOutputV1;
use crate::MAX_CELL_HEAD_ACTION_WIDTH_V1;
use crate::MAX_CELL_HEAD_INPUT_WIDTH_V1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::SharedFeatureBatchV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;

const S: i64 = 1 << 24;
const K: i64 = 8 * S;

fn must<T, E: Debug>(value: Result<T, E>) -> T {
    value.unwrap_or_else(|error| panic!("fixture failed: {error:?}"))
}

fn head(
    generation: u64,
    width: usize,
    weights: &[i64],
    bias: &[i64],
    threshold: i64,
) -> CellHeadV1 {
    let cell = must(StableId::new("cell:analysis"));
    let generation = must(Generation::new(generation));
    let encoder = Digest32::of_bytes(b"analysis-test-encoder");
    let actions = bias.len() - 2;
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, actions, weights, bias, threshold,
    );
    must(CellHeadV1::new(
        cell,
        generation,
        encoder,
        digest,
        width,
        actions,
        weights.to_vec(),
        bias.to_vec(),
        threshold,
    ))
}

struct SyntheticIdentityEncoder;

impl SharedEncoderDriver for SyntheticIdentityEncoder {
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

fn batch(head: &CellHeadV1, features: &[i64]) -> SharedFeatureBatchV1 {
    let request = SharedEncoderRequestV1 {
        request_id: must(StableId::new("execution:analysis")),
        generation: head.generation(),
        encoder_digest: head.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(features),
        input_features_q24: features.to_vec(),
    };
    let mut owner = must(SharedEncoderOwnerV1::new(
        head.encoder_digest(),
        head.generation(),
        SyntheticIdentityEncoder,
    ));
    must(owner.encode_for_cells(&request, std::slice::from_ref(head.cell_id())))
}

fn evaluate(head: &CellHeadV1, features: &[i64]) -> Result<CellHeadOutputV1, CellHeadError> {
    head.evaluate(&batch(head, features))
}

fn values(output: &CellHeadOutputV1) -> Vec<i64> {
    output
        .action_logits_q24
        .iter()
        .copied()
        .chain([output.value_q24, output.uncertainty_q24])
        .collect()
}

fn rows(bounds: &CellHeadPairBoundsV1) -> Vec<CellHeadRowBoundsV1> {
    bounds
        .action_rows()
        .iter()
        .copied()
        .chain([bounds.value_row(), bounds.uncertainty_row()])
        .collect()
}

#[test]
fn mixed_signed_rows_attain_exact_ranges_and_pair_difference_in_actual_evaluation() {
    let base = head(
        /*generation*/ 7,
        /*width*/ 2,
        &[S / 4, -S / 8, -S / 8, S / 4, S / 8, S / 8, S / 8, 0],
        &[S / 2, -S / 2, 0, S],
        S,
    );
    let candidate = head(
        /*generation*/ 8,
        /*width*/ 2,
        &[S / 4 + 1, -S / 8, -S / 8, S / 4, S / 8, S / 8, S / 8, 0],
        &[S / 2 - 3, -S / 2, 1, S],
        S,
    );
    let bounds = must(analyze_cell_head_pair_v1(&base, &candidate));
    assert!(bounds.base_outputs_in_range() && bounds.candidate_outputs_in_range());
    let expected = [
        (-5 * S / 2, 7 * S / 2, -5 * S / 2 - 11, 7 * S / 2 + 5, 11),
        (-7 * S / 2, 5 * S / 2, -7 * S / 2, 5 * S / 2, 0),
        (-2 * S, 2 * S, -2 * S + 1, 2 * S + 1, 1),
        (0, 2 * S, 0, 2 * S, 0),
    ];
    let ranges = rows(&bounds);
    for (row, (a, b, c, d, e)) in ranges.iter().zip(expected) {
        assert_eq!(
            *row,
            CellHeadRowBoundsV1 {
                base_min_q24: a,
                base_max_q24: b,
                candidate_min_q24: c,
                candidate_max_q24: d,
                absolute_difference_bound_q24: e
            }
        );
    }
    let mut minima = [[i64::MAX; 4]; 2];
    let mut maxima = [[i64::MIN; 4]; 2];
    let mut max_difference = [0_u64; 4];
    for x in [-K, K] {
        for y in [-K, K] {
            let output = [
                values(&must(evaluate(&base, &[x, y]))),
                values(&must(evaluate(&candidate, &[x, y]))),
            ];
            for row in 0..4 {
                for side in 0..2 {
                    minima[side][row] = minima[side][row].min(output[side][row]);
                    maxima[side][row] = maxima[side][row].max(output[side][row]);
                }
                max_difference[row] =
                    max_difference[row].max(output[0][row].abs_diff(output[1][row]));
            }
        }
    }
    for row in 0..4 {
        assert_eq!(
            (
                minima[0][row],
                maxima[0][row],
                minima[1][row],
                maxima[1][row],
                max_difference[row]
            ),
            (
                ranges[row].base_min_q24,
                ranges[row].base_max_q24,
                ranges[row].candidate_min_q24,
                ranges[row].candidate_max_q24,
                ranges[row].absolute_difference_bound_q24
            )
        );
    }
    println!(
        "HEPTA_HEAD_NUMERIC_ENDPOINTS {}",
        serde_json::json!({
            "base_digest":base.head_digest().to_string(),"candidate_digest":candidate.head_digest().to_string(),
            "vertices":4,"actual_minima_q24":minima,"actual_maxima_q24":maxima,
            "actual_max_difference_q24":max_difference,
        })
    );
}

#[test]
fn zero_numerical_delta_keeps_distinct_generations_and_batch_fences() {
    let base = head(
        /*generation*/ 7,
        /*width*/ 1,
        &[1, 0, 0],
        &[0, 0, 0],
        /*threshold*/ 0,
    );
    let candidate = head(
        /*generation*/ 8,
        /*width*/ 1,
        &[1, 0, 0],
        &[0, 0, 0],
        /*threshold*/ 0,
    );
    let before = (base.canonical_bytes(), candidate.canonical_bytes());
    let bounds = must(analyze_cell_head_pair_v1(&base, &candidate));
    assert_eq!(
        (bounds.base_head(), bounds.candidate_head()),
        (&base, &candidate)
    );
    assert!(
        rows(&bounds)
            .iter()
            .all(|row| row.absolute_difference_bound_q24 == 0)
    );
    let old_batch = batch(&base, &[K]);
    assert_eq!(
        candidate.evaluate(&old_batch),
        Err(CellHeadError::GenerationMismatch)
    );
    let left = must(base.evaluate(&old_batch));
    let right = must(evaluate(&candidate, &[K]));
    assert_eq!(values(&left), values(&right));
    assert_ne!(left.head_digest, right.head_digest);
    assert_ne!(left.action_digest, right.action_digest);
    assert_eq!(
        (base.canonical_bytes(), candidate.canonical_bytes()),
        before
    );
}

#[test]
fn legal_parameter_edits_can_fail_each_output_role_on_legal_endpoints() {
    for role in 0..3 {
        let mut weights = [0; 3];
        let mut bias = [0; 3];
        weights[role] = if role == 2 { S / 2 } else { S };
        if role == 2 {
            bias[role] = 4 * S;
        }
        let base = head(
            /*generation*/ 7, /*width*/ 1, &weights, &bias, /*threshold*/ 0,
        );
        weights[role] += 1;
        let candidate = head(
            /*generation*/ 8, /*width*/ 1, &weights, &bias, /*threshold*/ 0,
        );
        let bounds = must(analyze_cell_head_pair_v1(&base, &candidate));
        assert!(bounds.base_outputs_in_range());
        assert!(!bounds.candidate_outputs_in_range());
        assert_eq!(rows(&bounds)[role].absolute_difference_bound_q24, 8);
        let left = must(evaluate(&base, &[K]));
        assert_eq!(values(&left)[role], K);
        assert_eq!(
            evaluate(&candidate, &[K]),
            Err(CellHeadError::OutputRangeViolation)
        );
        assert_eq!(
            evaluate(&candidate, &[-K]),
            Err(CellHeadError::OutputRangeViolation)
        );
        assert!(evaluate(&candidate, &[0]).is_ok());
        println!(
            "HEPTA_HEAD_NUMERIC_COUNTEREXAMPLE {}",
            serde_json::json!({
                "role":role,"parameter_delta_raw_q24":1,"feature_raw_q24":K,
                "base_endpoint_raw_q24":K,"candidate_mathematical_endpoint_raw_q24":rows(&bounds)[role].candidate_max_q24,
                "candidate_evaluate":"OutputRangeViolation","difference_bound_raw_q24":8,
            })
        );
    }
    let base = head(
        /*generation*/ 7,
        /*width*/ 1,
        &[0, 0, 0],
        &[0, 0, 0],
        /*threshold*/ 0,
    );
    let negative = head(
        /*generation*/ 8,
        /*width*/ 1,
        &[0, 0, 1],
        &[0, 0, 0],
        /*threshold*/ 0,
    );
    let bounds = must(analyze_cell_head_pair_v1(&base, &negative));
    assert_eq!(
        (
            bounds.uncertainty_row().candidate_min_q24,
            bounds.uncertainty_row().candidate_max_q24
        ),
        (-8, 8)
    );
    assert!(!bounds.candidate_outputs_in_range());
    assert_eq!(
        evaluate(&negative, &[-K]),
        Err(CellHeadError::OutputRangeViolation)
    );
}

#[test]
fn truncation_includes_bias_before_one_final_division_and_handles_both_signs() {
    let base = head(
        /*generation*/ 7,
        /*width*/ 1,
        &[1, -1, 0],
        &[-1, 1, 0],
        /*threshold*/ 0,
    );
    let candidate = head(
        /*generation*/ 8,
        /*width*/ 1,
        &[2, -2, 0],
        &[-1, 1, 0],
        /*threshold*/ 0,
    );
    let bounds = must(analyze_cell_head_pair_v1(&base, &candidate));
    assert_eq!(bounds.action_rows()[0].absolute_difference_bound_q24, 8);
    let cases = [
        (-S - 1, -2, -3),
        (-S, -2, -3),
        (-S + 1, -1, -2),
        (-1, -1, -1),
        (0, -1, -1),
        (1, 0, 0),
        (S - 1, 0, 0),
        (S, 0, 1),
        (S + 1, 0, 1),
    ];
    for (feature, left, right) in cases {
        assert_eq!(
            values(&must(evaluate(&base, &[feature]))),
            vec![left, -left, 0]
        );
        assert_eq!(
            values(&must(evaluate(&candidate, &[feature]))),
            vec![right, -right, 0]
        );
        assert!(left.abs_diff(right) <= bounds.action_rows()[0].absolute_difference_bound_q24);
    }
    println!(
        "HEPTA_HEAD_NUMERIC_TRUNCATION {}",
        serde_json::json!({"actual_asserted_cases":cases,"single_final_division":true})
    );
}

#[test]
fn cell_encoder_and_shape_mismatches_are_not_coerced() {
    let base = head(
        /*generation*/ 7,
        /*width*/ 1,
        &[0, 0, 0],
        &[0, 0, 0],
        /*threshold*/ 0,
    );
    let other = must(StableId::new("cell:other"));
    let encoder = Digest32::of_bytes(b"other-encoder");
    for (cell, encoder, width, actions, error) in [
        (
            other,
            base.encoder_digest(),
            1,
            1,
            CellHeadAnalysisErrorV1::CellIdentityMismatch,
        ),
        (
            base.cell_id().clone(),
            encoder,
            1,
            1,
            CellHeadAnalysisErrorV1::EncoderBindingMismatch,
        ),
        (
            base.cell_id().clone(),
            base.encoder_digest(),
            2,
            1,
            CellHeadAnalysisErrorV1::ShapeMismatch,
        ),
        (
            base.cell_id().clone(),
            base.encoder_digest(),
            1,
            2,
            CellHeadAnalysisErrorV1::ShapeMismatch,
        ),
    ] {
        let weights = vec![0; (actions + 2) * width];
        let bias = vec![0; actions + 2];
        let digest = canonical_cell_head_digest_v1(
            &cell,
            base.generation(),
            encoder,
            width,
            actions,
            &weights,
            &bias,
            /*abstain_threshold_q24*/ 0,
        );
        let changed = must(CellHeadV1::new(
            cell,
            base.generation(),
            encoder,
            digest,
            width,
            actions,
            weights,
            bias,
            /*abstain_threshold_q24*/ 0,
        ));
        assert_eq!(analyze_cell_head_pair_v1(&base, &changed), Err(error));
    }
}

#[test]
fn maximum_shape_and_signed_parameters_use_wide_intermediates() {
    let width = MAX_CELL_HEAD_INPUT_WIDTH_V1;
    let count = MAX_CELL_HEAD_ACTION_WIDTH_V1 + 2;
    let base = head(
        /*generation*/ 7,
        width,
        &vec![-K; width * count],
        &vec![-K; count],
        /*threshold*/ 0,
    );
    let candidate = head(
        /*generation*/ 8,
        width,
        &vec![K; width * count],
        &vec![K; count],
        /*threshold*/ 0,
    );
    let bounds = must(analyze_cell_head_pair_v1(&base, &candidate));
    let radius = K * 8 * width as i64;
    let expected = CellHeadRowBoundsV1 {
        base_min_q24: -K - radius,
        base_max_q24: -K + radius,
        candidate_min_q24: K - radius,
        candidate_max_q24: K + radius,
        absolute_difference_bound_q24: 2 * (K + radius) as u64,
    };
    assert_eq!(rows(&bounds), vec![expected; count]);
    assert!(!bounds.base_outputs_in_range() && !bounds.candidate_outputs_in_range());
    assert_eq!(
        evaluate(&candidate, &vec![K; width]),
        Err(CellHeadError::OutputRangeViolation)
    );
}

#[test]
fn zero_score_difference_does_not_guarantee_the_abstention_bit() {
    let base = head(
        /*generation*/ 7,
        /*width*/ 1,
        &[0, 0, 0],
        &[0, 0, 1],
        /*threshold*/ 1,
    );
    let candidate = head(
        /*generation*/ 7,
        /*width*/ 1,
        &[0, 0, 0],
        &[0, 0, 1],
        /*threshold*/ 0,
    );
    let bounds = must(analyze_cell_head_pair_v1(&base, &candidate));
    assert!(
        rows(&bounds)
            .iter()
            .all(|row| row.absolute_difference_bound_q24 == 0)
    );
    assert_eq!(bounds.abstention_gap_difference_bound_q24(), 1);
    let left = must(evaluate(&base, &[0]));
    let right = must(evaluate(&candidate, &[0]));
    assert_eq!(values(&left), values(&right));
    assert!(!left.abstain && right.abstain);
}
