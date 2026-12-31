use super::read_bounded_line;
use super::read_stdio_messages;
use crate::outgoing_message::ConnectionId;
use crate::outgoing_message::QueuedOutgoingMessage;
use crate::transport::TransportEvent;
use codex_app_server_protocol::JSONRPCMessage;
use codex_app_server_protocol::JSONRPCRequest;
use codex_app_server_protocol::RequestId;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::io::ErrorKind;
use tokio::io::BufReader;
use tokio::sync::mpsc;
use tokio::sync::oneshot;

async fn collect_stdio_events(
    input: &[u8],
    max_message_size: usize,
) -> (Vec<TransportEvent>, Result<String, oneshot::error::RecvError>) {
    let (event_tx, mut event_rx) = mpsc::channel(/*buffer*/ 8);
    let (writer_tx, _writer_rx) = mpsc::channel::<QueuedOutgoingMessage>(/*buffer*/ 8);
    let (name_tx, name_rx) = oneshot::channel();
    read_stdio_messages(
        BufReader::with_capacity(/*capacity*/ 1, input),
        &event_tx,
        &writer_tx,
        ConnectionId(17),
        name_tx,
        max_message_size,
    )
    .await;
    drop(event_tx);
    let mut events = Vec::new();
    while let Some(event) = event_rx.recv().await {
        events.push(event);
    }
    (events, name_rx.await)
}

#[tokio::test]
async fn bounded_lines_preserve_fragmented_utf8_crlf_and_final_eof() {
    let mut input = BufReader::with_capacity(/*capacity*/ 1, "é\r\n\nlast\r".as_bytes());
    assert_eq!(
        read_bounded_line(&mut input, /*max_message_size*/ 5)
            .await
            .unwrap(),
        Some("é".to_string())
    );
    assert_eq!(
        read_bounded_line(&mut input, /*max_message_size*/ 5)
            .await
            .unwrap(),
        Some(String::new())
    );
    assert_eq!(
        read_bounded_line(&mut input, /*max_message_size*/ 5)
            .await
            .unwrap(),
        Some("last\r".to_string())
    );
    assert_eq!(
        read_bounded_line(&mut input, /*max_message_size*/ 5)
            .await
            .unwrap(),
        None
    );
}

#[tokio::test]
async fn bounded_lines_accept_exact_limit_with_lf_crlf_or_eof() {
    for bytes in [b"abcd\n".as_slice(), b"abcd\r\n", b"abcd"] {
        let mut input = BufReader::with_capacity(/*capacity*/ 1, bytes);
        assert_eq!(
            read_bounded_line(&mut input, /*max_message_size*/ 4)
                .await
                .unwrap(),
            Some("abcd".to_string())
        );
        assert_eq!(
            read_bounded_line(&mut input, /*max_message_size*/ 4)
                .await
                .unwrap(),
            None
        );
    }
}

#[tokio::test]
async fn oversized_line_stops_consuming_at_the_framing_bound() {
    let bytes = vec![b'x'; 4096];
    let mut input = bytes.as_slice();
    let error = read_bounded_line(&mut input, /*max_message_size*/ 4)
        .await
        .unwrap_err();
    assert_eq!(error.kind(), ErrorKind::InvalidData);
    assert_eq!(input.len(), bytes.len() - 6);
}

#[tokio::test]
async fn bare_cr_is_payload_and_invalid_utf8_is_rejected() {
    for bytes in [b"abcd\r".as_slice(), b"\xff\n"] {
        let mut input = BufReader::with_capacity(/*capacity*/ 1, bytes);
        let error = read_bounded_line(&mut input, /*max_message_size*/ 4)
            .await
            .unwrap_err();
        assert_eq!(error.kind(), ErrorKind::InvalidData);
    }
}

#[tokio::test]
async fn overflowed_limit_rejects_before_consuming_input() {
    let mut input = b"untouched\n".as_slice();
    let error = read_bounded_line(&mut input, usize::MAX)
        .await
        .unwrap_err();
    assert_eq!(error.kind(), ErrorKind::InvalidInput);
    assert_eq!(input, b"untouched\n");
}

#[tokio::test]
async fn stdio_loop_preserves_initialize_and_multiple_frames_then_closes() {
    let initialize = JSONRPCMessage::Request(JSONRPCRequest {
        id: RequestId::Integer(1),
        method: "initialize".to_string(),
        params: Some(json!({ "clientInfo": { "name": "bounded-reader", "version": "1.0" } })),
        trace: None,
    });
    let next = JSONRPCMessage::Request(JSONRPCRequest {
        id: RequestId::Integer(2),
        method: "config/read".to_string(),
        params: None,
        trace: None,
    });
    let input = format!(
        "{}\r\nnot-json\n{}",
        serde_json::to_string(&initialize).unwrap(),
        serde_json::to_string(&next).unwrap(),
    );
    let (events, name) = collect_stdio_events(input.as_bytes(), /*max_message_size*/ 512).await;
    assert_eq!(name.unwrap(), "bounded-reader");
    assert_eq!(events.len(), 3);
    for (event, expected) in events[..2].iter().zip([initialize, next]) {
        match event {
            TransportEvent::IncomingMessage {
                connection_id,
                message,
            } => {
                assert_eq!(*connection_id, ConnectionId(17));
                assert_eq!(message, &expected);
            }
            other => panic!("expected incoming frame, got {other:?}"),
        }
    }
    assert!(matches!(
        events[2],
        TransportEvent::ConnectionClosed {
            connection_id: ConnectionId(17)
        }
    ));
}

#[tokio::test]
async fn stdio_loop_closes_on_oversize_or_invalid_utf8_without_forwarding_tail() {
    let first = JSONRPCMessage::Request(JSONRPCRequest {
        id: RequestId::Integer(3),
        method: "config/read".to_string(),
        params: None,
        trace: None,
    });
    let first_json = serde_json::to_string(&first).unwrap();
    let max_message_size = first_json.len();
    let mut oversized = vec![b'x'; max_message_size + 1];
    oversized.push(b'\n');
    for invalid in [oversized, vec![0xff, b'\n']] {
        let mut input = first_json.as_bytes().to_vec();
        input.push(b'\n');
        input.extend_from_slice(&invalid);
        input.extend_from_slice(first_json.as_bytes());
        input.push(b'\n');
        let (events, name) = collect_stdio_events(&input, max_message_size).await;
        assert!(name.is_err());
        assert_eq!(events.len(), 2);
        match &events[0] {
            TransportEvent::IncomingMessage { message, .. } => assert_eq!(message, &first),
            other => panic!("expected the first frame, got {other:?}"),
        }
        assert!(matches!(
            events[1],
            TransportEvent::ConnectionClosed {
                connection_id: ConnectionId(17)
            }
        ));
    }
}
