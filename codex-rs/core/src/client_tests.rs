use super::AuthRequestTelemetryContext;
use super::CompactConversationRequestSettings;
use super::ModelClient;
use super::PendingUnauthorizedRetry;
use super::Prompt;
use super::UnauthorizedRecoveryExecution;
use super::WebsocketConnectionIdentity;
use super::X_CODEX_INSTALLATION_ID_HEADER;
use super::X_CODEX_PARENT_THREAD_ID_HEADER;
use super::X_CODEX_TURN_METADATA_HEADER;
use super::X_CODEX_WINDOW_ID_HEADER;
use super::X_OPENAI_SUBAGENT_HEADER;
use super::has_active_ephemeral_model_input_contributor;
use crate::AttestationContext;
use crate::AttestationProvider;
use crate::GenerateAttestationFuture;
use crate::config::Config;
use crate::model_provider_policy::ModelProviderPolicyContext;
use crate::responses_metadata::CodexResponsesMetadata;
use crate::responses_metadata::CodexResponsesRequestKind;
use crate::responses_metadata::CompactionTurnMetadata;
use crate::test_support::TestCodexResponsesRequestKind;
use crate::test_support::responses_metadata as test_responses_metadata;
use codex_analytics::CompactionImplementation;
use codex_analytics::CompactionPhase;
use codex_analytics::CompactionReason;
use codex_analytics::CompactionTrigger;
use codex_api::AgentIdentityTelemetry;
use codex_api::ApiError;
use codex_api::ResponseEvent;
use codex_api::RetryConfig;
use codex_api::TransportError;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::ExtensionData;
use codex_extension_api::ExtensionRegistry;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ModelProviderRequestKind;
use codex_http_client::HttpClientFactory;
use codex_http_client::OutboundProxyPolicy;
use codex_login::AuthCredentialsStoreMode;
use codex_login::AuthKeyringBackendKind;
use codex_login::AuthManager;
use codex_login::CodexAuth;
use codex_login::auth::AgentIdentityAuthPolicy;
use codex_model_provider::BearerAuthProvider;
use codex_model_provider::ModelProvider;
use codex_model_provider::ModelProviderFuture;
use codex_model_provider::ProviderAccountResult;
use codex_model_provider::ProviderUnauthorizedRecovery;
use codex_model_provider::SharedModelProvider;
use codex_model_provider::create_model_provider;
use codex_model_provider_info::CHATGPT_CODEX_BASE_URL;
use codex_model_provider_info::ModelProviderInfo;
use codex_model_provider_info::WireApi;
use codex_model_provider_info::create_oss_provider_with_base_url;
use codex_models_manager::manager::SharedModelsManager;
use codex_otel::SessionTelemetry;
use codex_protocol::ThreadId;
use codex_protocol::auth::AuthMode;
use codex_protocol::error::CodexErr;
use codex_protocol::error::CodexErrorDetails;
use codex_protocol::models::BaseInstructions;
use codex_protocol::models::ContentItem;
use codex_protocol::models::ContentItemKind;
use codex_protocol::models::InternalChatMessageMetadataPassthrough;
use codex_protocol::models::ResponseItem;
use codex_protocol::openai_models::ModelInfo;
use codex_protocol::openai_models::ModelsResponse;
use codex_protocol::openai_models::ReasoningEffort;
use codex_protocol::protocol::InternalSessionSource;
use codex_protocol::protocol::SessionSource;
use codex_protocol::protocol::SubAgentSource;
use codex_rollout_trace::CompactionTraceContext;
use codex_rollout_trace::ExecutionStatus;
use codex_rollout_trace::InferenceTraceAttempt;
use codex_rollout_trace::InferenceTraceContext;
use codex_rollout_trace::RawTraceEventPayload;
use codex_rollout_trace::RolloutTrace;
use codex_rollout_trace::TraceWriter;
use codex_rollout_trace::replay_bundle;
use futures::StreamExt;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::collections::BTreeMap;
use std::collections::HashMap;
use std::collections::VecDeque;
use std::path::PathBuf;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::task::Context;
use std::task::Poll;
use std::time::Duration;
use tempfile::TempDir;
use tokio::sync::Notify;
use tokio_tungstenite::tungstenite::extensions::ExtensionsConfig;
use tokio_tungstenite::tungstenite::extensions::compression::deflate::DeflateConfig;
use tokio_tungstenite::tungstenite::protocol::WebSocketConfig;
use tracing::Event;
use tracing::Subscriber;
use tracing::field::Visit;
use tracing_subscriber::Layer;
use tracing_subscriber::layer::Context as LayerContext;
use tracing_subscriber::layer::SubscriberExt;
use tracing_subscriber::registry::LookupSpan;
use tracing_subscriber::util::SubscriberInitExt;
use wiremock::Mock;
use wiremock::MockServer;
use wiremock::ResponseTemplate;
use wiremock::matchers::method;
use wiremock::matchers::path;

#[path = "client_websocket_auth_snapshot_tests.rs"]
mod websocket_auth_snapshot;

const TEST_CHATGPT_ID_TOKEN: &str = "eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJlbWFpbCI6InVzZXJAZXhhbXBsZS5jb20iLCJlbWFpbF92ZXJpZmllZCI6dHJ1ZSwiaHR0cHM6Ly9hcGkub3BlbmFpLmNvbS9hdXRoIjp7ImNoYXRncHRfdXNlcl9pZCI6InVzZXItMTIzNDUiLCJ1c2VyX2lkIjoidXNlci0xMjM0NSIsImNoYXRncHRfcGxhbl90eXBlIjoicHJvIiwiY2hhdGdwdF9hY2NvdW50X2lkIjoiYWNjb3VudC0xMjMifX0.c2ln";
const TEST_INSTALLATION_ID: &str = "11111111-1111-4111-8111-111111111111";

fn test_model_client(session_source: SessionSource) -> ModelClient {
    test_model_client_with_thread_id(ThreadId::new(), session_source)
}

fn test_model_client_with_thread_id(
    thread_id: ThreadId,
    session_source: SessionSource,
) -> ModelClient {
    let provider = create_oss_provider_with_base_url("https://example.com/v1", WireApi::Responses);
    ModelClient::new(
        /*auth_manager*/ None,
        AgentIdentityAuthPolicy::JwtOnly,
        thread_id,
        provider,
        session_source,
        "test_originator".to_string(),
        /*model_verbosity*/ None,
        /*content_item_kinds_enabled*/ true,
        /*enable_request_compression*/ false,
        /*include_timing_metrics*/ false,
        /*beta_features_header*/ None,
        /*concurrent_reasoning_summaries_enabled*/ false,
        /*attestation_provider*/ None,
        HttpClientFactory::new(OutboundProxyPolicy::ReqwestDefault),
    )
}

#[test]
fn chatgpt_codex_wire_strips_local_content_metadata_but_openai_wire_keeps_it() {
    let mut client = test_model_client(SessionSource::Exec);
    let chatgpt_provider =
        ModelProviderInfo::create_openai_provider(Some(CHATGPT_CODEX_BASE_URL.to_string()))
            .to_api_provider(Some(AuthMode::Chatgpt))
            .expect("ChatGPT provider should build");
    let openai_provider =
        ModelProviderInfo::create_openai_provider(Some("https://api.openai.com/v1".to_string()))
            .to_api_provider(Some(AuthMode::ApiKey))
            .expect("OpenAI provider should build");

    let item_with_metadata = || ResponseItem::Message {
        id: None,
        role: "user".to_string(),
        content: vec![ContentItem::InputText {
            text: "hello".to_string(),
        }],
        phase: None,
        internal_chat_message_metadata_passthrough: Some(InternalChatMessageMetadataPassthrough {
            turn_id: Some("metadata-turn".to_string()),
            create_time: serde_json::Number::from_f64(1.0),
            content_item_kinds: Some(vec![ContentItemKind("user.text".to_string())]),
            ..Default::default()
        }),
    };

    let mut chatgpt_item = item_with_metadata();
    client.prepare_response_items_for_request(
        std::slice::from_mut(&mut chatgpt_item),
        &chatgpt_provider,
    );
    let chatgpt_wire = serde_json::to_value(&chatgpt_item).expect("item should serialize");
    assert!(
        chatgpt_wire
            .get("internal_chat_message_metadata_passthrough")
            .is_none()
    );

    let mut openai_item = item_with_metadata();
    client.prepare_response_items_for_request(
        std::slice::from_mut(&mut openai_item),
        &openai_provider,
    );
    let openai_wire = serde_json::to_value(&openai_item).expect("item should serialize");
    assert_eq!(
        openai_wire
            .get("internal_chat_message_metadata_passthrough")
            .and_then(|metadata| metadata.get("content_item_kinds"))
            .and_then(|kinds| kinds.as_array())
            .map(Vec::len),
        Some(1)
    );

    // The wire policy follows the resolved endpoint, not the friendly name.
    // A custom provider name using the first-party OpenAI URL keeps metadata.
    let mut custom_name_provider =
        ModelProviderInfo::create_openai_provider(Some("https://api.openai.com/v1/".to_string()));
    custom_name_provider.name = "custom-openai-proxy-name".to_string();
    let custom_name_provider = custom_name_provider
        .to_api_provider(Some(AuthMode::ApiKey))
        .expect("custom OpenAI provider should build");
    let mut custom_name_item = item_with_metadata();
    client.prepare_response_items_for_request(
        std::slice::from_mut(&mut custom_name_item),
        &custom_name_provider,
    );
    assert!(
        serde_json::to_value(&custom_name_item)
            .expect("item should serialize")
            .get("internal_chat_message_metadata_passthrough")
            .is_some()
    );

    // Conversely, an `OpenAI`-named provider on a non-standard endpoint is
    // treated conservatively and does not receive local-only metadata.
    let mut nonstandard_provider =
        ModelProviderInfo::create_openai_provider(Some("https://proxy.example.com/v1".to_string()));
    nonstandard_provider.name = "OpenAI".to_string();
    let nonstandard_provider = nonstandard_provider
        .to_api_provider(Some(AuthMode::ApiKey))
        .expect("non-standard provider should build");
    let mut nonstandard_item = item_with_metadata();
    client.prepare_response_items_for_request(
        std::slice::from_mut(&mut nonstandard_item),
        &nonstandard_provider,
    );
    assert!(
        serde_json::to_value(&nonstandard_item)
            .expect("item should serialize")
            .get("internal_chat_message_metadata_passthrough")
            .is_none()
    );

    // Exercise complete request serialization for both formats and feature states.
    // No first-party network request is made.
    let prompt = Prompt {
        input: vec![item_with_metadata()],
        base_instructions: codex_protocol::models::BaseInstructions {
            text: "test instructions".to_string(),
            ..Default::default()
        },
        ..Default::default()
    };
    let original_input = serde_json::to_value(&prompt.input).expect("serialize original prompt");
    let metadata = test_responses_metadata_for_client(
        &client,
        Some("metadata-turn"),
        format!("{}:0", client.state.thread_id),
        None,
        TestCodexResponsesRequestKind::Turn,
    );
    for content_item_kinds_enabled in [true, false] {
        Arc::get_mut(&mut client.state)
            .expect("test owns the model client")
            .content_item_kinds_enabled = content_item_kinds_enabled;
        for use_responses_lite in [true, false] {
            let mut model_info = test_model_info();
            model_info.use_responses_lite = use_responses_lite;
            for (provider, keeps_metadata) in [
                (&chatgpt_provider, false),
                (&openai_provider, true),
                (&custom_name_provider, true),
                (&nonstandard_provider, false),
            ] {
                let mut request = client
                    .build_responses_request(
                        &prompt,
                        &model_info,
                        None,
                        codex_protocol::config_types::ReasoningSummary::None,
                        None,
                        &metadata,
                        provider,
                    )
                    .expect("build actual provider request");
                client.prepare_response_items_for_request(&mut request.input, provider);
                let wire = serde_json::to_value(request).expect("serialize actual request");
                let input = wire["input"].as_array().expect("actual request input");
                let user_item = input.last().expect("user message remains in request");
                assert_eq!(
                    user_item
                        .get("internal_chat_message_metadata_passthrough")
                        .is_some(),
                    keeps_metadata,
                    "resolved endpoint {}",
                    provider.base_url
                );
                let item_metadata = &user_item["internal_chat_message_metadata_passthrough"];
                assert_eq!(
                    item_metadata.get("content_item_kinds").is_some(),
                    keeps_metadata && content_item_kinds_enabled
                );
                if keeps_metadata {
                    assert_eq!(item_metadata["turn_id"], "metadata-turn");
                    assert_eq!(item_metadata["create_time"], 1.0);
                }
                if use_responses_lite {
                    assert_eq!(input[0]["type"], "additional_tools");
                    assert_eq!(input[1]["content"][0]["text"], "test instructions");
                    let kinds = input[1]
                        .pointer("/internal_chat_message_metadata_passthrough/content_item_kinds");
                    if keeps_metadata && content_item_kinds_enabled {
                        assert_eq!(kinds, Some(&serde_json::json!(["model.base_instructions"])));
                    } else {
                        assert!(kinds.is_none());
                    }
                }
                assert_eq!(
                    serde_json::to_value(&prompt.input).expect("serialize retained prompt"),
                    original_input,
                    "provider serialization must not alter local annotations"
                );
            }
        }
    }
}

struct TransportSelectionEphemeralContributor {
    active: bool,
}

impl EphemeralModelInputContributor for TransportSelectionEphemeralContributor {
    fn is_active(&self, _thread_store: &ExtensionData, _turn_store: &ExtensionData) -> bool {
        self.active
    }
}

fn transport_selection_registry(active: Option<bool>) -> ExtensionRegistry<Config> {
    let mut builder = ExtensionRegistryBuilder::<Config>::new();
    if let Some(active) = active {
        builder.ephemeral_model_input_contributor(Arc::new(
            TransportSelectionEphemeralContributor { active },
        ));
    }
    builder.build()
}

fn transport_selection_context<'a>(
    registry: &'a ExtensionRegistry<Config>,
    stores: (&'a ExtensionData, &'a ExtensionData, &'a ExtensionData),
    request_kind: ModelProviderRequestKind,
) -> ModelProviderPolicyContext<'a> {
    ModelProviderPolicyContext {
        registry,
        session_store: stores.0,
        thread_store: stores.1,
        turn_store: stores.2,
        thread_id: "thread-1".to_string(),
        turn_id: "turn-1".to_string(),
        request_kind,
        ephemeral_input_cwd: None,
    }
}

#[test]
fn websocket_transport_gate_uses_exact_active_turn_contributors() {
    let stores = (
        ExtensionData::new("session-1"),
        ExtensionData::new("thread-1"),
        ExtensionData::new("turn-1"),
    );
    let active = transport_selection_registry(Some(true));
    let inactive = transport_selection_registry(Some(false));
    let empty = transport_selection_registry(/*active*/ None);

    assert!(has_active_ephemeral_model_input_contributor(
        &transport_selection_context(
            &active,
            (&stores.0, &stores.1, &stores.2),
            ModelProviderRequestKind::Turn,
        )
    ));
    assert!(!has_active_ephemeral_model_input_contributor(
        &transport_selection_context(
            &inactive,
            (&stores.0, &stores.1, &stores.2),
            ModelProviderRequestKind::Turn,
        )
    ));
    assert!(!has_active_ephemeral_model_input_contributor(
        &transport_selection_context(
            &empty,
            (&stores.0, &stores.1, &stores.2),
            ModelProviderRequestKind::Turn,
        )
    ));
    assert!(!has_active_ephemeral_model_input_contributor(
        &transport_selection_context(
            &active,
            (&stores.0, &stores.1, &stores.2),
            ModelProviderRequestKind::Memory,
        )
    ));
}

#[test]
fn websocket_connection_identity_binds_provider_and_stable_handshake_semantics() {
    let provider = codex_api::Provider {
        name: "provider-a".to_string(),
        base_url: "https://deployment.example.test/v1".to_string(),
        query_params: Some(HashMap::from([(
            "api-version".to_string(),
            "2026-08-01".to_string(),
        )])),
        headers: http::HeaderMap::new(),
        retry: RetryConfig {
            max_attempts: 1,
            base_delay: Duration::from_millis(1),
            retry_429: false,
            retry_5xx: false,
            retry_transport: false,
        },
        stream_idle_timeout: Duration::from_secs(5),
    };
    let mut metadata_a = CodexResponsesMetadata::new(
        "installation-a".to_string(),
        "session-a".to_string(),
        "thread-a".to_string(),
        "window-a".to_string(),
    );
    metadata_a.request_kind = Some(CodexResponsesRequestKind::Turn);
    metadata_a.sandbox_mode = Some("workspace-write".to_string());
    metadata_a.turn_started_at_unix_ms = Some(1);
    let identity_a = WebsocketConnectionIdentity::from_provider(
        &provider,
        Some("feature-a"),
        &metadata_a,
        &http::HeaderMap::new(),
    )
    .expect("identity a");

    let mut changed_lineage = metadata_a.clone();
    changed_lineage.parent_turn_id = Some("parent-next".to_string());
    changed_lineage.root_turn_id = Some("root-next".to_string());
    assert_ne!(
        identity_a,
        WebsocketConnectionIdentity::from_provider(
            &provider,
            Some("feature-a"),
            &changed_lineage,
            &http::HeaderMap::new(),
        )
        .expect("per-request lineage identity")
    );
    assert_ne!(
        serde_json::to_value(metadata_a.turn_recovery_compatibility_projection()).unwrap(),
        serde_json::to_value(changed_lineage.turn_recovery_compatibility_projection()).unwrap(),
    );
    for field in ["parent_thread", "forked_thread", "agent", "subagent"] {
        let mut changed = metadata_a.clone();
        match field {
            "parent_thread" => changed.parent_thread_id = Some(ThreadId::new()),
            "forked_thread" => changed.forked_from_thread_id = Some(ThreadId::new()),
            "agent" => changed.agent_name = Some("/other".to_string()),
            "subagent" => changed.subagent_kind = Some("thread_spawn".to_string()),
            _ => unreachable!(),
        }
        assert_ne!(
            identity_a,
            WebsocketConnectionIdentity::from_provider(
                &provider,
                Some("feature-a"),
                &changed,
                &http::HeaderMap::new(),
            )
            .expect("changed thread or agent identity"),
            "{field} remains bound to the connection",
        );
    }

    let mut volatile_metadata = metadata_a.clone();
    volatile_metadata.session_id = "session-after-restart".to_string();
    volatile_metadata.window_id = "window-after-restart".to_string();
    volatile_metadata.turn_started_at_unix_ms = Some(2);
    volatile_metadata.context_window_id = Some(uuid::Uuid::new_v4());
    assert_eq!(
        identity_a,
        WebsocketConnectionIdentity::from_provider(
            &provider,
            Some("feature-a"),
            &volatile_metadata,
            &http::HeaderMap::new()
        )
        .expect("volatile identity")
    );

    let mut prewarm_metadata = metadata_a.clone();
    prewarm_metadata.request_kind = Some(CodexResponsesRequestKind::Prewarm);
    assert_ne!(
        identity_a,
        WebsocketConnectionIdentity::from_provider(
            &provider,
            Some("feature-a"),
            &prewarm_metadata,
            &http::HeaderMap::new(),
        )
        .expect("prewarm identity")
    );
    assert_ne!(
        serde_json::to_value(metadata_a.turn_recovery_compatibility_projection()).unwrap(),
        serde_json::to_value(prewarm_metadata.turn_recovery_compatibility_projection()).unwrap(),
        "connection identity retains the full request-specific recovery projection"
    );

    let prewarm_recovery =
        serde_json::to_value(prewarm_metadata.turn_recovery_compatibility_projection())
            .expect("prewarm recovery projection");
    assert_eq!(prewarm_recovery["request_kind"], "prewarm");
    assert_ne!(
        prewarm_recovery,
        serde_json::to_value(metadata_a.turn_recovery_compatibility_projection())
            .expect("turn recovery projection")
    );
    for request_kind in [
        CodexResponsesRequestKind::Memory,
        CodexResponsesRequestKind::Compaction(CompactionTurnMetadata::new(
            CompactionTrigger::Auto,
            CompactionReason::ContextLimit,
            CompactionImplementation::ResponsesCompact,
            CompactionPhase::PreTurn,
        )),
    ] {
        let mut changed_kind = metadata_a.clone();
        changed_kind.request_kind = Some(request_kind);
        assert_ne!(
            identity_a,
            WebsocketConnectionIdentity::from_provider(
                &provider,
                Some("feature-a"),
                &changed_kind,
                &http::HeaderMap::new(),
            )
            .expect("different request kind identity")
        );
    }

    let mut changed_metadata = metadata_a.clone();
    changed_metadata.sandbox_mode = Some("danger-full-access".to_string());
    assert_ne!(
        identity_a,
        WebsocketConnectionIdentity::from_provider(
            &provider,
            Some("feature-a"),
            &changed_metadata,
            &http::HeaderMap::new()
        )
        .expect("changed compatibility identity")
    );
    assert_ne!(
        identity_a,
        WebsocketConnectionIdentity::from_provider(
            &provider,
            Some("feature-b"),
            &metadata_a,
            &http::HeaderMap::new()
        )
        .expect("changed beta identity")
    );

    let mut changed_query = provider.clone();
    changed_query.query_params = Some(HashMap::from([(
        "api-version".to_string(),
        "different-version".to_string(),
    )]));
    assert_ne!(
        identity_a,
        WebsocketConnectionIdentity::from_provider(
            &changed_query,
            Some("feature-a"),
            &metadata_a,
            &http::HeaderMap::new(),
        )
        .expect("changed query identity")
    );
    let mut changed_headers = provider.clone();
    changed_headers.headers.insert(
        "x-provider-scope",
        http::HeaderValue::from_static("different"),
    );
    assert_ne!(
        identity_a,
        WebsocketConnectionIdentity::from_provider(
            &changed_headers,
            Some("feature-a"),
            &metadata_a,
            &http::HeaderMap::new(),
        )
        .expect("changed provider header identity")
    );
    let mut changed_extra = metadata_a.clone();
    changed_extra
        .extra
        .insert("codex_security_surface".to_string(), "sdk".to_string());
    assert_ne!(
        identity_a,
        WebsocketConnectionIdentity::from_provider(
            &provider,
            Some("feature-a"),
            &changed_extra,
            &http::HeaderMap::new(),
        )
        .expect("changed extra identity")
    );

    let mut changed_provider = provider;
    changed_provider.base_url = "https://other.example.test/v1".to_string();
    assert_ne!(
        identity_a,
        WebsocketConnectionIdentity::from_provider(
            &changed_provider,
            Some("feature-a"),
            &metadata_a,
            &http::HeaderMap::new()
        )
        .expect("changed provider identity")
    );
}

#[tokio::test]
async fn compact_uses_bearer_after_agent_identity_session_fallback() -> anyhow::Result<()> {
    let server = MockServer::start().await;
    let registration_count = Arc::new(AtomicUsize::new(0));
    let response_count = Arc::clone(&registration_count);
    Mock::given(method("POST"))
        .and(path("/v1/agent/register"))
        .respond_with(move |_request: &wiremock::Request| {
            response_count.fetch_add(1, Ordering::SeqCst);
            ResponseTemplate::new(/*status*/ 503)
        })
        .mount(&server)
        .await;
    Mock::given(method("POST"))
        .and(path("/v1/responses/compact"))
        .respond_with(ResponseTemplate::new(/*status*/ 200).set_body_json(json!({
            "output": []
        })))
        .expect(/*requests*/ 1)
        .mount(&server)
        .await;

    let codex_home = TempDir::new()?;
    let auth_manager = chatgpt_auth_manager(&codex_home, server.uri()).await;
    let mut provider = ModelProviderInfo::create_openai_provider(/*base_url*/ None);
    provider.base_url = Some(format!("{}/v1", server.uri()));
    provider.supports_websockets = false;
    let thread_id = ThreadId::new();
    let client = ModelClient::new(
        Some(auth_manager),
        AgentIdentityAuthPolicy::ChatGptAuth,
        thread_id,
        provider,
        SessionSource::Cli,
        "test_originator".to_string(),
        /*model_verbosity*/ None,
        /*content_item_kinds_enabled*/ true,
        /*enable_request_compression*/ false,
        /*include_timing_metrics*/ false,
        /*beta_features_header*/ None,
        /*concurrent_reasoning_summaries_enabled*/ false,
        /*attestation_provider*/ None,
        HttpClientFactory::new(OutboundProxyPolicy::ReqwestDefault),
    );
    let prompt = Prompt {
        input: vec![ResponseItem::Message {
            id: None,
            role: "user".to_string(),
            content: vec![ContentItem::InputText {
                text: "please compact".to_string(),
            }],
            phase: None,
            internal_chat_message_metadata_passthrough: None,
        }],
        base_instructions: BaseInstructions {
            text: "base instructions".to_string(),
            provenance: None,
        },
        ..Default::default()
    };
    let responses_metadata = test_responses_metadata_for_client(
        &client,
        /*turn_id*/ None,
        format!("{}:0", client.state.thread_id),
        /*parent_thread_id*/ None,
        TestCodexResponsesRequestKind::Turn,
    );

    let output = client
        .compact_conversation_history(
            &prompt,
            &test_model_info(),
            /*turn_state*/ None,
            CompactConversationRequestSettings {
                effort: None,
                summary: codex_protocol::config_types::ReasoningSummary::None,
                service_tier: None,
            },
            &test_session_telemetry(),
            &CompactionTraceContext::disabled(),
            &responses_metadata,
            /*provider_policy_context*/ None,
        )
        .await?;

    assert!(output.is_empty());
    assert_eq!(registration_count.load(Ordering::SeqCst), 3);
    let requests = server
        .received_requests()
        .await
        .expect("server should record requests");
    let compact_request = requests
        .iter()
        .find(|request| request.url.path() == "/v1/responses/compact")
        .expect("compact request should be captured");
    assert_eq!(
        compact_request
            .headers
            .get(http::header::AUTHORIZATION)
            .and_then(|value| value.to_str().ok()),
        Some("Bearer test-access-token")
    );
    assert_eq!(
        compact_request
            .headers
            .get("ChatGPT-Account-ID")
            .and_then(|value| value.to_str().ok()),
        Some("account-123")
    );

    Ok(())
}

fn test_model_provider() -> SharedModelProvider {
    test_model_client(SessionSource::Cli).state.provider.clone()
}

fn test_responses_metadata_for_client(
    client: &ModelClient,
    turn_id: Option<&str>,
    window_id: String,
    parent_thread_id: Option<ThreadId>,
    request_kind: TestCodexResponsesRequestKind,
) -> CodexResponsesMetadata {
    let thread_id = client.state.thread_id.to_string();
    test_responses_metadata(
        TEST_INSTALLATION_ID,
        &thread_id,
        &thread_id,
        turn_id,
        window_id,
        &client.state.session_source,
        parent_thread_id,
        request_kind,
    )
}

fn test_model_info() -> ModelInfo {
    serde_json::from_value(json!({
        "slug": "gpt-test",
        "display_name": "gpt-test",
        "description": "desc",
        "default_reasoning_level": "medium",
        "supported_reasoning_levels": [
            {"effort": "medium", "description": "medium"}
        ],
        "shell_type": "shell_command",
        "visibility": "list",
        "supported_in_api": true,
        "priority": 1,
        "upgrade": null,
        "model_messages": null,
        "support_verbosity": false,
        "default_verbosity": null,
        "apply_patch_tool_type": null,
        "truncation_policy": {"mode": "bytes", "limit": 10000},
        "supports_image_detail_original": false,
        "context_window": 272000,
        "auto_compact_token_limit": null,
        "experimental_supported_tools": []
    }))
    .expect("deserialize test model info")
}

fn test_session_telemetry() -> SessionTelemetry {
    SessionTelemetry::new(
        ThreadId::new(),
        "gpt-test",
        "gpt-test",
        /*account_id*/ None,
        /*account_email*/ None,
        /*auth_mode*/ None,
        "test-originator".to_string(),
        /*log_user_prompts*/ false,
        "test-terminal".to_string(),
        SessionSource::Cli,
    )
}

#[test]
fn ultra_reasoning_uses_max_for_requests() {
    assert_eq!(
        (
            super::reasoning_effort_for_request(ReasoningEffort::Ultra),
            super::reasoning_effort_for_request(ReasoningEffort::High),
        ),
        (ReasoningEffort::Max, ReasoningEffort::High,)
    );
}

fn write_chatgpt_auth_json(codex_home: &std::path::Path) {
    let auth_json = json!({
        "tokens": {
            "id_token": TEST_CHATGPT_ID_TOKEN,
            "access_token": "test-access-token",
            "refresh_token": "test-refresh-token",
            "account_id": "account-123"
        },
        "last_refresh": "2099-01-01T00:00:00Z"
    });
    std::fs::write(
        codex_home.join("auth.json"),
        serde_json::to_string_pretty(&auth_json).expect("serialize auth.json"),
    )
    .expect("write auth.json");
}

async fn chatgpt_auth_manager(
    codex_home: &TempDir,
    agent_identity_authapi_base_url: String,
) -> Arc<AuthManager> {
    write_chatgpt_auth_json(codex_home.path());
    let auth_manager = AuthManager::shared(
        codex_home.path().to_path_buf(),
        /*enable_codex_api_key_env*/ false,
        AuthCredentialsStoreMode::File,
        /*forced_chatgpt_workspace_id*/ None,
        /*chatgpt_base_url*/ None,
        AuthKeyringBackendKind::default(),
        codex_login::test_support::transport_default_auth_route_config(),
    )
    .await;
    let auth = auth_manager.auth().await.expect("auth should load");
    AuthManager::from_auth_for_testing_with_agent_identity_authapi_base_url(
        auth,
        agent_identity_authapi_base_url,
    )
}

#[derive(Default)]
struct TagCollectorVisitor {
    tags: BTreeMap<String, String>,
}

impl Visit for TagCollectorVisitor {
    fn record_str(&mut self, field: &tracing::field::Field, value: &str) {
        self.tags
            .insert(field.name().to_string(), value.to_string());
    }

    fn record_debug(&mut self, field: &tracing::field::Field, value: &dyn std::fmt::Debug) {
        self.tags
            .insert(field.name().to_string(), format!("{value:?}"));
    }
}

#[derive(Clone)]
struct TagCollectorLayer {
    tags: Arc<Mutex<BTreeMap<String, String>>>,
}

impl<S> Layer<S> for TagCollectorLayer
where
    S: Subscriber + for<'a> LookupSpan<'a>,
{
    fn on_event(&self, event: &Event<'_>, _ctx: LayerContext<'_, S>) {
        if event.metadata().target() != "feedback_tags" {
            return;
        }
        let mut visitor = TagCollectorVisitor::default();
        event.record(&mut visitor);
        self.tags.lock().unwrap().extend(visitor.tags);
    }
}

fn started_inference_attempt(temp: &TempDir) -> anyhow::Result<InferenceTraceAttempt> {
    let writer = Arc::new(TraceWriter::create(
        temp.path(),
        "trace-1".to_string(),
        "rollout-1".to_string(),
        "thread-root".to_string(),
    )?);
    writer.append(RawTraceEventPayload::ThreadStarted {
        thread_id: "thread-root".to_string(),
        agent_path: "/root".to_string(),
        metadata_payload: None,
    })?;
    writer.append(RawTraceEventPayload::CodexTurnStarted {
        codex_turn_id: "turn-1".to_string(),
        thread_id: "thread-root".to_string(),
    })?;

    let inference_trace = InferenceTraceContext::enabled(
        writer,
        "thread-root".to_string(),
        "turn-1".to_string(),
        "gpt-test".to_string(),
        "test-provider".to_string(),
    );
    let attempt = inference_trace.start_attempt();
    attempt.record_started(&json!({
        "model": "gpt-test",
        "input": [{
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": "hello"}]
        }],
    }));
    Ok(attempt)
}

fn output_message(id: &str, text: &str) -> ResponseItem {
    ResponseItem::Message {
        id: Some(codex_protocol::ResponseItemId::with_suffix("msg", id)),
        role: "assistant".to_string(),
        content: vec![ContentItem::OutputText {
            text: text.to_string(),
        }],
        phase: None,
        internal_chat_message_metadata_passthrough: None,
    }
}

async fn replay_until_cancelled(temp: &TempDir) -> anyhow::Result<RolloutTrace> {
    let mut rollout = replay_bundle(temp.path())?;
    for _ in 0..50 {
        let inference = rollout
            .inference_calls
            .values()
            .next()
            .expect("inference should be reduced");
        if inference.execution.status == ExecutionStatus::Cancelled {
            return Ok(rollout);
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
        rollout = replay_bundle(temp.path())?;
    }
    Ok(rollout)
}

struct NotifyAfterEventStream {
    events: VecDeque<ResponseEvent>,
    yielded: usize,
    notify_after: usize,
    notify: Arc<Notify>,
}

impl futures::Stream for NotifyAfterEventStream {
    type Item = std::result::Result<ResponseEvent, ApiError>;

    fn poll_next(mut self: Pin<&mut Self>, _cx: &mut Context<'_>) -> Poll<Option<Self::Item>> {
        let Some(event) = self.events.pop_front() else {
            return Poll::Pending;
        };
        self.yielded += 1;
        if self.yielded == self.notify_after {
            self.notify.notify_one();
        }
        Poll::Ready(Some(Ok(event)))
    }
}

#[test]
fn build_subagent_headers_sets_other_subagent_label() {
    let client = test_model_client(SessionSource::SubAgent(SubAgentSource::Other(
        "memory_consolidation".to_string(),
    )));
    let headers = client.build_subagent_headers();
    let value = headers
        .get(X_OPENAI_SUBAGENT_HEADER)
        .and_then(|value| value.to_str().ok());
    assert_eq!(value, Some("memory_consolidation"));
}

#[test]
fn internal_session_prompt_cache_key_is_scoped_to_parent_thread() {
    let parent_thread_id = ThreadId::new();
    let client = test_model_client(SessionSource::Internal(InternalSessionSource::Guardian));
    let metadata = test_responses_metadata_for_client(
        &client,
        Some("turn-123"),
        "window-1".to_string(),
        Some(parent_thread_id),
        TestCodexResponsesRequestKind::Turn,
    );

    assert_eq!(
        client.prompt_cache_key(&metadata),
        format!("guardian:{parent_thread_id}")
    );
}

#[test]
fn build_subagent_headers_sets_internal_memory_consolidation_label() {
    let client = test_model_client(SessionSource::Internal(
        InternalSessionSource::MemoryConsolidation,
    ));
    let headers = client.build_subagent_headers();
    let value = headers
        .get(X_OPENAI_SUBAGENT_HEADER)
        .and_then(|value| value.to_str().ok());
    assert_eq!(value, Some("memory_consolidation"));
    assert_eq!(
        headers.get("originator"),
        Some(&http::HeaderValue::from_static("test_originator"))
    );
}

#[test]
fn build_ws_client_metadata_includes_window_lineage_and_turn_metadata() {
    let parent_thread_id = ThreadId::new();
    let client = test_model_client(SessionSource::SubAgent(SubAgentSource::ThreadSpawn {
        parent_thread_id,
        depth: 2,
        agent_path: None,
        agent_nickname: None,
        agent_role: None,
    }));

    let thread_id = client.state.thread_id.to_string();
    let expected_window_id = format!("{thread_id}:1");
    let responses_metadata = test_responses_metadata_for_client(
        &client,
        Some("turn-123"),
        expected_window_id.clone(),
        Some(parent_thread_id),
        TestCodexResponsesRequestKind::Turn,
    );
    let client_metadata =
        client.build_ws_client_metadata(&responses_metadata, /*use_responses_lite*/ false);
    let parent_thread_id = parent_thread_id.to_string();
    let turn_metadata: serde_json::Value = serde_json::from_str(
        client_metadata
            .get(X_CODEX_TURN_METADATA_HEADER)
            .expect("turn metadata"),
    )
    .expect("valid turn metadata");
    for (client_key, metadata_key, expected) in [
        (
            X_CODEX_INSTALLATION_ID_HEADER,
            "installation_id",
            "11111111-1111-4111-8111-111111111111",
        ),
        ("session_id", "session_id", thread_id.as_str()),
        ("thread_id", "thread_id", thread_id.as_str()),
        ("turn_id", "turn_id", "turn-123"),
        (
            X_CODEX_WINDOW_ID_HEADER,
            "window_id",
            expected_window_id.as_str(),
        ),
        (
            X_CODEX_PARENT_THREAD_ID_HEADER,
            "parent_thread_id",
            parent_thread_id.as_str(),
        ),
    ] {
        assert_eq!(
            client_metadata.get(client_key).map(String::as_str),
            Some(expected)
        );
        assert_eq!(turn_metadata[metadata_key].as_str(), Some(expected));
    }
    assert_eq!(
        client_metadata
            .get(X_OPENAI_SUBAGENT_HEADER)
            .map(String::as_str),
        Some("collab_spawn")
    );
}

#[tokio::test]
async fn summarize_memories_returns_empty_for_empty_input() {
    let client = test_model_client(SessionSource::Cli);
    let model_info = test_model_info();
    let session_telemetry = test_session_telemetry();

    let output = client
        .summarize_memories(
            Vec::new(),
            &model_info,
            /*effort*/ None,
            &session_telemetry,
        )
        .await
        .expect("empty summarize request should succeed");
    assert_eq!(output.len(), 0);
}

#[tokio::test]
async fn dropped_response_stream_traces_cancelled_partial_output() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let attempt = started_inference_attempt(&temp)?;

    // The provider has produced one complete output item, but no terminal
    // response.completed event. The harness has enough information to keep this
    // item in history, so the trace should preserve it when the stream is
    // abandoned.
    let item = output_message("1", "partial answer");
    let api_stream = futures::stream::iter([Ok(ResponseEvent::OutputItemDone(item))])
        .chain(futures::stream::pending());
    let (mut stream, _) = super::map_response_events(
        api_stream,
        super::ResponseEventMapContext {
            upstream_request_id: None,
            session_telemetry: test_session_telemetry(),
            inference_trace_attempt: attempt,
            provider: test_model_provider(),
            provider_attempt: None,
            redact_provider_errors: false,
            encoded_request_observer: None,
        },
    );

    let observed = stream
        .next()
        .await
        .expect("mapped stream should yield output item")?;
    assert!(matches!(observed, ResponseEvent::OutputItemDone(_)));

    // Dropping the consumer is how turn interruption/preemption stops polling
    // the provider stream. The mapper task observes that drop asynchronously
    // and records cancellation using the output items it has already seen.
    drop(stream);

    // Cancellation is recorded by the mapper task after Drop wakes it, so the
    // replay may need a short wait before the terminal event appears on disk.
    let rollout = replay_until_cancelled(&temp).await?;
    let inference = rollout
        .inference_calls
        .values()
        .next()
        .expect("inference should be reduced");

    assert_eq!(inference.execution.status, ExecutionStatus::Cancelled);
    assert_eq!(inference.response_item_ids.len(), 1);
    assert_eq!(rollout.raw_payloads.len(), 2);

    Ok(())
}

#[tokio::test]
async fn response_stream_records_last_model_feedback_ids() {
    let tags = Arc::new(Mutex::new(BTreeMap::new()));
    let _guard = tracing_subscriber::registry()
        .with(TagCollectorLayer { tags: tags.clone() })
        .set_default();

    let api_stream = futures::stream::iter([
        Ok(ResponseEvent::Created),
        Ok(ResponseEvent::Completed {
            response_id: "resp-123".to_string(),
            token_usage: None,
            end_turn: Some(true),
        }),
    ]);
    let (mut stream, _) = super::map_response_events(
        api_stream,
        super::ResponseEventMapContext {
            upstream_request_id: Some("req-123".to_string()),
            session_telemetry: test_session_telemetry(),
            inference_trace_attempt: InferenceTraceAttempt::disabled(),
            provider: test_model_provider(),
            provider_attempt: None,
            redact_provider_errors: false,
            encoded_request_observer: None,
        },
    );

    while stream.next().await.is_some() {}

    let tags = tags.lock().unwrap().clone();
    assert_eq!(
        tags.get("last_model_request_id").map(String::as_str),
        Some("\"req-123\"")
    );
    assert_eq!(
        tags.get("last_model_response_id").map(String::as_str),
        Some("\"resp-123\"")
    );
}

#[tokio::test]
async fn bedrock_unauthorized_error_uses_provider_mapping() {
    let provider = create_model_provider(
        ModelProviderInfo::create_amazon_bedrock_provider(/*aws*/ None),
        /*auth_manager*/ None,
    );
    let mut auth_recovery = None;
    let mut provider_auth_recovery_attempted = false;
    let url = "https://bedrock-mantle.us-east-2.api.aws/openai/v1/responses";
    let error = super::handle_unauthorized(
        TransportError::Http {
            status: http::StatusCode::UNAUTHORIZED,
            url: Some(url.to_string()),
            headers: None,
            body: Some(
                "Signature expired: 20260609T133205Z is now earlier than 20260614T062525Z"
                    .to_string(),
            ),
        },
        &mut auth_recovery,
        &mut provider_auth_recovery_attempted,
        &test_session_telemetry(),
        &provider,
        /*redact_provider_error*/ false,
    )
    .await
    .expect_err("expired Bedrock signature should fail");

    assert_eq!(
        error.to_string(),
        format!(
            "Amazon Bedrock rejected the request because its AWS signature has expired. Refresh your AWS credentials and retry. If `AWS_BEARER_TOKEN_BEDROCK` is set, update or unset it, then restart Codex, url: {url}"
        )
    );
}

#[test]
fn ephemeral_provider_errors_remove_untrusted_diagnostics() {
    const SENTINEL: &str = "echoed-ephemeral-secret";
    let errors = [
        codex_protocol::error::CodexErr::InvalidRequest(SENTINEL.to_string()),
        codex_protocol::error::CodexErr::new(
            codex_protocol::error::CodexErrorDetails::CyberPolicy {
                message: SENTINEL.to_string(),
            },
        ),
        codex_protocol::error::CodexErr::UnexpectedStatus(
            codex_protocol::error::UnexpectedResponseError {
                status: http::StatusCode::IM_A_TEAPOT,
                body: SENTINEL.to_string(),
                user_message: Some(SENTINEL.to_string()),
                url: Some(format!("https://example.test/{SENTINEL}")),
                cf_ray: Some("safe-ray".to_string()),
                request_id: Some("safe-request".to_string()),
                identity_authorization_error: Some(SENTINEL.to_string()),
                identity_error_code: Some(SENTINEL.to_string()),
            },
        ),
    ];

    for error in errors {
        let redacted = super::redact_ephemeral_provider_error(error, /*redact*/ true);
        assert!(!redacted.to_string().contains(SENTINEL));
        assert!(!format!("{redacted:?}").contains(SENTINEL));
        assert!(!format!("{redacted:?}").contains("safe-request"));
        assert!(!format!("{redacted:?}").contains("safe-ray"));
        assert!(
            !redacted
                .to_error_event(/*message_prefix*/ None)
                .message
                .contains(SENTINEL)
        );
    }

    let redacted = super::redact_ephemeral_provider_error(
        codex_protocol::error::CodexErr::Stream(SENTINEL.to_string())
            .with_retry_delay(Duration::from_secs(3)),
        /*redact*/ true,
    );
    assert_eq!(redacted.retry_delay(), Some(Duration::from_secs(3)));
}

#[tokio::test]
async fn ephemeral_unauthorized_and_stream_errors_are_redacted() -> anyhow::Result<()> {
    const SENTINEL: &str = "echoed-ephemeral-secret";
    let provider = test_model_provider();
    let mut auth_recovery = None;
    let mut provider_auth_recovery_attempted = false;
    let mut headers = http::HeaderMap::new();
    headers.insert("x-request-id", http::HeaderValue::from_static(SENTINEL));
    headers.insert(
        "x-openai-authorization-error",
        http::HeaderValue::from_static(SENTINEL),
    );
    let error = super::handle_unauthorized(
        TransportError::Http {
            status: http::StatusCode::UNAUTHORIZED,
            url: Some(format!("https://example.test/{SENTINEL}")),
            headers: Some(headers),
            body: Some(SENTINEL.to_string()),
        },
        &mut auth_recovery,
        &mut provider_auth_recovery_attempted,
        &test_session_telemetry(),
        &provider,
        /*redact_provider_error*/ true,
    )
    .await
    .expect_err("missing auth recovery should return the provider error");
    assert_eq!(error.http_status_code_value(), Some(401));
    assert!(!error.to_string().contains(SENTINEL));

    let temp = TempDir::new()?;
    let attempt = started_inference_attempt(&temp)?;
    let api_stream = futures::stream::iter([Err(ApiError::InvalidRequest {
        message: SENTINEL.to_string(),
    })]);
    let (mut stream, _) = super::map_response_events(
        api_stream,
        super::ResponseEventMapContext {
            upstream_request_id: None,
            session_telemetry: test_session_telemetry(),
            inference_trace_attempt: attempt,
            provider,
            provider_attempt: None,
            redact_provider_errors: true,
            encoded_request_observer: None,
        },
    );
    let error = stream
        .next()
        .await
        .expect("stream should return the mapped error")
        .expect_err("provider error should remain an error");
    assert!(!error.to_string().contains(SENTINEL));
    assert!(!std::fs::read_to_string(temp.path().join("trace.jsonl"))?.contains(SENTINEL));
    Ok(())
}

#[derive(Debug)]
struct TestRecoveryProvider {
    inner: SharedModelProvider,
    should_fail: bool,
    attempts: Arc<AtomicUsize>,
}

impl ModelProvider for TestRecoveryProvider {
    fn info(&self) -> &ModelProviderInfo {
        self.inner.info()
    }

    fn auth_manager(&self) -> Option<Arc<AuthManager>> {
        None
    }

    fn auth(&self) -> ModelProviderFuture<'_, Option<CodexAuth>> {
        self.inner.auth()
    }

    fn account_state(&self) -> ProviderAccountResult {
        self.inner.account_state()
    }

    fn recover_from_unauthorized(
        &self,
    ) -> ModelProviderFuture<'_, codex_protocol::error::Result<ProviderUnauthorizedRecovery>> {
        self.attempts.fetch_add(1, Ordering::Relaxed);
        Box::pin(async move {
            if self.should_fail {
                Err(CodexErr::Io(std::io::Error::other(
                    "provider recovery failed",
                )))
            } else {
                Ok(ProviderUnauthorizedRecovery::Recovered)
            }
        })
    }

    fn models_manager(
        &self,
        codex_home: PathBuf,
        config_model_catalog: Option<ModelsResponse>,
    ) -> SharedModelsManager {
        self.inner.models_manager(codex_home, config_model_catalog)
    }
}

#[tokio::test]
async fn provider_owned_auth_recovery_is_bounded_and_preserves_unauthorized_failures() {
    for should_fail in [false, true] {
        let attempts = Arc::new(AtomicUsize::new(0));
        let provider: SharedModelProvider = Arc::new(TestRecoveryProvider {
            inner: test_model_provider(),
            should_fail,
            attempts: Arc::clone(&attempts),
        });
        assert!(provider.auth_manager().is_none());

        let unauthorized = || TransportError::Http {
            status: http::StatusCode::UNAUTHORIZED,
            url: Some("https://example.com/v1/responses".to_string()),
            headers: None,
            body: Some("unauthorized".to_string()),
        };
        let mut auth_recovery = None;
        let mut provider_auth_recovery_attempted = false;
        let telemetry = test_session_telemetry();
        let result = super::handle_unauthorized(
            unauthorized(),
            &mut auth_recovery,
            &mut provider_auth_recovery_attempted,
            &telemetry,
            &provider,
            /*redact_provider_error*/ false,
        )
        .await;

        let error = if should_fail {
            result.expect_err("failed provider recovery should return the original error")
        } else {
            let recovered = result.expect("provider recovery should succeed without AuthManager");
            assert_eq!(
                (recovered.mode, recovered.phase),
                ("provider", "provider_refresh")
            );
            super::handle_unauthorized(
                unauthorized(),
                &mut auth_recovery,
                &mut provider_auth_recovery_attempted,
                &telemetry,
                &provider,
                /*redact_provider_error*/ false,
            )
            .await
            .expect_err("provider recovery should not run more than once")
        };

        match error.details() {
            CodexErrorDetails::UnexpectedStatus(response) => {
                assert_eq!(response.status, http::StatusCode::UNAUTHORIZED);
                assert_eq!(response.body, "unauthorized");
            }
            other => panic!("unexpected error after provider recovery: {other}"),
        }
        assert_eq!(attempts.load(Ordering::Relaxed), 1);
    }
}

#[tokio::test]
async fn provider_owned_auth_recovery_preserves_ephemeral_redaction() {
    const SENTINEL: &str = "echoed-ephemeral-secret";
    let attempts = Arc::new(AtomicUsize::new(0));
    let provider: SharedModelProvider = Arc::new(TestRecoveryProvider {
        inner: test_model_provider(),
        should_fail: true,
        attempts: Arc::clone(&attempts),
    });
    let mut auth_recovery = None;
    let mut provider_auth_recovery_attempted = false;

    let error = super::handle_unauthorized(
        TransportError::Http {
            status: http::StatusCode::UNAUTHORIZED,
            url: Some(format!("https://example.test/{SENTINEL}")),
            headers: None,
            body: Some(SENTINEL.to_string()),
        },
        &mut auth_recovery,
        &mut provider_auth_recovery_attempted,
        &test_session_telemetry(),
        &provider,
        /*redact_provider_error*/ true,
    )
    .await
    .expect_err("failed provider recovery should preserve the redacted original error");

    assert_eq!(attempts.load(Ordering::Relaxed), 1);
    assert_eq!(error.http_status_code_value(), Some(401));
    assert!(!error.to_string().contains(SENTINEL));
    assert!(!format!("{error:?}").contains(SENTINEL));
}

#[tokio::test]
async fn dropped_backpressured_response_stream_traces_cancelled_partial_output()
-> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let attempt = started_inference_attempt(&temp)?;
    let backpressured_item_yielded = Arc::new(Notify::new());
    let mut events = VecDeque::new();
    for _ in 0..super::RESPONSE_STREAM_CHANNEL_CAPACITY {
        events.push_back(ResponseEvent::Created);
    }
    events.push_back(ResponseEvent::OutputItemDone(output_message(
        "1",
        "partial answer",
    )));
    let api_stream = NotifyAfterEventStream {
        events,
        yielded: 0,
        notify_after: super::RESPONSE_STREAM_CHANNEL_CAPACITY + 1,
        notify: Arc::clone(&backpressured_item_yielded),
    };

    let (stream, _) = super::map_response_events(
        api_stream,
        super::ResponseEventMapContext {
            upstream_request_id: None,
            session_telemetry: test_session_telemetry(),
            inference_trace_attempt: attempt,
            provider: test_model_provider(),
            provider_attempt: None,
            redact_provider_errors: false,
            encoded_request_observer: None,
        },
    );

    // Fill the mapper channel with non-terminal events, then yield one output
    // item. The mapper has observed that item and is blocked trying to send it
    // downstream, so dropping the consumer covers the send-failure path rather
    // than the `consumer_dropped` select branch.
    backpressured_item_yielded.notified().await;
    drop(stream);

    let rollout = replay_until_cancelled(&temp).await?;
    let inference = rollout
        .inference_calls
        .values()
        .next()
        .expect("inference should be reduced");

    assert_eq!(inference.execution.status, ExecutionStatus::Cancelled);
    assert_eq!(inference.response_item_ids.len(), 1);
    assert_eq!(rollout.raw_payloads.len(), 2);

    Ok(())
}

#[test]
fn auth_request_telemetry_context_tracks_attached_auth_and_retry_phase() {
    let auth_context = AuthRequestTelemetryContext::new(
        Some(AuthMode::Chatgpt),
        &BearerAuthProvider::for_test(Some("access-token"), Some("workspace-123")),
        /*agent_identity_telemetry*/ None,
        PendingUnauthorizedRetry::from_recovery(UnauthorizedRecoveryExecution {
            mode: "managed",
            phase: "refresh_token",
        }),
    );

    assert_eq!(auth_context.auth_mode, Some("Chatgpt"));
    assert!(auth_context.auth_header_attached);
    assert_eq!(auth_context.auth_header_name, Some("authorization"));
    assert!(auth_context.retry_after_unauthorized);
    assert_eq!(auth_context.recovery_mode, Some("managed"));
    assert_eq!(auth_context.recovery_phase, Some("refresh_token"));
}

#[test]
fn auth_request_telemetry_context_tracks_agent_identity_ids() {
    let auth_context = AuthRequestTelemetryContext::new(
        Some(AuthMode::Chatgpt),
        &BearerAuthProvider::for_test(/*token*/ None, /*account_id*/ None),
        Some(AgentIdentityTelemetry {
            agent_id: "agent-runtime-context".to_string(),
            task_id: "task-run-context".to_string(),
        }),
        PendingUnauthorizedRetry::default(),
    );

    assert_eq!(
        auth_context.agent_identity_telemetry(),
        Some(&AgentIdentityTelemetry {
            agent_id: "agent-runtime-context".to_string(),
            task_id: "task-run-context".to_string(),
        })
    );
}

fn model_client_with_counting_attestation(
    include_attestation: bool,
) -> (ModelClient, Arc<AtomicUsize>) {
    #[derive(Debug)]
    struct CountingAttestationProvider {
        calls: Arc<AtomicUsize>,
    }

    impl AttestationProvider for CountingAttestationProvider {
        fn header_for_request(
            &self,
            _context: AttestationContext,
        ) -> GenerateAttestationFuture<'_> {
            let calls = self.calls.clone();
            Box::pin(async move {
                let call = calls.fetch_add(1, Ordering::Relaxed) + 1;
                Some(http::HeaderValue::from_bytes(format!("v1.header-{call}").as_bytes()).unwrap())
            })
        }
    }

    let attestation_calls = Arc::new(AtomicUsize::new(0));
    let (auth_manager, provider) = if include_attestation {
        (
            Some(AuthManager::from_auth_for_testing(
                CodexAuth::create_dummy_chatgpt_auth_for_testing(),
            )),
            ModelProviderInfo::create_openai_provider(Some(CHATGPT_CODEX_BASE_URL.to_string())),
        )
    } else {
        (
            None,
            create_oss_provider_with_base_url("https://example.com/v1", WireApi::Responses),
        )
    };
    let model_client = ModelClient::new(
        auth_manager,
        AgentIdentityAuthPolicy::JwtOnly,
        ThreadId::new(),
        provider,
        SessionSource::Exec,
        "test_originator".to_string(),
        /*model_verbosity*/ None,
        /*content_item_kinds_enabled*/ true,
        /*enable_request_compression*/ false,
        /*include_timing_metrics*/ false,
        /*beta_features_header*/ None,
        /*concurrent_reasoning_summaries_enabled*/ false,
        Some(Arc::new(CountingAttestationProvider {
            calls: attestation_calls.clone(),
        })),
        HttpClientFactory::new(OutboundProxyPolicy::ReqwestDefault),
    );
    (model_client, attestation_calls)
}

#[tokio::test]
async fn websocket_handshake_includes_attestation_for_chatgpt_codex_responses() {
    let (model_client, attestation_calls) =
        model_client_with_counting_attestation(/*include_attestation*/ true);
    let responses_metadata = test_responses_metadata_for_client(
        &model_client,
        /*turn_id*/ None,
        format!("{}:0", model_client.state.thread_id),
        /*parent_thread_id*/ None,
        TestCodexResponsesRequestKind::WebsocketConnection,
    );

    let headers = model_client
        .build_websocket_headers(&responses_metadata)
        .await;

    assert_eq!(
        headers
            .get(crate::attestation::X_OAI_ATTESTATION_HEADER)
            .and_then(|value| value.to_str().ok()),
        Some("v1.header-1"),
    );
    assert_eq!(attestation_calls.load(Ordering::Relaxed), 1);
}

#[tokio::test]
async fn existing_call_sideband_headers_include_attestation() {
    let (model_client, attestation_calls) =
        model_client_with_counting_attestation(/*include_attestation*/ true);

    let headers = model_client
        .realtime_sideband_headers(http::HeaderMap::new())
        .await
        .expect("existing call sideband headers should build");

    assert_eq!(
        headers
            .get(crate::attestation::X_OAI_ATTESTATION_HEADER)
            .and_then(|value| value.to_str().ok()),
        Some("v1.header-1"),
    );
    assert_eq!(attestation_calls.load(Ordering::Relaxed), 1);
}

#[tokio::test]
async fn non_chatgpt_codex_endpoints_omit_attestation_generation() {
    let (model_client, attestation_calls) =
        model_client_with_counting_attestation(/*include_attestation*/ false);
    let mut response_headers = http::HeaderMap::new();

    if let Some(header_value) = model_client.generate_attestation_header_for().await {
        response_headers.insert(crate::attestation::X_OAI_ATTESTATION_HEADER, header_value);
    }
    let mut compaction_headers = http::HeaderMap::new();
    if let Some(header_value) = model_client.generate_attestation_header_for().await {
        compaction_headers.insert(crate::attestation::X_OAI_ATTESTATION_HEADER, header_value);
    }
    let mut realtime_headers = http::HeaderMap::new();
    if let Some(header_value) = model_client.generate_attestation_header_for().await {
        realtime_headers.insert(crate::attestation::X_OAI_ATTESTATION_HEADER, header_value);
    }

    assert_eq!(
        response_headers.get(crate::attestation::X_OAI_ATTESTATION_HEADER),
        None,
    );
    assert_eq!(
        compaction_headers.get(crate::attestation::X_OAI_ATTESTATION_HEADER),
        None,
    );
    assert_eq!(
        realtime_headers.get(crate::attestation::X_OAI_ATTESTATION_HEADER),
        None,
    );
    assert_eq!(attestation_calls.load(Ordering::Relaxed), 0);
}

#[tokio::test]
async fn websocket_connection_reuses_volatile_metadata_but_rebinds_all_extra() {
    core_test_support::skip_if_no_network!();
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind websocket server");
    let base_url = format!("http://{}/v1", listener.local_addr().unwrap());
    let handshakes = Arc::new(AtomicUsize::new(0));
    let server_handshakes = handshakes.clone();
    let server = tokio::spawn(async move {
        let mut connections = tokio::task::JoinSet::new();
        loop {
            let (tcp, _) = listener
                .accept()
                .await
                .expect("accept websocket connection");
            let handshakes = server_handshakes.clone();
            connections.spawn(async move {
                // Match the client's compression offer without bypassing handshake validation.
                let mut extensions = ExtensionsConfig::default();
                extensions.permessage_deflate = Some(DeflateConfig::default());

                let mut config = WebSocketConfig::default();
                config.extensions = extensions;
                let mut socket = tokio_tungstenite::accept_hdr_async_with_config(
                    tcp,
                    move |_request: &tokio_tungstenite::tungstenite::handshake::server::Request,
                          response: tokio_tungstenite::tungstenite::handshake::server::Response| {
                        handshakes.fetch_add(1, Ordering::SeqCst);
                        Ok(response)
                    },
                    Some(config),
                )
                .await
                .expect("websocket handshake");
                while socket.next().await.is_some() {}
            });
        }
    });
    let mut provider = create_oss_provider_with_base_url(&base_url, WireApi::Responses);
    provider.supports_websockets = true;
    provider.websocket_connect_timeout_ms = Some(5_000);
    let mut client = test_model_client(SessionSource::Exec);
    Arc::get_mut(&mut client.state)
        .expect("client state is unique before creating a session")
        .provider = create_model_provider(provider, /*auth_manager*/ None);
    let session_telemetry = test_session_telemetry();
    let mut session = client.new_session();
    let mut metadata = test_responses_metadata_for_client(
        &client,
        Some("turn-a"),
        "window-a".to_string(),
        /*parent_thread_id*/ None,
        TestCodexResponsesRequestKind::Turn,
    );
    let configured = BTreeMap::from([
        ("codex_security_surface".to_string(), "sdk".to_string()),
        (
            "future_product_boundary".to_string(),
            "account-a".to_string(),
        ),
    ]);
    metadata.extra = configured.clone();
    metadata
        .extra
        .insert("fiber_run_id".to_string(), "first".to_string());

    // The current connection contract binds the full recovery projection.
    // Only the explicitly volatile session/window/time fields permit reuse.
    for (change, expected_handshakes, expected_reused) in [
        ("initial", 1, false),
        ("volatile", 1, true),
        ("caller-attribution", 2, false),
        ("configured-key", 3, false),
        ("unclassified-key", 4, false),
        ("unchanged", 4, true),
    ] {
        match change {
            "volatile" => {
                metadata.session_id = "session-after-restart".to_string();
                metadata.window_id = "window-after-restart".to_string();
                metadata.turn_started_at_unix_ms = Some(2);
            }
            "caller-attribution" => {
                metadata
                    .extra
                    .insert("fiber_run_id".to_string(), "second".to_string());
            }
            "configured-key" => {
                metadata.extra.insert(
                    "future_product_boundary".to_string(),
                    "account-b".to_string(),
                );
            }
            "unclassified-key" => {
                metadata.extra.insert(
                    "future_unclassified_boundary".to_string(),
                    "new".to_string(),
                );
            }
            _ => {}
        }
        let setup = client.current_client_setup().await.expect("client setup");
        let auth_context = AuthRequestTelemetryContext::new(
            setup.auth.as_ref().map(CodexAuth::auth_mode),
            setup.api_auth.as_ref(),
            setup.agent_identity_telemetry,
            PendingUnauthorizedRetry::default(),
        );
        session
            .websocket_connection(super::WebsocketConnectParams {
                session_telemetry: &session_telemetry,
                api_provider: setup.api_provider,
                api_auth: setup.api_auth,
                responses_metadata: &metadata,
                auth_context,
                request_route_telemetry: super::RequestRouteTelemetry::for_endpoint(
                    super::RESPONSES_ENDPOINT,
                ),
            })
            .await
            .expect("websocket connection");
        assert_eq!(
            handshakes.load(Ordering::SeqCst),
            expected_handshakes,
            "{change}"
        );
        assert_eq!(
            session.websocket_session.connection_reused(),
            expected_reused
        );
    }
    server.abort();
    assert!(server.await.unwrap_err().is_cancelled());
}

#[path = "client_websocket_request_metadata_tests.rs"]
mod websocket_request_metadata;
