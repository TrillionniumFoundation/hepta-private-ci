use std::future::Future;
use std::time::Duration;

use anyhow::Context;
use anyhow::Result;

/// Bounds failure-only observation without changing the original health result.
pub(crate) async fn bounded_health_diagnostic(
    diagnostic: impl Future<Output = Result<String>>,
) -> Result<String> {
    tokio::time::timeout(Duration::from_secs(/*secs*/ 1), diagnostic)
        .await
        .context("raw health diagnostic timed out after one second")?
}
