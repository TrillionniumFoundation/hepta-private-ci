use super::*;
use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::sync::Arc;

fn source() -> Value {
    json!({"schema":"hepta.agentd.source.q24.v1","rows":1,"width":1,
        "values_q24":[16_777_216],"mask":[1],"coordinates":[{"x":0,"y":0,"time_micros":0}],
        "expires_at_ms":3_000_000_000_000_u64})
}

fn sequence(input_bytes: &[u8]) -> ImmutableFeatureSequenceV3 {
    let d = Digest32::of_bytes(b"explicit source fixture selection");
    ImmutableFeatureSequenceV3::build(
        FeatureSequenceIdentityV3 {
            base: SharedFeatureIdentityV2 {
                principal_id: StableId::new("principal.fixture").unwrap(),
                purpose_id: StableId::new("run.fixture").unwrap(),
                scope_id: StableId::new("scope.fixture").unwrap(),
                generation: Generation::new(1).unwrap(),
                authority_epoch: 1,
                encoder_digest: d,
                tokenizer_digest: d,
                preprocessor_digest: d,
                normalizer_digest: d,
                quantization_digest: d,
                source_frontier_digest: d,
                input_digest: Digest32::of_bytes(input_bytes),
            },
            modality: FeatureModalityV3::Text,
            preprocessing_digest: d,
            adapter_digest: d,
        },
        3_000_000_000_000,
        1,
        1,
        Arc::from(vec![16_777_216]),
        Arc::from(vec![1]),
        Arc::from(vec![FeatureCoordinatesV3::default()]),
    )
    .unwrap()
}

#[test]
fn q24_source_requires_original_bytes_and_bounds_before_decoding() {
    let original = serde_json::to_vec(&source()).unwrap();
    let selected = sequence(&original);
    assert_eq!(
        require_source(&original, &selected).unwrap(),
        Digest32::of_bytes(&original)
    );
    let mut whitespace = original.clone();
    whitespace.push(b' ');
    assert!(require_source(&whitespace, &selected).is_err());
    assert!(require_source(&[], &selected).is_err());
    let mut oversized = original;
    oversized.resize(65_537, b' ');
    assert!(require_source(&oversized, &sequence(&oversized)).is_err());
}

#[test]
fn q24_source_digest_alone_cannot_substitute_selected_numeric_material() {
    for (field, value) in [
        ("schema", json!("other")),
        ("rows", json!(2)),
        ("width", json!(2)),
        ("values_q24", json!([16_777_217])),
        ("mask", json!([0])),
        ("coordinates", json!([{"x":1,"y":0,"time_micros":0}])),
        ("expires_at_ms", json!(3_000_000_000_001_u64)),
        ("undeclared", json!(true)),
    ] {
        let mut changed = source();
        changed[field] = value;
        let bytes = serde_json::to_vec(&changed).unwrap();
        // The digest is deliberately consistent with the substituted bytes;
        // rejection must also compare the original owner's numeric material.
        assert!(
            require_source(&bytes, &sequence(&bytes)).is_err(),
            "{field}"
        );
    }
}
