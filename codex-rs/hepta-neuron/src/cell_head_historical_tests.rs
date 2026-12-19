use super::*;

use crate::CellHeadHistoricalErrorV1 as HistoricalError;

fn scalar_head(weights: [i64; 4]) -> CellHeadV1 {
    let cell = id("historical:scalar");
    let weights = weights.to_vec();
    let bias = vec![0; 4];
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation(8),
        encoder_digest(),
        1,
        2,
        &weights,
        &bias,
        0,
    );
    must(CellHeadV1::new(
        cell,
        generation(8),
        encoder_digest(),
        digest,
        1,
        2,
        weights,
        bias,
        0,
    ))
}

#[test]
fn historical_prediction_matches_live_values_and_preserves_legacy_digest() {
    // Reuse the original live fixture. The historical query invokes no driver.
    let batch = feature_batch();
    let head = head_for(id("cell:0"));
    let live = must(head.evaluate(&batch));
    let historical = must(
        head.predict_historical_features_q24_v1(batch.encoder_digest(), batch.feature_vector_q24()),
    );
    assert_eq!(historical.action_predictions_q24.as_ref(), &[11, 12]);
    assert_eq!((historical.value_q24, historical.uncertainty_q24), (23, 13));
    assert_eq!(historical.action_predictions_q24, live.action_logits_q24);
    assert_eq!(
        (historical.value_q24, historical.uncertainty_q24),
        (live.value_q24, live.uncertainty_q24)
    );
    assert_eq!(historical.cell_id, *head.cell_id());
    assert_eq!(historical.head_generation, head.generation());
    assert_eq!(historical.head_digest, head.head_digest());
    assert_eq!(historical.encoder_digest, batch.encoder_digest());
    assert_eq!(historical.feature_digest, batch.feature_digest());
    assert!(!historical.authority.grants_any());
    assert_ne!(historical.prediction_digest, live.action_digest);
    // Fixed pre-M0 V1 framing, independently hashed with stdlib SHA-256.
    assert_eq!(
        live.action_digest.to_string(),
        "62d06aafe4918c27782e5eaca71cbdf6c2efb924d52fbe99df97be4d4fe2fb61"
    );
}

#[test]
fn historical_prediction_does_not_relabel_the_live_batch_generation() {
    let batch = feature_batch();
    let original = head_for(id("cell:0"));
    let digest = canonical_cell_head_digest_v1(
        original.cell_id(),
        generation(8),
        original.encoder_digest(),
        original.input_width(),
        original.action_width(),
        original.weights_q24(),
        original.bias_q24(),
        original.abstain_threshold_q24(),
    );
    let head = must(CellHeadV1::new(
        original.cell_id().clone(),
        generation(8),
        original.encoder_digest(),
        digest,
        original.input_width(),
        original.action_width(),
        original.weights_q24().to_vec(),
        original.bias_q24().to_vec(),
        original.abstain_threshold_q24(),
    ));
    assert_eq!(
        head.evaluate(&batch),
        Err(CellHeadError::GenerationMismatch)
    );
    let historical = must(
        head.predict_historical_features_q24_v1(batch.encoder_digest(), batch.feature_vector_q24()),
    );
    assert_eq!(historical.head_generation, generation(8));
    assert_eq!(batch.generation(), generation(7));
    assert_eq!(historical.action_predictions_q24.as_ref(), &[11, 12]);
    assert_ne!(historical.head_digest, original.head_digest());
    assert!(!historical.authority.grants_any());
}

#[test]
fn historical_prediction_keeps_signed_truncation_and_input_limits() {
    const Q: i64 = 1 << 24;
    let small = scalar_head([1, -1, 0, 0]);
    for (feature, expected) in [
        (Q / 2, [0, 0]),
        (-Q / 2, [0, 0]),
        (Q + Q / 2, [1, -1]),
        (-Q - Q / 2, [-1, 1]),
    ] {
        let output = must(small.predict_historical_features_q24_v1(encoder_digest(), &[feature]));
        assert_eq!(output.action_predictions_q24.as_ref(), &expected);
    }
    let unit = scalar_head([Q, -Q, 0, 0]);
    for feature in [-MAX_CELL_HEAD_Q24_V1, MAX_CELL_HEAD_Q24_V1] {
        let output = must(unit.predict_historical_features_q24_v1(encoder_digest(), &[feature]));
        assert_eq!(output.action_predictions_q24.as_ref(), &[feature, -feature]);
    }
    for feature in [-MAX_CELL_HEAD_Q24_V1 - 1, MAX_CELL_HEAD_Q24_V1 + 1] {
        assert_eq!(
            unit.predict_historical_features_q24_v1(encoder_digest(), &[feature]),
            Err(HistoricalError::FeatureRangeViolation)
        );
    }
    for features in [vec![], vec![0, 0]] {
        assert_eq!(
            unit.predict_historical_features_q24_v1(encoder_digest(), &features),
            Err(HistoricalError::Head(CellHeadError::FeatureWidthMismatch))
        );
    }
    assert_eq!(
        unit.predict_historical_features_q24_v1(Digest32::ZERO, &[0]),
        Err(HistoricalError::Head(CellHeadError::EncoderBindingMismatch))
    );
}

#[test]
fn both_entry_points_reject_output_range_and_negative_uncertainty() {
    let batch = feature_batch();
    let original = head_for(id("cell:0"));
    // First row exceeds +8Q; second case has valid signed parameters but -1 uncertainty.
    for bias in [vec![MAX_CELL_HEAD_Q24_V1, 0, 0, 0], vec![0, 0, 0, -14]] {
        let digest = canonical_cell_head_digest_v1(
            original.cell_id(),
            original.generation(),
            original.encoder_digest(),
            original.input_width(),
            original.action_width(),
            original.weights_q24(),
            &bias,
            original.abstain_threshold_q24(),
        );
        let head = must(CellHeadV1::new(
            original.cell_id().clone(),
            original.generation(),
            original.encoder_digest(),
            digest,
            original.input_width(),
            original.action_width(),
            original.weights_q24().to_vec(),
            bias,
            original.abstain_threshold_q24(),
        ));
        assert_eq!(
            head.evaluate(&batch),
            Err(CellHeadError::OutputRangeViolation)
        );
        assert_eq!(
            head.predict_historical_features_q24_v1(
                batch.encoder_digest(),
                batch.feature_vector_q24()
            ),
            Err(HistoricalError::Head(CellHeadError::OutputRangeViolation))
        );
    }
}
