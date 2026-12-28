use super::run_websocket_connection;
use crate::OutgoingError;
use crate::OutgoingMessage;
use crate::OutgoingWriteTracker;
use crate::QueuedOutgoingMessage;
use crate::TransportEvent;
use codex_app_server_protocol::JSONRPCErrorError;
use codex_app_server_protocol::RequestId;
use futures::StreamExt;
use pretty_assertions::assert_eq;
use serde_json::json;
use tokio::net::TcpListener;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio::time::Duration;
use tokio::time::timeout;
use tokio_tungstenite::accept_async;
use tokio_tungstenite::connect_async;
use tokio_tungstenite::tungstenite::Message;
use tokio_util::task::AbortOnDropHandle;

#[tokio::test]
async fn websocket_transport_carries_original_ack_and_drain_through_the_actual_socket_write() {
    let listener = TcpListener::bind("127.0.0.1:0")
        .await
        .expect("loopback listener");
    let address = listener.local_addr().expect("listener address");
    let (events_tx, mut events_rx) = mpsc::channel(/*buffer*/ 4);
    let connection = AbortOnDropHandle::new(tokio::spawn(async move {
        let (socket, _) = listener.accept().await.expect("real client socket");
        let websocket = accept_async(socket).await.expect("real websocket upgrade");
        let (writer, reader) = websocket.split();
        run_websocket_connection(writer, reader, events_tx).await;
    }));
    let (mut client, _) = timeout(
        Duration::from_secs(/*secs*/ 5),
        connect_async(format!("ws://{address}/rpc")),
    )
    .await
    .expect("client upgrade deadline")
    .expect("real client websocket");
    let (connection_id, writer, disconnect) =
        match timeout(Duration::from_secs(/*secs*/ 5), events_rx.recv())
            .await
            .expect("opened deadline")
            .expect("opened event")
        {
            TransportEvent::ConnectionOpened {
                connection_id,
                writer,
                disconnect_sender: Some(disconnect),
                ..
            } => (connection_id, writer, disconnect),
            other => panic!("expected actual connection open, got {other:?}"),
        };
    let tracker = OutgoingWriteTracker::default();
    let (requested_tx, requested_rx) = oneshot::channel();
    writer
        .send(QueuedOutgoingMessage {
            message: OutgoingMessage::Error(OutgoingError {
                id: RequestId::Integer(71),
                error: JSONRPCErrorError {
                    code: -32000,
                    message: "final socket reply".to_owned(),
                    data: None,
                },
            }),
            write_complete_tx: Some(tracker.track(Some(requested_tx))),
        })
        .await
        .expect("queue original socket reply");
    let received = timeout(Duration::from_secs(/*secs*/ 5), client.next())
        .await
        .expect("wire reply deadline")
        .expect("wire reply")
        .expect("wire frame");
    let Message::Text(received) = received else {
        panic!("expected original JSON-RPC text frame");
    };
    assert_eq!(
        serde_json::from_str::<serde_json::Value>(&received).expect("wire JSON-RPC"),
        json!({"id": 71, "error": {"code": -32000, "message": "final socket reply"}})
    );
    timeout(Duration::from_secs(/*secs*/ 5), requested_rx)
        .await
        .expect("original acknowledgement deadline")
        .expect("actual socket completion");
    assert!(
        timeout(
            Duration::from_secs(/*secs*/ 5),
            tracker.wait_for_all_writes(),
        )
        .await
        .expect("write drain deadline")
    );
    assert!(!disconnect.is_cancelled());
    disconnect.cancel();
    assert!(matches!(
        timeout(Duration::from_secs(/*secs*/ 5), events_rx.recv())
            .await
            .expect("closed deadline")
            .expect("closed event"),
        TransportEvent::ConnectionClosed { connection_id: closed } if closed == connection_id
    ));
    timeout(Duration::from_secs(/*secs*/ 5), connection)
        .await
        .expect("connection cleanup deadline")
        .expect("connection owner joins");
}
