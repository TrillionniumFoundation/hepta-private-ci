use super::super::SequenceAttentionPolicyV3;
use super::super::SequenceHeadBindingV3;
use super::super::SequenceHeadParametersV3;
use super::super::SequenceReadFenceV3;
use super::super::evaluate_sequence_heads_v3;
use super::*;
use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::sync::Arc;

const Q: i64 = 1 << 24;

fn head(parameters: SequenceHeadParametersV3) -> SequenceCellHeadV3 {
    SequenceCellHeadV3::new(
        SequenceHeadBindingV3 {
            cell_id: StableId::new("bias-reader").expect("id"),
            encoder_digest: Digest32::from_array([1; 32]),
            tokenizer_digest: Digest32::from_array([2; 32]),
            normalizer_digest: Digest32::from_array([3; 32]),
            quantization_digest: Digest32::from_array([4; 32]),
            preprocessing_digest: Digest32::from_array([5; 32]),
            adapter_digest: Digest32::from_array([6; 32]),
            modality: FeatureModalityV3::Text,
            attention: SequenceAttentionPolicyV3::Causal,
        },
        parameters,
    )
    .expect("valid original V3 head")
}

fn asymmetric_head() -> SequenceCellHeadV3 {
    head(SequenceHeadParametersV3 {
        query_q24: vec![Q, -Q / 2],
        key_q24: vec![-Q / 4, Q / 8],
        value_q24: vec![Q / 16, -Q / 32],
        local_q24: vec![-Q / 64, Q / 128],
        bias_q24: -Q / 256,
    })
}

fn scalar_head(bias_q24: i64) -> SequenceCellHeadV3 {
    head(SequenceHeadParametersV3 {
        query_q24: vec![0],
        key_q24: vec![0],
        value_q24: vec![0],
        local_q24: vec![Q],
        bias_q24,
    })
}

#[test]
fn exact_signed_bias_deltas_preserve_every_other_canonical_byte() {
    let original = asymmetric_head();
    let mut binding = original.binding.clone();
    binding.modality = FeatureModalityV3::Video;
    binding.attention = SequenceAttentionPolicyV3::Bidirectional;
    let original =
        SequenceCellHeadV3::new(binding, original.parameters).expect("nondefault binding");
    let before = original.to_canonical_bytes_v1();
    for raw in [256_i64, -256, 1 << 32, -(1 << 32)] {
        let updated = original
            .materialize_bias_delta_q32_v1(FixedQ32::from_raw(raw))
            .expect("exact signed delta");
        let mut expected = before.clone();
        let tail = expected.len() - 8;
        expected[tail..].copy_from_slice(&(-Q / 256 + raw / 256).to_be_bytes());
        assert_eq!(updated.to_canonical_bytes_v1(), expected);
        assert_eq!(updated.digest(), Digest32::of_bytes(&expected));
        assert_eq!(original.to_canonical_bytes_v1(), before);
    }
}

#[test]
fn zero_and_inexact_deltas_are_rejected_before_changing_the_head() {
    let original = asymmetric_head();
    let before = original.to_canonical_bytes_v1();
    assert_eq!(
        original.materialize_bias_delta_q32_v1(FixedQ32::ZERO),
        Err(SequenceHeadBiasErrorV1::ZeroDelta)
    );
    for raw in [1, -1, 255, -255, 257, -257, i64::MAX] {
        assert_eq!(
            original.materialize_bias_delta_q32_v1(FixedQ32::from_raw(raw)),
            Err(SequenceHeadBiasErrorV1::InexactQ32Delta)
        );
    }
    assert_eq!(original.to_canonical_bytes_v1(), before);
}

#[test]
fn exact_bias_endpoints_are_accepted_but_outward_and_extreme_deltas_are_rejected() {
    let original = scalar_head(/*bias_q24*/ 0);
    for endpoint in [-Q24_BOUND, Q24_BOUND] {
        let updated = original
            .materialize_bias_delta_q32_v1(FixedQ32::from_raw(endpoint * 256))
            .expect("exact endpoint");
        assert_eq!(updated, scalar_head(endpoint));
        let outward = endpoint.signum() * 256;
        assert_eq!(
            updated.materialize_bias_delta_q32_v1(FixedQ32::from_raw(outward)),
            Err(SequenceHeadBiasErrorV1::BiasOutOfRange)
        );
    }
    for raw in [i64::MIN, i64::MAX - 255] {
        assert_eq!(
            original.materialize_bias_delta_q32_v1(FixedQ32::from_raw(raw)),
            Err(SequenceHeadBiasErrorV1::BiasOutOfRange)
        );
    }
}

#[test]
fn whole_head_norm_counts_all_four_projection_vectors_and_bias_in_exact_q64() {
    let original = asymmetric_head();
    // Nine promoted magnitudes are 2^32, 2^31, ..., 2^24. Their squared sum
    // is a geometric series, independent of the implementation's accumulation.
    let expected = ((1_u128 << 66) - (1_u128 << 48)) / 3;
    assert_eq!(original.whole_head_squared_l2_raw_q64_v1(), Ok(expected));
    let zero_bias = original
        .materialize_bias_delta_q32_v1(FixedQ32::from_raw(Q))
        .expect("remove only the bias");
    assert_eq!(
        zero_bias.whole_head_squared_l2_raw_q64_v1(),
        Ok(expected - (1_u128 << 48))
    );
}

#[test]
fn zero_and_maximum_head_norms_have_no_epsilon_floor_or_overflow() {
    let zero = head(SequenceHeadParametersV3 {
        query_q24: vec![0],
        key_q24: vec![0],
        value_q24: vec![0],
        local_q24: vec![0],
        bias_q24: 0,
    });
    assert_eq!(zero.whole_head_squared_l2_raw_q64_v1(), Ok(0));
    for bias_q24 in [-Q24_BOUND, Q24_BOUND] {
        let maximum = head(SequenceHeadParametersV3 {
            query_q24: vec![Q; 512],
            key_q24: vec![-Q; 512],
            value_q24: vec![-Q; 512],
            local_q24: vec![Q; 512],
            bias_q24,
        });
        assert_eq!(
            maximum.whole_head_squared_l2_raw_q64_v1(),
            Ok(2112_u128 << 64)
        );
    }
}

fn score(head: &SequenceCellHeadV3, values: &[i64]) -> i64 {
    let rows = values.len() / head.width;
    let binding = &head.binding;
    let identity = FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: StableId::new("subject").expect("id"),
            purpose_id: StableId::new("numeric-test").expect("id"),
            scope_id: StableId::new("scope").expect("id"),
            generation: Generation::new(/*value*/ 1).expect("generation"),
            authority_epoch: 1,
            encoder_digest: binding.encoder_digest,
            tokenizer_digest: binding.tokenizer_digest,
            preprocessor_digest: Digest32::from_array([7; 32]),
            normalizer_digest: binding.normalizer_digest,
            quantization_digest: binding.quantization_digest,
            source_frontier_digest: Digest32::from_array([8; 32]),
            input_digest: Digest32::from_array([9; 32]),
        },
        modality: binding.modality,
        preprocessing_digest: binding.preprocessing_digest,
        adapter_digest: binding.adapter_digest,
    };
    let source = Arc::new(
        ImmutableFeatureSequenceV3::build(
            identity.clone(),
            /*expires_at_ms*/ 1000,
            rows,
            head.width,
            Arc::from(values),
            Arc::from(vec![1; rows]),
            Arc::from(vec![FeatureCoordinatesV3::default(); rows]),
        )
        .expect("original feature contract"),
    );
    let fence = SequenceReadFenceV3 {
        now_ms: 10,
        expected_identity: identity,
        expected_content_digest: source.content_digest(),
        maximum_attention_pairs: 16,
    };
    evaluate_sequence_heads_v3(&fence, &source, &[Arc::new(head.clone())])
        .expect("original numerical reader")
        .cells[0]
        .score_q24
}

#[test]
fn original_reader_retains_ties_to_even_after_exact_bias_materialization() {
    let original = scalar_head(/*bias_q24*/ 0);
    let delta = FixedQ32::from_raw(/*raw*/ 256);
    let once = original
        .materialize_bias_delta_q32_v1(delta)
        .expect("bias one");
    let twice = once.materialize_bias_delta_q32_v1(delta).expect("bias two");
    // Raw local outputs [0, 2] yield row contributions [0, 1]. Their mean
    // advances .5 -> 1.5 -> 2.5; exact bias edits do not imply exact score shifts.
    assert_eq!(
        (
            score(&original, &[0, 2]),
            score(&once, &[0, 2]),
            score(&twice, &[0, 2])
        ),
        (0, 2, 2)
    );
    assert_ne!(once.digest(), twice.digest());
}

#[test]
fn original_reader_clips_each_row_before_final_rounded_averaging() {
    let original = scalar_head(Q24_BOUND - 2);
    let updated = original
        .materialize_bias_delta_q32_v1(FixedQ32::from_raw(/*raw*/ 512))
        .expect("exact endpoint without parameter clamping");
    // Before: [B, B-4]. After: [B+2, B-2] clips to [B, B-2]. Clamping only
    // the old final score plus delta would incorrectly produce B rather than B-1.
    assert_eq!(
        (score(&original, &[4, -4]), score(&updated, &[4, -4])),
        (Q24_BOUND - 2, Q24_BOUND - 1)
    );
}
