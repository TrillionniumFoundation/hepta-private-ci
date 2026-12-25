use super::*;
use codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES;
use codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS;
use codex_extension_api::EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION;
use codex_extension_api::MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION;
use codex_protocol::ThreadId;

const RAW: &str = "source staged policy";

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

fn context() -> PromptRuntimeContextV3 {
    PromptRuntimeContextV3::new(
        StableId::new("source-v3:compilation").expect("id"),
        digest("attachment"),
        Digest32::of_bytes(RAW.as_bytes()),
        digest("source"),
        digest("execution"),
        digest("tokenization"),
        RAW.len() as u64,
        "fixture-model",
        10_000,
        RAW,
    )
    .expect("bounded historical metadata")
}

struct Scope {
    session: ExtensionData,
    thread: ExtensionData,
    turn: ExtensionData,
    thread_id: ThreadId,
    thread_name: String,
    base: ModelProviderSha256Digest,
}

impl Scope {
    fn new() -> Self {
        let thread_id =
            ThreadId::from_string("00000000-0000-4000-8000-000000000303").expect("thread");
        let thread_name = thread_id.to_string();
        Self {
            session: ExtensionData::new("source-v3-session"),
            thread: ExtensionData::new(thread_name.clone()),
            turn: ExtensionData::new("source-v3-turn"),
            thread_id,
            thread_name,
            base: api_digest(digest("base")).expect("digest"),
        }
    }

    fn context_input(&self) -> TurnContextContributionInput<'_> {
        TurnContextContributionInput {
            thread_id: self.thread_id,
            turn_id: "source-v3-turn",
            session_store: &self.session,
            thread_store: &self.thread,
            turn_store: &self.turn,
            model_context_window: Some(4096),
        }
    }

    fn ephemeral_input(&self) -> EphemeralModelInputContext<'_> {
        EphemeralModelInputContext {
            schema_version: EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION,
            session_store: &self.session,
            thread_store: &self.thread,
            turn_store: &self.turn,
            attempt_id: "source-v3-attempt",
            base_logical_request_sha256: &self.base,
            thread_id: &self.thread_name,
            turn_id: "source-v3-turn",
            cwd: std::path::Path::new(if cfg!(windows) {
                r"C:\workspace"
            } else {
                "/workspace"
            }),
            request_kind: ModelProviderRequestKind::Turn,
            provider_id: "fixture-provider",
            model: "fixture-model",
            transport: ModelProviderTransport::Http,
            generate: true,
            model_context_window: Some(4096),
            max_content_bytes: EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES,
            max_content_tokens: EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS,
        }
    }

    fn invocation(&self) -> ModelProviderInvocationInput<'_> {
        ModelProviderInvocationInput {
            schema_version: MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION,
            session_store: &self.session,
            thread_store: &self.thread,
            turn_store: &self.turn,
            attempt_id: "source-v3-attempt",
            request_binding_id: "source-v3-request",
            thread_id: &self.thread_name,
            turn_id: "source-v3-turn",
            request_kind: ModelProviderRequestKind::Turn,
            provider_id: "fixture-provider",
            provider_config_sha256: &self.base,
            model: "fixture-model",
            transport: ModelProviderTransport::Http,
            endpoint_sha256: &self.base,
            logical_request_sha256: &self.base,
            wire_semantic_sha256: &self.base,
            ephemeral_input_sha256: None,
            ephemeral_input_witness_sha256: None,
            previous_response_id_sha256: None,
            generate: true,
        }
    }
}

fn registry(
    ready: bool,
    events: Arc<std::sync::Mutex<Vec<&'static str>>>,
) -> codex_extension_api::ExtensionRegistry<()> {
    let prepared = events.clone();
    let final_use = events.clone();
    let dispatched = events.clone();
    let recorded = events;
    let host = PromptRuntimeHostV3::new(
        move |_request| {
            prepared.lock().expect("events").push("prepare");
            Box::pin(std::future::ready(Ok(ready.then(context))))
        },
        move |_request| {
            final_use.lock().expect("events").push("final_use");
            Box::pin(std::future::ready(Err(PromptRuntimeHostErrorV3::new(
                "unexpected_final_use",
                "the unavailable bridge must refuse before this callback",
            ))))
        },
        move |_record| {
            dispatched.lock().expect("events").push("dispatch");
            Box::pin(std::future::ready(Ok(())))
        },
        move |_record| {
            recorded.lock().expect("events").push("record");
            Box::pin(std::future::ready(Ok(())))
        },
    )
    .expect("host");
    let mut builder = ExtensionRegistryBuilder::new();
    install_prompt_runtime_v3(&mut builder, host);
    builder.build()
}

#[test]
fn source_metadata_stays_bound_and_redacts_the_payload() {
    let mut value = context();
    value.validate().expect("valid metadata");
    assert_eq!(value.developer_bundle(), RAW);
    assert!(!format!("{value:?}").contains(RAW));
    value.context_payload_digest = digest("different payload");
    assert_eq!(value.validate(), Err(PromptRuntimeV3Error::InvalidContext));
}

#[tokio::test]
async fn staged_source_refuses_before_injection_proof_or_dispatch() {
    let events = Arc::new(std::sync::Mutex::new(Vec::new()));
    let registry = registry(true, events.clone());
    let scope = Scope::new();
    assert_eq!(registry.context_contributors().len(), 1);
    assert_eq!(registry.ephemeral_model_input_contributors().len(), 1);
    assert_eq!(registry.model_provider_policy_contributors().len(), 1);
    let fragments = registry.context_contributors()[0]
        .contribute_turn_context(scope.context_input())
        .await;
    assert!(
        fragments.is_empty(),
        "an unwired source bundle must not enter the request"
    );
    let error = registry.ephemeral_model_input_contributors()[0]
        .contribute(scope.ephemeral_input())
        .await
        .err()
        .expect("no proposal without a real physical bridge");
    assert_eq!(
        error.reason_code(),
        "prompt_runtime_v3_physical_send_unavailable"
    );
    let error = registry.model_provider_policy_contributors()[0]
        .begin(scope.invocation())
        .await
        .expect_err("no policy lease without a real physical bridge");
    assert_eq!(
        error.reason_code(),
        "prompt_runtime_v3_physical_send_unavailable"
    );
    let state = scope.turn.get_or_init(PromptRuntimeTurnStateV3::default);
    assert!(!state.injected.load(Ordering::Acquire));
    assert!(state.proofs.lock().await.is_empty());
    assert_eq!(*events.lock().expect("events"), vec!["prepare"]);
}

#[tokio::test]
async fn an_unstaged_source_does_not_claim_or_modify_the_request() {
    let events = Arc::new(std::sync::Mutex::new(Vec::new()));
    let registry = registry(false, events.clone());
    let scope = Scope::new();
    assert!(
        registry.context_contributors()[0]
            .contribute_turn_context(scope.context_input())
            .await
            .is_empty()
    );
    assert!(
        registry.ephemeral_model_input_contributors()[0]
            .contribute(scope.ephemeral_input())
            .await
            .expect("no source claim")
            .is_none()
    );
    let decision = registry.model_provider_policy_contributors()[0]
        .begin(scope.invocation())
        .await
        .expect("original empty-source behavior");
    let ModelProviderPolicyDecision::Allow { lease } = decision else {
        panic!("an empty source must retain its original noop lease");
    };
    lease
        .finish(ModelProviderTerminal::NotDispatched {
            reason_code: "source_absent".to_owned(),
        })
        .await
        .expect("noop");
    assert_eq!(*events.lock().expect("events"), vec!["prepare"]);
}
