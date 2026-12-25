//! Structural numerical fixtures only; this is not an owner-authority test.
use codex_hepta_neuron::CellMemCreditParameterV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;

use super::MemDirectCandidateEncoderV1;
use crate::LoadedSequenceHeadV1;

#[test]
fn pure_candidate_preserves_complete_parent_and_two_rounding_steps() {
    const Q: i64 = 1 << 24;
    let digest = Digest32::of_bytes(b"explicit structural fixture");
    let parent = json!({
        "schema": "hepta.sequence-reader.head.v1",
        "cell_id": "direct-fixture",
        "encoder_digest": digest.to_string(),
        "tokenizer_digest": digest.to_string(),
        "normalizer_digest": digest.to_string(),
        "quantization_digest": digest.to_string(),
        "preprocessing_digest": digest.to_string(),
        "adapter_digest": digest.to_string(),
        "modality": "text",
        "attention": "causal",
        "query_q24": [Q / 2, -Q / 4],
        "key_q24": [-Q / 8, Q / 16],
        "value_q24": [Q / 3, -Q / 5],
        "local_q24": [-Q / 7, Q / 8],
        "bias_q24": 0,
    });
    let bytes = serde_json::to_vec_pretty(&parent).expect("literal parent");
    let material = CellMemCreditParameterV1::new(
        CellScopeV1 {
            agent_id: StableId::new("fixture-agent").expect("id"),
            cell_id: StableId::new("direct-fixture").expect("id"),
            run_id: StableId::new("fixture-run").expect("id"),
            principal_digest: digest,
        },
        digest,
        digest,
        digest,
        Digest32::of_bytes(&bytes),
        b"not an authenticated parameter source".to_vec(),
        bytes.clone(),
        0,
    )
    .expect("bounded structural material only");
    let original = material.clone();
    // For ±3 and eta=.75, first RNE gives ±2 and grid4 RNE gives 0.
    // Collapsing the two operations would instead give a magnitude of 4.
    for (cumulative, eta, bias) in [
        (3_i128, 3 * Q / 4, 0),
        (-3, 3 * Q / 4, 0),
        (6, Q, -8),
        (-6, Q, 8),
    ] {
        let output = MemDirectCandidateEncoderV1
            .encode_checked(
                &material,
                cumulative,
                u32::try_from(eta).expect("fixed legal step"),
            )
            .expect("original checked candidate encoder");
        let mut expected = parent.clone();
        expected["bias_q24"] = json!(bias);
        assert_eq!(
            serde_json::from_slice::<Value>(&output).expect("actual JSON"),
            expected,
        );
        let expected_bytes = serde_json::to_vec(&expected).expect("full expected fields");
        let actual = LoadedSequenceHeadV1::decode(&output, Digest32::of_bytes(&output))
            .expect("original decoder consumes returned bytes");
        let expected_head =
            LoadedSequenceHeadV1::decode(&expected_bytes, Digest32::of_bytes(&expected_bytes))
                .expect("same original decoder");
        assert_eq!(actual.head(), expected_head.head());
        assert_eq!(material, original);
        assert_eq!(material.head_bytes(), bytes.as_slice());
    }
}
