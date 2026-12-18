use super::*;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ModelProviderExactTokenizationReceipt;
use codex_extension_api::ModelProviderExactTokenizer;
use codex_extension_api::ModelProviderExactTokenizerDescriptor;

struct Probe {
    expected_wire: Vec<u8>,
    capability_id: String,
    calls: Arc<AtomicUsize>,
    wrong_attempt: bool,
}

impl ModelProviderExactTokenizer for Probe {
    fn tokenize(
        &self,
        request: ModelProviderExactTokenizerRequest<'_>,
    ) -> Result<ModelProviderExactTokenizationReceipt, ModelProviderPolicyError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        assert_eq!(request.canonical_final_request, self.expected_wire);
        assert_eq!(
            &bytes_sha256(request.canonical_final_request)?,
            request.wire_semantic_sha256
        );
        let descriptor = ModelProviderExactTokenizerDescriptor::new(
            request.provider_id,
            request.model,
            bytes_sha256(b"fixture-binary")?,
            "fixture-tokenizer-v1",
            bytes_sha256(b"fixture-vocabulary")?,
            bytes_sha256(b"fixture-normalization")?,
        )?;
        let attempt_id = if self.wrong_attempt {
            "wrong-attempt"
        } else {
            request.attempt_id
        };
        ModelProviderExactTokenizationReceipt::new(
            attempt_id,
            self.capability_id.clone(),
            descriptor,
            request.wire_semantic_sha256.clone(),
            request.wire_semantic_sha256.clone(),
            u64::try_from(request.canonical_final_request.len()).expect("bounded fixture"),
            /*token_count*/ 7,
        )
    }
}

fn tokenizer(
    capability_id: &str,
    wire: &Value,
    calls: Arc<AtomicUsize>,
    wrong_attempt: bool,
) -> ModelProviderExactTokenizerHost {
    ModelProviderExactTokenizerHost::new(
        capability_id,
        Probe {
            expected_wire: canonical_json_bytes(wire).expect("canonical fixture"),
            capability_id: capability_id.to_owned(),
            calls,
            wrong_attempt,
        },
    )
    .expect("fixture host")
}

#[test]
fn finalization_tokenizes_the_frozen_wire_with_turn_thread_session_precedence() {
    for selected_scope in 0..3 {
        let registry = ExtensionRegistryBuilder::<Config>::new().build();
        let session = ExtensionData::new("session");
        let thread = ExtensionData::new("thread");
        let turn = ExtensionData::new("turn");
        let stores = [&session, &thread, &turn];
        let calls: Vec<_> = (0..3).map(|_| Arc::new(AtomicUsize::new(0))).collect();
        let logical = serde_json::json!({"model": "model", "input": ["snowman: \u{2603}"]});
        let wire = serde_json::json!({"routing_hint": null, "request": logical});
        for index in 0..=selected_scope {
            stores[index].insert(tokenizer(
                &format!("capability-{index}"),
                &wire,
                Arc::clone(&calls[index]),
                index != selected_scope,
            ));
        }
        let context = ModelProviderPolicyContext {
            registry: &registry,
            session_store: &session,
            thread_store: &thread,
            turn_store: &turn,
            thread_id: "thread".to_owned(),
            turn_id: "turn".to_owned(),
            request_kind: ModelProviderRequestKind::Turn,
            ephemeral_input_cwd: None,
        };
        let prepared = prepare_model_provider_policy(
            &context,
            /*provider_id*/ "provider",
            /*model*/ "model",
            ModelProviderTransport::Http,
            /*endpoint*/ "https://example.test/responses",
            &logical,
            &wire,
            /*previous_response_id*/ None,
            /*generate*/ true,
        )
        .expect("prepared provider attempt");
        let state = turn
            .get::<ModelProviderExactTokenizationState>()
            .expect("turn receipt state");
        let receipt = state
            .get(&prepared.attempt_id)
            .expect("exact physical attempt receipt");
        assert_eq!(
            receipt.tokenizer_capability_id(),
            format!("capability-{selected_scope}")
        );
        assert_eq!(
            receipt.wire_semantic_sha256(),
            &prepared.wire_semantic_sha256
        );
        assert_eq!(
            receipt.final_request_sha256(),
            &prepared.wire_semantic_sha256
        );
        for (index, calls) in calls.iter().enumerate() {
            assert_eq!(
                calls.load(Ordering::SeqCst),
                usize::from(index == selected_scope)
            );
        }
    }
}

#[test]
fn invalid_finalization_and_tokenizer_receipts_never_publish_a_receipt() {
    let registry = ExtensionRegistryBuilder::<Config>::new().build();
    let session = ExtensionData::new("session");
    let thread = ExtensionData::new("thread");
    let turn = ExtensionData::new("turn");
    let logical = serde_json::json!({"input": ["hello"]});
    let wire = serde_json::json!({"request": logical});
    let calls = Arc::new(AtomicUsize::new(0));
    turn.insert(tokenizer(
        "capability",
        &wire,
        Arc::clone(&calls),
        /*wrong_attempt*/ true,
    ));
    let context = ModelProviderPolicyContext {
        registry: &registry,
        session_store: &session,
        thread_store: &thread,
        turn_store: &turn,
        thread_id: "thread".to_owned(),
        turn_id: "turn".to_owned(),
        request_kind: ModelProviderRequestKind::Turn,
        ephemeral_input_cwd: None,
    };
    let prepare = || {
        prepare_model_provider_attempt(
            &context,
            /*provider_id*/ "provider",
            /*model*/ "model",
            ModelProviderTransport::Http,
            /*endpoint*/ "https://example.test/responses",
            &logical,
            /*previous_response_id*/ None,
            /*generate*/ true,
        )
        .expect("attempt envelope")
    };
    let invalid = prepare();
    let invalid_id = invalid.attempt_id().to_owned();
    assert!(
        invalid
            .finalize(
                &serde_json::json!({"input": ["changed"]}),
                &wire,
                /*ephemeral_input*/ None
            )
            .is_err()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    let bad_receipt = prepare();
    let bad_receipt_id = bad_receipt.attempt_id().to_owned();
    assert!(
        bad_receipt
            .finalize(&logical, &wire, /*ephemeral_input*/ None)
            .is_err()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    let state = turn
        .get::<ModelProviderExactTokenizationState>()
        .expect("turn receipt state");
    assert!(state.get(&invalid_id).is_none());
    assert!(state.get(&bad_receipt_id).is_none());
}
