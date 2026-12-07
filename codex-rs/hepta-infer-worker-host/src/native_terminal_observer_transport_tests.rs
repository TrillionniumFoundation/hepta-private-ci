//! A complete reply remains usable after the authenticated peer closes.
//! Endpoint changes and incomplete frames still reject without a credential fallback.
use super::*;
use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;
use tokio::io::AsyncReadExt;
use tokio::net::UnixListener;
use tokio::net::UnixStream;

const REQUEST: &[u8] = b"bounded authored request";
const RESPONSE: &[u8] = b"retained exact observer reply";

enum Reply {
    Complete,
    Truncated,
    ReplacedSocket,
    WritableAncestor,
}

struct Fixture {
    _directory: tempfile::TempDir,
    listener: UnixListener,
    endpoint: UnixNativeTerminalObserverV1,
}

fn fixture() -> Fixture {
    let directory = tempfile::tempdir().unwrap();
    let parent = directory.path().canonicalize().unwrap();
    std::fs::set_permissions(&parent, std::fs::Permissions::from_mode(/*mode*/ 0o700)).unwrap();
    let socket = parent.join("observer.sock");
    let listener = UnixListener::bind(&socket).unwrap();
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(/*mode*/ 0o600)).unwrap();
    let endpoint = UnixNativeTerminalObserverV1::new(UnixNativeObserverConfigV1 {
        socket,
        uid: rustix::process::geteuid().as_raw(),
        principal_id: StableId::new("closed-peer-qualification").unwrap(),
        timeout: Duration::from_secs(/*secs*/ 2),
    })
    .unwrap();
    Fixture {
        _directory: directory,
        listener,
        endpoint,
    }
}

async fn read_original_request(stream: &mut UnixStream) {
    let mut prefix = [0_u8; 4];
    stream.read_exact(&mut prefix).await.unwrap();
    assert_eq!(u32::from_be_bytes(prefix) as usize, REQUEST.len());
    let mut request = vec![0; REQUEST.len()];
    stream.read_exact(&mut request).await.unwrap();
    assert_eq!(request, REQUEST);
}

async fn close_after_reply(listener: UnixListener, socket: PathBuf, reply: Reply) {
    let (mut stream, _) = listener.accept().await.unwrap();
    // Receiving the exact request proves the client already authenticated this
    // connection before disclosing any bytes. No test credential is injected.
    read_original_request(&mut stream).await;
    let _replacement = if matches!(reply, Reply::ReplacedSocket) {
        std::fs::rename(&socket, socket.with_extension("original")).unwrap();
        let replacement = UnixListener::bind(&socket).unwrap();
        std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(/*mode*/ 0o600)).unwrap();
        Some(replacement)
    } else {
        None
    };
    if matches!(reply, Reply::WritableAncestor) {
        std::fs::set_permissions(
            socket.parent().unwrap(),
            std::fs::Permissions::from_mode(/*mode*/ 0o722),
        )
        .unwrap();
    }
    let mut frame = (RESPONSE.len() as u32).to_be_bytes().to_vec();
    frame.extend_from_slice(RESPONSE);
    if matches!(reply, Reply::Truncated) {
        let _ = frame.pop();
    }
    stream.writable().await.unwrap();
    let written = stream.try_write(&frame).unwrap();
    assert_eq!(written, frame.len());
    // There is deliberately no await between this small single write and drop.
    // The current-thread runtime cannot resume the client until after close.
    drop(stream);
}

async fn exchange(reply: Reply) -> Result<Vec<u8>> {
    let Fixture {
        _directory,
        listener,
        endpoint,
    } = fixture();
    let peer = tokio::spawn(close_after_reply(
        listener,
        endpoint.config.socket.clone(),
        reply,
    ));
    let result = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 2),
        endpoint.exchange_bytes(REQUEST.to_vec()),
    )
    .await
    .expect("bounded local test exchange");
    peer.await.unwrap();
    result
}

#[tokio::test(flavor = "current_thread")]
async fn observer_closed_peer_keeps_complete_response() {
    assert_eq!(exchange(Reply::Complete).await.unwrap(), RESPONSE);
}

#[tokio::test(flavor = "current_thread")]
async fn observer_closed_peer_rejects_truncated_response() {
    let error = exchange(Reply::Truncated).await.unwrap_err();
    let error = error.downcast_ref::<std::io::Error>().unwrap();
    assert_eq!(error.kind(), std::io::ErrorKind::UnexpectedEof);
}

#[tokio::test(flavor = "current_thread")]
async fn observer_closed_peer_rejects_replaced_socket() {
    assert!(
        exchange(Reply::ReplacedSocket)
            .await
            .unwrap_err()
            .to_string()
            .contains("socket changed")
    );
}

#[tokio::test(flavor = "current_thread")]
async fn observer_closed_peer_rejects_writable_ancestor() {
    assert!(
        exchange(Reply::WritableAncestor)
            .await
            .unwrap_err()
            .to_string()
            .contains("ancestry is not protected")
    );
}
