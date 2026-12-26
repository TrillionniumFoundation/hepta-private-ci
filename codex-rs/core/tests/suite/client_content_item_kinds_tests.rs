use super::*;
use anyhow::Context;
use codex_model_provider_info::ContentItemKindsCapability;
use codex_protocol::models::ContentItemKind;
use codex_protocol::models::InternalChatMessageMetadataPassthrough;
use core_test_support::responses::mount_sse_sequence;
use core_test_support::responses::sse;
use pretty_assertions::assert_eq;
use wiremock::Mock;
use wiremock::MockServer;
use wiremock::ResponseTemplate;
use wiremock::matchers::method;
use wiremock::matchers::path;

fn classified_message(text: &str, kind: &str) -> ResponseItem {
    ResponseItem::Message {
        id: None,
        role: "user".to_string(),
        content: vec![ContentItem::InputText {
            text: text.to_string(),
        }],
        phase: None,
        internal_chat_message_metadata_passthrough: Some(InternalChatMessageMetadataPassthrough {
            turn_id: Some("private-turn".to_string()),
            create_time: Some(12.into()),
            content_item_kinds: Some(vec![ContentItemKind(kind.to_string())]),
            executed_tool_calls: Some(vec![]),
        }),
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn content_item_kinds_http_filters_real_turn_history() -> anyhow::Result<()> {
    skip_if_no_network!(Ok(()));

    let server = MockServer::start().await;
    let endpoint = format!("{}/v1", server.uri());
    let provider = ModelProviderInfo {
        name: "Explicit content classifications".to_string(),
        base_url: Some(endpoint.clone()),
        content_item_kinds_capability: Some(ContentItemKindsCapability { endpoint }),
        request_max_retries: Some(0),
        stream_max_retries: Some(0),
        ..ModelProviderInfo::default()
    };
    assert_eq!(provider.validate(), Ok(()));
    assert!(provider.mock_internal_chat_metadata.is_none());

    let mut assistant = ev_assistant_message("msg-1", "classified answer");
    assistant["item"]["internal_chat_message_metadata_passthrough"] = json!({
        "turn_id": "private-server-turn",
        "create_time": 123,
        "content_item_kinds": ["assistant.output"],
    });
    let response_mock = mount_sse_sequence(
        &server,
        vec![
            sse(vec![
                ev_response_created("resp-1"),
                assistant,
                ev_completed("resp-1"),
            ]),
            sse(vec![ev_response_created("resp-2"), ev_completed("resp-2")]),
        ],
    )
    .await;
    let test = test_codex()
        .with_config(move |config| {
            config.model_provider_id = provider.name.clone();
            config.model_provider = provider;
            config
                .features
                .enable(Feature::ContentItemKinds)
                .expect("enable content classifications");
        })
        .build_with_auto_env(&server)
        .await?;

    test.submit_turn("first classified turn").await?;
    test.submit_turn("second classified turn").await?;

    let requests = response_mock.requests();
    assert_eq!(requests.len(), 2);
    for request in &requests {
        let body = request.body_json();
        let input = body["input"].as_array().context("request input")?;
        assert!(!input.is_empty());
        for item in input {
            if let Some(metadata) = item.get("internal_chat_message_metadata_passthrough") {
                let fields = metadata.as_object().context("metadata object")?;
                assert_eq!(fields.len(), 1);
                assert!(fields.contains_key("content_item_kinds"));
            }
        }
    }
    let second = requests[1].body_json();
    let assistant = second["input"]
        .as_array()
        .context("second request input")?
        .iter()
        .find(|item| {
            item["content"].as_array().is_some_and(|content| {
                content
                    .iter()
                    .any(|part| part["text"] == "classified answer")
            })
        })
        .context("prior assistant answer")?;
    assert_eq!(
        assistant["internal_chat_message_metadata_passthrough"],
        json!({"content_item_kinds": ["assistant.output"]})
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn content_item_kinds_http_does_not_follow_an_unbound_redirect() -> anyhow::Result<()> {
    skip_if_no_network!(Ok(()));

    let receiver = MockServer::start().await;
    let other_endpoint = MockServer::start().await;
    Mock::given(method("POST"))
        .and(path("/v1/responses"))
        .respond_with(
            ResponseTemplate::new(/*s*/ 307)
                .insert_header("location", format!("{}/v1/responses", other_endpoint.uri())),
        )
        .mount(&receiver)
        .await;
    Mock::given(method("POST"))
        .and(path("/v1/responses"))
        .respond_with(
            ResponseTemplate::new(/*s*/ 200)
                .insert_header("content-type", "text/event-stream")
                .set_body_string(sse(vec![ev_completed("unexpected-redirect")])),
        )
        .mount(&other_endpoint)
        .await;

    let endpoint = format!("{}/v1", receiver.uri());
    let provider = ModelProviderInfo {
        name: "Bound classifications".to_string(),
        base_url: Some(endpoint.clone()),
        content_item_kinds_capability: Some(ContentItemKindsCapability { endpoint }),
        request_max_retries: Some(0),
        stream_max_retries: Some(0),
        ..ModelProviderInfo::default()
    };
    let harness = websocket_harness_with_provider_options(
        provider,
        /*runtime_metrics_enabled*/ false,
        /*concurrent_reasoning_summaries_enabled*/ false,
        &[Feature::ContentItemKinds],
    )
    .await;
    let mut client_session = harness.client.new_session();
    let prompt = prompt_with_input(vec![classified_message("hello", "user.text")]);
    let original = serde_json::to_value(&prompt.input)?;
    let metadata = turn_metadata(&harness, /*turn_id*/ None);
    // No policy or recovery checkpoint is supplied: the field capability itself
    // must select the no-redirect transport.
    let result = client_session
        .stream_unguarded_for_test(
            &prompt,
            &harness.model_info,
            &harness.session_telemetry,
            harness.effort.clone(),
            harness.summary,
            /*service_tier*/ None,
            &metadata,
            &InferenceTraceContext::disabled(),
        )
        .await;
    let error = match result {
        Err(error) => error,
        Ok(_) => anyhow::bail!("a bound receiver must not redirect the request"),
    };
    assert!(error.to_string().contains("307"), "{error}");
    let received = receiver
        .received_requests()
        .await
        .context("receiver requests")?;
    assert_eq!(received.len(), 1);
    let body: serde_json::Value = serde_json::from_slice(&received[0].body)?;
    assert_eq!(
        body["input"][0]["internal_chat_message_metadata_passthrough"],
        json!({"content_item_kinds": ["user.text"]})
    );
    assert!(
        other_endpoint
            .received_requests()
            .await
            .context("redirect destination requests")?
            .is_empty()
    );
    assert_eq!(serde_json::to_value(&prompt.input)?, original);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn content_item_kinds_websocket_filters_initial_and_incremental() -> anyhow::Result<()> {
    skip_if_no_network!(Ok(()));

    let server = start_websocket_server(vec![vec![
        vec![ev_response_created("resp-1"), ev_completed("resp-1")],
        vec![ev_response_created("resp-2"), ev_completed("resp-2")],
    ]])
    .await;
    let mut provider = websocket_provider(&server);
    let authority = server
        .uri()
        .strip_prefix("ws://")
        .context("WebSocket URI")?;
    let endpoint = format!("http://{authority}/v1");
    provider.base_url = Some(endpoint.clone());
    provider.content_item_kinds_capability = Some(ContentItemKindsCapability { endpoint });
    assert_eq!(provider.validate(), Ok(()));
    let harness = websocket_harness_with_provider_options(
        provider,
        /*runtime_metrics_enabled*/ false,
        /*concurrent_reasoning_summaries_enabled*/ false,
        &[Feature::ContentItemKinds],
    )
    .await;
    let first = classified_message("hello", "user.text");
    let second = classified_message("second", "user.followup");
    let first_prompt = prompt_with_input(vec![first.clone()]);
    let second_prompt = prompt_with_input(vec![first, second]);
    let durable = serde_json::to_value(&second_prompt.input)?;
    let mut client_session = harness.client.new_session();
    stream_until_complete_with_model_info(
        &mut client_session,
        &harness,
        &first_prompt,
        &harness.model_info,
        "resp-1",
    )
    .await;
    stream_until_complete_with_model_info(
        &mut client_session,
        &harness,
        &second_prompt,
        &harness.model_info,
        "resp-2",
    )
    .await;

    assert_eq!(server.handshakes().len(), 1);
    let connection = server.single_connection();
    assert_eq!(connection.len(), 2);
    let first = connection[0].body_json();
    let second = connection[1].body_json();
    assert_eq!(first["type"], "response.create");
    assert_eq!(first["input"].as_array().map(Vec::len), Some(1));
    assert_eq!(
        first["input"][0]["internal_chat_message_metadata_passthrough"],
        json!({"content_item_kinds": ["user.text"]})
    );
    assert_eq!(second["previous_response_id"], "resp-1");
    assert_eq!(second["input"].as_array().map(Vec::len), Some(1));
    assert_eq!(
        second["input"][0]["internal_chat_message_metadata_passthrough"],
        json!({"content_item_kinds": ["user.followup"]})
    );
    assert_eq!(serde_json::to_value(&second_prompt.input)?, durable);
    server.shutdown().await;
    Ok(())
}
