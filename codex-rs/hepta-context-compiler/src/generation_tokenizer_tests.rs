//! Protocol rejection tests. These do not qualify any model or tokenizer engine.
use super::*;
use pretty_assertions::assert_eq;

fn response(payload: &[u8]) -> Count {
    let digest = Digest32::of_bytes(b"protocol-test-observation").to_string();
    Count {
        schema: "hepta.generation-tokenizer-count.v1".to_owned(),
        binding: Observation {
            schema: "hepta.generation-tokenizer-observation.v1".to_owned(),
            provider_id: "protocol-test-provider".to_owned(),
            model: "protocol-test-model".to_owned(),
            revision: "1".repeat(40),
            manifest_sha256: digest.clone(),
            profile_sha256: digest.clone(),
            tokenizer_version: "protocol-test-version".to_owned(),
            tokenizer_binary_sha256: digest.clone(),
            vocabulary_sha256: digest.clone(),
            normalization_sha256: digest.clone(),
            artifact_owner_sha256: digest.clone(),
        },
        payload_bytes: payload.len(),
        payload_sha256: Digest32::of_bytes(payload).to_string(),
        token_count: 2,
        token_ids_sha256: digest,
    }
}

#[test]
fn generation_count_response_binds_all_bytes_and_exact_observed_owner() {
    let payload = "framing:证据\n\"ab\"".as_bytes();
    let count = response(payload);
    let binding = count.binding.clone();
    assert_eq!(count.validate(&binding, payload), Ok(2));
    assert!(count.validate(&binding, b"ab").is_err());
    let mut changed = payload.to_vec();
    changed[0] = b'F';
    assert!(count.validate(&binding, &changed).is_err());
    let mut changed = binding.clone();
    changed.model.push_str("-other");
    assert!(count.validate(&changed, payload).is_err());
    let mut changed = binding;
    changed.vocabulary_sha256 = Digest32::of_bytes(b"other-vocabulary").to_string();
    assert!(count.validate(&changed, payload).is_err());
}

#[test]
fn generation_count_response_rejects_invalid_bounds_and_missing_token_evidence() {
    let payload = b"actual complete input";
    for token_count in [0, 4_000_001] {
        let mut count = response(payload);
        count.token_count = token_count;
        assert!(count.validate(&count.binding, payload).is_err());
    }
    let mut count = response(payload);
    count.payload_bytes -= 1;
    assert!(count.validate(&count.binding, payload).is_err());
    let mut count = response(payload);
    count.token_ids_sha256 = "0".repeat(64);
    assert!(count.validate(&count.binding, payload).is_err());
}
