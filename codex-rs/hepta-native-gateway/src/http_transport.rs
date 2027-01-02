//! Bounded loopback transport. Accepted byte counts describe socket writes,
//! never proof that a remote application consumed those bytes.

use std::future::Future;
use std::time::Duration;

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use tokio::io::AsyncWrite;
use tokio::io::AsyncWriteExt;
use tokio::task::JoinSet;

const MAX_CONNECTION_TASKS: usize = 32;
const UI_CHUNK_BYTES: usize = 64 * 1024;
const UI_TRANSFER_TIMEOUT: Duration = Duration::from_secs(30);
const MAX_UI_HEADER_BYTES: usize = 4096;

#[derive(Default)]
pub(crate) struct ConnectionTasks {
    tasks: JoinSet<()>,
}

impl ConnectionTasks {
    /// Overload closes the newly accepted socket by dropping its unpolled
    /// future. No task or permit-waiting queue is created for rejected work.
    pub(crate) fn try_spawn<F>(&mut self, connection: F) -> bool
    where
        F: Future<Output = Result<()>> + Send + 'static,
    {
        while let Some(result) = self.tasks.try_join_next() {
            if let Err(error) = result {
                eprintln!("hepta connection task failed: {error}");
            }
        }
        if self.tasks.len() >= MAX_CONNECTION_TASKS {
            return false;
        }
        self.tasks.spawn(async move {
            if let Err(error) = connection.await {
                eprintln!("hepta loopback request failed: {error:#}");
            }
        });
        true
    }

    pub(crate) async fn shutdown(&mut self) {
        self.tasks.shutdown().await;
    }
}

pub(crate) async fn write_ui_response<W: AsyncWrite + Unpin>(
    stream: &mut W,
    headers: &[u8],
    body: &[u8],
) -> Result<()> {
    write_ui_with_budget(stream, headers, body, UI_TRANSFER_TIMEOUT).await
}

async fn write_ui_with_budget<W: AsyncWrite + Unpin>(
    stream: &mut W,
    headers: &[u8],
    body: &[u8],
    budget: Duration,
) -> Result<()> {
    ensure!(
        headers.len() <= MAX_UI_HEADER_BYTES,
        "UI headers exceed bound"
    );
    ensure!(
        body.len() <= crate::ui_bundle::MAX_ASSET_BYTES,
        "UI asset exceeds bound"
    );
    let total = headers.len() + body.len();
    let mut accepted = 0;
    let outcome = tokio::time::timeout(budget, async {
        for bytes in [headers, body] {
            let mut offset = 0;
            while offset < bytes.len() {
                let end = (offset + UI_CHUNK_BYTES).min(bytes.len());
                let written = stream.write(&bytes[offset..end]).await?;
                if written == 0 {
                    return Err(std::io::Error::from(std::io::ErrorKind::WriteZero));
                }
                offset += written;
                accepted += written;
                // Yield between bounded chunks even when the socket stays ready.
                tokio::task::yield_now().await;
            }
        }
        stream.flush().await
    })
    .await;
    outcome
        .with_context(|| {
            format!("UI transfer timed out; socket accepted {accepted}/{total} bytes")
        })?
        .with_context(|| format!("UI transfer failed; socket accepted {accepted}/{total} bytes"))
}

#[cfg(test)]
#[path = "http_transport_tests.rs"]
mod tests;
