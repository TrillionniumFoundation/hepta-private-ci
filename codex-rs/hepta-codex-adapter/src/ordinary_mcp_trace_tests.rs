use super::*;
use codex_app_server_client::RemoteAppServerConnectArgs;
use codex_app_server_client::RemoteAppServerEndpoint;
use codex_app_server_protocol::ItemCompletedNotification;
use codex_app_server_protocol::ItemStartedNotification;
use codex_app_server_protocol::McpToolCallResult;
use codex_app_server_protocol::McpToolCallStatus;
use codex_app_server_protocol::ThreadStartParams;
use codex_app_server_protocol::Turn;
use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnItemsView;
use codex_app_server_protocol::UserInput;
use futures::SinkExt;
use futures::StreamExt;
use serde_json::Value;
use tokio::net::TcpListener;
use tokio::net::TcpStream;
use tokio::sync::oneshot;
use tokio_tungstenite::WebSocketStream;
use tokio_tungstenite::accept_async;
use tokio_tungstenite::tungstenite::Message;

const VERSION: &str = "1.2.3";
const HOME: &str = "/tmp/hepta-agent-home";
const CONNECTION: u64 = 17;
const PEER_DEADLINE: Duration = Duration::from_secs(15);

pub(super) fn params() -> TurnStartParams {
    TurnStartParams {
        thread_id: "thread:test".into(),
        client_user_message_id: Some("request:test".into()),
        input: vec![UserInput::Text {
            text: "authorized visible input".into(),
            text_elements: Vec::new(),
        }],
        environments: Some(Vec::new()),
        ..Default::default()
    }
}

fn thread_response() -> ThreadStartResponse {
    let cwd = std::env::current_dir().unwrap();
    serde_json::from_value(json!({
        "thread": {"id":"thread:test","sessionId":"session:test","preview":"","ephemeral":true,
        "modelProvider":"fixture","createdAt":1,"updatedAt":2,"status":{"type":"idle"},
        "cwd":cwd,"cliVersion":"test","source":"appServer","turns":[]},
        "model":"fixture","modelProvider":"fixture","cwd":cwd,"approvalPolicy":"never",
        "approvalsReviewer":"user","sandbox":{"type":"readOnly","networkAccess":false},"reasoningEffort":null
    })).unwrap()
}

pub(super) fn thread_observation() -> RemoteAppServerObservedResponse<ThreadStartResponse> {
    RemoteAppServerObservedResponse::from_test_response(
        thread_response(),
        "thread/start".into(),
        RequestId::Integer(1),
        CONNECTION,
        Some(VERSION.into()),
        Some(HOME.into()),
    )
}

pub(super) fn scope() -> OrdinaryMcpTraceScopeV1 {
    OrdinaryMcpTraceScopeV1 {
        maximum_request_bytes: 64 * 1024,
        maximum_calls: 4,
        maximum_capture_bytes: 64 * 1024,
        maximum_duration: Duration::from_secs(30),
    }
}

pub(super) fn intent(params: &TurnStartParams, connection: u64) -> CodexOperationIntent {
    let mut intent = crate::tests::product_intent();
    intent.payload_digest = Digest32::of_bytes(&serde_json::to_vec(params).unwrap());
    intent.lease_payload_digest = intent.payload_digest;
    intent.deadline_ms = now_ms().unwrap() + 60_000;
    let binding = intent.app_server_binding.as_mut().unwrap();
    binding.user_input_digest = Digest32::of_bytes(&serde_json::to_vec(&params.input).unwrap());
    binding.connection_id = connection;
    intent
}

pub(super) fn frozen() -> OrdinaryMcpTraceCaptureV1 {
    let params = params();
    OrdinaryMcpTraceCaptureV1::freeze(
        scope(),
        intent(&params, CONNECTION),
        &thread_observation(),
        params,
        RequestId::Integer(2),
        OrdinaryMcpTraceRevocationV1::default(),
    )
    .unwrap()
}

// Synthetic state controls only; public dispatch provenance is covered by the
// real socket tests below and by the separate HTTP MCP integration in the host.
fn observing() -> OrdinaryMcpTraceCaptureV1 {
    let mut capture = frozen();
    capture.params = None;
    capture.turn_id = Some(StableId::new("turn:test").unwrap());
    capture.phase = Phase::Observing;
    capture
}

pub(super) fn observed(notification: ServerNotification) -> RemoteAppServerObservedEvent {
    RemoteAppServerObservedEvent::from_test_event(
        AppServerEvent::ServerNotification(Box::new(notification)),
        CONNECTION,
        Some(VERSION.into()),
        Some(HOME.into()),
    )
}

fn item(status: McpToolCallStatus) -> ThreadItem {
    ThreadItem::McpToolCall {
        id: "call:test".into(),
        server: "files".into(),
        tool: "read".into(),
        status,
        arguments: json!({"path":"README.md"}),
        app_context: None,
        mcp_app_resource_uri: Some("excluded-uri".into()),
        plugin_id: None,
        read_only_hint: Some(true),
        result: Some(Box::new(McpToolCallResult {
            content: vec![json!({"type":"text","text":"visible result"})],
            structured_content: Some(json!({"excluded":true})),
            meta: None,
        })),
        error: None,
        duration_ms: Some(10),
    }
}

pub(super) fn start() -> ServerNotification {
    ServerNotification::ItemStarted(ItemStartedNotification {
        item: item(McpToolCallStatus::InProgress),
        thread_id: "thread:test".into(),
        turn_id: "turn:test".into(),
        started_at_ms: 10,
    })
}

pub(super) fn complete() -> ServerNotification {
    ServerNotification::ItemCompleted(ItemCompletedNotification {
        item: item(McpToolCallStatus::Completed),
        thread_id: "thread:test".into(),
        turn_id: "turn:test".into(),
        completed_at_ms: 20,
    })
}

pub(super) fn terminal(status: TurnStatus) -> ServerNotification {
    ServerNotification::TurnCompleted(TurnCompletedNotification {
        thread_id: "thread:test".into(),
        turn: Turn {
            id: "turn:test".into(),
            items: Vec::new(),
            items_view: TurnItemsView::NotLoaded,
            error: None,
            status,
            started_at: None,
            completed_at: None,
            duration_ms: None,
        },
    })
}

#[test]
fn freeze_rejects_request_source_and_input_drift() {
    for change in 0..7 {
        let mut params = params();
        let mut intent = intent(&params, CONNECTION);
        let mut response = thread_response();
        match change {
            0 => params.thread_id = "different-thread".into(),
            1 => params.client_user_message_id = Some("different-message".into()),
            2 => params.input.clear(),
            3 => intent.payload_digest = Digest32::of_bytes(b"wrong-request"),
            4 => response.thread.session_id = "different-session".into(),
            5 => intent.app_server_binding.as_mut().unwrap().connection_id += 1,
            6 => intent.method_id = StableId::new("other-method").unwrap(),
            _ => unreachable!(),
        }
        let thread = RemoteAppServerObservedResponse::from_test_response(
            response,
            "thread/start".into(),
            RequestId::Integer(1),
            CONNECTION,
            Some(VERSION.into()),
            Some(HOME.into()),
        );
        assert!(
            OrdinaryMcpTraceCaptureV1::freeze(
                scope(),
                intent,
                &thread,
                params,
                RequestId::Integer(2),
                OrdinaryMcpTraceRevocationV1::default()
            )
            .is_err()
        );
    }
}

#[test]
fn source_terminal_statuses_remain_observations_without_authority() {
    for (status, expected) in [
        (TurnStatus::Completed, TerminalOutcome::Completed),
        (TurnStatus::Failed, TerminalOutcome::Failed),
        (TurnStatus::Interrupted, TerminalOutcome::Interrupted),
    ] {
        let mut capture = observing();
        capture.observe(&observed(start())).unwrap();
        let charged_start = capture.pairing.as_ref().unwrap().retained_charge();
        capture.observe(&observed(start())).unwrap();
        assert_eq!(
            capture.pairing.as_ref().unwrap().retained_charge(),
            charged_start
        );
        capture.observe(&observed(complete())).unwrap();
        let charged_complete = capture.pairing.as_ref().unwrap().retained_charge();
        capture.observe(&observed(complete())).unwrap();
        assert_eq!(
            capture.pairing.as_ref().unwrap().retained_charge(),
            charged_complete
        );
        capture.observe(&observed(terminal(status))).unwrap();
        let artifact = capture.finish().unwrap();
        assert_eq!(
            (
                artifact.call_count(),
                artifact.source_terminal(),
                artifact.authority()
            ),
            (1, expected, AuthorityPosture::DENY_ALL)
        );
        let payload: Value = serde_json::from_slice(artifact.payload()).unwrap();
        assert_eq!(
            payload["observedMcp"]["calls"][0]["outcome"]["resultText"],
            json!(["visible result"])
        );
        assert_eq!(
            payload["observedMcp"]["calls"][0]["outcome"]["resultFieldsOmitted"],
            true
        );
        assert!(!String::from_utf8_lossy(artifact.payload()).contains("excluded"));
        assert!(!String::from_utf8_lossy(artifact.payload()).contains("authorized visible input"));
    }
}

#[test]
fn matching_source_contradictions_reject_but_unrelated_turns_ignore() {
    let mut capture = observing();
    let mut unrelated = start();
    if let ServerNotification::ItemStarted(value) = &mut unrelated {
        value.turn_id = "other-turn".into();
        value.thread_id = "other-thread".into();
    }
    capture.observe(&observed(unrelated)).unwrap();
    capture
        .observe(&observed(terminal(TurnStatus::Completed)))
        .unwrap();
    assert_eq!(capture.finish().unwrap().call_count(), 0);
    let mut capture = observing();
    let mut contradiction = start();
    if let ServerNotification::ItemStarted(value) = &mut contradiction {
        value.thread_id = "wrong-thread".into();
    }
    assert!(capture.observe(&observed(contradiction)).is_err());
    assert!(capture.pairing.is_none());
    let mut capture = observing();
    let wrong_connection = RemoteAppServerObservedEvent::from_test_event(
        observed(start()).event().clone(),
        CONNECTION + 1,
        Some(VERSION.into()),
        Some(HOME.into()),
    );
    assert!(capture.observe(&wrong_connection).is_err());
}

#[test]
fn changed_replay_unpaired_completion_and_incomplete_end_are_irreversible() {
    for change in 0..4 {
        let mut capture = observing();
        capture.observe(&observed(start())).unwrap();
        let result = match change {
            0 => {
                let mut changed = start();
                if let ServerNotification::ItemStarted(value) = &mut changed {
                    value.started_at_ms += 1;
                }
                capture.observe(&observed(changed))
            }
            1 => {
                let mut changed = complete();
                if let ServerNotification::ItemCompleted(value) = &mut changed
                    && let ThreadItem::McpToolCall { arguments, .. } = &mut value.item
                {
                    *arguments = json!({"path":"other"});
                }
                capture.observe(&observed(changed))
            }
            2 => capture.observe(&observed(terminal(TurnStatus::Completed))),
            3 => {
                capture.observe(&observed(complete())).unwrap();
                let mut changed = complete();
                if let ServerNotification::ItemCompleted(value) = &mut changed {
                    value.completed_at_ms += 1;
                }
                capture.observe(&observed(changed))
            }
            _ => unreachable!(),
        };
        assert!(result.is_err());
        assert!(capture.pairing.is_none());
        assert!(
            capture
                .observe(&observed(terminal(TurnStatus::Completed)))
                .is_err()
        );
        assert!(capture.finish().is_err());
    }
    assert!(observing().observe(&observed(complete())).is_err());
}

#[test]
fn cancellation_revocation_expiry_and_stream_gap_block_late_export() {
    for change in 0..5 {
        let mut capture = observing();
        capture
            .observe(&observed(terminal(TurnStatus::Completed)))
            .unwrap();
        let expected = match change {
            0 => {
                capture.cancel();
                CaptureError::Cancelled
            }
            1 => {
                capture.revocation.clone().revoke();
                CaptureError::Revoked
            }
            2 => {
                capture.intent.deadline_ms = 0;
                CaptureError::Expired
            }
            3 => {
                capture.started = capture
                    .started
                    .checked_sub(Duration::from_secs(60))
                    .unwrap();
                CaptureError::Expired
            }
            4 => {
                capture.observation_gap();
                CaptureError::StreamLost
            }
            _ => unreachable!(),
        };
        assert_eq!(capture.finish().err(), Some(expected));
    }
    let mut capture = observing();
    let gap = RemoteAppServerObservedEvent::from_test_event(
        AppServerEvent::Lagged { skipped: 1 },
        CONNECTION,
        Some(VERSION.into()),
        Some(HOME.into()),
    );
    assert_eq!(capture.observe(&gap), Err(CaptureError::StreamLost));
    assert_eq!(
        capture.observe(&observed(terminal(TurnStatus::Completed))),
        Err(CaptureError::StreamLost)
    );
}

#[test]
fn complete_encoding_and_metadata_overhead_are_in_the_budget() {
    let mut small = scope();
    small.maximum_capture_bytes =
        HEADER_RESERVE + PAIRING_METADATA_BASE + small.maximum_calls * MAX_CALL_METADATA;
    let p = params();
    assert_eq!(
        OrdinaryMcpTraceCaptureV1::freeze(
            small,
            intent(&p, CONNECTION),
            &thread_observation(),
            p,
            RequestId::Integer(2),
            OrdinaryMcpTraceRevocationV1::default()
        )
        .err(),
        Some(CaptureError::BudgetExceeded)
    );
    let mut capture = observing();
    capture.observe(&observed(start())).unwrap();
    assert!(capture.pairing.as_ref().unwrap().retained_charge() > PAIRING_METADATA_BASE);
    capture.observe(&observed(complete())).unwrap();
    capture
        .observe(&observed(terminal(TurnStatus::Completed)))
        .unwrap();
    capture.scope.maximum_capture_bytes = 100;
    assert_eq!(capture.finish().err(), Some(CaptureError::BudgetExceeded));
    let p = params();
    let mut one_call = scope();
    one_call.maximum_calls = 1;
    let mut capture = OrdinaryMcpTraceCaptureV1::freeze(
        one_call,
        intent(&p, CONNECTION),
        &thread_observation(),
        p,
        RequestId::Integer(2),
        OrdinaryMcpTraceRevocationV1::default(),
    )
    .unwrap();
    capture.params = None;
    capture.turn_id = Some(StableId::new("turn:test").unwrap());
    capture.phase = Phase::Observing;
    capture.observe(&observed(start())).unwrap();
    let mut second = start();
    if let ServerNotification::ItemStarted(value) = &mut second
        && let ThreadItem::McpToolCall { id, .. } = &mut value.item
    {
        *id = "second-call".into();
    }
    assert_eq!(
        capture.observe(&observed(second)),
        Err(CaptureError::BudgetExceeded)
    );
    assert!(capture.pairing.is_none());
}

type Socket = WebSocketStream<TcpStream>;
async fn read_json(socket: &mut Socket) -> Option<Value> {
    loop {
        match tokio::time::timeout(PEER_DEADLINE, socket.next())
            .await
            .unwrap()?
        {
            Ok(Message::Text(text)) => return Some(serde_json::from_str(text.as_str()).unwrap()),
            Ok(Message::Ping(bytes)) => socket.send(Message::Pong(bytes)).await.unwrap(),
            Ok(Message::Close(_)) => return None,
            other => panic!("unexpected fixture message {other:?}"),
        }
    }
}

async fn reply(socket: &mut Socket, request: &Value, result: Value) {
    socket
        .send(Message::Text(
            json!({"id":request["id"],"result":result})
                .to_string()
                .into(),
        ))
        .await
        .unwrap();
}

// A real initialized RemoteAppServerClient, with no model/provider/tool process.
// The fixture holds any turn/start reply so the public future can be cancelled.
pub(super) struct TransportFixture {
    pub(super) client: RemoteAppServerClient,
    pub(super) thread: RemoteAppServerObservedResponse<ThreadStartResponse>,
    pub(super) seen: oneshot::Receiver<Value>,
    pub(super) release: oneshot::Sender<()>,
    pub(super) replied: oneshot::Receiver<()>,
    pub(super) peer: tokio::task::JoinHandle<usize>,
}

pub(super) async fn transport() -> TransportFixture {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("ws://{}", listener.local_addr().unwrap());
    let (seen_tx, seen_rx) = oneshot::channel();
    let (release_tx, release_rx) = oneshot::channel();
    let (replied_tx, replied_rx) = oneshot::channel();
    let peer = tokio::spawn(async move {
        let mut socket = accept_async(listener.accept().await.unwrap().0)
            .await
            .unwrap();
        let initialize = read_json(&mut socket).await.unwrap();
        assert_eq!(initialize["method"], "initialize");
        reply(
            &mut socket,
            &initialize,
            json!({"userAgent":"codex_cli_rs/1.2.3 (test)","codexHome":HOME}),
        )
        .await;
        assert_eq!(
            read_json(&mut socket).await.unwrap()["method"],
            "initialized"
        );
        let thread = read_json(&mut socket).await.unwrap();
        assert_eq!(thread["method"], "thread/start");
        reply(
            &mut socket,
            &thread,
            serde_json::to_value(thread_response()).unwrap(),
        )
        .await;
        let Some(request) = read_json(&mut socket).await else {
            return 0;
        };
        assert_eq!(request["method"], "turn/start");
        seen_tx.send(request.clone()).unwrap();
        tokio::time::timeout(PEER_DEADLINE, release_rx)
            .await
            .unwrap()
            .unwrap();
        reply(
            &mut socket,
            &request,
            json!({"turn":{"id":"turn:test","items":[],"status":"inProgress","error":null}}),
        )
        .await;
        replied_tx.send(()).unwrap();
        assert!(
            read_json(&mut socket).await.is_none(),
            "observer must not resend"
        );
        1
    });
    let client = RemoteAppServerClient::connect_with_bounded_events(
        RemoteAppServerConnectArgs {
            endpoint: RemoteAppServerEndpoint::WebSocket {
                websocket_url: url,
                auth_token: None,
            },
            client_name: "codex-app-server-client-test".into(),
            client_version: "0.0.0-test".into(),
            experimental_api: true,
            mcp_server_openai_form_elicitation: false,
            opt_out_notification_methods: Vec::new(),
            channel_capacity: 8,
        },
        32,
    )
    .await
    .unwrap();
    let thread = client
        .request_typed_observed_response(ClientRequest::ThreadStart {
            request_id: RequestId::Integer(1),
            params: ThreadStartParams::default(),
        })
        .await
        .unwrap();
    TransportFixture {
        client,
        thread,
        seen: seen_rx,
        release: release_tx,
        replied: replied_rx,
        peer,
    }
}

#[tokio::test]
async fn dropping_unpolled_public_dispatch_consumes_the_request_without_sending() {
    let TransportFixture {
        client,
        thread,
        peer,
        ..
    } = transport().await;
    let p = params();
    let mut capture = OrdinaryMcpTraceCaptureV1::freeze(
        scope(),
        intent(&p, client.connection_id()),
        &thread,
        p,
        RequestId::Integer(2),
        OrdinaryMcpTraceRevocationV1::default(),
    )
    .unwrap();
    drop(capture.dispatch(&client));
    assert_eq!(
        capture.dispatch(&client).await.err(),
        Some(CaptureError::DispatchAlreadyStarted)
    );
    client.shutdown().await.unwrap();
    assert_eq!(
        tokio::time::timeout(PEER_DEADLINE, peer)
            .await
            .unwrap()
            .unwrap(),
        0
    );
}

#[tokio::test]
async fn revocation_before_first_poll_blocks_the_original_send() {
    let TransportFixture {
        client,
        thread,
        peer,
        ..
    } = transport().await;
    let p = params();
    let revocation = OrdinaryMcpTraceRevocationV1::default();
    let mut capture = OrdinaryMcpTraceCaptureV1::freeze(
        scope(),
        intent(&p, client.connection_id()),
        &thread,
        p,
        RequestId::Integer(2),
        revocation.clone(),
    )
    .unwrap();
    let dispatch = capture.dispatch(&client);
    revocation.revoke();
    assert_eq!(dispatch.await.err(), Some(CaptureError::Revoked));
    assert_eq!(capture.finish().err(), Some(CaptureError::Revoked));
    client.shutdown().await.unwrap();
    assert_eq!(
        tokio::time::timeout(PEER_DEADLINE, peer)
            .await
            .unwrap()
            .unwrap(),
        0
    );
}

#[tokio::test]
async fn cancelling_dispatched_public_future_never_resends_the_frozen_request() {
    let TransportFixture {
        client,
        thread,
        seen,
        release,
        replied,
        peer,
    } = transport().await;
    let p = params();
    let expected = serde_json::to_value(&p).unwrap();
    let mut capture = OrdinaryMcpTraceCaptureV1::freeze(
        scope(),
        intent(&p, client.connection_id()),
        &thread,
        p,
        RequestId::Integer(2),
        OrdinaryMcpTraceRevocationV1::default(),
    )
    .unwrap();
    let mut dispatch = Box::pin(capture.dispatch(&client));
    let sent = tokio::select! {
        value = tokio::time::timeout(PEER_DEADLINE, seen) => value.unwrap().unwrap(),
        result = &mut dispatch => panic!("held response completed unexpectedly: {result:?}"),
    };
    assert_eq!(sent["params"], expected);
    drop(dispatch);
    assert_eq!(
        capture.dispatch(&client).await.err(),
        Some(CaptureError::DispatchAlreadyStarted)
    );
    release.send(()).unwrap();
    tokio::time::timeout(PEER_DEADLINE, replied)
        .await
        .unwrap()
        .unwrap();
    client.shutdown().await.unwrap();
    assert_eq!(
        tokio::time::timeout(PEER_DEADLINE, peer)
            .await
            .unwrap()
            .unwrap(),
        1
    );
}

#[tokio::test]
async fn delayed_first_poll_does_not_extend_either_dispatch_deadline() {
    // A held RPC response distinguishes fresh remaining time from V1's stale
    // value. These are bounded real-clock controls, not virtual-time evidence.
    for absolute_limit in [false, true] {
        let TransportFixture {
            client,
            thread,
            mut seen,
            release,
            replied,
            peer,
        } = transport().await;
        let p = params();
        let mut limited_scope = scope();
        let mut bound = intent(&p, client.connection_id());
        if absolute_limit {
            bound.deadline_ms = now_ms().unwrap() + 3_000;
        } else {
            limited_scope.maximum_duration = Duration::from_secs(3);
        }
        let mut capture = OrdinaryMcpTraceCaptureV1::freeze(
            limited_scope,
            bound,
            &thread,
            p,
            RequestId::Integer(2),
            OrdinaryMcpTraceRevocationV1::default(),
        )
        .unwrap();
        let started = capture.started;
        let dispatch = capture.dispatch(&client);
        tokio::time::sleep(Duration::from_secs(1)).await;
        let first_poll_elapsed = started.elapsed();
        let result = tokio::time::timeout(Duration::from_millis(2_500), dispatch).await;
        let ended_elapsed = started.elapsed();
        let sent = seen.try_recv();
        if sent.is_ok() {
            release.send(()).unwrap();
            tokio::time::timeout(PEER_DEADLINE, replied)
                .await
                .unwrap()
                .unwrap();
        } else {
            drop(release);
        }
        client.shutdown().await.unwrap();
        let actual_requests = tokio::time::timeout(PEER_DEADLINE, peer)
            .await
            .unwrap()
            .unwrap();
        assert!(
            first_poll_elapsed < Duration::from_millis(2_500),
            "fixture did not poll before expiry: {first_poll_elapsed:?}"
        );
        assert_eq!(actual_requests, 1);
        assert!(
            ended_elapsed < Duration::from_millis(3_750),
            "held RPC exceeded the original budget plus scheduling allowance: {ended_elapsed:?}"
        );
        assert!(
            matches!(result, Ok(Err(CaptureError::Expired))),
            "absolute_limit={absolute_limit}, first_poll={first_poll_elapsed:?}, ended={ended_elapsed:?}, result={result:?}"
        );
    }
}

#[path = "ordinary_mcp_history_transport_tests.rs"]
mod history_transport;
