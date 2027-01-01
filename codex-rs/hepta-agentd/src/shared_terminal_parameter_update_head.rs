//! Actual bounded numerical reads for the controlled native qualification.
//! This helper is not an encoder, FinalUse grant or worker dispatch attestation.

use std::sync::Arc;

use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_infer_worker_host::model_worker::SequenceAttentionPolicyV3;
use codex_hepta_infer_worker_host::model_worker::SequenceCellHeadV3;
use codex_hepta_infer_worker_host::model_worker::SequenceHeadBindingV3;
use codex_hepta_infer_worker_host::model_worker::SequenceHeadParametersV3;
use codex_hepta_infer_worker_host::model_worker::SequenceReadFenceV3;
use codex_hepta_infer_worker_host::model_worker::evaluate_sequence_heads_v3;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use super::native;

pub(super) const Q: i64 = 1 << 24;

pub(super) fn baseline() -> SequenceCellHeadV3 {
    SequenceCellHeadV3::new(
        SequenceHeadBindingV3 {
            cell_id: native::id("cell"),
            encoder_digest: native::digest("encoder"),
            tokenizer_digest: native::digest("tokenizer"),
            normalizer_digest: native::digest("normalizer"),
            quantization_digest: native::digest("quantization"),
            preprocessing_digest: native::digest("preprocessor"),
            adapter_digest: native::digest("parameter-native-sequence-adapter"),
            modality: FeatureModalityV3::Text,
            attention: SequenceAttentionPolicyV3::Causal,
        },
        SequenceHeadParametersV3 {
            query_q24: vec![Q, -Q / 2],
            key_q24: vec![-Q / 4, Q / 8],
            value_q24: vec![Q / 16, -Q / 32],
            local_q24: vec![-Q / 64, Q / 128],
            bias_q24: 0,
        },
    )
    .expect("original bounded Sequence head constructor")
}

pub(super) fn score(head: &SequenceCellHeadV3, features: &[i64]) -> i64 {
    assert_eq!(features.len(), 2);
    let identity = FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: native::id("parameter-native-principal"),
            purpose_id: native::id("parameter-native-numerical-qualification"),
            scope_id: native::id("parameter-native-scope"),
            generation: Generation::new(/*value*/ 1).expect("feature generation"),
            authority_epoch: 1,
            encoder_digest: native::digest("encoder"),
            tokenizer_digest: native::digest("tokenizer"),
            preprocessor_digest: native::digest("preprocessor"),
            normalizer_digest: native::digest("normalizer"),
            quantization_digest: native::digest("quantization"),
            source_frontier_digest: native::digest("parameter-native-numerical-source"),
            input_digest: native::digest("parameter-native-numerical-input"),
        },
        modality: FeatureModalityV3::Text,
        preprocessing_digest: native::digest("preprocessor"),
        adapter_digest: native::digest("parameter-native-sequence-adapter"),
    };
    let source = Arc::new(
        ImmutableFeatureSequenceV3::build(
            identity.clone(),
            /*expires_at_ms*/ 1000,
            /*rows*/ 1,
            /*width*/ 2,
            Arc::from(features.to_vec()),
            Arc::from(vec![1]),
            Arc::from(vec![FeatureCoordinatesV3::default()]),
        )
        .expect("original one-row immutable feature sequence"),
    );
    let fence = SequenceReadFenceV3 {
        now_ms: 10,
        expected_identity: identity,
        expected_content_digest: source.content_digest(),
        maximum_attention_pairs: 1,
    };
    let result = evaluate_sequence_heads_v3(&fence, &source, &[Arc::new(head.clone())])
        .expect("actual original Q24 sequence arithmetic");
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(result.cells.len(), 1);
    result.cells[0].score_q24
}
