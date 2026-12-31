use super::ResponsesWebsocketConnection;
use super::ResponsesWebsocketTimingLogContext;
use super::WsCommand;
use super::WsStream;
use super::stream_state;
use crate::common::ResponseCreateWsRequest;
use crate::common::ResponseEvent;
use crate::common::ResponseStream;
use crate::common::ResponsesWsRequest;
use crate::common::SafetyBuffering;
use crate::dispatch_metadata::RequestDispatchMetadata;
use crate::error::ApiError;
use codex_client::TransportError;
use codex_protocol::protocol::ModelVerification;
use futures::StreamExt;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use std::sync::Arc;
use std::sync::OnceLock;
use std::time::Duration;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio_tungstenite::tungstenite::Error as WsError;
use tokio_tungstenite::tungstenite::Message;

fn request() -> ResponsesWsRequest<'static> {
    ResponsesWsRequest::ResponseCreate(ResponseCreateWsRequest {
        model: "gpt-test",
        instructions: "",
        previous_response_id: None,
        input: &[],
        tools: None,
        tool_choice: "auto",
        parallel_tool_calls: false,
        reasoning: None,
        store: false,
        stream: true,
        stream_options: None,
        include: &[],
        service_tier: None,
        prompt_cache_key: None,
        text: None,
        generate: None,
        client_metadata: None,
    })
}

fn transport() -> (
    WsStream,
    mpsc::Receiver<WsCommand>,
    mpsc::UnboundedSender<Result<Message, WsError>>,
) {
    let (tx_command, commands) = mpsc::channel(/*buffer*/ 8);
    let (messages, rx_message) = mpsc::unbounded_channel();
    let pump_task = tokio::spawn(std::future::pending::<()>());
    (
        WsStream {
            tx_command,
            rx_message,
            pump_task,
            dispatch_guard: None,
        },
        commands,
        messages,
    )
}

struct Harness {
    connection: ResponsesWebsocketConnection,
    commands: mpsc::Receiver<WsCommand>,
    messages: Option<mpsc::UnboundedSender<Result<Message, WsError>>>,
}

impl Harness {
    fn new(idle_timeout: Duration) -> Self {
        let (stream, commands, messages) = transport();
        Self {
            connection: ResponsesWebsocketConnection::new(
                stream,
                idle_timeout,
                /*server_reasoning_included*/ false,
                /*server_model*/ None,
                /*routing_hint*/ None,
                /*telemetry*/ None,
            ),
            commands,
            messages: Some(messages),
        }
    }

    fn message(&self, message: Message) {
        self.messages
            .as_ref()
            .expect("open message source")
            .send(Ok(message))
            .expect("response owner must still exist");
    }

    async fn handoff(&mut self) -> oneshot::Sender<Result<(), WsError>> {
        let command = tokio::time::timeout(Duration::from_secs(1), self.commands.recv())
            .await
            .expect("request was not dispatched")
            .expect("command channel closed");
        let WsCommand::Send {
            message, tx_result, ..
        } = command;
        let Message::Text(text) = message else {
            panic!("expected text request")
        };
        assert_eq!(
            serde_json::from_str::<Value>(&text).expect("request JSON")["type"],
            "response.create"
        );
        tx_result
    }
}

async fn open(connection: &ResponsesWebsocketConnection) -> ResponseStream {
    connection
        .stream_request(
            request(),
            /*connection_reused*/ false,
            /*turn_state*/ None,
        )
        .await
        .expect("open ordinary response stream")
}

async fn next(stream: &mut ResponseStream) -> Result<ResponseEvent, ApiError> {
    tokio::time::timeout(Duration::from_secs(1), stream.next())
        .await
        .expect("response event timed out")
        .expect("response ended before the event")
}

fn text(value: Value) -> Message {
    Message::Text(value.to_string().into())
}

fn completed() -> Message {
    text(json!({"type":"response.completed","response":{"id":"done"}}))
}

fn delta() -> Message {
    text(json!({"type":"response.output_text.delta","delta":"visible"}))
}

fn checked_metadata() -> Message {
    text(
        json!({"type":"response.output_text.delta","delta":"visible",
        "safety_buffering":{"use_cases":["cyber"],"reasons":["user_risk"]}}),
    )
}

fn ignored_metadata() -> Message {
    text(json!({"type":"codex.response.metadata",
        "headers":{"x-models-etag":"etag","openai-model":"server"}}))
}

fn assert_stream_error(error: ApiError, expected: &str) {
    let ApiError::Stream(message) = error else {
        panic!("expected Stream, got {error:?}")
    };
    assert_eq!(message, expected);
}

#[tokio::test]
async fn completed_preserves_connection_and_leaves_the_next_frame_unread() {
    let mut harness = Harness::new(Duration::from_secs(1));
    let mut first = open(&harness.connection).await;
    let acknowledgement = harness.handoff().await;
    harness.message(delta());
    harness.message(completed());
    harness.message(Message::Binary(vec![1_u8].into()));
    acknowledgement.send(Ok(())).expect("acknowledge request");
    assert!(
        matches!(next(&mut first).await.expect("delta"), ResponseEvent::OutputTextDelta(value) if value == "visible")
    );
    assert!(
        matches!(next(&mut first).await.expect("completed"), ResponseEvent::Completed { response_id, .. } if response_id == "done")
    );
    assert!(first.next().await.is_none());
    {
        let guard = harness.connection.stream.lock().await;
        let socket = guard.as_ref().expect("completed must retain the socket");
        assert_eq!(socket.rx_message.len(), 1);
    }
    let mut second = open(&harness.connection).await;
    harness
        .handoff()
        .await
        .send(Ok(()))
        .expect("second request");
    assert_stream_error(
        next(&mut second).await.expect_err("unread binary is next"),
        "unexpected binary websocket event",
    );
    assert!(harness.connection.is_closed().await);
}

#[tokio::test]
async fn business_error_retires_immediately_before_completed_without_waiting_for_close() {
    let mut harness = Harness::new(Duration::from_secs(1));
    let mut stream = open(&harness.connection).await;
    let acknowledgement = harness.handoff().await;
    harness.message(text(json!({"type":"response.failed","response":{"error":{
        "code":"invalid_prompt","message":"synthetic websocket failure"}}})));
    harness.message(completed());
    acknowledgement.send(Ok(())).expect("acknowledge request");
    assert!(
        matches!(next(&mut stream).await, Err(ApiError::InvalidRequest { message }) if message == "synthetic websocket failure")
    );
    assert!(harness.connection.is_closed().await);
    assert!(stream.next().await.is_none());
}

#[tokio::test]
async fn transport_eof_binary_and_close_preserve_their_distinct_errors() {
    for ending in ["transport", "eof", "binary", "close"] {
        let mut harness = Harness::new(Duration::from_secs(1));
        let mut stream = open(&harness.connection).await;
        let acknowledgement = harness.handoff().await;
        let expected = match ending {
            "transport" => {
                harness
                    .messages
                    .as_ref()
                    .expect("sender")
                    .send(Err(WsError::ConnectionClosed))
                    .expect("error frame");
                WsError::ConnectionClosed.to_string()
            }
            "eof" => {
                drop(harness.messages.take());
                "stream closed before response.completed".to_string()
            }
            "binary" => {
                harness.message(Message::Binary(vec![0_u8].into()));
                "unexpected binary websocket event".to_string()
            }
            "close" => {
                harness.message(Message::Close(None));
                "websocket closed by server before response.completed".to_string()
            }
            _ => unreachable!(),
        };
        acknowledgement.send(Ok(())).expect("acknowledge request");
        assert_stream_error(
            next(&mut stream).await.expect_err("terminal error"),
            &expected,
        );
        assert!(harness.connection.is_closed().await, "{ending}");
    }
}

#[tokio::test]
async fn request_send_failure_retires_with_the_original_error() {
    let mut harness = Harness::new(Duration::from_secs(1));
    let mut stream = open(&harness.connection).await;
    harness
        .handoff()
        .await
        .send(Err(WsError::ConnectionClosed))
        .expect("fail request send");
    assert_stream_error(
        next(&mut stream).await.expect_err("send error"),
        &format!(
            "failed to send websocket request: {}",
            WsError::ConnectionClosed
        ),
    );
    assert!(harness.connection.is_closed().await);
}

#[tokio::test(start_paused = true)]
async fn request_send_timeout_retires_with_the_original_error() {
    let mut harness = Harness::new(Duration::from_millis(5));
    let mut stream = open(&harness.connection).await;
    let _held_acknowledgement = harness.handoff().await;
    tokio::time::advance(Duration::from_millis(5)).await;
    assert_stream_error(
        next(&mut stream).await.expect_err("send timeout"),
        "idle timeout sending websocket request",
    );
    assert!(harness.connection.is_closed().await);
}

#[tokio::test(start_paused = true)]
async fn poll_timeout_retires_with_the_original_error() {
    let mut harness = Harness::new(Duration::from_millis(5));
    let mut stream = open(&harness.connection).await;
    let acknowledgement = harness.handoff().await;
    harness.message(text(
        json!({"type":"response.created","response":{"id":"before-poll-timeout"}}),
    ));
    acknowledgement.send(Ok(())).expect("request sent");
    assert!(matches!(
        next(&mut stream)
            .await
            .expect("request sent and first frame read"),
        ResponseEvent::Created,
    ));
    tokio::time::advance(Duration::from_millis(5)).await;
    assert_stream_error(
        next(&mut stream).await.expect_err("poll timeout"),
        "idle timeout waiting for websocket",
    );
    assert!(harness.connection.is_closed().await);
}

#[tokio::test(flavor = "current_thread")]
async fn completed_ready_wins_over_closed_even_after_ignored_send_failures() {
    for frames in [
        vec![completed()],
        vec![ignored_metadata(), delta(), completed()],
    ] {
        let mut harness = Harness::new(Duration::from_secs(1));
        let stream = open(&harness.connection).await;
        let acknowledgement = harness.handoff().await;
        for frame in frames {
            harness.message(frame);
        }
        // No await between closing the consumer and releasing the request:
        // worker and closed become ready together on this single-thread runtime.
        drop(stream);
        acknowledgement
            .send(Ok(()))
            .expect("request result becomes ready");
        assert!(!harness.connection.is_closed().await);
        let guard = harness.connection.stream.lock().await;
        assert_eq!(
            guard
                .as_ref()
                .expect("retained connection")
                .rx_message
                .len(),
            0
        );
    }
}

#[tokio::test(flavor = "current_thread")]
async fn checked_metadata_send_failures_retire_instead_of_consuming_completed() {
    let frames = [
        text(json!({"type":"response.metadata","metadata":{
            "openai_verification_recommendation":["trusted_access_for_cyber"]}})),
        text(json!({"type":"response.metadata","metadata":{
            "openai_chatgpt_moderation_metadata":{"tag":"test"}}})),
        checked_metadata(),
    ];
    for frame in frames {
        let mut harness = Harness::new(Duration::from_secs(1));
        let stream = open(&harness.connection).await;
        let acknowledgement = harness.handoff().await;
        harness.message(frame);
        harness.message(completed());
        drop(stream);
        acknowledgement.send(Ok(())).expect("release worker");
        assert!(harness.connection.is_closed().await);
    }
}

#[tokio::test]
async fn consumer_closed_while_request_send_is_pending_retires() {
    let mut harness = Harness::new(Duration::from_secs(1));
    let stream = open(&harness.connection).await;
    let _held_acknowledgement = harness.handoff().await;
    drop(stream);
    assert!(harness.connection.is_closed().await);
}

#[tokio::test]
async fn consumer_closed_while_poll_is_pending_retires() {
    let mut harness = Harness::new(Duration::from_secs(1));
    let mut stream = open(&harness.connection).await;
    let acknowledgement = harness.handoff().await;
    harness.message(text(
        json!({"type":"response.created","response":{"id":"start"}}),
    ));
    acknowledgement.send(Ok(())).expect("request sent");
    assert!(matches!(
        next(&mut stream).await.expect("created"),
        ResponseEvent::Created
    ));
    drop(stream);
    assert!(harness.connection.is_closed().await);
}

#[tokio::test]
#[allow(clippy::await_holding_invalid_type)]
async fn cancelled_consumer_before_lock_handoff_keeps_the_connection_and_does_not_send() {
    let mut harness = Harness::new(Duration::from_secs(1));
    let guard = harness.connection.stream.lock().await;
    let stream = open(&harness.connection).await;
    tokio::task::yield_now().await;
    drop(stream);
    drop(guard);
    tokio::task::yield_now().await;
    assert!(!harness.connection.is_closed().await);
    assert!(matches!(
        harness.commands.try_recv(),
        Err(mpsc::error::TryRecvError::Empty)
    ));
}

#[tokio::test]
#[allow(clippy::await_holding_invalid_type)]
async fn cancelled_single_attempt_before_dispatch_permit_does_not_mark_or_send() {
    let mut harness = Harness::new(Duration::from_secs(1));
    let dispatch = RequestDispatchMetadata::new();
    let guard = harness.connection.stream.lock().await;
    {
        let future = harness.connection.stream_request_single_attempt(
            request(),
            /*connection_reused*/ false,
            /*turn_state*/ None,
            dispatch.clone(),
        );
        tokio::pin!(future);
        assert!(futures::poll!(future.as_mut()).is_pending());
    }
    drop(guard);
    tokio::task::yield_now().await;
    assert!(!dispatch.transport_invoked());
    assert!(!harness.connection.is_closed().await);
    assert!(matches!(
        harness.commands.try_recv(),
        Err(mpsc::error::TryRecvError::Empty)
    ));
}

#[tokio::test]
async fn special_wrapped_codes_take_priority_over_absent_success_and_invalid_http_statuses() {
    for (code, fallback) in [
        (
            super::WEBSOCKET_CONNECTION_LIMIT_REACHED_CODE,
            super::WEBSOCKET_CONNECTION_LIMIT_REACHED_MESSAGE,
        ),
        (
            super::PREVIOUS_RESPONSE_NOT_FOUND_CODE,
            super::PREVIOUS_RESPONSE_NOT_FOUND_MESSAGE,
        ),
    ] {
        for status in [None, Some(0), Some(200), Some(503), Some(65535)] {
            let mut harness = Harness::new(Duration::from_secs(1));
            let mut stream = open(&harness.connection).await;
            let acknowledgement = harness.handoff().await;
            let mut payload = json!({"type":"error","error":{"code":code}});
            if let Some(status) = status {
                payload["status"] = json!(status);
            }
            harness.message(text(payload));
            harness.message(completed());
            acknowledgement.send(Ok(())).expect("request sent");
            assert!(
                matches!(next(&mut stream).await, Err(ApiError::Retryable { message, delay })
                if message == fallback && delay.is_none())
            );
            assert!(harness.connection.is_closed().await);
        }
    }
}

#[tokio::test]
async fn wrapped_429_and_503_remain_http_errors_with_the_exact_body_and_headers() {
    for status in [429, 503] {
        let mut harness = Harness::new(Duration::from_secs(1));
        let mut stream = open(&harness.connection).await;
        let acknowledgement = harness.handoff().await;
        let payload = json!({"type":"error","status":status,"error":{
            "code":"unknown","message":"provider error","headers":{"Retry-After":"1"}},
            "headers":{"x-test":"value","Retry-After":7,"x-test-bool":true}});
        harness.message(text(payload.clone()));
        acknowledgement.send(Ok(())).expect("request sent");
        let error = next(&mut stream).await.expect_err("HTTP terminal error");
        let ApiError::Transport(TransportError::Http {
            status: actual,
            url,
            headers,
            body,
        }) = error
        else {
            panic!("wrapped status was changed to a different error: {error:?}");
        };
        let mut expected_headers = http::HeaderMap::new();
        expected_headers.insert("x-test", http::HeaderValue::from_static("value"));
        expected_headers.insert("retry-after", http::HeaderValue::from_static("7"));
        expected_headers.insert("x-test-bool", http::HeaderValue::from_static("true"));
        assert_eq!(
            (actual.as_u16(), url, headers, body),
            (
                status,
                None,
                Some(expected_headers),
                Some(payload.to_string())
            )
        );
        assert!(harness.connection.is_closed().await);
    }
}

#[tokio::test]
async fn malformed_wrappers_long_unknown_strings_and_nontext_control_frames_do_not_add_rejections()
{
    let mut harness = Harness::new(Duration::from_secs(1));
    let mut stream = open(&harness.connection).await;
    let acknowledgement = harness.handoff().await;
    harness.message(Message::Text("not JSON".into()));
    harness.message(text(json!({"type":"error","status":70000,
        "error":{"code":super::WEBSOCKET_CONNECTION_LIMIT_REACHED_CODE}})));
    harness.message(text(
        json!({"type":format!("error{}", "x".repeat(100)), "status":503,
        "error":{"code":super::WEBSOCKET_CONNECTION_LIMIT_REACHED_CODE}}),
    ));
    harness.message(text(json!({"type":"error","error":{
        "code":format!("{}{}", super::WEBSOCKET_CONNECTION_LIMIT_REACHED_CODE, "x".repeat(100))}})));
    harness.message(Message::Ping(vec![1_u8].into()));
    harness.message(Message::Pong(vec![2_u8].into()));
    harness.message(completed());
    acknowledgement.send(Ok(())).expect("request sent");
    assert!(matches!(
        next(&mut stream)
            .await
            .expect("completed without new rejection"),
        ResponseEvent::Completed { .. }
    ));
    assert!(!harness.connection.is_closed().await);
}

#[derive(Debug, PartialEq, Eq)]
enum Seen {
    Etag(String),
    Model(String),
    Verifications(Vec<ModelVerification>),
    Moderation(Value),
    Safety(SafetyBuffering),
    Delta(String),
    Completed(String),
}

fn seen(event: ResponseEvent) -> Seen {
    match event {
        ResponseEvent::ModelsEtag(value) => Seen::Etag(value),
        ResponseEvent::ServerModel(value) => Seen::Model(value),
        ResponseEvent::ModelVerifications(value) => Seen::Verifications(value),
        ResponseEvent::TurnModerationMetadata(value) => Seen::Moderation(value.metadata),
        ResponseEvent::SafetyBuffering(value) => Seen::Safety(value),
        ResponseEvent::OutputTextDelta(value) => Seen::Delta(value),
        ResponseEvent::Completed {
            response_id,
            token_usage,
            end_turn,
        } => {
            assert!(token_usage.is_none());
            assert!(end_turn.is_none());
            Seen::Completed(response_id)
        }
        other => panic!("unexpected event: {other:?}"),
    }
}

#[tokio::test]
async fn metadata_order_model_deduplication_turn_state_and_payloads_are_preserved() {
    let mut harness = Harness::new(Duration::from_secs(1));
    let turn_state = Arc::new(OnceLock::new());
    let mut stream = harness
        .connection
        .stream_request(
            request(),
            /*connection_reused*/ false,
            Some(Arc::clone(&turn_state)),
        )
        .await
        .expect("ordinary entry");
    let acknowledgement = harness.handoff().await;
    harness.message(ignored_metadata());
    harness.message(text(json!({"type":"response.metadata",
        "headers":{"openai-model":"server","x-codex-turn-state":"turn-state"},
        "metadata":{"openai_verification_recommendation":["trusted_access_for_cyber"],
            "openai_chatgpt_moderation_metadata":{"tag":"test"},
            "type":"safety_buffering","use_cases":["cyber"],"reasons":["user_risk"]}})));
    harness.message(delta());
    harness.message(completed());
    acknowledgement.send(Ok(())).expect("request sent");
    let mut events = Vec::new();
    while let Some(event) = tokio::time::timeout(Duration::from_secs(1), stream.next())
        .await
        .expect("stream must finish")
    {
        events.push(seen(event.expect("metadata succeeds")));
    }
    assert_eq!(
        events,
        vec![
            Seen::Etag("etag".into()),
            Seen::Model("server".into()),
            Seen::Verifications(vec![ModelVerification::TrustedAccessForCyber]),
            Seen::Moderation(json!({"tag":"test"})),
            Seen::Safety(SafetyBuffering {
                use_cases: vec!["cyber".into()],
                reasons: vec!["user_risk".into()],
                show_buffering_ui: true,
                faster_model: None
            }),
            Seen::Delta("visible".into()),
            Seen::Completed("done".into()),
        ]
    );
    assert_eq!(turn_state.get().map(String::as_str), Some("turn-state"));
    assert!(!harness.connection.is_closed().await);
}

#[tokio::test]
async fn cancellation_of_each_pending_channel_send_retires_in_the_real_effect_driver() {
    for message in [ignored_metadata(), checked_metadata(), delta(), completed()] {
        let (mut socket, mut commands, messages) = transport();
        let (sender, receiver) = mpsc::channel(/*buffer*/ 1);
        sender
            .try_send(Ok(ResponseEvent::Created))
            .expect("fill the channel");
        let mut machine = stream_state::Machine::default();
        let context = ResponsesWebsocketTimingLogContext {
            model: "gpt-test".into(),
            session_id: None,
            thread_id: None,
            turn_id: None,
            traceparent: None,
            previous_response_id: None,
            request_start_ms: None,
            warmup: false,
            connection_reused: false,
        };
        {
            let worker = stream_state::run(
                &mut machine,
                &mut socket,
                sender,
                super::serialize_websocket_request(&request()).expect("request"),
                Duration::from_secs(1),
                /*telemetry*/ None,
                /*turn_state*/ None,
                &context,
            );
            tokio::pin!(worker);
            let initial = futures::poll!(worker.as_mut());
            assert!(initial.is_pending(), "{initial:?}");
            let WsCommand::Send { tx_result, .. } =
                commands.try_recv().expect("pending request send");
            messages.send(Ok(message)).expect("response frame");
            tx_result.send(Ok(())).expect("request sent");
            let blocked = futures::poll!(worker.as_mut());
            assert!(blocked.is_pending(), "{blocked:?}");
            drop(receiver);
        }
        match machine.finish(stream_state::WorkerResult::ConsumerClosed) {
            stream_state::Outcome::Retire(error) => {
                assert_stream_error(error, "response event consumer dropped")
            }
            stream_state::Outcome::Keep => {
                panic!("pending send must not keep a cancelled connection")
            }
        }
    }
}

#[test]
fn typed_transition_requires_owned_wrapped_fields_in_both_configurations() {
    use super::hia_websocket_state::Action;
    use super::hia_websocket_state::Evidence;
    use super::hia_websocket_state::Observation;
    use super::hia_websocket_state::Phase;
    use super::hia_websocket_state::Reply;
    use super::hia_websocket_state::WrappedFields;
    use super::hia_websocket_state::transition;

    let evidence = Evidence {
        input: true,
        pending_send: false,
    };
    assert!(
        transition(
            Phase::Text,
            Observation::WrappedDecoded,
            evidence,
            /*wrapped*/ None,
        )
        .is_err()
    );
    let empty = WrappedFields {
        kind: "",
        status: None,
        error: false,
        code: None,
    };
    assert!(
        transition(
            Phase::Ready,
            Observation::BeginRequest,
            evidence,
            Some(empty),
        )
        .is_err()
    );
    assert_eq!(
        transition(
            Phase::Text,
            Observation::WrappedDecoded,
            evidence,
            Some(empty),
        )
        .expect("an owned empty kind remains a valid unknown event"),
        Reply {
            action: Action::DecodeResponse,
            phase: Phase::DecodeResponse,
            pending: false,
        },
    );
}
