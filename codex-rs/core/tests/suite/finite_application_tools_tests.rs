use std::collections::BTreeSet;
use std::time::Duration;

use anyhow::Context;
use anyhow::Result;
use codex_core::StartThreadOptions;
use codex_core::TurnInputRequest;
use codex_features::Feature;
use codex_protocol::dynamic_tools::DynamicToolCallOutputContentItem;
use codex_protocol::dynamic_tools::DynamicToolFunctionSpec;
use codex_protocol::dynamic_tools::DynamicToolResponse;
use codex_protocol::dynamic_tools::DynamicToolSpec;
use codex_protocol::items::DynamicToolCallItem;
use codex_protocol::items::DynamicToolCallStatus;
use codex_protocol::items::TurnItem;
use codex_protocol::openai_models::ToolMode;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::Op;
use codex_protocol::user_input::UserInput;
use core_test_support::responses::ev_assistant_message;
use core_test_support::responses::ev_completed;
use core_test_support::responses::ev_function_call;
use core_test_support::responses::ev_response_created;
use core_test_support::responses::mount_sse_sequence;
use core_test_support::responses::sse;
use core_test_support::responses::start_mock_server;
use core_test_support::skip_if_no_network;
use core_test_support::test_codex::test_codex;
use core_test_support::wait_for_event_match;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn finite_tools_are_advertised_and_dispatched_through_a_real_session() -> Result<()> {
    skip_if_no_network!(Ok(()));

    tokio::time::timeout(Duration::from_secs(/*secs*/ 30), async {
        let server = start_mock_server().await;
        let call_id = "finite-notes-call";
        let arguments = json!({"section": "tasks"});
        let mock = mount_sse_sequence(
            &server,
            vec![
                sse(vec![
                    ev_response_created("finite-first"),
                    ev_function_call(call_id, "hepta_notes_state", &arguments.to_string()),
                    ev_completed("finite-first"),
                ]),
                sse(vec![
                    ev_response_created("finite-followup"),
                    ev_assistant_message("finite-answer", "The notes tool completed."),
                    ev_completed("finite-followup"),
                ]),
            ],
        )
        .await;
        let mut builder = test_codex()
            .with_model_info_override("gpt-5.4", |model| {
                model.tool_mode = Some(ToolMode::CodeModeOnly);
                model.supports_search_tool = true;
                model.experimental_supported_tools =
                    vec!["send_user_message_async".into(), "test_sync_tool".into()];
            })
            .with_config(|config| {
                for feature in [
                    Feature::HeptaFiniteApplicationTools,
                    Feature::ShellTool,
                    Feature::UnifiedExec,
                    Feature::Plugins,
                    Feature::Apps,
                    Feature::CodeMode,
                    Feature::CodeModeOnly,
                    Feature::CurrentTimeReminder,
                    Feature::ViewImage,
                ] {
                    config.features.enable(feature).unwrap_or_else(|error| {
                        panic!("finite integration feature override: {error}")
                    });
                }
                config.update_plan_enabled = true;
            });
        let test = builder.build_with_auto_env(&server).await?;
        let expected_names = [
            "hepta_notes_state",
            "hepta_notes_replace",
            "hepta_notes_status",
        ];
        let dynamic_tools = expected_names
            .iter()
            .map(|name| {
                DynamicToolSpec::Function(DynamicToolFunctionSpec {
                    name: (*name).to_string(),
                    description: format!("Finite application tool {name}"),
                    input_schema: json!({
                        "type": "object",
                        "properties": {"section": {"type": "string"}},
                        "required": ["section"],
                        "additionalProperties": false,
                    }),
                    defer_loading: false,
                })
            })
            .collect();
        let thread = test
            .thread_manager
            .start_thread(StartThreadOptions {
                dynamic_tools,
                ..StartThreadOptions::new(test.config.clone())
            })
            .await?
            .thread;
        thread
            .start_or_steer_turn(TurnInputRequest::user_input(vec![UserInput::Text {
                text: "Read the tasks section with hepta_notes_state.".to_string(),
                text_elements: Vec::new(),
            }]))
            .await?;

        let started = wait_for_event_match(&thread, |event| match event {
            EventMsg::ItemStarted(event) => match &event.item {
                TurnItem::DynamicToolCall(call) => Some(call.clone()),
                _ => None,
            },
            _ => None,
        })
        .await;
        assert_eq!(
            started,
            DynamicToolCallItem {
                id: call_id.to_string(),
                namespace: None,
                tool: "hepta_notes_state".to_string(),
                arguments: arguments.clone(),
                status: DynamicToolCallStatus::InProgress,
                content_items: None,
                success: None,
                error: None,
                duration: None,
            }
        );

        let content_items = vec![DynamicToolCallOutputContentItem::InputText {
            text: "Tasks: finish the ordinary integration check.".to_string(),
        }];
        thread
            .submit(Op::DynamicToolResponse {
                id: started.id,
                response: DynamicToolResponse {
                    content_items: content_items.clone(),
                    success: true,
                },
            })
            .await?;
        let completed = wait_for_event_match(&thread, |event| match event {
            EventMsg::ItemCompleted(event) => match &event.item {
                TurnItem::DynamicToolCall(call) => Some(call.clone()),
                _ => None,
            },
            _ => None,
        })
        .await;
        assert!(completed.duration.is_some());
        assert_eq!(
            completed,
            DynamicToolCallItem {
                id: call_id.to_string(),
                namespace: None,
                tool: "hepta_notes_state".to_string(),
                arguments,
                status: DynamicToolCallStatus::Completed,
                content_items: Some(content_items),
                success: Some(true),
                error: None,
                duration: completed.duration,
            }
        );
        let turn = wait_for_event_match(&thread, |event| match event {
            EventMsg::TurnComplete(turn) => Some(turn.clone()),
            _ => None,
        })
        .await;
        assert_eq!(turn.error, None);

        let requests = mock.requests();
        assert_eq!(requests.len(), 2);
        for request in &requests {
            let body = request.body_json();
            let tools = body["tools"].as_array().context("outgoing tool catalog")?;
            assert_eq!(tools.len(), expected_names.len());
            let names = tools
                .iter()
                .map(|tool| {
                    assert_eq!(tool["type"], json!("function"));
                    tool["name"].as_str().context("finite function name")
                })
                .collect::<Result<BTreeSet<_>>>()?;
            assert_eq!(names, expected_names.into_iter().collect::<BTreeSet<_>>());
        }
        assert_eq!(
            requests[1].function_call_output(call_id)["output"],
            json!("Tasks: finish the ordinary integration check.")
        );
        Ok(())
    })
    .await
    .context("finite application tools integration exceeded 30 seconds")?
}
