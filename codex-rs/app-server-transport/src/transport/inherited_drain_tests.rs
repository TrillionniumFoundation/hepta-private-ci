use std::fs::Metadata;
use std::os::fd::OwnedFd;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;

use codex_app_server_protocol::ClientResponsePayload;
use codex_app_server_protocol::RequestId;
use codex_app_server_protocol::ThreadArchiveResponse;
use codex_uds::UnixStream;
use codex_utils_absolute_path::AbsolutePathBuf;
use futures::StreamExt;
use pretty_assertions::assert_eq;
use serde_json::json;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::sync::mpsc;
use tokio::time::Duration;
use tokio::time::timeout;
use tokio_tungstenite::WebSocketStream;
use tokio_tungstenite::client_async;
use tokio_tungstenite::tungstenite::Message;
use tokio_util::sync::CancellationToken;
use tokio_util::task::AbortOnDropHandle;

use super::InheritedControlSocket;
use super::TransportEvent;
use super::start_inherited_control_socket_acceptor_with_connection_shutdown;
use crate::OutgoingMessage;
use crate::OutgoingResponse;
use crate::QueuedOutgoingMessage;

fn inherited_listener() -> (tempfile::TempDir, PathBuf, InheritedControlSocket) {
    let directory = tempfile::tempdir().expect("fixture directory");
    let path = directory.path().join("original.sock");
    let listener = std::os::unix::net::UnixListener::bind(&path).expect("fixture listener");
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600))
        .expect("private socket");
    let socket = InheritedControlSocket::from_inherited(
        OwnedFd::from(listener),
        AbsolutePathBuf::from_absolute_path(&path).expect("absolute socket path"),
    )
    .expect("adopt original listener");
    (directory, path, socket)
}

async fn connect(path: &Path) -> WebSocketStream<UnixStream> {
    let stream = UnixStream::connect(path)
        .await
        .expect("connect to original listener");
    timeout(
        Duration::from_secs(2),
        client_async("ws://localhost/rpc", stream),
    )
    .await
    .expect("upgrade deadline")
    .expect("real websocket upgrade")
    .0
}

async fn next_event(receiver: &mut mpsc::Receiver<TransportEvent>) -> TransportEvent {
    timeout(Duration::from_secs(2), receiver.recv())
        .await
        .expect("transport event deadline")
        .expect("transport event")
}

async fn assert_peer_closed(websocket: &mut WebSocketStream<UnixStream>) {
    let closed = timeout(Duration::from_secs(2), websocket.next())
        .await
        .expect("connection close deadline");
    assert!(matches!(
        closed,
        None | Some(Err(_)) | Some(Ok(Message::Close(_)))
    ));
}

fn assert_original_socket(path: &Path, before: &Metadata) {
    let after = std::fs::metadata(path).expect("external owner retains original socket node");
    assert_eq!(
        (
            after.dev(),
            after.ino(),
            after.uid(),
            after.gid(),
            after.mode()
        ),
        (
            before.dev(),
            before.ino(),
            before.uid(),
            before.gid(),
            before.mode()
        )
    );
}

#[tokio::test]
async fn inherited_drain_delivers_final_reply_and_reports_connection_closed() {
    let (_directory, path, socket) = inherited_listener();
    let before = std::fs::metadata(&path).expect("original socket");
    let (sender, mut receiver) = mpsc::channel(8);
    let acceptor_shutdown = CancellationToken::new();
    let connection_shutdown = CancellationToken::new();
    let _acceptor_owner = acceptor_shutdown.clone().drop_guard();
    let _connection_owner = connection_shutdown.clone().drop_guard();
    let acceptor = AbortOnDropHandle::new(
        start_inherited_control_socket_acceptor_with_connection_shutdown(
            socket,
            sender,
            acceptor_shutdown.clone(),
            connection_shutdown.clone(),
        ),
    );
    let mut websocket = connect(&path).await;
    let (connection_id, writer, disconnect) = match next_event(&mut receiver).await {
        TransportEvent::ConnectionOpened {
            connection_id,
            writer,
            disconnect_sender: Some(disconnect),
            ..
        } => (connection_id, writer, disconnect),
        event => panic!("expected live connection, received {event:?}"),
    };

    acceptor_shutdown.cancel();
    timeout(Duration::from_secs(2), acceptor)
        .await
        .expect("acceptor drain deadline")
        .expect("acceptor exits cleanly");
    assert_eq!(
        std::os::unix::net::UnixStream::connect(&path)
            .expect_err("drain closes listener")
            .kind(),
        std::io::ErrorKind::ConnectionRefused
    );
    assert!(!connection_shutdown.is_cancelled());
    assert!(!disconnect.is_cancelled());

    writer
        .send(QueuedOutgoingMessage::new(OutgoingMessage::Response(
            OutgoingResponse {
                id: RequestId::Integer(7),
                result: Box::new(ClientResponsePayload::ThreadArchive(
                    ThreadArchiveResponse {},
                )),
            },
        )))
        .await
        .expect("in-flight response is accepted after admission closes");
    let reply = timeout(Duration::from_secs(2), websocket.next())
        .await
        .expect("final reply deadline")
        .expect("final reply frame")
        .expect("final reply remains connected");
    let Message::Text(reply) = reply else {
        panic!("expected original JSON-RPC response");
    };
    assert_eq!(
        serde_json::from_str::<serde_json::Value>(&reply).expect("original response wire"),
        json!({ "id": 7, "result": {} })
    );

    disconnect.cancel();
    assert!(matches!(
        next_event(&mut receiver).await,
        TransportEvent::ConnectionClosed { connection_id: closed } if closed == connection_id
    ));
    assert_peer_closed(&mut websocket).await;
    assert!(
        !connection_shutdown.is_cancelled(),
        "one connection cannot cancel its owner"
    );
    assert_original_socket(&path, &before);
}

#[tokio::test]
async fn inherited_split_lifecycle_startup_error_closes_connections_and_keeps_socket_path() {
    let (_directory, path, socket) = inherited_listener();
    let before = std::fs::metadata(&path).expect("original socket");
    let (sender, mut receiver) = mpsc::channel(8);
    let acceptor_shutdown = CancellationToken::new();
    let connection_shutdown = CancellationToken::new();
    let acceptor = AbortOnDropHandle::new(
        start_inherited_control_socket_acceptor_with_connection_shutdown(
            socket,
            sender,
            acceptor_shutdown.clone(),
            connection_shutdown.clone(),
        ),
    );
    let mut websocket = connect(&path).await;
    let (connection_id, _retained_writer) = match next_event(&mut receiver).await {
        TransportEvent::ConnectionOpened {
            connection_id,
            writer,
            ..
        } => (connection_id, writer),
        event => panic!("expected live connection, received {event:?}"),
    };
    let failed: std::io::Result<()> = async {
        let _acceptor_owner = acceptor_shutdown.clone().drop_guard();
        let _connection_owner = connection_shutdown.clone().drop_guard();
        Err(std::io::Error::other(
            "fixture startup failed after the original upgrade",
        ))
    }
    .await;
    assert!(failed.is_err());
    timeout(Duration::from_secs(2), acceptor)
        .await
        .expect("failed startup acceptor deadline")
        .expect("acceptor exits cleanly");
    assert!(matches!(
        next_event(&mut receiver).await,
        TransportEvent::ConnectionClosed { connection_id: closed } if closed == connection_id
    ));
    assert_peer_closed(&mut websocket).await;
    assert_eq!(
        std::os::unix::net::UnixStream::connect(&path)
            .expect_err("failed startup closes listener")
            .kind(),
        std::io::ErrorKind::ConnectionRefused
    );
    assert_original_socket(&path, &before);
}

#[tokio::test]
async fn inherited_drain_stops_unfinished_websocket_upgrade() {
    let (_directory, path, socket) = inherited_listener();
    let before = std::fs::metadata(&path).expect("original socket");
    let (sender, mut receiver) = mpsc::channel(8);
    let acceptor_shutdown = CancellationToken::new();
    let connection_shutdown = CancellationToken::new();
    let _acceptor_owner = acceptor_shutdown.clone().drop_guard();
    let _connection_owner = connection_shutdown.clone().drop_guard();
    let acceptor = AbortOnDropHandle::new(
        start_inherited_control_socket_acceptor_with_connection_shutdown(
            socket,
            sender,
            acceptor_shutdown.clone(),
            connection_shutdown.clone(),
        ),
    );
    let mut unfinished = UnixStream::connect(&path)
        .await
        .expect("pending upgrade connection");
    unfinished
        .write_all(b"GET /rpc HTTP/1.1\r\nHost: localhost\r\n")
        .await
        .expect("partial real HTTP upgrade");
    // Complete a later connection so the accept loop has processed the earlier
    // connection while its unfinished upgrade remains pending in a separate task.
    let mut established = connect(&path).await;
    let (connection_id, _retained_writer, disconnect) = match next_event(&mut receiver).await {
        TransportEvent::ConnectionOpened {
            connection_id,
            writer,
            disconnect_sender: Some(disconnect),
            ..
        } => (connection_id, writer, disconnect),
        event => panic!("expected only the completed upgrade, received {event:?}"),
    };

    acceptor_shutdown.cancel();
    timeout(Duration::from_secs(2), acceptor)
        .await
        .expect("acceptor drain deadline")
        .expect("acceptor exits cleanly");
    let mut byte = [0_u8; 1];
    let closed = timeout(Duration::from_secs(2), unfinished.read(&mut byte))
        .await
        .expect("unfinished upgrade must stop with admission");
    assert!(matches!(closed, Ok(0) | Err(_)));
    assert!(!disconnect.is_cancelled());
    assert!(matches!(
        receiver.try_recv(),
        Err(mpsc::error::TryRecvError::Empty)
    ));

    connection_shutdown.cancel();
    assert!(matches!(
        next_event(&mut receiver).await,
        TransportEvent::ConnectionClosed { connection_id: closed } if closed == connection_id
    ));
    assert_peer_closed(&mut established).await;
    assert_original_socket(&path, &before);
}
