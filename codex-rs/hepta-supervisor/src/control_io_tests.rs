use std::io::Read;
use std::io::Write;
use std::net::Shutdown;
use std::os::unix::net::UnixStream;
use std::time::Duration;

use pretty_assertions::assert_eq;

use super::finish_write_shutdown;

#[test]
fn closed_peer_preserves_a_complete_buffered_response() -> std::io::Result<()> {
    let (mut client, mut peer) = UnixStream::pair()?;
    let response = b"{\"request_id\":17,\"complete\":true}\n";
    client.set_read_timeout(Some(Duration::from_secs(1)))?;
    peer.write_all(response)?;
    drop(peer);
    finish_write_shutdown(client.shutdown(Shutdown::Write))?;
    let mut received = Vec::new();
    client.read_to_end(&mut received)?;
    assert_eq!(received, response);
    Ok(())
}

#[tokio::test]
async fn async_closed_peer_preserves_a_complete_buffered_response() -> std::io::Result<()> {
    use tokio::io::AsyncReadExt;
    use tokio::io::AsyncWriteExt;

    let (client, mut peer) = tokio::net::UnixStream::pair()?;
    let response = b"{\"request_id\":19,\"complete\":true}\n";
    peer.write_all(response).await?;
    drop(peer);
    let (mut reader, mut writer) = tokio::io::split(client);
    finish_write_shutdown(writer.shutdown().await)?;
    let mut received = Vec::new();
    tokio::time::timeout(Duration::from_secs(1), reader.read_to_end(&mut received)).await??;
    assert_eq!(received, response);
    Ok(())
}

#[tokio::test]
async fn client_rejects_peer_close_without_a_response() -> anyhow::Result<()> {
    use tokio::io::AsyncBufReadExt;
    use tokio::io::AsyncReadExt;
    use tokio::io::BufReader;

    let temp = tempfile::Builder::new()
        .prefix("hsup-close-")
        .tempdir_in("/tmp")?;
    let socket = temp.path().join("control.sock");
    let listener = tokio::net::UnixListener::bind(&socket)?;
    let peer = tokio::spawn(async move {
        let (stream, _) = listener.accept().await?;
        let mut reader = BufReader::new(stream).take(65_537);
        let mut request = Vec::new();
        reader.read_until(b'\n', &mut request).await?;
        assert!(request.ends_with(b"\n"));
        Ok::<(), std::io::Error>(())
    });
    let client = crate::SupervisordClient::new(socket)?;
    assert!(
        client.health().await.is_err(),
        "EOF is not a health response"
    );
    tokio::time::timeout(Duration::from_secs(1), peer).await???;
    Ok(())
}

#[test]
fn shutdown_only_tolerates_not_connected() {
    for kind in [
        std::io::ErrorKind::BrokenPipe,
        std::io::ErrorKind::ConnectionReset,
        std::io::ErrorKind::TimedOut,
        std::io::ErrorKind::PermissionDenied,
        std::io::ErrorKind::Interrupted,
    ] {
        let error = finish_write_shutdown(Err(std::io::Error::from(kind)))
            .expect_err("non-closure errors must remain visible");
        assert_eq!(error.kind(), kind);
    }
}
