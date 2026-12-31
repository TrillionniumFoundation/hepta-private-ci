use super::*;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_extension_api::HostedModelConfigurationOwnerV1;
use codex_extension_api::ModelProviderPolicyContributor;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use pretty_assertions::assert_eq;

async fn built_configuration(
    client: &ModelClient,
    prompt: &Prompt,
    model: &ModelInfo,
    previous: &mut Option<HostedModelConfigurationObservationV1>,
) -> HostedModelConfigurationObservationV1 {
    let setup = client
        .current_client_setup()
        .await
        .expect("actual client setup");
    let metadata = test_responses_metadata_for_client(
        client,
        Some("turn-1"),
        "window-1".to_string(),
        None,
        TestCodexResponsesRequestKind::Turn,
    );
    let request = client
        .build_responses_request(
            prompt,
            model,
            None,
            codex_protocol::config_types::ReasoningSummary::None,
            None,
            &metadata,
            &setup.api_provider,
        )
        .expect("actual request builder");
    client
        .hosted_configuration_for_attempt(
            previous,
            &setup.api_provider.name,
            None,
            prompt,
            model,
            &request,
        )
        .expect("actual owner observation")
}

#[tokio::test]
async fn hosted_configuration_real_builder_ignores_input_and_attempt_metadata() {
    for lite in [false, true] {
        let client = test_model_client(SessionSource::Cli);
        assert!(client.hosted_configuration_observation().is_err());
        let mut model = test_model_info();
        model.use_responses_lite = lite;
        let mut prompt = Prompt::default();
        prompt.base_instructions.text = "Use the selected tools.".to_string();
        let first = built_configuration(&client, &prompt, &model, &mut None).await;
        prompt.input.push(ResponseItem::Message {
            id: None,
            role: "user".to_string(),
            content: vec![ContentItem::InputText {
                text: "new request content".to_string(),
            }],
            phase: None,
            internal_chat_message_metadata_passthrough: None,
        });
        prompt.input.push(ResponseItem::Message {
            id: None,
            role: "developer".to_string(),
            content: vec![ContentItem::InputText {
                text: "fresh memory evidence".to_string(),
            }],
            phase: None,
            internal_chat_message_metadata_passthrough: None,
        });
        let clone = client
            .clone()
            .with_prompt_cache_key_override(Some("another-attempt".into()));
        let second = built_configuration(&clone, &prompt, &model, &mut None).await;
        assert_eq!(first.incarnation(), second.incarnation());
        assert_eq!(first.configuration(), second.configuration());
        first
            .revalidate()
            .expect("dynamic content does not invalidate configuration");
    }
}

#[tokio::test]
async fn hosted_configuration_real_model_instructions_schema_changes_and_aba_reject() {
    let client = test_model_client(SessionSource::Cli);
    let prompt = Prompt::default();
    let model = test_model_info();
    let original = built_configuration(&client, &prompt, &model, &mut None).await;
    let mut alternate = model.clone();
    alternate.context_window = Some(123456);
    let changed = built_configuration(&client.clone(), &prompt, &alternate, &mut None).await;
    assert_ne!(
        original.configuration().model_info_sha256,
        changed.configuration().model_info_sha256
    );
    assert_eq!(
        original.revalidate().unwrap_err().reason_code(),
        "hosted_model_configuration_changed"
    );
    let back = built_configuration(&client, &prompt, &model, &mut None).await;
    assert!(back.incarnation() > changed.incarnation());
    assert!(
        original.revalidate().is_err(),
        "ABA must not revive an old observation"
    );
    let mut instructions = prompt.clone();
    instructions.base_instructions.text = "A changed host instruction.".to_string();
    let changed = built_configuration(&client, &instructions, &model, &mut None).await;
    assert_ne!(
        back.configuration().instructions_sha256,
        changed.configuration().instructions_sha256
    );
    let mut schema = instructions.clone();
    schema.output_schema = Some(json!({"type":"object","properties":{"result":{"type":"string"}}}));
    let schema_observation = built_configuration(&client, &schema, &model, &mut None).await;
    assert_ne!(
        changed.configuration().request_settings_sha256,
        schema_observation.configuration().request_settings_sha256
    );
    assert!(changed.revalidate().is_err());
}

#[tokio::test]
async fn hosted_configuration_clone_cross_owner_retirement_and_retry_do_not_mint() {
    let client = test_model_client(SessionSource::Cli);
    let model = test_model_info();
    let prompt = Prompt::default();
    let original = built_configuration(&client, &prompt, &model, &mut None).await;
    let other = test_model_client(SessionSource::Cli);
    let same = built_configuration(&other, &prompt, &model, &mut None).await;
    assert_eq!(same.configuration(), original.configuration());
    assert!(
        other
            .state
            .hosted_configuration
            .revalidate(&original, original.configuration())
            .is_err()
    );
    let mut changed = prompt.clone();
    changed.base_instructions.text = "new actual selection".into();
    built_configuration(&client, &changed, &model, &mut None).await;
    let setup = client.current_client_setup().await.expect("setup");
    let metadata = test_responses_metadata_for_client(
        &client,
        None,
        "retry".into(),
        None,
        TestCodexResponsesRequestKind::Turn,
    );
    let request = client
        .build_responses_request(
            &prompt,
            &model,
            None,
            codex_protocol::config_types::ReasoningSummary::None,
            None,
            &metadata,
            &setup.api_provider,
        )
        .expect("request");
    assert!(
        client
            .hosted_configuration_for_attempt(
                &mut Some(original.clone()),
                &setup.api_provider.name,
                None,
                &prompt,
                &model,
                &request
            )
            .is_err()
    );
    let clone = client.clone();
    let current = client.hosted_configuration_observation().expect("current");
    drop(client);
    current
        .revalidate()
        .expect("one actual client clone is still live");
    drop(clone);
    assert_eq!(
        current.revalidate().unwrap_err().reason_code(),
        "hosted_model_configuration_unavailable"
    );
}

#[tokio::test]
async fn hosted_configuration_concurrent_equal_requests_share_one_incarnation() {
    let client = test_model_client(SessionSource::Cli);
    let actual =
        built_configuration(&client, &Prompt::default(), &test_model_info(), &mut None).await;
    let writer = HostedModelConfigurationOwnerV1::default();
    let values = std::thread::scope(|scope| {
        let handles = (0..8)
            .map(|_| {
                let owner = writer.clone();
                let configuration = actual.configuration().clone();
                scope.spawn(move || owner.observe(configuration).expect("concurrent observe"))
            })
            .collect::<Vec<_>>();
        handles
            .into_iter()
            .map(|handle| handle.join().expect("join"))
            .collect::<Vec<_>>()
    });
    assert!(values.iter().all(|value| value.incarnation() == 1));
    for value in values {
        value
            .revalidate()
            .expect("same configuration remains current");
    }
}

struct AllowProvider;
impl ModelProviderPolicyContributor for AllowProvider {}

struct InspectThenChangeConfiguration {
    client: ModelClient,
    observed: Arc<AtomicUsize>,
    original_error: bool,
    replace_attachment: bool,
}

impl EphemeralModelInputContributor for InspectThenChangeConfiguration {
    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        Box::pin(async move {
            let observed = input
                .turn_store
                .get::<HostedModelConfigurationObservationV1>()
                .expect("actual HTTP builder attached a readonly observation");
            observed.revalidate_for_request(
                input.provider_id,
                input.model,
                Some(input.request_kind),
            )?;
            self.observed.fetch_add(1, Ordering::SeqCst);
            tokio::task::yield_now().await;
            if self.replace_attachment {
                let foreign_owner = HostedModelConfigurationOwnerV1::default();
                input
                    .turn_store
                    .insert(foreign_owner.observe(observed.configuration().clone())?);
                return Ok(None);
            }
            let mut prompt = Prompt::default();
            prompt.base_instructions.text = "selected while the memory contributor awaited".into();
            built_configuration(&self.client, &prompt, &test_model_info(), &mut None).await;
            if self.original_error {
                return Err(ModelProviderPolicyError::new(
                    "original_contributor_failure",
                    "original failure",
                ));
            }
            Ok(None)
        })
    }
}

#[tokio::test]
async fn hosted_configuration_actual_http_rechecks_after_memory_await_before_send() {
    for (original_error, replace_attachment) in [(false, false), (true, false), (false, true)] {
        let server = MockServer::start().await;
        Mock::given(method("POST"))
            .and(path("/v1/responses"))
            .respond_with(ResponseTemplate::new(200).set_body_string("data: [DONE]\n\n"))
            .expect(0)
            .mount(&server)
            .await;
        let mut client = test_model_client(SessionSource::Cli);
        Arc::get_mut(&mut client.state)
            .expect("unique fixture client")
            .provider = create_model_provider(
            create_oss_provider_with_base_url(&format!("{}/v1", server.uri()), WireApi::Responses),
            None,
        );
        let observed = Arc::new(AtomicUsize::new(0));
        let mut registry = ExtensionRegistryBuilder::<Config>::new();
        registry.model_provider_policy_contributor(Arc::new(AllowProvider));
        registry.ephemeral_model_input_contributor(Arc::new(InspectThenChangeConfiguration {
            client: client.clone(),
            observed: Arc::clone(&observed),
            original_error,
            replace_attachment,
        }));
        let registry = registry.build();
        let thread_id = client.state.thread_id.to_string();
        let session_store = ExtensionData::new("session-1");
        let thread_store = ExtensionData::new(&thread_id);
        let turn_store = ExtensionData::new("turn-1");
        let input_cwd = tempfile::tempdir().expect("ephemeral input directory");
        let context = ModelProviderPolicyContext {
            registry: &registry,
            session_store: &session_store,
            thread_store: &thread_store,
            turn_store: &turn_store,
            thread_id,
            turn_id: "turn-1".into(),
            request_kind: ModelProviderRequestKind::Turn,
            ephemeral_input_cwd: Some(input_cwd.path().to_path_buf()),
        };
        let session = client.new_session();
        let metadata = test_responses_metadata_for_client(
            &client,
            Some("turn-1"),
            "window-1".into(),
            None,
            TestCodexResponsesRequestKind::Turn,
        );
        let result = session
            .stream_responses_api(
                &Prompt::default(),
                &test_model_info(),
                &test_session_telemetry(),
                None,
                codex_protocol::config_types::ReasoningSummary::None,
                None,
                &metadata,
                &InferenceTraceContext::disabled(),
                Some(&context),
                None,
            )
            .await;
        let Err(error) = result else {
            panic!("configuration change must prevent HTTP dispatch")
        };
        let expected = if original_error {
            "original_contributor_failure"
        } else {
            "hosted_model_configuration_changed"
        };
        assert!(error.to_string().contains(expected), "{error}");
        assert_eq!(observed.load(Ordering::SeqCst), 1);
    }
}

#[tokio::test]
async fn hosted_configuration_binds_actual_tool_json_in_both_encodings() {
    for lite in [false, true] {
        let client = test_model_client(SessionSource::Cli);
        let mut model = test_model_info();
        model.use_responses_lite = lite;
        let prompt = Prompt::default();
        let setup = client.current_client_setup().await.expect("setup");
        let metadata = test_responses_metadata_for_client(
            &client,
            None,
            "tools".into(),
            None,
            TestCodexResponsesRequestKind::Turn,
        );
        let mut request = client
            .build_responses_request(
                &prompt,
                &model,
                None,
                codex_protocol::config_types::ReasoningSummary::None,
                None,
                &metadata,
                &setup.api_provider,
            )
            .expect("actual builder");
        let first = client
            .hosted_configuration_for_attempt(
                &mut None,
                &setup.api_provider.name,
                None,
                &prompt,
                &model,
                &request,
            )
            .expect("initial tools");
        let changed_tools =
            json!([{"type":"function","name":"lookup","parameters":{"type":"object"}}]);
        if lite {
            let Some(ResponseItem::AdditionalTools { tools, .. }) = request.input.first_mut()
            else {
                panic!("actual Lite tools prefix")
            };
            *tools = serde_json::from_value(changed_tools).expect("actual tools JSON shape");
        } else {
            let raw: Arc<serde_json::value::RawValue> =
                serde_json::value::to_raw_value(&changed_tools)
                    .expect("tools JSON")
                    .into();
            request.tools = Some(raw.into());
        }
        let second = client
            .hosted_configuration_for_attempt(
                &mut None,
                &setup.api_provider.name,
                None,
                &prompt,
                &model,
                &request,
            )
            .expect("changed host tools");
        assert_ne!(
            first.configuration().tools_sha256,
            second.configuration().tools_sha256
        );
        assert!(first.revalidate().is_err());
    }
}
