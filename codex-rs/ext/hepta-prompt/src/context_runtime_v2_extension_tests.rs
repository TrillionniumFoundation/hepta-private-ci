use super::super::ContextCompilerRuntimeAttachmentV2;
use super::*;
use codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES;
use codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS;
use codex_extension_api::EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn policy_digest(value: &str) -> ModelProviderSha256Digest {
    ModelProviderSha256Digest::parse(digest(value).to_string()).expect("fixture digest")
}

#[tokio::test]
async fn explicit_runtime_mode_connects_prepare_final_use_claim_and_terminal() {
    let events = Arc::new(std::sync::Mutex::new(Vec::new()));
    let prepare_events = events.clone();
    let final_events = events.clone();
    let dispatch_events = events.clone();
    let terminal_events = events.clone();
    let deadline = current_unix_ms().expect("clock") + 30_000;
    let payload = "approved developer policy";
    let host = ContextCompilerRuntimeHostV2::new(
        "fixture-runtime",
        move |request| {
            assert_eq!(request.attempt_id, "fixture-attempt");
            prepare_events.lock().expect("events").push("prepare");
            Box::pin(std::future::ready(
                ContextCompilerRuntimeAttachmentV2::new(
                    StableId::new("fixture-compilation").expect("identity"),
                    digest("attachment"),
                    digest("preparation"),
                    Digest32::of_bytes(payload.as_bytes()),
                    digest("fixture-provider"),
                    digest("fixture-model"),
                    payload.len() as u64,
                    deadline,
                    payload.to_owned(),
                )
                .map(Some),
            ))
        },
        move |request| {
            request.metadata.validate().expect("final-use metadata");
            assert_eq!(request.attempt_id, "fixture-attempt");
            final_events.lock().expect("events").push("final-use");
            Box::pin(std::future::ready(Ok(())))
        },
        move |record| {
            record.intent().validate().expect("dispatch intent");
            assert_eq!(record.intent().binding.thread_id, "fixture-thread");
            dispatch_events.lock().expect("events").push("dispatch");
            Box::pin(std::future::ready(Ok(())))
        },
        move |record| {
            record.receipt().validate().expect("terminal receipt");
            terminal_events.lock().expect("events").push("terminal");
            Box::pin(std::future::ready(Ok(())))
        },
    )
    .expect("runtime host");
    let extension = ContextCompilerRuntimeExtensionV2 { host };
    let session = ExtensionData::new("fixture-session");
    let thread = ExtensionData::new("fixture-thread");
    let turn = ExtensionData::new("fixture-turn");
    let base = policy_digest("base-request");
    let cwd = if cfg!(windows) {
        r"C:\workspace"
    } else {
        "/workspace"
    };
    let proposal = extension
        .contribute(EphemeralModelInputContext {
            schema_version: EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION,
            session_store: &session,
            thread_store: &thread,
            turn_store: &turn,
            attempt_id: "fixture-attempt",
            base_logical_request_sha256: &base,
            thread_id: "fixture-thread",
            turn_id: "fixture-turn",
            cwd: std::path::Path::new(cwd),
            request_kind: ModelProviderRequestKind::Turn,
            provider_id: "fixture-provider",
            model: "fixture-model",
            transport: ApiTransport::Http,
            generate: true,
            model_context_window: Some(4096),
            max_content_bytes: EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES,
            max_content_tokens: EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS,
        })
        .await
        .expect("contributor")
        .expect("prepared proposal");
    assert!(proposal.is_developer_policy());
    assert_eq!(proposal.source().as_str(), SOURCE_ID);
    let payload_digest = proposal.content_sha256().clone();
    let (content, guard) = proposal.into_content_and_final_use_guard();
    assert_eq!(content, payload);
    guard
        .expect("required final-use guard")
        .revalidate()
        .await
        .expect("final use");
    let witness = policy_digest("host-witness");
    let decision = extension
        .begin(ModelProviderInvocationInput {
            schema_version: MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION,
            session_store: &session,
            thread_store: &thread,
            turn_store: &turn,
            attempt_id: "fixture-attempt",
            request_binding_id: "fixture-request",
            thread_id: "fixture-thread",
            turn_id: "fixture-turn",
            request_kind: ModelProviderRequestKind::Turn,
            provider_id: "fixture-provider",
            provider_config_sha256: &base,
            model: "fixture-model",
            transport: ApiTransport::Http,
            endpoint_sha256: &base,
            logical_request_sha256: &base,
            wire_semantic_sha256: &base,
            ephemeral_input_sha256: Some(&payload_digest),
            ephemeral_input_witness_sha256: Some(&witness),
            previous_response_id_sha256: None,
            generate: true,
        })
        .await
        .expect("provider policy");
    let ModelProviderPolicyDecision::Allow { lease } = decision else {
        panic!("valid prepared context must acquire its lifecycle lease");
    };
    lease
        .finish(ApiTerminal::NotDispatched {
            reason_code: "fixture_completed_without_transport".to_owned(),
        })
        .await
        .expect("terminal record");
    assert_eq!(
        *events.lock().expect("events"),
        vec!["prepare", "final-use", "dispatch", "terminal"]
    );
}

#[tokio::test]
async fn runtime_contributor_checks_host_bounds_before_registering_attempt() {
    let payload = "bounded!";
    for (max_bytes, max_tokens, window) in [(7, 8, 8), (8, 7, 8), (8, 8, 7)] {
        let deadline = current_unix_ms().expect("clock") + 30_000;
        let host = ContextCompilerRuntimeHostV2::new(
            "bounded-fixture-runtime",
            move |_request| {
                Box::pin(std::future::ready(
                    ContextCompilerRuntimeAttachmentV2::new(
                        StableId::new("bounded-fixture-compilation").expect("identity"),
                        digest("attachment"),
                        digest("preparation"),
                        Digest32::of_bytes(payload.as_bytes()),
                        digest("fixture-provider"),
                        digest("fixture-model"),
                        /*serialized_token_count*/ 1,
                        deadline,
                        payload.to_owned(),
                    )
                    .map(Some),
                ))
            },
            |_request| Box::pin(std::future::ready(Ok(()))),
            |_record| Box::pin(std::future::ready(Ok(()))),
            |_record| Box::pin(std::future::ready(Ok(()))),
        )
        .expect("runtime host");
        let extension = ContextCompilerRuntimeExtensionV2 { host };
        let session = ExtensionData::new("fixture-session");
        let thread = ExtensionData::new("fixture-thread");
        let turn = ExtensionData::new("fixture-turn");
        let base = policy_digest("base-request");
        let cwd = if cfg!(windows) {
            r"C:\workspace"
        } else {
            "/workspace"
        };
        let error = extension
            .contribute(EphemeralModelInputContext {
                schema_version: EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION,
                session_store: &session,
                thread_store: &thread,
                turn_store: &turn,
                attempt_id: "bounded-fixture-attempt",
                base_logical_request_sha256: &base,
                thread_id: "fixture-thread",
                turn_id: "fixture-turn",
                cwd: std::path::Path::new(cwd),
                request_kind: ModelProviderRequestKind::Turn,
                provider_id: "fixture-provider",
                model: "fixture-model",
                transport: ApiTransport::Http,
                generate: true,
                model_context_window: Some(window),
                max_content_bytes: max_bytes,
                max_content_tokens: max_tokens,
            })
            .await
            .err()
            .expect("actual prepared text must respect the host");
        assert_eq!(
            error.reason_code(),
            "context_compiler_runtime_host_budget_exceeded"
        );
        let state = turn.get_or_init(ContextCompilerRuntimeTurnStateV2::default);
        assert!(state.attempts.lock().await.is_empty());
    }
}
