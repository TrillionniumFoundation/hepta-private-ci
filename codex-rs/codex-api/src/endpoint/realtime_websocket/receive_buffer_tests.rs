use super::*;
use crate::endpoint::websocket_receive_limits::MESSAGE_LIMIT;
use crate::endpoint::websocket_receive_limits::OVERFLOW;
use crate::endpoint::websocket_receive_limits::PAYLOAD_LIMIT;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::task::Poll;
use std::time::Duration;
use tokio::net::TcpListener;
use tokio::time::timeout;
use tokio_tungstenite::accept_async;
use tokio_tungstenite::connect_async;

async fn socket_pair() -> (
    WebSocketStream<MaybeTlsStream<TcpStream>>,
    WebSocketStream<TcpStream>,
) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let (server, client) = tokio::join!(
        async {
            let (stream, _) = listener.accept().await.unwrap();
            accept_async(stream).await.unwrap()
        },
        async { connect_async(format!("ws://{address}")).await.unwrap().0 },
    );
    (client, server)
}

async fn assert_pump_overflow(frame: Message, count: usize) {
    let (client, mut server) = socket_pair().await;
    let (mut stream, rx_message) = WsStream::new(client);
    let (release, held) = oneshot::channel();
    let server = tokio::spawn(async move {
        for _ in 0..count {
            server.send(frame.clone()).await.unwrap();
        }
        // A pong proves that the live pump consumed every preceding frame
        // while the event consumer remained idle, including at the limit.
        server.send(Message::Ping(b"full".to_vec().into())).await.unwrap();
        assert_eq!(
            timeout(Duration::from_secs(/*secs*/ 10), server.next())
                .await
                .unwrap()
                .unwrap()
                .unwrap(),
            Message::Pong(b"full".to_vec().into())
        );
        server.send(Message::Text("x".into())).await.unwrap();
        // Do not let peer EOF masquerade as the overflow exit.
        let _ = held.await;
    });
    timeout(Duration::from_secs(/*secs*/ 10), &mut stream.pump_task)
        .await
        .expect("overflow must stop the live pump without consumer progress")
        .unwrap();
    assert_eq!(rx_message.messages.len(), count);
    let connection = RealtimeWebsocketConnection::new(
        stream,
        rx_message,
        RealtimeEventParser::FramelessBidi,
        RealtimeTranscriptState::default(),
    );
    let events = connection.events();
    let cloned = events.clone();
    let (first, second) = tokio::join!(events.next_event(), cloned.next_event());
    let errors: Vec<_> = [first, second]
        .into_iter()
        .filter_map(|result| match result {
            Err(ApiError::Stream(error)) => Some(error),
            Ok(None) => None,
            other => panic!("unexpected overflow result: {other:?}"),
        })
        .collect();
    assert_eq!(
        errors,
        vec![format!(
            "failed to read websocket message: {}",
            WsError::Io(std::io::Error::other(OVERFLOW))
        )]
    );
    assert_eq!(connection.next_event().await.unwrap(), None);
    release.send(()).unwrap();
    server.await.unwrap();
}

#[tokio::test]
async fn idle_consumer_is_bounded_by_frame_count_even_for_empty_frames() {
    assert_pump_overflow(Message::Text("".into()), MESSAGE_LIMIT).await;
}

#[tokio::test]
async fn idle_consumer_is_bounded_by_total_payload_bytes() {
    let frame_bytes = 1024 * 1024;
    assert_pump_overflow(
        Message::Text("x".repeat(frame_bytes).into()),
        PAYLOAD_LIMIT as usize / frame_bytes,
    )
    .await;
}

#[tokio::test]
async fn full_queue_preserves_original_transport_error() {
    let (mut sender, receiver) = receive_buffer::channel();
    for _ in 0..MESSAGE_LIMIT {
        assert!(sender.send(Ok(Message::Text("".into()))));
    }
    assert!(!sender.send(Err(WsError::Io(std::io::Error::from_raw_os_error(/*code*/ 13)))));
    match receiver.recv().await.unwrap() {
        Err(WsError::Io(error)) => assert_eq!(error.raw_os_error(), Some(13)),
        other => panic!("lost original transport error: {other:?}"),
    }
    assert!(receiver.clone().recv().await.is_err());
}

#[tokio::test]
async fn payload_permits_return_when_message_is_dequeued() {
    let (mut sender, receiver) = receive_buffer::channel();
    let payload = Message::Binary(vec![0; PAYLOAD_LIMIT as usize].into());
    assert!(sender.send(Ok(payload.clone())));
    assert_eq!(receiver.recv().await.unwrap().unwrap(), payload);
    assert!(sender.send(Ok(payload.clone())));
    assert_eq!(receiver.recv().await.unwrap().unwrap(), payload);
}

#[tokio::test]
async fn cancelled_receive_and_last_receiver_drop_use_live_pump() {
    let (client, mut server) = socket_pair().await;
    let (mut stream, receiver) = WsStream::new(client);
    let cloned = receiver.clone();
    let mut waiting = Box::pin(receiver.recv());
    std::future::poll_fn(|cx| {
        assert!(std::future::Future::poll(waiting.as_mut(), cx).is_pending());
        Poll::Ready(())
    })
    .await;
    drop(waiting);
    drop(receiver);
    server
        .send(Message::Text("after cancellation".into()))
        .await
        .unwrap();
    assert_eq!(
        timeout(Duration::from_secs(/*secs*/ 10), cloned.recv())
            .await
            .unwrap()
            .unwrap()
            .unwrap(),
        Message::Text("after cancellation".into())
    );
    drop(cloned);
    timeout(Duration::from_secs(/*secs*/ 10), &mut stream.pump_task)
        .await
        .expect("last event receiver drop must wake the idle pump")
        .unwrap();
    drop(server);
}

#[tokio::test]
async fn dropping_stream_stops_idle_pump() {
    let (client, server) = socket_pair().await;
    let (stream, receiver) = WsStream::new(client);
    drop(stream);
    assert!(
        timeout(Duration::from_secs(/*secs*/ 10), receiver.recv())
            .await
            .unwrap()
            .is_err()
    );
    drop(server);
}

#[tokio::test]
async fn ordinary_transport_error_follows_fifo_events() {
    let (client, mut server) = socket_pair().await;
    let (mut stream, receiver) = WsStream::new(client);
    let server = tokio::spawn(async move {
        for id in ["first", "second"] {
            server
                .send(Message::Text(
                    json!({"type": "session.updated", "session": {"id": id}})
                        .to_string()
                        .into(),
                ))
                .await
                .unwrap();
        }
        // Drop without a close frame: the real read error must remain in FIFO.
    });
    timeout(Duration::from_secs(/*secs*/ 10), &mut stream.pump_task)
        .await
        .unwrap()
        .unwrap();
    let connection = RealtimeWebsocketConnection::new(
        stream,
        receiver,
        RealtimeEventParser::V1,
        RealtimeTranscriptState::default(),
    );
    for id in ["first", "second"] {
        assert_eq!(
            connection.next_event().await.unwrap(),
            Some(RealtimeEvent::SessionUpdated {
                realtime_session_id: id.to_string(),
                instructions: None,
            })
        );
    }
    let error = connection.next_event().await.unwrap_err();
    assert!(matches!(error, ApiError::Stream(message)
        if message.starts_with("failed to read websocket message: ")));
    assert_eq!(connection.next_event().await.unwrap(), None);
    server.await.unwrap();
}
