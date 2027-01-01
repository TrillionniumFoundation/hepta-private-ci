use super::*;
use crate::model_worker::SequenceReadFenceV3;
use crate::model_worker::evaluate_sequence_heads_v3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::io::Write;

const Q: i64 = 1 << 24;

fn head() -> SequenceCellHeadV3 {
    SequenceCellHeadV3::new(
        SequenceHeadBindingV3 {
            cell_id: StableId::new("reader").expect("id"),
            encoder_digest: Digest32::from_array([1; 32]),
            tokenizer_digest: Digest32::from_array([2; 32]),
            normalizer_digest: Digest32::from_array([3; 32]),
            quantization_digest: Digest32::from_array([4; 32]),
            preprocessing_digest: Digest32::from_array([5; 32]),
            adapter_digest: Digest32::from_array([6; 32]),
            modality: FeatureModalityV3::Text,
            attention: SequenceAttentionPolicyV3::Causal,
        },
        SequenceHeadParametersV3 {
            query_q24: vec![Q, -Q / 2],
            key_q24: vec![-Q / 4, Q / 8],
            value_q24: vec![Q / 16, -Q / 32],
            local_q24: vec![-Q / 64, Q / 128],
            bias_q24: -Q / 256,
        },
    )
    .expect("original numerical head")
}

fn file_for(bytes: &[u8]) -> File {
    let mut file = tempfile::tempfile().expect("file");
    file.write_all(bytes).expect("artifact");
    file
}

#[test]
fn canonical_selected_bytes_preserve_legacy_digest_and_ordered_numeric_readout() {
    let original = Arc::new(head());
    let bytes = original.to_canonical_bytes_v1();
    // Independently assembled from the pre-existing V3 byte contract using
    // Python struct.pack and hashlib, not this encoder/decoder pair.
    let selected =
        Digest32::from_str("d566af6ca8413b754614eaeedea2eff8058a102bf551ce0e78fdab610ad73252")
            .expect("legacy golden");
    assert_eq!(
        (bytes.len(), original.digest(), Digest32::of_bytes(&bytes)),
        (322, selected, selected)
    );
    let loaded = LoadedSequenceHeadV1::load_canonical(file_for(&bytes), selected)
        .expect("explicit canonical selection");
    assert_eq!(
        (loaded.artifact_digest(), loaded.head()),
        (selected, &original)
    );
    for (values, expected) in [(vec![Q, 0, 0, Q], 247_250), (vec![0, Q, Q, 0], -203_162)] {
        let identity = FeatureSequenceIdentityV3 {
            base: SharedFeatureIdentityV2 {
                principal_id: StableId::new("subject").expect("id"),
                purpose_id: StableId::new("reader").expect("id"),
                scope_id: StableId::new("scope").expect("id"),
                generation: Generation::new(/*value*/ 1).expect("generation"),
                authority_epoch: 1,
                encoder_digest: Digest32::from_array([1; 32]),
                tokenizer_digest: Digest32::from_array([2; 32]),
                preprocessor_digest: Digest32::from_array([7; 32]),
                normalizer_digest: Digest32::from_array([3; 32]),
                quantization_digest: Digest32::from_array([4; 32]),
                source_frontier_digest: Digest32::from_array([8; 32]),
                input_digest: Digest32::from_array([9; 32]),
            },
            modality: FeatureModalityV3::Text,
            preprocessing_digest: Digest32::from_array([5; 32]),
            adapter_digest: Digest32::from_array([6; 32]),
        };
        let source = Arc::new(
            ImmutableFeatureSequenceV3::build(
                identity.clone(),
                /*expires_at_ms*/ 1000,
                /*rows*/ 2,
                /*width*/ 2,
                Arc::from(values),
                Arc::from(vec![1, 1]),
                Arc::from(vec![FeatureCoordinatesV3::default(); 2]),
            )
            .expect("ordered source"),
        );
        let fence = SequenceReadFenceV3 {
            now_ms: 10,
            expected_identity: identity,
            expected_content_digest: source.content_digest(),
            maximum_attention_pairs: 3,
        };
        let actual =
            evaluate_sequence_heads_v3(&fence, &source, std::slice::from_ref(loaded.head()))
                .expect("existing numerical consumer");
        assert_eq!(
            actual,
            evaluate_sequence_heads_v3(&fence, &source, std::slice::from_ref(&original))
                .expect("original numerical head")
        );
        assert_eq!(actual.cells[0].score_q24, expected);
    }
}

#[test]
fn canonical_decoder_rejects_every_truncation_and_noncanonical_header_or_numbers() {
    let bytes = head().to_canonical_bytes_v1();
    for length in 0..bytes.len() {
        assert_eq!(
            SequenceCellHeadV3::from_canonical_bytes_v1(&bytes[..length]),
            Err(SequenceReadErrorV3::InvalidHead),
            "truncation at {length}"
        );
    }
    let mut invalid = Vec::new();
    for (offset, value) in [
        (0, b'x'),
        (36, b'4'),
        (37, b'x'),
        (42, 255),
        (42, b'/'),
        (240, 0),
        (240, 6),
        (241, 0),
        (241, 3),
    ] {
        let mut changed = bytes.clone();
        changed[offset] = value;
        invalid.push(changed);
    }
    for length in [0_u32, 129, u32::MAX] {
        let mut changed = bytes.clone();
        changed[38..42].copy_from_slice(&length.to_be_bytes());
        invalid.push(changed);
    }
    for width in [0_u64, 513, u64::MAX, 2_u64.swap_bytes()] {
        let mut changed = bytes.clone();
        changed[242..250].copy_from_slice(&width.to_be_bytes());
        invalid.push(changed);
    }
    for index in 0..6 {
        let mut changed = bytes.clone();
        changed[48 + index * 32..80 + index * 32].fill(0);
        invalid.push(changed);
    }
    // The wire contains signed integers only; these float bit patterns are
    // invalid Q24 coefficients, never a float-to-fixed conversion path.
    for value in [
        Q + 1,
        -Q - 1,
        i64::MAX,
        f64::NAN.to_bits() as i64,
        f64::INFINITY.to_bits() as i64,
        Q.swap_bytes(),
    ] {
        let mut changed = bytes.clone();
        changed[250..258].copy_from_slice(&value.to_be_bytes());
        invalid.push(changed);
    }
    for value in [8 * Q + 1, -8 * Q - 1] {
        let mut changed = bytes.clone();
        changed[314..322].copy_from_slice(&value.to_be_bytes());
        invalid.push(changed);
    }
    let mut trailing = bytes.clone();
    trailing.push(0);
    invalid.push(trailing);
    let mut oversized = bytes;
    oversized.resize(16_765, 0);
    invalid.push(oversized);
    for changed in invalid {
        assert_eq!(
            SequenceCellHeadV3::from_canonical_bytes_v1(&changed),
            Err(SequenceReadErrorV3::InvalidHead)
        );
    }
}

#[test]
fn canonical_maximum_shape_and_all_defined_tags_keep_the_original_parameter_bounds() {
    let bytes = head().to_canonical_bytes_v1();
    let mut maximum = bytes[..38].to_vec();
    maximum.extend_from_slice(&128_u32.to_be_bytes());
    maximum.extend_from_slice(&[b'a'; 128]);
    maximum.extend_from_slice(&bytes[48..242]);
    maximum.extend_from_slice(&512_u64.to_be_bytes());
    for index in 0..2048 {
        maximum.extend_from_slice(&(if index % 2 == 0 { Q } else { -Q }).to_be_bytes());
    }
    maximum.extend_from_slice(&(-8 * Q).to_be_bytes());
    let decoded = SequenceCellHeadV3::from_canonical_bytes_v1(&maximum).expect("bounded maximum");
    assert_eq!(
        (maximum.len(), decoded.parameter_count(), decoded.digest()),
        (16_764, 2049, Digest32::of_bytes(&maximum))
    );
    assert_eq!(decoded.to_canonical_bytes_v1(), maximum);
    for modality in 1..=5 {
        for attention in 1..=2 {
            let mut changed = bytes.clone();
            changed[240] = modality;
            changed[241] = attention;
            changed[314..322].copy_from_slice(&(8 * Q).to_be_bytes());
            let decoded =
                SequenceCellHeadV3::from_canonical_bytes_v1(&changed).expect("defined tags");
            assert_eq!(decoded.to_canonical_bytes_v1(), changed);
        }
    }
}

#[test]
fn canonical_loader_rejects_wrong_pin_and_parameter_reordering_without_reselection() {
    let original = head();
    let bytes = original.to_canonical_bytes_v1();
    let mut reordered = bytes.clone();
    reordered[250..266].copy_from_slice(&bytes[266..282]);
    reordered[266..282].copy_from_slice(&bytes[250..266]);
    for pin in [original.digest(), Digest32::ZERO] {
        assert!(matches!(
            LoadedSequenceHeadV1::load_canonical(file_for(&reordered), pin),
            Err(SequenceArtifactErrorV1::ContentMismatch)
        ));
    }
    // A separately pinned, valid permutation is a different model, not a
    // malformed format. The loader never silently sorts parameter coordinates.
    let reselected =
        LoadedSequenceHeadV1::load_canonical(file_for(&reordered), Digest32::of_bytes(&reordered))
            .expect("distinct explicit selection");
    assert_ne!(reselected.head().as_ref(), &original);
    let mut file = file_for(&bytes);
    let loaded =
        LoadedSequenceHeadV1::load_canonical(file.try_clone().expect("file"), original.digest())
            .expect("immutable load from offset zero");
    file.rewind().expect("rewind");
    file.write_all(&reordered).expect("replace fixture bytes");
    assert_eq!(loaded.head().as_ref(), &original);
    assert!(matches!(
        LoadedSequenceHeadV1::load_canonical(file, original.digest()),
        Err(SequenceArtifactErrorV1::ContentMismatch)
    ));
}

#[test]
fn canonical_and_json_loaders_require_explicit_format_selection() {
    let document = serde_json::json!({
        "schema": "hepta.sequence-reader.head.v1", "cell_id": "reader",
        "encoder_digest": Digest32::from_array([1; 32]).to_string(),
        "tokenizer_digest": Digest32::from_array([2; 32]).to_string(),
        "normalizer_digest": Digest32::from_array([3; 32]).to_string(),
        "quantization_digest": Digest32::from_array([4; 32]).to_string(),
        "preprocessing_digest": Digest32::from_array([5; 32]).to_string(),
        "adapter_digest": Digest32::from_array([6; 32]).to_string(),
        "modality": "text", "attention": "causal", "query_q24": [Q, -Q / 2],
        "key_q24": [-Q / 4, Q / 8], "value_q24": [Q / 16, -Q / 32],
        "local_q24": [-Q / 64, Q / 128], "bias_q24": -Q / 256
    });
    let json = serde_json::to_vec(&document).expect("legacy JSON");
    let selected = Digest32::of_bytes(&json);
    let legacy = LoadedSequenceHeadV1::load(file_for(&json), selected).expect("legacy selection");
    assert_eq!(legacy.head().as_ref(), &head());
    assert_ne!(legacy.artifact_digest(), legacy.head().digest());
    assert!(matches!(
        LoadedSequenceHeadV1::load_canonical(file_for(&json), selected),
        Err(SequenceArtifactErrorV1::InvalidHead(
            SequenceReadErrorV3::InvalidHead
        ))
    ));
    let bytes = head().to_canonical_bytes_v1();
    assert!(matches!(
        LoadedSequenceHeadV1::load(file_for(&bytes), head().digest()),
        Err(SequenceArtifactErrorV1::InvalidDocument)
    ));
    let mut trailing = bytes;
    trailing.push(0);
    assert!(matches!(
        LoadedSequenceHeadV1::load_canonical(file_for(&trailing), Digest32::of_bytes(&trailing)),
        Err(SequenceArtifactErrorV1::InvalidHead(
            SequenceReadErrorV3::InvalidHead
        ))
    ));
}
