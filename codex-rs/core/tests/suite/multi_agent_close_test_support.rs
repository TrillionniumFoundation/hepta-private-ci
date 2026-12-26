use std::sync::Arc;
use std::time::Duration;

use anyhow::Context;
use anyhow::Result;
use codex_core::CodexThread;
use codex_core::ThreadManager;
use codex_core::TurnInputRequest;
use codex_features::Feature;
use codex_protocol::ThreadId;
use codex_protocol::openai_models::ToolMode;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::MultiAgentVersion;
use codex_protocol::user_input::UserInput;
use core_test_support::responses::ResponseMock;
use core_test_support::responses::ev_assistant_message;
use core_test_support::responses::ev_completed;
use core_test_support::responses::ev_function_call_with_namespace;
use core_test_support::responses::ev_response_created;
use core_test_support::responses::mount_sse_once_match;
use core_test_support::responses::sse;
use core_test_support::test_codex::TestCodexBuilder;
use core_test_support::test_codex::test_codex;
use core_test_support::wait_for_event_match;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

pub(super) const TEST_TIMEOUT: Duration = Duration::from_secs(/*secs*/ 60);

pub(super) fn agent_builder() -> TestCodexBuilder {
    test_codex()
        .with_model_info_override("gpt-5.4", |model| {
            model.multi_agent_version = Some(MultiAgentVersion::V1);
            model.tool_mode = Some(ToolMode::Direct);
            model.supports_search_tool = false;
        })
        .with_config(|config| {
            for feature in [Feature::Collab, Feature::Sqlite] {
                config.features.enable(feature).unwrap_or_else(|error| {
                    panic!("agent close integration feature override: {error}")
                });
            }
            for feature in [Feature::MultiAgentV2, Feature::HeptaFiniteApplicationTools] {
                config.features.disable(feature).unwrap_or_else(|error| {
                    panic!("agent close integration feature override: {error}")
                });
            }
            config.agent_max_depth = 3;
            config.agent_max_threads = Some(4);
            config.ephemeral = false;
        })
}

fn request_body(request: &wiremock::Request) -> Option<Value> {
    let compressed = request
        .headers
        .get("content-encoding")
        .and_then(|value| value.to_str().ok())
        .is_some_and(|value| {
            value
                .split(',')
                .any(|encoding| encoding.trim().eq_ignore_ascii_case("zstd"))
        });
    let body = if compressed {
        zstd::stream::decode_all(std::io::Cursor::new(&request.body)).ok()?
    } else {
        request.body.clone()
    };
    serde_json::from_slice(&body).ok()
}

fn has_output(body: &Value, call_id: &str) -> bool {
    body["input"].as_array().is_some_and(|input| {
        input
            .iter()
            .any(|item| item["type"] == "function_call_output" && item["call_id"] == call_id)
    })
}

async fn completed_turn(thread: &CodexThread) {
    let turn = wait_for_event_match(thread, |event| match event {
        EventMsg::TurnComplete(turn) => Some(turn.clone()),
        _ => None,
    })
    .await;
    assert_eq!(turn.error, None);
}

async fn submit_turn(thread: &CodexThread, prompt: &str) -> Result<()> {
    thread
        .start_or_steer_turn(TurnInputRequest::user_input(vec![UserInput::Text {
            text: prompt.to_string(),
            text_elements: Vec::new(),
        }]))
        .await?;
    Ok(())
}

pub(super) async fn start_tool_turn(
    server: &wiremock::MockServer,
    thread: &CodexThread,
    call_id: &str,
    name: &str,
    arguments: Value,
) -> Result<ResponseMock> {
    let thread_id = thread.session_configured().thread_id;
    let prompt = format!("Execute the agent lifecycle fixture operation {call_id}.");
    let first_id = format!("{call_id}-first");
    let expected_prompt = prompt.clone();
    let first_call = call_id.to_string();
    mount_sse_once_match(
        server,
        move |request: &wiremock::Request| {
            request_body(request).is_some_and(|body| {
                body["client_metadata"]["thread_id"] == json!(thread_id)
                    && body.to_string().contains(&expected_prompt)
                    && !has_output(&body, &first_call)
            })
        },
        sse(vec![
            ev_response_created(&first_id),
            ev_function_call_with_namespace(
                call_id,
                "multi_agent_v1",
                name,
                &arguments.to_string(),
            ),
            ev_completed(&first_id),
        ]),
    )
    .await;
    let second_id = format!("{call_id}-second");
    let second_call = call_id.to_string();
    let observed = mount_sse_once_match(
        server,
        move |request: &wiremock::Request| {
            request_body(request).is_some_and(|body| {
                body["client_metadata"]["thread_id"] == json!(thread_id)
                    && has_output(&body, &second_call)
            })
        },
        sse(vec![
            ev_response_created(&second_id),
            ev_assistant_message(&second_id, "Agent operation observed."),
            ev_completed(&second_id),
        ]),
    )
    .await;
    submit_turn(thread, &prompt).await?;
    Ok(observed)
}

pub(super) async fn finish_tool_turn(
    thread: &CodexThread,
    observed: &ResponseMock,
    call_id: &str,
) -> Result<String> {
    completed_turn(thread).await;
    observed
        .function_call_output_text(call_id)
        .context("the real tool output must reach the next model request")
}

pub(super) async fn spawn_child(
    server: &wiremock::MockServer,
    manager: &ThreadManager,
    parent: &CodexThread,
    call_id: &str,
) -> Result<(ThreadId, Arc<CodexThread>)> {
    let parent_id = parent.session_configured().thread_id;
    let task = format!("Complete the initial ordinary child task {call_id}.");
    let expected_task = task.clone();
    let response_id = format!("{call_id}-child");
    mount_sse_once_match(
        server,
        move |request: &wiremock::Request| {
            request_body(request).is_some_and(|body| {
                body["client_metadata"]["x-codex-parent-thread-id"] == json!(parent_id)
                    && body.to_string().contains(&expected_task)
            })
        },
        sse(vec![
            ev_response_created(&response_id),
            ev_assistant_message(&response_id, "Child task completed."),
            ev_completed(&response_id),
        ]),
    )
    .await;
    let observed = start_tool_turn(
        server,
        parent,
        call_id,
        "spawn_agent",
        json!({"message": task, "model": "gpt-5.4", "fork_context": false}),
    )
    .await?;
    let output = finish_tool_turn(parent, &observed, call_id).await?;
    let output: Value = serde_json::from_str(&output)?;
    let child_id = ThreadId::from_string(
        output["agent_id"]
            .as_str()
            .context("spawn_agent must return its actual child id")?,
    )?;
    let child = manager.get_thread(child_id).await?;
    completed_turn(&child).await;
    child.flush_rollout().await?;
    Ok((child_id, child))
}

pub(super) async fn ordinary_turn(
    server: &wiremock::MockServer,
    thread: &CodexThread,
    prompt: &str,
) -> Result<()> {
    let thread_id = thread.session_configured().thread_id;
    let expected_prompt = prompt.to_string();
    mount_sse_once_match(
        server,
        move |request: &wiremock::Request| {
            request_body(request).is_some_and(|body| {
                body["client_metadata"]["thread_id"] == json!(thread_id)
                    && body.to_string().contains(&expected_prompt)
            })
        },
        sse(vec![
            ev_response_created(prompt),
            ev_assistant_message(prompt, "The retained runtime handled this request."),
            ev_completed(prompt),
        ]),
    )
    .await;
    submit_turn(thread, prompt).await?;
    completed_turn(thread).await;
    Ok(())
}
