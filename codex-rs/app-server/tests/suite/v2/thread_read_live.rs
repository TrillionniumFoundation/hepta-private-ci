use anyhow::Result;
use app_test_support::MockResponsesConfig;
use app_test_support::TestAppServer;
use codex_app_server_protocol::JSONRPCError;
use codex_app_server_protocol::RequestId;
use codex_app_server_protocol::ThreadItem;
use codex_app_server_protocol::ThreadReadLiveParams;
use codex_app_server_protocol::ThreadReadLiveResponse;
use codex_app_server_protocol::ThreadReadParams;
use codex_app_server_protocol::ThreadStartParams;
use codex_app_server_protocol::ThreadStartResponse;
use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::TurnStartResponse;
use codex_app_server_protocol::TurnStatus;
use codex_app_server_protocol::UserInput;
use core_test_support::responses;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::time::timeout;

#[cfg(windows)]
const READ_TIMEOUT: std::time::Duration = std::time::Duration::from_secs(25);
#[cfg(not(windows))]
const READ_TIMEOUT: std::time::Duration = std::time::Duration::from_secs(10);

#[tokio::test]
async fn live_read_preserves_the_same_ephemeral_session_without_materialization() -> Result<()> {
    let server = responses::start_mock_server().await;
    let response_mock = responses::mount_sse_once(
        &server,
        responses::sse(vec![
            responses::ev_response_created("response:original"),
            responses::ev_assistant_message("message:original", "the actual retained answer"),
            responses::ev_completed("response:original"),
        ]),
    )
    .await;
    let codex_home = TempDir::new()?;
    MockResponsesConfig::new(&server.uri()).write(codex_home.path())?;
    let mut app = TestAppServer::builder()
        .with_codex_home(codex_home.path())
        .build_initialized()
        .await?;
    let start_id = app
        .send_thread_start_request_with_auto_env(ThreadStartParams {
            model: Some("mock-model".to_string()),
            ephemeral: Some(true),
            ..Default::default()
        })
        .await?;
    let ThreadStartResponse { thread, .. } =
        timeout(READ_TIMEOUT, app.read_response(start_id)).await??;
    assert!(thread.ephemeral);
    assert_eq!(thread.path, None);

    let empty_id = app
        .send_thread_read_live_request(ThreadReadLiveParams {
            thread_id: thread.id.clone(),
            session_id: thread.session_id.clone(),
        })
        .await?;
    let empty: ThreadReadLiveResponse =
        timeout(READ_TIMEOUT, app.read_response(empty_id)).await??;
    assert_eq!(empty.thread.turns, Vec::new());

    let input = vec![UserInput::Text {
        text: "the original submitted input".to_string(),
        text_elements: Vec::new(),
    }];
    let start_turn_id = app
        .send_turn_start_request(TurnStartParams {
            thread_id: thread.id.clone(),
            client_user_message_id: Some("client:original".to_string()),
            input: input.clone(),
            ..Default::default()
        })
        .await?;
    let started: TurnStartResponse =
        timeout(READ_TIMEOUT, app.read_response(start_turn_id)).await??;
    let terminal = timeout(
        READ_TIMEOUT,
        app.read_stream_until_notification_message("turn/completed"),
    )
    .await??;
    let terminal: TurnCompletedNotification =
        serde_json::from_value(terminal.params.expect("terminal notification params"))?;
    assert_eq!(terminal.thread_id, thread.id);
    assert_eq!(terminal.turn.id, started.turn.id);
    assert_eq!(terminal.turn.status, TurnStatus::Completed);

    let read_id = app
        .send_thread_read_live_request(ThreadReadLiveParams {
            thread_id: thread.id.clone(),
            session_id: thread.session_id.clone(),
        })
        .await?;
    let observed: ThreadReadLiveResponse =
        timeout(READ_TIMEOUT, app.read_response(read_id)).await??;
    assert_eq!(observed.thread.id, thread.id);
    assert_eq!(observed.thread.session_id, thread.session_id);
    assert!(observed.thread.ephemeral);
    assert_eq!(observed.thread.path, None);
    assert_eq!(observed.thread.turns.len(), 1);
    let turn = &observed.thread.turns[0];
    assert_eq!(turn.id, started.turn.id);
    assert_eq!(turn.status, TurnStatus::Completed);
    assert!(turn.items.iter().any(|item| matches!(
        item,
        ThreadItem::UserMessage { client_id: Some(id), content, .. }
            if id == "client:original" && content == &input
    )));
    assert!(turn.items.iter().any(|item| matches!(
        item,
        ThreadItem::AgentMessage { text, .. } if text == "the actual retained answer"
    )));
    let repeated_id = app
        .send_thread_read_live_request(ThreadReadLiveParams {
            thread_id: thread.id.clone(),
            session_id: thread.session_id.clone(),
        })
        .await?;
    let repeated: ThreadReadLiveResponse =
        timeout(READ_TIMEOUT, app.read_response(repeated_id)).await??;
    assert_eq!(repeated.thread.turns, observed.thread.turns);
    assert_eq!(response_mock.requests().len(), 1);

    let legacy_id = app
        .send_thread_read_request(ThreadReadParams {
            thread_id: thread.id.clone(),
            include_turns: true,
        })
        .await?;
    let legacy_error: JSONRPCError = timeout(
        READ_TIMEOUT,
        app.read_stream_until_error_message(RequestId::Integer(legacy_id)),
    )
    .await??;
    assert_eq!(
        legacy_error.error.message,
        "ephemeral threads do not support includeTurns"
    );

    let wrong_session = app
        .send_thread_read_live_request(ThreadReadLiveParams {
            thread_id: thread.id.clone(),
            session_id: "a different runtime session".to_string(),
        })
        .await?;
    let mismatch: JSONRPCError = timeout(
        READ_TIMEOUT,
        app.read_stream_until_error_message(RequestId::Integer(wrong_session)),
    )
    .await??;
    assert_eq!(mismatch.error.message, "live thread session does not match");

    let unknown_id = app
        .send_thread_read_live_request(ThreadReadLiveParams {
            thread_id: uuid::Uuid::new_v4().to_string(),
            session_id: thread.session_id.clone(),
        })
        .await?;
    let unknown: JSONRPCError = timeout(
        READ_TIMEOUT,
        app.read_stream_until_error_message(RequestId::Integer(unknown_id)),
    )
    .await??;
    assert_eq!(unknown.error.message, "live thread is not loaded");

    assert!(
        timeout(READ_TIMEOUT, app.shutdown_gracefully())
            .await??
            .success()
    );
    let mut reopened = TestAppServer::builder()
        .with_codex_home(codex_home.path())
        .build_initialized()
        .await?;
    let cold_id = reopened
        .send_thread_read_live_request(ThreadReadLiveParams {
            thread_id: thread.id,
            session_id: thread.session_id,
        })
        .await?;
    let cold: JSONRPCError = timeout(
        READ_TIMEOUT,
        reopened.read_stream_until_error_message(RequestId::Integer(cold_id)),
    )
    .await??;
    assert_eq!(cold.error.message, "live thread is not loaded");
    assert_eq!(response_mock.requests().len(), 1);
    Ok(())
}

#[tokio::test]
async fn live_read_rejects_a_loaded_persistent_thread() -> Result<()> {
    let server = responses::start_mock_server().await;
    let codex_home = TempDir::new()?;
    MockResponsesConfig::new(&server.uri()).write(codex_home.path())?;
    let mut app = TestAppServer::builder()
        .with_codex_home(codex_home.path())
        .build_initialized()
        .await?;
    let start_id = app
        .send_thread_start_request_with_auto_env(ThreadStartParams {
            model: Some("mock-model".to_string()),
            ..Default::default()
        })
        .await?;
    let ThreadStartResponse { thread, .. } =
        timeout(READ_TIMEOUT, app.read_response(start_id)).await??;
    assert!(!thread.ephemeral);
    let read_id = app
        .send_thread_read_live_request(ThreadReadLiveParams {
            thread_id: thread.id,
            session_id: thread.session_id,
        })
        .await?;
    let refusal: JSONRPCError = timeout(
        READ_TIMEOUT,
        app.read_stream_until_error_message(RequestId::Integer(read_id)),
    )
    .await??;
    assert_eq!(
        refusal.error.message,
        "thread/readLive requires an ephemeral thread"
    );
    Ok(())
}
