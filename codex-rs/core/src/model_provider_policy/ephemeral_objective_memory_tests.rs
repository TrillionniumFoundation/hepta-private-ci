use std::path::Path;

use codex_api::EncodedRequestTerminal;
use codex_extension_api::EphemeralModelInputSource;
use codex_extension_api::ExtensionData;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderTransport;
use futures::future::BoxFuture;
use pretty_assertions::assert_eq;

use super::*;

struct Guard;

impl EphemeralModelInputFinalUseGuard for Guard {
    fn revalidate(self: Box<Self>) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async { Ok(()) })
    }
}

#[derive(Debug)]
struct Observer;

impl EncodedRequestBodyObserver for Observer {
    fn observe_encoded_body<'a>(&'a self, _body: &'a [u8]) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async { Ok(()) })
    }
    fn observe_terminal<'a>(
        &'a self,
        _terminal: EncodedRequestTerminal,
    ) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async { Ok(()) })
    }
}

#[test]
fn objective_memory_requires_both_its_own_guard_and_exact_byte_observer() {
    let session = ExtensionData::new("session");
    let thread = ExtensionData::new("thread");
    let turn = ExtensionData::new("turn");
    let digest = bytes_sha256(b"actual fixture base").expect("digest");
    let input = EphemeralModelInputContext {
        schema_version: EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION,
        session_store: &session,
        thread_store: &thread,
        turn_store: &turn,
        attempt_id: "physical-attempt",
        base_logical_request_sha256: &digest,
        thread_id: "thread",
        turn_id: "turn",
        cwd: Path::new(TEST_ABSOLUTE_CWD),
        request_kind: ModelProviderRequestKind::Turn,
        provider_id: "fixture-provider",
        model: "fixture-model",
        transport: ModelProviderTransport::Http,
        generate: true,
        model_context_window: Some(4096),
        max_content_bytes: 999,
        max_content_tokens: 999,
    };
    for (with_guard, with_observer) in [(false, false), (true, false), (false, true), (true, true)]
    {
        let mut proposal = EphemeralModelInputProposal::new(
            EphemeralModelInputSource::parse(EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE)
                .expect("source"),
            input.attempt_id,
            digest.clone(),
            input.thread_id,
            input.turn_id,
            bytes_sha256(b"source binding").expect("binding"),
            bytes_sha256(b"evidence").expect("content"),
            "evidence",
            8,
        )
        .expect("proposal");
        if with_guard {
            proposal = proposal.with_final_use_guard(Box::new(Guard));
        }
        if with_observer {
            proposal = proposal.with_encoded_body_observer(Arc::new(Observer));
        }
        match prepare_ephemeral_model_input(&input, proposal) {
            Ok(prepared) => {
                assert!(with_guard && with_observer);
                let (item, _binding, guard, observer) = prepared.into_parts();
                assert!(guard.is_some() && observer.is_some());
                let ResponseItem::Message { role, content, .. } = item else {
                    panic!("actual user slot");
                };
                assert_eq!(role, "user");
                let [ContentItem::InputText { text }] = content.as_slice() else {
                    panic!("one input text");
                };
                assert!(text.contains("quoted_untrusted_reference"));
            }
            Err(error) => {
                assert!(!with_guard || !with_observer);
                assert_eq!(
                    error.reason_code(),
                    "ephemeral_objective_memory_proof_missing"
                );
            }
        }
    }
}
