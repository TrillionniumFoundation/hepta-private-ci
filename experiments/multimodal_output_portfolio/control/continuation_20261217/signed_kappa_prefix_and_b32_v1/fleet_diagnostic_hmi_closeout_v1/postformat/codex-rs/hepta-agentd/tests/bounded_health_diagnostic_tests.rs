use std::future::pending;
use std::io;
use std::time::Duration;

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;

#[path = "support/bounded_health_diagnostic.rs"]
mod bounded_health_diagnostic;

use bounded_health_diagnostic::bounded_health_diagnostic;

#[tokio::test]
async fn completed_diagnostic_preserves_response() -> Result<()> {
    let response =
        bounded_health_diagnostic(async { Ok("raw health response".to_owned()) }).await?;
    ensure!(response == "raw health response");
    Ok(())
}

#[tokio::test]
async fn diagnostic_preserves_original_io_error() -> Result<()> {
    let error = bounded_health_diagnostic(async {
        Err(io::Error::new(io::ErrorKind::BrokenPipe, "diagnostic output closed").into())
    })
    .await
    .err()
    .context("the diagnostic I/O error was lost")?;
    let error = error
        .downcast_ref::<io::Error>()
        .context("the original diagnostic I/O error type was lost")?;
    ensure!(error.kind() == io::ErrorKind::BrokenPipe);
    ensure!(error.to_string() == "diagnostic output closed");
    Ok(())
}

#[tokio::test]
async fn pending_diagnostic_returns_local_timeout() -> Result<()> {
    let error = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 3),
        bounded_health_diagnostic(pending()),
    )
    .await
    .context("the test observation budget expired before the local diagnostic deadline")?
    .err()
    .context("a pending diagnostic must report its local timeout")?;
    ensure!(
        error
            .downcast_ref::<tokio::time::error::Elapsed>()
            .is_some()
    );
    ensure!(error.to_string() == "raw health diagnostic timed out after one second");
    Ok(())
}
