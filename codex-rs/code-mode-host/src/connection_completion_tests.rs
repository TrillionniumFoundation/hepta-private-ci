use std::io;
use std::sync::Arc;

use anyhow::Context;
use codex_code_mode_protocol::host::ClientToHost;
use codex_code_mode_protocol::host::FramedReader;
use pretty_assertions::assert_eq;
use tokio::io::AsyncWriteExt;
use tokio::sync::mpsc;
use tokio::task::JoinError;
use tokio::time::error::Elapsed;

use super::ConnectionCleanupError;
use super::finish_connection;
use crate::peer::HostPeer;

fn peer() -> Arc<HostPeer> {
    const CAPACITY: usize = 1;
    let (outgoing, _receiver) = mpsc::channel(CAPACITY);
    Arc::new(HostPeer::new(outgoing))
}

async fn truncated_control_frame_error() -> anyhow::Error {
    let (mut writer, reader) = tokio::io::duplex(/*max_buf_size*/ 16);
    writer.write_all(&[1]).await.expect("partial length prefix");
    drop(writer);
    FramedReader::new(reader)
        .read::<ClientToHost>()
        .await
        .context("failed to read code-mode client control message")
        .expect_err("the real frame reader must reject a truncated prefix")
}

#[tokio::test]
async fn input_read_error_keeps_primary_with_writer_join_failure() {
    let primary = truncated_control_frame_error().await;
    let peer = peer();
    peer.fail("separate peer failure must not replace either supplied error".to_string());
    let supervisor = tokio::spawn(std::future::pending::<()>());
    supervisor.abort();

    let error = finish_connection(Err(primary), peer, supervisor)
        .await
        .expect_err("both failures must survive connection completion");
    let combined = error
        .downcast_ref::<ConnectionCleanupError>()
        .expect("owned primary and writer error");
    assert_eq!(
        (
            combined.primary.to_string(),
            error
                .chain()
                .find_map(|cause| cause.downcast_ref::<io::Error>())
                .map(io::Error::kind),
            combined
                .writer_cleanup
                .downcast_ref::<JoinError>()
                .map(JoinError::is_cancelled),
        ),
        (
            "failed to read code-mode client control message".to_string(),
            Some(io::ErrorKind::UnexpectedEof),
            Some(true),
        )
    );
    assert!(error.to_string().contains("code-mode writer supervisor task failed"));
}

#[tokio::test]
async fn input_read_error_keeps_primary_with_writer_supervisor_timeout() {
    let primary = truncated_control_frame_error().await;
    let supervisor = tokio::spawn(std::future::pending::<()>());
    let abort = supervisor.abort_handle();

    // Use the same production timeout, without a new feature or test-only clock.
    let error = finish_connection(Err(primary), peer(), supervisor)
        .await
        .expect_err("pending supervision must time out");
    abort.abort();
    let combined = error
        .downcast_ref::<ConnectionCleanupError>()
        .expect("timeout must not replace the input error");
    assert_eq!(
        (
            combined.primary.to_string(),
            combined.writer_cleanup.to_string(),
            combined.writer_cleanup.downcast_ref::<Elapsed>().is_some(),
        ),
        (
            "failed to read code-mode client control message".to_string(),
            "timed out supervising code-mode writer task".to_string(),
            true,
        )
    );
}

#[tokio::test]
async fn input_read_error_alone_is_unchanged() {
    let primary = truncated_control_frame_error().await;
    let error = finish_connection(Err(primary), peer(), tokio::spawn(async {}))
        .await
        .expect_err("input failure");
    assert_eq!(
        (
            error.to_string(),
            error.downcast_ref::<io::Error>().map(io::Error::kind),
            error.downcast_ref::<ConnectionCleanupError>().is_some(),
        ),
        (
            "failed to read code-mode client control message".to_string(),
            Some(io::ErrorKind::UnexpectedEof),
            false,
        )
    );
}

#[tokio::test]
async fn writer_join_error_alone_is_unchanged() {
    let supervisor = tokio::spawn(std::future::pending::<()>());
    supervisor.abort();
    let error = finish_connection(Ok(()), peer(), supervisor)
        .await
        .expect_err("writer supervision failure");
    assert_eq!(
        (
            error.to_string(),
            error.downcast_ref::<JoinError>().map(JoinError::is_cancelled),
            error.downcast_ref::<ConnectionCleanupError>().is_some(),
        ),
        (
            "code-mode writer supervisor task failed".to_string(),
            Some(true),
            false,
        )
    );
}

#[tokio::test]
async fn successful_supervision_keeps_peer_failure() {
    let peer = peer();
    peer.fail("recorded peer failure".to_string());
    let error = finish_connection(Ok(()), peer, tokio::spawn(async {}))
        .await
        .expect_err("the original peer failure remains visible");
    assert_eq!(error.to_string(), "recorded peer failure");
}

#[tokio::test]
async fn successful_connection_completion_remains_successful() {
    finish_connection(Ok(()), peer(), tokio::spawn(async {}))
        .await
        .expect("successful input, writer, and peer");
}
