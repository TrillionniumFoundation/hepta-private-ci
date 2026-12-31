use super::WsStream;
use super::receive_buffer;
use super::tests::connection_with_stream;
use super::tests::empty_ws_request;
use crate::common::ResponseEvent;
use crate::dispatch_metadata::RequestDispatchMetadata;
use crate::error::ApiError;
use futures::SinkExt;
use futures::StreamExt;
use pretty_assertions::assert_eq;
use std::time::Duration;
use tokio::net::TcpListener;
use tokio::net::TcpStream;
use tokio::time::timeout;
use tokio_tungstenite::WebSocketStream;
use tokio_tungstenite::tungstenite::Message;

async fn connected_pair() -> (WsStream, WebSocketStream<TcpStream>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind fixture");
    let address = listener.local_addr().expect("fixture address");
    let client = async {
        let tcp = TcpStream::connect(address).await.expect("connect fixture");
        tokio_tungstenite::client_async(format!("ws://{address}/"), tcp)
            .await
            .expect("client handshake")
            .0
    };
    let server = async {
        let (tcp, _) = listener.accept().await.expect("accept fixture");
        tokio_tungstenite::accept_async(tcp)
            .await
            .expect("server handshake")
    };
    let (client, server) = tokio::join!(client, server);
    (WsStream::new(client), server)
}

#[tokio::test]
async fn stalled_response_consumer_receives_terminal_overflow() {
    timeout(Duration::from_secs(/*secs*/ 5), async {
        let (stream, mut server) = connected_pair().await;
        let mut connection = connection_with_stream(Some(stream));
        connection.idle_timeout = Duration::from_secs(/*secs*/ 5);
        let server_task = tokio::spawn(async move {
            assert!(matches!(server.next().await, Some(Ok(Message::Text(_)))));
            let delta = r#"{"type":"response.output_text.delta","delta":"x"}"#;
            for _ in 0..2 * receive_buffer::MESSAGE_LIMIT + 4 {
                if server.send(Message::Text(delta.into())).await.is_err() {
                    return;
                }
            }
            // Keep the producer alive: EOF must not be the reason for retirement.
            let _ = server.next().await;
        });
        let mut response = connection
            .stream_request_single_attempt(
                empty_ws_request(),
                /*connection_reused*/ false,
                /*turn_state*/ None,
                RequestDispatchMetadata::new(),
            )
            .await
            .expect("request dispatch");
        // Do not poll the response until the actual pump has caused retirement.
        // The dispatch handshake guarantees the worker already owns this lock.
        let retired = connection.stream.lock().await;
        assert!(retired.is_none());
        drop(retired);
        let mut accepted_events = 0;
        loop {
            match response.rx_event.recv().await.expect("terminal error") {
                Ok(ResponseEvent::OutputTextDelta(delta)) => {
                    assert_eq!(delta, "x");
                    accepted_events += 1;
                }
                Err(ApiError::Stream(message)) => {
                    assert_eq!(message, format!("IO error: {}", receive_buffer::OVERFLOW));
                    break;
                }
                other => panic!("unexpected stream event: {other:?}"),
            }
        }
        assert!(accepted_events <= 1600);
        assert!(response.rx_event.recv().await.is_none());
        server_task.await.expect("server completes");
    })
    .await
    .expect("bounded stalled-consumer regression");
}

#[tokio::test]
async fn payload_budget_is_released_and_overflow_keeps_first_error() {
    let (mut sender, mut receiver) = receive_buffer::channel();
    let full = Message::Text("x".repeat(receive_buffer::PAYLOAD_LIMIT as usize).into());
    assert!(sender.send(Ok(full)));
    let received = receiver.messages.recv().await.expect("admitted payload");
    assert_eq!(received.message.as_ref().expect("payload").len(), receive_buffer::PAYLOAD_LIMIT as usize);
    drop(received);
    assert!(sender.send(Ok(Message::Text("next".into()))));
    drop(receiver.messages.recv().await.expect("budget reused"));
    assert!(receiver.failure.borrow().is_none());
    assert!(sender.send(Ok(Message::Text("prefix".into()))));
    assert!(sender.send(Err(tokio_tungstenite::tungstenite::Error::ConnectionClosed)));
    assert_eq!(
        receiver.messages.recv().await.expect("prefix").message.expect("text"),
        Message::Text("prefix".into())
    );
    assert!(matches!(
        receiver.messages.recv().await.expect("error").message,
        Err(tokio_tungstenite::tungstenite::Error::ConnectionClosed)
    ));
    assert!(receiver.failure.borrow().is_none());

    let full = Message::Text("y".repeat(receive_buffer::PAYLOAD_LIMIT as usize).into());
    assert!(sender.send(Ok(full)));
    assert!(!sender.send(Ok(Message::Text("z".into()))));
    assert_eq!(receiver.messages.len(), 1);
    let first = receiver.failure.borrow().clone().expect("overflow retained");
    sender.fail(tokio_tungstenite::tungstenite::Error::ConnectionClosed);
    let second = receiver.failure.borrow().clone().expect("first retained");
    assert!(std::sync::Arc::ptr_eq(&first, &second));
    assert_eq!(first.as_ref(), format!("IO error: {}", receive_buffer::OVERFLOW));
    assert!(matches!(
        receiver.terminal.take().expect("terminal slot").await.expect("original error"),
        tokio_tungstenite::tungstenite::Error::Io(error)
            if error.to_string() == receive_buffer::OVERFLOW
    ));
    assert!(!sender.send(Ok(Message::Text("after terminal".into()))));
}

#[test]
fn empty_frames_still_consume_frame_capacity() {
    let (mut sender, receiver) = receive_buffer::channel();
    for _ in 0..receive_buffer::MESSAGE_LIMIT {
        assert!(sender.send(Ok(Message::Text("".into()))));
    }
    assert!(!sender.send(Ok(Message::Text("".into()))));
    assert_eq!(receiver.messages.len(), receive_buffer::MESSAGE_LIMIT);
    assert_eq!(
        receiver.failure.borrow().as_ref().expect("overflow").to_string(),
        format!("IO error: {}", receive_buffer::OVERFLOW)
    );
}

#[tokio::test]
async fn normal_frame_order_ping_pong_and_close_are_preserved() {
    timeout(Duration::from_secs(/*secs*/ 5), async {
        let (mut stream, mut server) = connected_pair().await;
        let server_task = tokio::spawn(async move {
            assert_eq!(
                server.next().await.expect("request").expect("request frame"),
                Message::Text("request".into())
            );
            server.send(Message::Text("first".into())).await.expect("first");
            server.send(Message::Ping("probe".into())).await.expect("ping");
            assert_eq!(
                server.next().await.expect("pong").expect("pong frame"),
                Message::Pong("probe".into())
            );
            server.send(Message::Text("second".into())).await.expect("second");
            server.send(Message::Close(None)).await.expect("close");
        });
        stream.send(Message::Text("request".into())).await.expect("send");
        for expected in [
            Message::Text("first".into()),
            Message::Text("second".into()),
            Message::Close(None),
        ] {
            assert_eq!(stream.next().await.expect("message").expect("frame"), expected);
        }
        assert!(stream.next().await.is_none());
        server_task.await.expect("server completes");
    })
    .await
    .expect("normal pump completes");
}

#[tokio::test]
async fn dropping_stream_stops_actual_pump_and_closes_failure_slot() {
    timeout(Duration::from_secs(/*secs*/ 5), async {
        let (stream, mut server) = connected_pair().await;
        let mut terminal = stream.rx_message.failure.clone();
        drop(stream);
        assert!(terminal.changed().await.is_err());
        let closed = server.next().await;
        assert!(!matches!(closed, Some(Ok(Message::Text(_)))));
    })
    .await
    .expect("drop cancels pump without waiting for peer traffic");
}

#[test]
fn receiver_drop_does_not_report_an_overload() {
    let (mut sender, receiver) = receive_buffer::channel();
    let terminal = receiver.failure.clone();
    drop(receiver);
    assert!(!sender.send(Ok(Message::Text("discard after receiver drop".into()))));
    assert!(terminal.borrow().is_none());
}

#[tokio::test]
async fn handshake_probe_keeps_abrupt_close_error() {
    timeout(Duration::from_secs(/*secs*/ 5), async {
        struct NoAuth;
        impl crate::auth::AuthProvider for NoAuth {
            fn add_auth_headers(&self, _headers: &mut http::HeaderMap) {}
        }
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind probe");
        let address = listener.local_addr().expect("probe address");
        let server = tokio::spawn(async move {
            let (tcp, _) = listener.accept().await.expect("probe connection");
            let stream = tokio_tungstenite::accept_async(tcp)
                .await
                .expect("HTTP upgrade completes");
            // EOF without the WebSocket close handshake is a transport error.
            drop(stream);
        });
        let client = super::ResponsesWebsocketClient::new(
            crate::provider::Provider {
                name: "probe-regression".into(),
                base_url: format!("http://{address}"),
                query_params: None,
                headers: http::HeaderMap::new(),
                retry: crate::provider::RetryConfig {
                    max_attempts: 0,
                    base_delay: Duration::from_millis(/*millis*/ 1),
                    retry_429: false,
                    retry_5xx: false,
                    retry_transport: false,
                },
                stream_idle_timeout: Duration::from_secs(/*secs*/ 5),
            },
            std::sync::Arc::new(NoAuth),
        );
        let factory = codex_http_client::HttpClientFactory::new(
            codex_http_client::OutboundProxyPolicy::ReqwestDefault,
        );
        let result = client
            .probe_handshake(
                &factory,
                http::HeaderMap::new(),
                http::HeaderMap::new(),
                Duration::from_secs(/*secs*/ 1),
            )
            .await;
        assert!(matches!(
            result,
            Err(ApiError::Stream(message))
                if message.starts_with("failed to read websocket probe event:")
        ));
        server.await.expect("probe server completes");
    })
    .await
    .expect("bounded real handshake-probe regression");
}
