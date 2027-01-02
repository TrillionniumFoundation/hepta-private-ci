use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use std::sync::Arc;
use std::sync::Mutex as StdMutex;

use codex_extension_api::ContextContributor;
use codex_extension_api::ExtensionData;
use codex_extension_api::ModelProviderInvocationInput;
use codex_extension_api::ModelProviderPolicyContributor;
use codex_extension_api::ModelProviderPolicyDecision;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ModelProviderTerminal;
use codex_extension_api::ModelProviderTransport;
use codex_extension_api::TurnContextContributionInput;
use codex_protocol::ThreadId;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid id: {error}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn provider_digest(value: &str) -> ModelProviderSha256Digest {
    ModelProviderSha256Digest::parse(digest(value).to_string())
        .unwrap_or_else(|error| panic!("valid provider digest: {}", error.detail()))
}

fn attachment() -> PromptRuntimeAttachmentV1 {
    PromptRuntimeAttachmentV1::new(
        id("compilation:prompt-runtime"),
        digest("context-attachment"),
        digest("context-payload"),
        "gpt-test",
        current_unix_ms()
            .unwrap_or_else(|error| panic!("clock: {error}"))
            .saturating_add(60_000),
        vec![
            PromptRuntimeDeveloperFragmentV1::new("Inspect evidence before mutation.")
                .unwrap_or_else(|error| panic!("fragment: {error}")),
        ],
    )
    .unwrap_or_else(|error| panic!("attachment: {error}"))
}

fn host(
    dispatch_records: Arc<StdMutex<Vec<PromptRuntimeDispatchRecordV1>>>,
    terminal_records: Arc<StdMutex<Vec<PromptRuntimeTerminalRecordV1>>>,
) -> PromptRuntimeHost {
    PromptRuntimeHost::new(
        "prompt-runtime-test",
        |_request| {
            let attachment = attachment();
            Box::pin(async move { Ok(Some(attachment)) })
        },
        move |record| {
            let dispatch_records = Arc::clone(&dispatch_records);
            Box::pin(async move {
                dispatch_records
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner)
                    .push(record);
                Ok(())
            })
        },
        move |record| {
            let terminal_records = Arc::clone(&terminal_records);
            Box::pin(async move {
                terminal_records
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner)
                    .push(record);
                Ok(())
            })
        },
    )
    .unwrap_or_else(|error| panic!("host: {error}"))
}

fn stores() -> (ExtensionData, ExtensionData, ExtensionData) {
    (
        ExtensionData::new("session:prompt-runtime"),
        ExtensionData::new("00000000-0000-4000-8000-000000000001"),
        ExtensionData::new("turn:prompt-runtime"),
    )
}

#[tokio::test]
async fn developer_attachment_reaches_physical_provider_terminal_observation() {
    let dispatches = Arc::new(StdMutex::new(Vec::new()));
    let records = Arc::new(StdMutex::new(Vec::new()));
    let extension = PromptRuntimeExtension {
        host: host(Arc::clone(&dispatches), Arc::clone(&records)),
    };
    let (session_store, thread_store, turn_store) = stores();
    let thread_id =
        ThreadId::from_string(thread_store.level_id()).unwrap_or_else(|error| panic!("{error}"));

    let fragments = extension
        .contribute_turn_context(TurnContextContributionInput {
            thread_id,
            turn_id: turn_store.level_id(),
            session_store: &session_store,
            thread_store: &thread_store,
            turn_store: &turn_store,
            model_context_window: Some(128_000),
        })
        .await;
    assert_eq!(fragments.len(), 1);
    assert_eq!(fragments[0].text(), "Inspect evidence before mutation.");

    let provider_config = provider_digest("provider-config");
    let endpoint = provider_digest("endpoint");
    let logical = provider_digest("logical-request");
    let wire = provider_digest("wire-request");
    let decision = extension
        .begin(ModelProviderInvocationInput {
            schema_version: codex_extension_api::MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION,
            session_store: &session_store,
            thread_store: &thread_store,
            turn_store: &turn_store,
            attempt_id: "provider-attempt:1",
            request_binding_id: "provider-request:1",
            thread_id: thread_store.level_id(),
            turn_id: turn_store.level_id(),
            request_kind: ModelProviderRequestKind::Turn,
            provider_id: "test-provider",
            provider_config_sha256: &provider_config,
            model: "gpt-test",
            transport: ModelProviderTransport::Http,
            endpoint_sha256: &endpoint,
            logical_request_sha256: &logical,
            wire_semantic_sha256: &wire,
            ephemeral_input_sha256: None,
            ephemeral_input_witness_sha256: None,
            previous_response_id_sha256: None,
            generate: true,
        })
        .await
        .unwrap_or_else(|error| panic!("provider begin: {}", error.detail()));
    let ModelProviderPolicyDecision::Allow { lease } = decision else {
        panic!("exercise-bound prompt must admit the physical provider send");
    };
    {
        let dispatches = dispatches
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        assert_eq!(dispatches.len(), 1);
        assert_eq!(dispatches[0].attempt_id, "provider-attempt:1");
        assert_eq!(
            dispatches[0].provider_request_digest,
            Digest32::from_str(wire.as_str()).unwrap_or_else(|error| panic!("{error}"))
        );
    }
    lease
        .finish(ModelProviderTerminal::Completed {
            response_id_sha256: provider_digest("response-id"),
            response_items_sha256: provider_digest("response-items"),
            token_usage_sha256: provider_digest("token-usage"),
            end_turn: Some(true),
        })
        .await
        .unwrap_or_else(|error| panic!("provider terminal: {}", error.detail()));

    let records = records
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    assert_eq!(records.len(), 1);
    let record = &records[0];
    assert_eq!(record.outcome, PromptRuntimeTerminalOutcomeV1::Delivered);
    if PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 {
        assert!(matches!(
            record.completed_output,
            Some(PromptRuntimeCompletedOutputV1 {
                response_id_digest,
                response_items_digest,
                token_usage_digest,
            }) if response_id_digest == digest("response-id")
                && response_items_digest == digest("response-items")
                && token_usage_digest == digest("token-usage")
        ));
    } else {
        assert_eq!(record.completed_output, None);
    }
    assert_eq!(
        record.provider_request_digest,
        Digest32::from_str(wire.as_str()).unwrap_or_else(|error| panic!("{error}"))
    );
    let observation = record.delivery_observation.as_ref().unwrap_or_else(|| {
        panic!("completed provider send must yield canonical delivery evidence")
    });
    assert!(observation.delivered);
    assert_eq!(observation.compilation_id, id("compilation:prompt-runtime"));
    record
        .validate()
        .unwrap_or_else(|error| panic!("record: {error}"));
}

#[tokio::test]
async fn not_dispatched_never_fabricates_delivery_credit() {
    let dispatches = Arc::new(StdMutex::new(Vec::new()));
    let records = Arc::new(StdMutex::new(Vec::new()));
    let extension = PromptRuntimeExtension {
        host: host(Arc::clone(&dispatches), Arc::clone(&records)),
    };
    let (session_store, thread_store, turn_store) = stores();
    let thread_id =
        ThreadId::from_string(thread_store.level_id()).unwrap_or_else(|error| panic!("{error}"));
    let _ = extension
        .contribute_turn_context(TurnContextContributionInput {
            thread_id,
            turn_id: turn_store.level_id(),
            session_store: &session_store,
            thread_store: &thread_store,
            turn_store: &turn_store,
            model_context_window: None,
        })
        .await;

    let provider_config = provider_digest("provider-config:2");
    let endpoint = provider_digest("endpoint:2");
    let logical = provider_digest("logical-request:2");
    let wire = provider_digest("wire-request:2");
    let decision = extension
        .begin(ModelProviderInvocationInput {
            schema_version: codex_extension_api::MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION,
            session_store: &session_store,
            thread_store: &thread_store,
            turn_store: &turn_store,
            attempt_id: "provider-attempt:2",
            request_binding_id: "provider-request:2",
            thread_id: thread_store.level_id(),
            turn_id: turn_store.level_id(),
            request_kind: ModelProviderRequestKind::Turn,
            provider_id: "test-provider",
            provider_config_sha256: &provider_config,
            model: "gpt-test",
            transport: ModelProviderTransport::Http,
            endpoint_sha256: &endpoint,
            logical_request_sha256: &logical,
            wire_semantic_sha256: &wire,
            ephemeral_input_sha256: None,
            ephemeral_input_witness_sha256: None,
            previous_response_id_sha256: None,
            generate: true,
        })
        .await
        .unwrap_or_else(|error| panic!("provider begin: {}", error.detail()));
    let ModelProviderPolicyDecision::Allow { lease } = decision else {
        panic!("provider send should reach the real terminal owner");
    };
    assert_eq!(
        dispatches
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .len(),
        1
    );
    lease
        .finish(ModelProviderTerminal::NotDispatched {
            reason_code: "cancelled_before_send".to_owned(),
        })
        .await
        .unwrap_or_else(|error| panic!("terminal: {}", error.detail()));

    let records = records
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    assert_eq!(records.len(), 1);
    assert_eq!(
        records[0].outcome,
        PromptRuntimeTerminalOutcomeV1::NotDispatched
    );
    assert!(records[0].delivery_observation.is_none());
    records[0]
        .validate()
        .unwrap_or_else(|error| panic!("record: {error}"));
}

#[tokio::test]
async fn concurrent_turn_resolution_prepares_exactly_one_attachment() {
    let calls = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let entered = Arc::new(tokio::sync::Notify::new());
    let release = Arc::new(tokio::sync::Notify::new());
    let expected = attachment();
    let extension = PromptRuntimeExtension {
        host: PromptRuntimeHost::new(
            "single-preparation",
            {
                let calls = Arc::clone(&calls);
                let entered = Arc::clone(&entered);
                let release = Arc::clone(&release);
                let expected = expected.clone();
                move |_request| {
                    calls.fetch_add(1, Ordering::SeqCst);
                    let entered = Arc::clone(&entered);
                    let release = Arc::clone(&release);
                    let expected = expected.clone();
                    Box::pin(async move {
                        entered.notify_one();
                        release.notified().await;
                        Ok(Some(expected))
                    })
                }
            },
            |_record| Box::pin(async { Ok(()) }),
            |_record| Box::pin(async { Ok(()) }),
        )
        .unwrap(),
    };
    let (_, thread, turn) = stores();
    let resolve = || {
        extension.resolve(
            thread.level_id().to_owned(),
            turn.level_id().to_owned(),
            Some(128_000),
            &turn,
        )
    };
    let (a, b, c, ()) = tokio::join!(resolve(), resolve(), resolve(), async {
        entered.notified().await;
        release.notify_one();
    });
    for result in [a, b, c] {
        let ResolvedAttachment::Ready(actual) = result else {
            panic!("all callers must receive the same prepared attachment");
        };
        assert_eq!(actual, expected);
    }
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn completed_prepare_failure_is_cached_for_only_its_turn() {
    let calls = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let expected = PromptRuntimeHostError::new("owner_unavailable", "bounded failure");
    let extension = PromptRuntimeExtension {
        host: PromptRuntimeHost::new(
            "failure-caching",
            {
                let calls = Arc::clone(&calls);
                let expected = expected.clone();
                move |_request| {
                    calls.fetch_add(1, Ordering::SeqCst);
                    let expected = expected.clone();
                    Box::pin(async move { Err(expected) })
                }
            },
            |_record| Box::pin(async { Ok(()) }),
            |_record| Box::pin(async { Ok(()) }),
        )
        .unwrap(),
    };
    let (_, thread, turn) = stores();
    for _ in 0..2 {
        let result = extension
            .resolve(
                thread.level_id().to_owned(),
                turn.level_id().to_owned(),
                Some(128_000),
                &turn,
            )
            .await;
        let ResolvedAttachment::Failed(error) = result else {
            panic!("failed preparation cannot become an absent attachment");
        };
        assert_eq!(error, expected);
    }
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    let next_turn = ExtensionData::new("turn:next");
    let result = extension
        .resolve(
            thread.level_id().to_owned(),
            next_turn.level_id().to_owned(),
            Some(128_000),
            &next_turn,
        )
        .await;
    assert!(matches!(result, ResolvedAttachment::Failed(error) if error == expected));
    assert_eq!(calls.load(Ordering::SeqCst), 2);
}

#[tokio::test]
async fn cancelled_preparation_does_not_poison_turn_resolution() {
    let calls = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let entered = Arc::new(tokio::sync::Notify::new());
    let expected = attachment();
    let extension = PromptRuntimeExtension {
        host: PromptRuntimeHost::new(
            "cancelled-preparation",
            {
                let calls = Arc::clone(&calls);
                let entered = Arc::clone(&entered);
                let expected = expected.clone();
                move |_request| {
                    let attempt = calls.fetch_add(1, Ordering::SeqCst);
                    let entered = Arc::clone(&entered);
                    let expected = expected.clone();
                    Box::pin(async move {
                        if attempt == 0 {
                            entered.notify_one();
                            std::future::pending::<()>().await;
                        }
                        Ok(Some(expected))
                    })
                }
            },
            |_record| Box::pin(async { Ok(()) }),
            |_record| Box::pin(async { Ok(()) }),
        )
        .unwrap(),
    };
    let (_, thread, turn) = stores();
    let mut cancelled = Box::pin(extension.resolve(
        thread.level_id().to_owned(),
        turn.level_id().to_owned(),
        Some(128_000),
        &turn,
    ));
    tokio::select! {
        _ = &mut cancelled => panic!("first preparation must remain pending"),
        _ = entered.notified() => {},
    }
    drop(cancelled);
    let result = extension
        .resolve(
            thread.level_id().to_owned(),
            turn.level_id().to_owned(),
            Some(128_000),
            &turn,
        )
        .await;
    let ResolvedAttachment::Ready(actual) = result else {
        panic!("cancellation must leave preparation retryable");
    };
    assert_eq!(actual, expected);
    assert_eq!(calls.load(Ordering::SeqCst), 2);
}

#[tokio::test]
async fn absent_attachment_is_cached_without_repeated_owner_calls() {
    let calls = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let factory_calls = Arc::clone(&calls);
    let extension = PromptRuntimeExtension {
        host: PromptRuntimeHost::new(
            "absent-preparation",
            move |_request| {
                factory_calls.fetch_add(1, Ordering::SeqCst);
                Box::pin(async { Ok(None) })
            },
            |_record| Box::pin(async { Ok(()) }),
            |_record| Box::pin(async { Ok(()) }),
        )
        .unwrap_or_else(|error| panic!("host: {error}")),
    };
    let (_, thread, turn) = stores();
    for _ in 0..2 {
        let result = extension
            .resolve(
                thread.level_id().to_owned(),
                turn.level_id().to_owned(),
                Some(128_000),
                &turn,
            )
            .await;
        assert!(matches!(result, ResolvedAttachment::None));
    }
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[path = "completed_terminal_tests.rs"]
mod completed_terminals;

struct GuardFixtureTokenizer;

impl codex_extension_api::ModelProviderExactTokenizer for GuardFixtureTokenizer {
    fn tokenize(
        &self,
        _request: codex_extension_api::ModelProviderExactTokenizerRequest<'_>,
    ) -> Result<codex_extension_api::ModelProviderExactTokenizationReceipt, ModelProviderPolicyError>
    {
        Err(ModelProviderPolicyError::new(
            "fixture_not_called",
            "the prompt guard consumes Core's separately tested tokenization state",
        ))
    }
}

#[tokio::test]
async fn provider_bound_guard_checks_receipt_before_owner_dispatch() {
    use codex_extension_api::ModelProviderExactTokenizationReceipt;
    use codex_extension_api::ModelProviderExactTokenizationState;
    use codex_extension_api::ModelProviderExactTokenizerDescriptor;
    use codex_extension_api::ModelProviderExactTokenizerHost;

    for scenario in ["missing", "wrong-wire", "wrong-instance", "bound"] {
        let dispatches = Arc::new(StdMutex::new(Vec::new()));
        let records = Arc::new(StdMutex::new(Vec::new()));
        let tokenizer =
            ModelProviderExactTokenizerHost::new("exact-prompt-fixture", GuardFixtureTokenizer)
                .expect("fixture tokenizer");
        let extension = PromptRuntimeExtension {
            host: host(Arc::clone(&dispatches), Arc::clone(&records))
                .with_exact_tokenizer(tokenizer.clone()),
        };
        let (session_store, thread_store, turn_store) = stores();
        if scenario == "wrong-instance" {
            turn_store.insert(
                ModelProviderExactTokenizerHost::new("exact-prompt-fixture", GuardFixtureTokenizer)
                    .expect("distinct tokenizer with the same public label"),
            );
        }
        let thread_id = ThreadId::from_string(thread_store.level_id()).expect("thread id");
        let fragments = extension
            .contribute_turn_context(TurnContextContributionInput {
                thread_id,
                turn_id: turn_store.level_id(),
                session_store: &session_store,
                thread_store: &thread_store,
                turn_store: &turn_store,
                model_context_window: Some(128_000),
            })
            .await;
        assert_eq!(fragments.len(), 1);
        let installed = turn_store
            .get::<ModelProviderExactTokenizerHost>()
            .expect("installed");
        if scenario == "wrong-instance" {
            assert_ne!(
                installed.as_ref(),
                &tokenizer,
                "a conflicting implementation must not be replaced"
            );
        } else {
            assert_eq!(installed.as_ref(), &tokenizer);
        }
        let provider_config = provider_digest("provider-config");
        let endpoint = provider_digest("endpoint");
        let logical = provider_digest("logical");
        let wire = provider_digest("wire");
        if scenario != "missing" {
            let receipt_wire = if scenario == "wrong-wire" {
                provider_digest("other-wire")
            } else {
                wire.clone()
            };
            turn_store
                .get_or_init(ModelProviderExactTokenizationState::default)
                .record(
                    ModelProviderExactTokenizationReceipt::new(
                        "provider-attempt:bound",
                        tokenizer.capability_id(),
                        ModelProviderExactTokenizerDescriptor::new(
                            "test-provider",
                            "gpt-test",
                            provider_digest("tokenizer-binary"),
                            "fixture-v1",
                            provider_digest("vocabulary"),
                            provider_digest("normalization"),
                        )
                        .expect("descriptor"),
                        receipt_wire.clone(),
                        receipt_wire,
                        /*final_request_bytes*/ 32,
                        /*token_count*/ 8,
                    )
                    .expect("receipt"),
                )
                .expect("record fixture receipt");
        }
        let decision = extension
            .begin(ModelProviderInvocationInput {
                schema_version: codex_extension_api::MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION,
                session_store: &session_store,
                thread_store: &thread_store,
                turn_store: &turn_store,
                attempt_id: "provider-attempt:bound",
                request_binding_id: "provider-request:bound",
                thread_id: thread_store.level_id(),
                turn_id: turn_store.level_id(),
                request_kind: ModelProviderRequestKind::Turn,
                provider_id: "test-provider",
                provider_config_sha256: &provider_config,
                model: "gpt-test",
                transport: ModelProviderTransport::Http,
                endpoint_sha256: &endpoint,
                logical_request_sha256: &logical,
                wire_semantic_sha256: &wire,
                ephemeral_input_sha256: None,
                ephemeral_input_witness_sha256: None,
                previous_response_id_sha256: None,
                generate: true,
            })
            .await
            .expect("policy decision");
        if scenario == "bound" {
            let ModelProviderPolicyDecision::Allow { lease } = decision else {
                panic!("matching Core receipt must reach the existing prompt owner");
            };
            assert_eq!(dispatches.lock().expect("dispatch lock").len(), 1);
            lease
                .finish(ModelProviderTerminal::NotDispatched {
                    reason_code: "test_cancelled_before_send".to_owned(),
                })
                .await
                .expect("existing terminal owner");
            let records = records.lock().expect("record lock");
            assert_eq!(records.len(), 1);
            assert_eq!(
                records[0].outcome,
                PromptRuntimeTerminalOutcomeV1::NotDispatched
            );
            assert!(records[0].delivery_observation.is_none());
        } else {
            let ModelProviderPolicyDecision::Block { reason_code, .. } = decision else {
                panic!("invalid tokenization must be blocked before dispatch");
            };
            let expected = match scenario {
                "missing" => "prompt_runtime_exact_tokenization_missing",
                "wrong-wire" => "prompt_runtime_exact_tokenization_binding_mismatch",
                "wrong-instance" => "prompt_runtime_exact_tokenizer_conflict",
                _ => unreachable!(),
            };
            assert_eq!(reason_code, expected);
            assert!(dispatches.lock().expect("dispatch lock").is_empty());
            assert!(records.lock().expect("record lock").is_empty());
        }
    }
}
