use std::io::ErrorKind;

use codex_uds::UnixListener;
use codex_uds::UnixStream;

use crate::AgentdError;

#[tokio::test]
async fn control_peer_check_runs_before_control_frames() {
    let temp_dir = tempfile::tempdir().expect("temporary directory");
    let socket_path = temp_dir.path().join("agentd-control.sock");
    let mut listener = UnixListener::bind(&socket_path)
        .await
        .expect("control listener should bind");
    let client_path = socket_path.clone();
    let client_task = tokio::spawn(async move { UnixStream::connect(client_path).await });
    let server_stream = listener
        .accept()
        .await
        .expect("control peer should connect");
    #[cfg(windows)]
    assert!(
        matches!(
            server_stream.ensure_current_user_peer().map_err(AgentdError::Io),
            Err(AgentdError::Io(error)) if error.kind() == ErrorKind::Unsupported
        ),
        "Windows AF_UNIX cannot authorize frames without kernel peer credentials"
    );
    let _client_stream = client_task
        .await
        .expect("client task should join")
        .expect("client should connect");
}
