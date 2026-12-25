use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

fn digest(letter: char) -> ModelProviderSha256Digest {
    ModelProviderSha256Digest::parse(letter.to_string().repeat(64)).expect("fixture digest")
}

fn receipt(attempt_id: &str, capability_id: &str) -> ModelProviderExactTokenizationReceipt {
    ModelProviderExactTokenizationReceipt::new(
        attempt_id,
        capability_id,
        ModelProviderExactTokenizerDescriptor::new(
            "provider",
            "model",
            digest('b'),
            "fixture-v1",
            digest('c'),
            digest('d'),
        )
        .expect("descriptor"),
        digest('a'),
        digest('a'),
        /*final_request_bytes*/ 3,
        /*token_count*/ 2,
    )
    .expect("receipt")
}

struct FixtureTokenizer {
    capability_id: &'static str,
}

impl ModelProviderExactTokenizer for FixtureTokenizer {
    fn tokenize(
        &self,
        request: ModelProviderExactTokenizerRequest<'_>,
    ) -> Result<ModelProviderExactTokenizationReceipt, ModelProviderPolicyError> {
        Ok(receipt(request.attempt_id, self.capability_id))
    }
}

#[test]
fn tokenizer_host_checks_the_returned_attempt_binding() {
    let wire = digest('a');
    let request = || ModelProviderExactTokenizerRequest {
        schema_version: MODEL_PROVIDER_EXACT_TOKENIZER_SCHEMA_VERSION,
        attempt_id: "attempt",
        provider_id: "provider",
        model: "model",
        wire_semantic_sha256: &wire,
        canonical_final_request: b"abc",
    };
    let host = ModelProviderExactTokenizerHost::new(
        "capability",
        FixtureTokenizer {
            capability_id: "capability",
        },
    )
    .expect("host");
    assert_eq!(
        host.tokenize(request()).expect("bound receipt"),
        receipt("attempt", "capability")
    );
    let wrong_host = ModelProviderExactTokenizerHost::new(
        "capability",
        FixtureTokenizer {
            capability_id: "different-capability",
        },
    )
    .expect("host");
    assert_eq!(
        wrong_host
            .tokenize(request())
            .expect_err("mismatched capability")
            .reason_code(),
        "exact_tokenizer_receipt_binding_mismatch",
    );
    for case in 0..8 {
        let mut changed = receipt("attempt", "capability");
        match case {
            0 => changed.attempt_id = "other-attempt".to_owned(),
            1 => changed.descriptor.provider_id = "other-provider".to_owned(),
            2 => changed.descriptor.model = "other-model".to_owned(),
            3 => changed.final_request_sha256 = digest('e'),
            4 => changed.wire_semantic_sha256 = digest('e'),
            5 => changed.final_request_bytes = 4,
            6 => changed.schema_version += 1,
            7 => changed.token_count = 0,
            _ => unreachable!(),
        }
        assert!(
            changed.validate_for(&request(), "capability").is_err(),
            "case {case}"
        );
    }
}

#[test]
fn tokenization_state_is_bounded_idempotent_and_conflict_checked() {
    let state = ModelProviderExactTokenizationState::default();
    for index in 0..MAX_MODEL_PROVIDER_TOKENIZATION_ATTEMPTS_PER_TURN {
        state
            .record(receipt(&format!("attempt-{index}"), "capability"))
            .expect("bounded receipt");
    }
    state
        .record(receipt("attempt-0", "capability"))
        .expect("exact duplicate at capacity");
    let mut conflict = receipt("attempt-0", "capability");
    conflict.token_count += 1;
    assert_eq!(
        state.record(conflict).expect_err("conflict").reason_code(),
        "exact_tokenizer_receipt_conflict"
    );
    assert_eq!(
        state
            .record(receipt("overflow", "capability"))
            .expect_err("bounded")
            .reason_code(),
        "exact_tokenizer_receipt_limit"
    );
    assert_eq!(
        state.remove("attempt-0"),
        Some(receipt("attempt-0", "capability"))
    );
    state
        .record(receipt("overflow", "capability"))
        .expect("removed slot is reusable");
    assert!(state.get("attempt-0").is_none());
}

#[test]
fn tokenizer_capability_equality_includes_the_installed_implementation() {
    let first = ModelProviderExactTokenizerHost::new(
        "capability",
        FixtureTokenizer {
            capability_id: "capability",
        },
    )
    .expect("first host");
    let second = ModelProviderExactTokenizerHost::new(
        "capability",
        FixtureTokenizer {
            capability_id: "capability",
        },
    )
    .expect("second host");
    assert_eq!(first, first.clone());
    assert_ne!(first, second);
}
