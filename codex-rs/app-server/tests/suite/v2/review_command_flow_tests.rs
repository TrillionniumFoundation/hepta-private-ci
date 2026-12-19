use anyhow::Result;
use app_test_support::TestAppServer;
use codex_app_server_protocol::ClientRequest;
use codex_app_server_protocol::CommandExecutionStatus;
use codex_app_server_protocol::ItemCompletedNotification;
use codex_app_server_protocol::ItemStartedNotification;
use codex_app_server_protocol::JSONRPCMessage;
use codex_app_server_protocol::ReviewDelivery;
use codex_app_server_protocol::ReviewStartParams;
use codex_app_server_protocol::ReviewStartResponse;
use codex_app_server_protocol::ReviewTarget;
use codex_app_server_protocol::ThreadItem;
use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnItemsView;
use codex_app_server_protocol::TurnStatus;
use codex_app_server_protocol::UserInput;
use core_test_support::responses;
use pretty_assertions::assert_eq;
use serde_json::json;
use tempfile::TempDir;
use tokio::time::timeout;

use super::DEFAULT_READ_TIMEOUT;
use super::create_config_toml;
use super::start_default_thread;

#[tokio::test]
async fn review_start_command_item_tracks_parent_turn_and_completion() -> Result<()> {
    let call_id = "review-command-call-1";
    let output_marker = "review-command-ok";
    let review_instructions = "Run the diagnostic command and summarize the result.";
    let review_text = "Review command finished.";
    let review_payload = json!({
        "findings": [],
        "overall_correctness": "patch is correct",
        "overall_explanation": review_text,
        "overall_confidence_score": 1.0
    })
    .to_string();
    let server = responses::start_mock_server().await;
    let response_mock = responses::mount_sse_sequence(
        &server,
        vec![
            responses::sse(vec![
                responses::ev_response_created("review-command-response"),
                responses::ev_function_call(
                    call_id,
                    "exec_command",
                    &json!({
                        "cmd": format!("echo {output_marker}"),
                        "login": false,
                        "yield_time_ms": 5000
                    })
                    .to_string(),
                ),
                responses::ev_completed("review-command-response"),
            ]),
            responses::sse(vec![
                responses::ev_response_created("review-result-response"),
                responses::ev_assistant_message("review-result-message", &review_payload),
                responses::ev_completed("review-result-response"),
            ]),
        ],
    )
    .await;

    let codex_home = TempDir::new()?;
    create_config_toml(codex_home.path(), &server.uri())?;
    // Windows without a sandbox backend rejects unmatched commands under
    // read-only/never. Explicitly permit this fixture's diagnostic command.
    let rules_dir = codex_home.path().join("rules");
    std::fs::create_dir_all(&rules_dir)?;
    std::fs::write(
        rules_dir.join("default.rules"),
        format!(r#"prefix_rule(pattern=["echo", "{output_marker}"], decision="allow")"#),
    )?;
    let mut mcp = TestAppServer::builder()
        .with_codex_home(codex_home.path())
        .build_initialized()
        .await?;
    let thread_id = start_default_thread(&mut mcp).await?;
    let ReviewStartResponse {
        turn,
        review_thread_id,
    } = mcp
        .request(|request_id| ClientRequest::ReviewStart {
            request_id,
            params: ReviewStartParams {
                thread_id: thread_id.clone(),
                delivery: Some(ReviewDelivery::Inline),
                target: ReviewTarget::Custom {
                    instructions: review_instructions.to_string(),
                },
            },
        })
        .await?;
    let turn_id = turn.id.clone();
    assert_eq!(
        (review_thread_id, turn.status, turn.items_view),
        (
            thread_id.clone(),
            TurnStatus::InProgress,
            TurnItemsView::NotLoaded
        )
    );
    assert_eq!(
        turn.items,
        vec![ThreadItem::UserMessage {
            id: turn_id.clone(),
            client_id: None,
            content: vec![UserInput::Text {
                text: review_instructions.to_string(),
                text_elements: Vec::new(),
            }],
        }]
    );

    let mut lifecycle = Vec::new();
    let deadline = tokio::time::Instant::now() + DEFAULT_READ_TIMEOUT;
    loop {
        let remaining = deadline.saturating_duration_since(tokio::time::Instant::now());
        let message = timeout(remaining, mcp.read_next_message()).await??;
        let JSONRPCMessage::Notification(notification) = message else {
            continue;
        };
        match notification.method.as_str() {
            "item/started" => {
                let started: ItemStartedNotification =
                    serde_json::from_value(notification.params.expect("params must be present"))?;
                if let ThreadItem::CommandExecution { id, status, .. } = started.item {
                    assert_eq!(
                        (started.thread_id, started.turn_id, id, status),
                        (
                            thread_id.clone(),
                            turn_id.clone(),
                            call_id.to_string(),
                            CommandExecutionStatus::InProgress,
                        )
                    );
                    assert!(lifecycle.is_empty());
                    lifecycle.push("command-started");
                }
            }
            "item/completed" => {
                let completed: ItemCompletedNotification =
                    serde_json::from_value(notification.params.expect("params must be present"))?;
                match completed.item {
                    ThreadItem::CommandExecution {
                        id,
                        status,
                        aggregated_output,
                        exit_code,
                        ..
                    } => {
                        assert_eq!(
                            (
                                completed.thread_id,
                                completed.turn_id,
                                id,
                                status,
                                exit_code,
                                aggregated_output.as_deref().map(str::trim),
                            ),
                            (
                                thread_id.clone(),
                                turn_id.clone(),
                                call_id.to_string(),
                                CommandExecutionStatus::Completed,
                                Some(0),
                                Some(output_marker),
                            )
                        );
                        assert_eq!(lifecycle, vec!["command-started"]);
                        lifecycle.push("command-completed");
                    }
                    ThreadItem::ExitedReviewMode { review, .. } => {
                        assert_eq!(
                            (completed.thread_id, completed.turn_id, review),
                            (thread_id.clone(), turn_id.clone(), review_text.to_string())
                        );
                        assert_eq!(lifecycle, vec!["command-started", "command-completed"]);
                        lifecycle.push("review-completed");
                    }
                    _ => {}
                }
            }
            "turn/completed" => {
                let completed: TurnCompletedNotification =
                    serde_json::from_value(notification.params.expect("params must be present"))?;
                assert_eq!(
                    (
                        completed.thread_id,
                        completed.turn.id,
                        completed.turn.status,
                        completed.turn.error,
                    ),
                    (
                        thread_id.clone(),
                        turn_id.clone(),
                        TurnStatus::Completed,
                        None
                    )
                );
                break;
            }
            _ => {}
        }
    }
    assert_eq!(
        lifecycle,
        vec!["command-started", "command-completed", "review-completed"]
    );
    let requests = response_mock.requests();
    assert_eq!(requests.len(), 2);
    let command_output = requests[1]
        .function_call_output_text(call_id)
        .expect("the review continuation must contain this command's output");
    assert!(command_output.contains(output_marker));

    Ok(())
}
