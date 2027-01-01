use super::*;
use codex_app_server_protocol::JSONRPCNotification;
use codex_app_server_protocol::JSONRPCRequest;
use codex_app_server_protocol::RequestId;
use pretty_assertions::assert_eq;
use serde_json::json;

fn initialize_envelope() -> ClientEnvelope {
    ClientEnvelope {
        event: ClientEvent::ClientMessage {
            message: JSONRPCMessage::Request(JSONRPCRequest {
                id: RequestId::Integer(1),
                method: "initialize".to_string(),
                params: Some(json!({
                    "clientInfo": {
                        "name": "remote-test-client",
                        "version": "0.1.0"
                    }
                })),
                trace: None,
            }),
        },
        client_id: ClientId("client-1".to_string()),
        stream_id: Some(StreamId("stream-1".to_string())),
        seq_id: Some(0),
        cursor: None,
    }
}

async fn receive_open(
    events: &mut mpsc::Receiver<TransportEvent>,
) -> (
    ConnectionId,
    mpsc::Sender<QueuedOutgoingMessage>,
    CancellationToken,
) {
    let opened = match events.recv().await.expect("connection opened event") {
        TransportEvent::ConnectionOpened {
            connection_id,
            writer,
            disconnect_sender: Some(disconnect_sender),
            ..
        } => (connection_id, writer, disconnect_sender),
        other => panic!("expected connection opened, got {other:?}"),
    };
    match events.recv().await.expect("initialize event") {
        TransportEvent::IncomingMessage { connection_id, .. } => {
            assert_eq!(connection_id, opened.0);
        }
        other => panic!("expected incoming initialize, got {other:?}"),
    }
    opened
}

#[tokio::test(flavor = "current_thread")]
async fn replaced_outbound_completion_does_not_close_current_connection() {
    let (server_event_tx, _server_event_rx) = mpsc::channel(CHANNEL_CAPACITY);
    let (transport_event_tx, mut events) = mpsc::channel(CHANNEL_CAPACITY);
    let shutdown_token = CancellationToken::new();
    let mut tracker = ClientTracker::new(server_event_tx, transport_event_tx, &shutdown_token);

    tracker
        .handle_message(initialize_envelope())
        .await
        .expect("first initialize");
    let (old_id, old_writer, _) = receive_open(&mut events).await;

    tracker
        .handle_message(initialize_envelope())
        .await
        .expect("same-key reinitialize");
    match events.recv().await.expect("old connection closed") {
        TransportEvent::ConnectionClosed { connection_id } => assert_eq!(connection_id, old_id),
        other => panic!("expected old connection closed, got {other:?}"),
    }
    let (new_id, new_writer, new_disconnect) = receive_open(&mut events).await;
    assert_ne!(old_id, new_id);

    // Observe the real cancelled receiver being dropped, without assuming a yield schedule.
    timeout(Duration::from_secs(/*secs*/ 1), old_writer.closed())
        .await
        .expect("old outbound receiver should close");
    assert!(
        timeout(
            Duration::from_millis(/*millis*/ 20),
            tracker.bookkeep_join_set()
        )
        .await
        .is_err(),
        "stale completion must not request closure of the replacement"
    );
    // This also checks that bookkeeping consumed the old completion, rather than never polling it.
    assert_eq!(tracker.join_set.len(), 1);
    let key = (
        ClientId("client-1".to_string()),
        StreamId("stream-1".to_string()),
    );
    assert_eq!(
        tracker
            .clients
            .get(&key)
            .map(|client| (client.connection_id, client.disconnect_token.is_cancelled())),
        Some((new_id, false))
    );
    assert!(!new_writer.is_closed());

    tracker
        .handle_message(ClientEnvelope {
            event: ClientEvent::ClientMessage {
                message: JSONRPCMessage::Notification(JSONRPCNotification {
                    method: "initialized".to_string(),
                    params: None,
                }),
            },
            client_id: key.0.clone(),
            stream_id: Some(key.1.clone()),
            seq_id: Some(1),
            cursor: None,
        })
        .await
        .expect("replacement should still forward messages");
    match events.recv().await.expect("replacement followup") {
        TransportEvent::IncomingMessage { connection_id, .. } => assert_eq!(connection_id, new_id),
        other => panic!("expected replacement incoming message, got {other:?}"),
    }

    new_disconnect.cancel();
    let completed = timeout(Duration::from_secs(/*secs*/ 1), tracker.bookkeep_join_set())
        .await
        .expect("current completion should be returned")
        .expect("current connection key");
    assert_eq!(completed, key);
    tracker
        .close_client(&completed)
        .await
        .expect("normal caller should close current connection");
    match events.recv().await.expect("current connection closed") {
        TransportEvent::ConnectionClosed { connection_id } => assert_eq!(connection_id, new_id),
        other => panic!("expected current connection closed, got {other:?}"),
    }
    assert!(tracker.clients.is_empty());
}

#[tokio::test]
async fn completion_for_removed_client_still_returns_stream_for_cleanup() {
    let (server_event_tx, _server_event_rx) = mpsc::channel(CHANNEL_CAPACITY);
    let (transport_event_tx, mut events) = mpsc::channel(CHANNEL_CAPACITY);
    let shutdown_token = CancellationToken::new();
    let mut tracker = ClientTracker::new(server_event_tx, transport_event_tx, &shutdown_token);
    tracker
        .handle_message(initialize_envelope())
        .await
        .expect("initialize");
    let (connection_id, writer, _) = receive_open(&mut events).await;
    let key = (
        ClientId("client-1".to_string()),
        StreamId("stream-1".to_string()),
    );
    tracker.close_client(&key).await.expect("explicit close");
    match events.recv().await.expect("connection closed") {
        TransportEvent::ConnectionClosed {
            connection_id: closed_id,
        } => assert_eq!(closed_id, connection_id),
        other => panic!("expected connection closed, got {other:?}"),
    }
    timeout(Duration::from_secs(/*secs*/ 1), writer.closed())
        .await
        .expect("removed outbound receiver should close");
    let completed = timeout(Duration::from_secs(/*secs*/ 1), tracker.bookkeep_join_set())
        .await
        .expect("removed completion should be returned")
        .expect("stream cleanup key");
    assert_eq!(completed, key);
    tracker
        .close_client(&completed)
        .await
        .expect("the caller's repeated close stays a no-op");
    assert!(tracker.clients.is_empty());
    assert_eq!(tracker.join_set.len(), 0);
    assert!(matches!(
        events.try_recv(),
        Err(mpsc::error::TryRecvError::Empty)
    ));
}
