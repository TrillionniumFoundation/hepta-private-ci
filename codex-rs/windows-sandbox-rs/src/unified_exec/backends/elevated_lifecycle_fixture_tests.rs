use super::finish_runner_session_parts;
use anyhow::Result;
use codex_utils_pty::SpawnedProcess;

pub(crate) async fn spawn(
    request: crate::runner_client::lifecycle_fixture::Command,
) -> Result<SpawnedProcess> {
    let tty = request.tty;
    let stdin_open = request.stdin_open;
    let transport = tokio::task::spawn_blocking(move || {
        crate::runner_client::lifecycle_fixture::spawn(request)
    })
    .await
    .map_err(|error| anyhow::anyhow!("lifecycle fixture broker task failed: {error}"))??;
    finish_runner_session_parts(transport.into_parts(), tty, stdin_open)
}
