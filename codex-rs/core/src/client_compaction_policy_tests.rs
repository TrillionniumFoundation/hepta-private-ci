use super::*;

use pretty_assertions::assert_eq;

use codex_extension_api::ModelProviderAttemptLease;
use codex_extension_api::ModelProviderInvocationInput;
use codex_extension_api::ModelProviderOutputBatch;
use codex_extension_api::ModelProviderOutputDecision;
use codex_extension_api::ModelProviderPolicyContributor;
use codex_extension_api::ModelProviderPolicyDecision;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderTerminal;

struct UnaryOutputPolicy {
    fail_terminal: bool,
    batches: Arc<Mutex<Vec<ModelProviderOutputBatch>>>,
    terminals: Arc<Mutex<Vec<ModelProviderTerminal>>>,
}

impl ModelProviderPolicyContributor for UnaryOutputPolicy {
    fn is_active(&self, _thread_store: &ExtensionData) -> bool {
        true
    }

    fn begin<'a>(
        &'a self,
        input: ModelProviderInvocationInput<'a>,
    ) -> ModelProviderPolicyFuture<'a, ModelProviderPolicyDecision> {
        assert_eq!(input.request_kind, ModelProviderRequestKind::Compaction);
        assert!(input.generate);
        Box::pin(std::future::ready(Ok(ModelProviderPolicyDecision::Allow {
            lease: Box::new(UnaryOutputLease {
                fail_terminal: self.fail_terminal,
                batches: Arc::clone(&self.batches),
                terminals: Arc::clone(&self.terminals),
            }),
        })))
    }
}

struct UnaryOutputLease {
    fail_terminal: bool,
    batches: Arc<Mutex<Vec<ModelProviderOutputBatch>>>,
    terminals: Arc<Mutex<Vec<ModelProviderTerminal>>>,
}

impl ModelProviderAttemptLease for UnaryOutputLease {
    fn authorize_output<'a>(
        &'a mut self,
        batch: ModelProviderOutputBatch,
    ) -> ModelProviderPolicyFuture<'a, ModelProviderOutputDecision> {
        self.batches.lock().expect("batch lock").push(batch);
        Box::pin(std::future::ready(Ok(ModelProviderOutputDecision::Drop {
            reason_code: "test_unary_output_denied".to_owned(),
            message: "unary output is no longer authorized".to_owned(),
        })))
    }

    fn finish(
        self: Box<Self>,
        terminal: ModelProviderTerminal,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            self.terminals.lock().expect("terminal lock").push(terminal);
            if self.fail_terminal {
                Err(ModelProviderPolicyError::new(
                    "test_unary_terminal_failed",
                    "unary terminal persistence failed",
                ))
            } else {
                Ok(())
            }
        })
    }
}

async fn assert_compaction_output_denied(fail_terminal: bool) {
    let server = MockServer::start().await;
    let output = vec![output_message("compact-output", "withheld compacted text")];
    Mock::given(method("POST"))
        .and(path("/v1/responses/compact"))
        .respond_with(ResponseTemplate::new(/*status*/ 200).set_body_json(json!({
            "output": output.clone()
        })))
        .expect(/*requests*/ 1)
        .mount(&server)
        .await;
    let client = ModelClient::new(
        /*auth_manager*/ None,
        AgentIdentityAuthPolicy::JwtOnly,
        ThreadId::new(),
        create_oss_provider_with_base_url(&format!("{}/v1", server.uri()), WireApi::Responses),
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
    let thread_id = client.state.thread_id.to_string();
    let turn_id = "turn:compaction-output";
    let stores = (
        ExtensionData::new("session:compaction-output"),
        ExtensionData::new(thread_id.clone()),
        ExtensionData::new(turn_id),
    );
    let batches = Arc::new(Mutex::new(Vec::new()));
    let terminals = Arc::new(Mutex::new(Vec::new()));
    let mut builder = ExtensionRegistryBuilder::<Config>::new();
    builder.model_provider_policy_contributor(Arc::new(UnaryOutputPolicy {
        fail_terminal,
        batches: Arc::clone(&batches),
        terminals: Arc::clone(&terminals),
    }));
    let registry = builder.build();
    let context = ModelProviderPolicyContext {
        registry: &registry,
        session_store: &stores.0,
        thread_store: &stores.1,
        turn_store: &stores.2,
        thread_id,
        turn_id: turn_id.to_owned(),
        request_kind: ModelProviderRequestKind::Compaction,
        ephemeral_input_cwd: None,
    };
    let prompt = Prompt {
        input: vec![output_message("input", "please compact")],
        base_instructions: BaseInstructions {
            text: "base instructions".to_owned(),
            provenance: None,
        },
        ..Default::default()
    };
    let metadata = test_responses_metadata_for_client(
        &client,
        Some(turn_id),
        format!("{}:0", client.state.thread_id),
        /*parent_thread_id*/ None,
        TestCodexResponsesRequestKind::Turn,
    );
    let error = client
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
            &metadata,
            Some(&context),
        )
        .await
        .expect_err("denied unary output must never be returned");
    let expected_error = if fail_terminal {
        "test_unary_terminal_failed"
    } else {
        "test_unary_output_denied"
    };
    assert!(error.to_string().contains(expected_error), "{error}");
    assert_eq!(
        *terminals.lock().expect("terminal lock"),
        vec![ModelProviderTerminal::Indeterminate {
            reason_code: "provider_output_authorization_failed".to_owned(),
            partial_response_sha256: None,
        }]
    );
    assert_eq!(
        *batches.lock().expect("batch lock"),
        vec![ModelProviderOutputBatch {
            sequence: 1,
            event_sha256: crate::model_provider_policy::canonical_sha256(&output)
                .expect("output digest"),
            encoded_bytes: u64::try_from(
                serde_json::to_vec(&output).expect("output encoding").len()
            )
            .expect("small output"),
        }]
    );
    server.verify().await;
}

#[tokio::test]
async fn denied_compaction_output_records_indeterminate_and_returns_denial() {
    assert_compaction_output_denied(/*fail_terminal*/ false).await;
}

#[tokio::test]
async fn denied_compaction_output_surfaces_terminal_persistence_failure() {
    assert_compaction_output_denied(/*fail_terminal*/ true).await;
}
