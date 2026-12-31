use std::fmt;
use std::sync::Arc;

use anyhow::Context;
use anyhow::Result;
use tokio::task::JoinHandle;

use crate::SHUTDOWN_TIMEOUT;
use crate::peer::HostPeer;

/// Completes the existing writer supervision without replacing an input error.
pub(super) async fn finish_connection(
    input_result: Result<()>,
    peer: Arc<HostPeer>,
    writer_supervisor: JoinHandle<()>,
) -> Result<()> {
    let writer_result = tokio::time::timeout(SHUTDOWN_TIMEOUT, writer_supervisor)
        .await
        .context("timed out supervising code-mode writer task")
        .and_then(|joined| joined.context("code-mode writer supervisor task failed"));
    let failure = if writer_result.is_ok() {
        peer.failure()
    } else {
        None
    };
    drop(peer);

    match (input_result, writer_result) {
        (Err(primary), Err(writer_cleanup)) => {
            return Err(ConnectionCleanupError {
                primary,
                writer_cleanup,
            }
            .into());
        }
        (Err(primary), Ok(())) => return Err(primary),
        (Ok(()), Err(writer_cleanup)) => return Err(writer_cleanup),
        (Ok(()), Ok(())) => {}
    }
    if let Some(failure) = failure {
        anyhow::bail!(failure);
    }
    Ok(())
}

/// Both original errors remain owned; the source chain follows the input error.
#[derive(Debug)]
struct ConnectionCleanupError {
    primary: anyhow::Error,
    writer_cleanup: anyhow::Error,
}

impl fmt::Display for ConnectionCleanupError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        let Self {
            primary,
            writer_cleanup,
        } = self;
        write!(
            formatter,
            "{primary}; writer supervision also failed: {writer_cleanup:#}"
        )
    }
}

impl std::error::Error for ConnectionCleanupError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(self.primary.as_ref())
    }
}

#[cfg(test)]
#[path = "connection_completion_tests.rs"]
mod tests;
