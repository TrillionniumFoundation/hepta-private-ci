use super::*;
use crate::common::ResponseCreateWsRequest;
use std::future::Future;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::task::Context;
use std::task::Poll;

struct CurrentGuard {
    state: Arc<AtomicU64>,
    checks: Arc<AtomicUsize>,
}
impl RequestDispatchGuard for CurrentGuard {
    fn revalidate(&self) -> Result<(), String> {
        self.checks.fetch_add(1, Ordering::SeqCst);
        if self.state.load(Ordering::SeqCst) == 1 {
            Ok(())
        } else {
            Err("configuration changed".into())
        }
    }
}

fn request() -> ResponsesWsRequest<'static> {
    ResponsesWsRequest::ResponseCreate(ResponseCreateWsRequest {
        model: "test-model",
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

fn connection() -> (ResponsesWebsocketConnection, mpsc::Receiver<WsCommand>) {
    let (tx_command, commands) = mpsc::channel(8);
    let (_tx_message, rx_message) = mpsc::unbounded_channel();
    let stream = WsStream {
        tx_command,
        rx_message,
        pump_task: tokio::spawn(std::future::pending::<()>()),
        dispatch_guard: None,
    };
    (
        ResponsesWebsocketConnection {
            stream: Arc::new(Mutex::new(Some(stream))),
            idle_timeout: Duration::from_secs(1),
            server_reasoning_included: false,
            server_model: None,
            routing_hint: None,
            telemetry: None,
        },
        commands,
    )
}

#[tokio::test]
async fn configuration_change_during_websocket_handoff_prevents_dispatch() {
    let (connection, mut commands) = connection();
    let state = Arc::new(AtomicU64::new(1));
    let checks = Arc::new(AtomicUsize::new(0));
    let witness = RequestDispatchMetadata::new();
    let mut pending = Box::pin(connection.stream_request_with_dispatch_guard(
        request(),
        false,
        None,
        Some(witness.clone()),
        Arc::new(CurrentGuard {
            state: Arc::clone(&state),
            checks: Arc::clone(&checks),
        }),
    ));
    {
        // Poll synchronously while the connection is unavailable. No mutex
        // guard is retained across an await in this test.
        let held = connection.stream.try_lock().expect("exclusive connection");
        let mut context = Context::from_waker(futures::task::noop_waker_ref());
        assert!(matches!(pending.as_mut().poll(&mut context), Poll::Pending));
        assert_eq!(checks.load(Ordering::SeqCst), 0);
        state.store(2, Ordering::SeqCst);
        drop(held);
    }
    let Err(ApiError::Stream(message)) = pending.await else {
        panic!("changed configuration must reject")
    };
    assert_eq!(message, "configuration changed");
    assert!(!witness.transport_invoked());
    assert!(commands.try_recv().is_err());
}

#[tokio::test]
async fn websocket_queue_retains_the_same_live_guard_after_permit() {
    let (connection, mut commands) = connection();
    let state = Arc::new(AtomicU64::new(1));
    let witness = RequestDispatchMetadata::new();
    let stream = connection
        .stream_request_with_dispatch_guard(
            request(),
            false,
            None,
            Some(witness.clone()),
            Arc::new(CurrentGuard {
                state: Arc::clone(&state),
                checks: Arc::new(AtomicUsize::new(0)),
            }),
        )
        .await
        .expect("unchanged handoff");
    let WsCommand::Send {
        dispatch_guard,
        tx_result,
        ..
    } = commands.recv().await.expect("actual send queue");
    assert!(witness.transport_invoked());
    state.store(2, Ordering::SeqCst);
    assert_eq!(
        dispatch_guard
            .expect("queue carries live observation")
            .revalidate()
            .unwrap_err(),
        "configuration changed"
    );
    let _ = tx_result.send(Err(WsError::ConnectionClosed));
    drop(stream);
}

#[tokio::test]
async fn closed_websocket_keeps_original_failure_before_configuration_guard() {
    let (connection, _commands) = connection();
    drop(connection.stream.lock().await.take());
    let checks = Arc::new(AtomicUsize::new(0));
    let witness = RequestDispatchMetadata::new();
    let result = connection
        .stream_request_with_dispatch_guard(
            request(),
            false,
            None,
            Some(witness.clone()),
            Arc::new(CurrentGuard {
                state: Arc::new(AtomicU64::new(2)),
                checks: Arc::clone(&checks),
            }),
        )
        .await;
    let Err(ApiError::Stream(message)) = result else {
        panic!("closed connection must reject")
    };
    assert_eq!(
        message,
        "websocket request became unavailable before dispatch"
    );
    assert_eq!(checks.load(Ordering::SeqCst), 0);
    assert!(!witness.transport_invoked());
}

#[tokio::test(flavor = "current_thread")]
async fn websocket_pump_revalidates_after_permit_before_real_socket_write() {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("local websocket listener");
    let address = listener.local_addr().expect("local address");
    let server = tokio::spawn(async move {
        let (socket, _) = listener.accept().await.expect("local connection");
        // Match the production client's permessage-deflate handshake.
        let mut websocket =
            tokio_tungstenite::accept_async_with_config(socket, Some(websocket_config()))
                .await
                .expect("real websocket handshake");
        let mut application_frames = 0;
        while let Some(message) = websocket.next().await {
            match message {
                Ok(Message::Text(_) | Message::Binary(_)) => application_frames += 1,
                Ok(Message::Close(_)) | Err(_) => break,
                Ok(_) => {}
            }
        }
        application_frames
    });
    let factory = HttpClientFactory::new(codex_http_client::OutboundProxyPolicy::ReqwestDefault);
    let connector = WebSocketConnector::new_with_tls_mode(
        &factory,
        codex_websocket_client::WebSocketTlsMode::TungsteniteDefault,
    )
    .expect("local connector");
    let (socket, _) = connector
        .connect(
            format!("ws://{address}/responses")
                .into_client_request()
                .expect("local websocket request"),
            websocket_config(),
        )
        .await
        .expect("real websocket connection");
    let connection = ResponsesWebsocketConnection::new(
        WsStream::new(socket),
        Duration::from_secs(2),
        false,
        None,
        None,
        None,
    );
    let state = Arc::new(AtomicU64::new(1));
    let checks = Arc::new(AtomicUsize::new(0));
    let witness = RequestDispatchMetadata::new();
    let mut response = connection
        .stream_request_with_dispatch_guard(
            request(),
            false,
            None,
            Some(witness.clone()),
            Arc::new(CurrentGuard {
                state: Arc::clone(&state),
                checks: Arc::clone(&checks),
            }),
        )
        .await
        .expect("unchanged configuration permits handoff");
    // This current-thread test changes the live state synchronously after the
    // permit returns, before yielding to the task or the real socket pump.
    assert_eq!(checks.load(Ordering::SeqCst), 1);
    assert!(witness.transport_invoked());
    state.store(2, Ordering::SeqCst);
    let event = tokio::time::timeout(Duration::from_secs(2), response.rx_event.recv())
        .await
        .expect("pump failure reaches the response")
        .expect("one response failure");
    let Err(ApiError::Stream(message)) = event else {
        panic!("the actual pump must reject the changed configuration")
    };
    assert!(message.contains("configuration changed"), "{message}");
    assert_eq!(checks.load(Ordering::SeqCst), 2);
    assert!(connection.is_closed().await);
    assert!(
        witness.transport_invoked(),
        "the earlier witness remains conservative"
    );
    let application_frames = tokio::time::timeout(Duration::from_secs(2), server)
        .await
        .expect("rejected pump closes its real socket")
        .expect("local server completed");
    assert_eq!(application_frames, 0);
}
