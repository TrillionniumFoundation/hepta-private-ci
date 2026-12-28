//! Exercise both exact-byte domains on one actual ModelClient HTTP request.

use codex_api::EncodedRequestBodyObserver;
use codex_api::EncodedRequestTerminal;
use codex_extension_api::EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputFinalUseBinding;
use codex_extension_api::EphemeralModelInputFinalUseGuard;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::EphemeralModelInputSource;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_extension_api::HostedModelConfigurationOwnerV1;
use codex_extension_api::ModelProviderAttemptLease;
use codex_extension_api::ModelProviderInvocationInput;
use codex_extension_api::ModelProviderPolicyContributor;
use codex_extension_api::ModelProviderPolicyDecision;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderTerminal;
use futures::future::BoxFuture;
use pretty_assertions::assert_eq;

use super::*;

#[derive(Debug, Default)]
struct Order {
    calls: Mutex<Vec<&'static str>>,
    begins: AtomicUsize,
    terminals: AtomicUsize,
    provider_terminals: Mutex<Vec<ModelProviderTerminal>>,
    observer_terminals: Mutex<Vec<(&'static str, EncodedRequestTerminal)>>,
    required_rejections: AtomicUsize,
}

struct Policy(Arc<Order>);
struct Lease(Arc<Order>);

impl ModelProviderPolicyContributor for Policy {
    fn begin<'a>(
        &'a self,
        input: ModelProviderInvocationInput<'a>,
    ) -> ModelProviderPolicyFuture<'a, ModelProviderPolicyDecision> {
        assert!(input.ephemeral_input_sha256.is_some());
        self.0.begins.fetch_add(1, Ordering::SeqCst);
        let order = Arc::clone(&self.0);
        Box::pin(async move {
            Ok(ModelProviderPolicyDecision::Allow {
                lease: Box::new(Lease(order)),
            })
        })
    }
}

impl ModelProviderAttemptLease for Lease {
    fn finish(
        self: Box<Self>,
        terminal: ModelProviderTerminal,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            tokio::task::yield_now().await;
            self.0
                .provider_terminals
                .lock()
                .expect("provider terminal")
                .push(terminal);
            self.0.terminals.fetch_add(1, Ordering::SeqCst);
            Ok(())
        })
    }
}

#[derive(Debug)]
struct ExistingObserver {
    original_owner: HostedModelConfigurationOwnerV1,
    order: Arc<Order>,
}

impl EncodedRequestBodyObserver for ExistingObserver {
    fn observe_encoded_body<'a>(&'a self, _body: &'a [u8]) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            self.order.calls.lock().expect("order").push("existing");
            tokio::task::yield_now().await;
            let current = self
                .original_owner
                .current_observation()
                .map_err(|error| error.detail().to_owned())?;
            let mut changed = current.configuration().clone();
            changed.tools_sha256 =
                crate::model_provider_policy::bytes_sha256(b"actual host catalog changed")
                    .map_err(|error| error.detail().to_owned())?;
            self.original_owner
                .observe(changed)
                .map_err(|error| error.detail().to_owned())?;
            Ok(())
        })
    }

    fn observe_terminal<'a>(
        &'a self,
        terminal: EncodedRequestTerminal,
    ) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            assert_eq!(self.order.terminals.load(Ordering::SeqCst), 1);
            self.order
                .observer_terminals
                .lock()
                .expect("observer terminals")
                .push(("existing", terminal));
            Ok(())
        })
    }
}

#[derive(Debug)]
struct RequiredObserver {
    original_observation: Arc<HostedModelConfigurationObservationV1>,
    attempt_id: String,
    order: Arc<Order>,
}

impl EncodedRequestBodyObserver for RequiredObserver {
    fn observe_encoded_body<'a>(&'a self, _body: &'a [u8]) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            self.order.calls.lock().expect("order").push("required");
            match self.original_observation.revalidate() {
                Ok(()) => Ok(()),
                Err(error) => {
                    self.order
                        .required_rejections
                        .fetch_add(1, Ordering::SeqCst);
                    Err(error.detail().to_owned())
                }
            }
        })
    }

    fn observe_terminal<'a>(
        &'a self,
        terminal: EncodedRequestTerminal,
    ) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            assert_eq!(self.order.terminals.load(Ordering::SeqCst), 1);
            self.order
                .observer_terminals
                .lock()
                .expect("observer terminals")
                .push(("required", terminal));
            Err("qualification terminal observer rejection".to_owned())
        })
    }
}

struct Guard(Arc<RequiredObserver>);

impl EphemeralModelInputFinalUseGuard for Guard {
    fn revalidate(self: Box<Self>) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(std::future::ready(Err(ModelProviderPolicyError::new(
            "fixture_finalized_binding_required",
            "expected the actual host binding",
        ))))
    }

    fn revalidate_for_provider_attempt(
        self: Box<Self>,
        binding: EphemeralModelInputFinalUseBinding,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            assert_eq!(self.0.order.begins.load(Ordering::SeqCst), 1);
            assert_eq!(binding.attempt_id, self.0.attempt_id);
            self.0.original_observation.revalidate()?;
            self.0.order.calls.lock().expect("order").push("guard");
            Ok(())
        })
    }
}

struct Source(Arc<Order>);

impl EphemeralModelInputContributor for Source {
    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        let result = (|| {
            let observer = Arc::new(RequiredObserver {
                original_observation: input
                    .turn_store
                    .get::<HostedModelConfigurationObservationV1>()
                    .expect("actual ModelClient observation"),
                attempt_id: input.attempt_id.to_owned(),
                order: Arc::clone(&self.0),
            });
            let content = "qualification Memory source";
            let proposal = EphemeralModelInputProposal::new(
                EphemeralModelInputSource::parse(EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE)?,
                input.attempt_id,
                input.base_logical_request_sha256.clone(),
                input.thread_id,
                input.turn_id,
                crate::model_provider_policy::bytes_sha256(b"qualification source binding")?,
                crate::model_provider_policy::bytes_sha256(content.as_bytes())?,
                content,
                u32::try_from(content.len()).expect("bounded fixture content"),
            )?
            .with_final_use_guard(Box::new(Guard(Arc::clone(&observer))))
            .with_encoded_body_observer(observer);
            Ok(Some(proposal))
        })();
        Box::pin(std::future::ready(result))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn session_observer_owner_change_is_seen_by_the_required_observer_before_http()
-> anyhow::Result<()> {
    let server = MockServer::start().await;
    let provider =
        create_oss_provider_with_base_url(&format!("{}/v1", server.uri()), WireApi::Responses);
    let client = ModelClient::new(
        /*auth_manager*/ None,
        AgentIdentityAuthPolicy::JwtOnly,
        ThreadId::new(),
        provider,
        SessionSource::Cli,
        "test_originator".to_owned(),
        /*model_verbosity*/ None,
        /*content_item_kinds_enabled*/ true,
        /*enable_request_compression*/ false,
        /*include_timing_metrics*/ false,
        /*beta_features_header*/ None,
        /*concurrent_reasoning_summaries_enabled*/ false,
        /*attestation_provider*/ None,
        HttpClientFactory::new(OutboundProxyPolicy::ReqwestDefault),
    );
    let order = Arc::new(Order::default());
    let mut registry = ExtensionRegistryBuilder::<Config>::new();
    registry.model_provider_policy_contributor(Arc::new(Policy(Arc::clone(&order))));
    registry.ephemeral_model_input_contributor(Arc::new(Source(Arc::clone(&order))));
    let registry = registry.build();
    let thread_id = client.state.thread_id.to_string();
    let session_store = ExtensionData::new(thread_id.clone());
    let thread_store = ExtensionData::new(thread_id.clone());
    let turn_store = ExtensionData::new("observer-turn");
    let context = ModelProviderPolicyContext {
        registry: &registry,
        session_store: &session_store,
        thread_store: &thread_store,
        turn_store: &turn_store,
        thread_id,
        turn_id: "observer-turn".to_owned(),
        request_kind: ModelProviderRequestKind::Turn,
        ephemeral_input_cwd: Some(if cfg!(windows) {
            PathBuf::from(r"C:\workspace")
        } else {
            PathBuf::from("/workspace")
        }),
    };
    let metadata = test_responses_metadata_for_client(
        &client,
        Some("observer-turn"),
        "observer-window".to_owned(),
        /*parent_thread_id*/ None,
        TestCodexResponsesRequestKind::Turn,
    );
    let prompt = Prompt {
        input: vec![ResponseItem::Message {
            id: None,
            role: "user".to_owned(),
            content: vec![ContentItem::InputText {
                text: "original user".to_owned(),
            }],
            phase: None,
            internal_chat_message_metadata_passthrough: None,
        }],
        base_instructions: BaseInstructions {
            text: "original instructions".to_owned(),
            provenance: None,
        },
        ..Default::default()
    };
    let mut session = client.new_session();
    session.set_encoded_request_body_observer(Arc::new(ExistingObserver {
        original_owner: client.state.hosted_configuration.clone(),
        order: Arc::clone(&order),
    }));
    let result = session
        .stream_responses_api(
            &prompt,
            &test_model_info(),
            &test_session_telemetry(),
            /*effort*/ None,
            codex_protocol::config_types::ReasoningSummary::None,
            /*service_tier*/ None,
            &metadata,
            &InferenceTraceContext::disabled(),
            Some(&context),
            /*turn_recovery_checkpoint*/ None,
        )
        .await;
    assert!(result.is_err());
    assert_eq!(
        *order.calls.lock().expect("actual callback order"),
        vec!["guard", "existing", "required"]
    );
    assert_eq!(order.required_rejections.load(Ordering::SeqCst), 1);
    assert_eq!(order.begins.load(Ordering::SeqCst), 1);
    assert_eq!(order.terminals.load(Ordering::SeqCst), 1);
    let reason_code = "provider_http_not_dispatched".to_owned();
    assert_eq!(
        *order.provider_terminals.lock().expect("provider terminal"),
        vec![ModelProviderTerminal::NotDispatched {
            reason_code: reason_code.clone(),
        }]
    );
    assert_eq!(
        *order.observer_terminals.lock().expect("observer terminals"),
        vec![
            (
                "existing",
                EncodedRequestTerminal::Rejected {
                    reason_code: reason_code.clone(),
                },
            ),
            ("required", EncodedRequestTerminal::Rejected { reason_code }),
        ]
    );
    assert!(
        server
            .received_requests()
            .await
            .unwrap_or_default()
            .is_empty()
    );
    Ok(())
}
