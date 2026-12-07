//! Keep proof-only renewal and observer-only recovery independently progressing.

use std::sync::Arc;
use std::time::Duration;

use tokio_util::sync::CancellationToken;

use crate::AgentdError;
use crate::AgentdProductionWriterHost;

pub(super) async fn run(
    host: Arc<AgentdProductionWriterHost>,
    interval: Duration,
    cancellation: CancellationToken,
) -> Result<(), AgentdError> {
    // These futures belong to the same required runtime task. Cancellation or
    // an error drops the sibling waiter; there are no detached recovery loops.
    // GrantProviderWorker retains its own permit until the synchronous issuer
    // returns, even after the renewal waiter is dropped here.
    tokio::select! {
        biased;
        () = cancellation.cancelled() => Ok(()),
        result = async {
            tokio::try_join!(
                observe(host.as_ref(), interval),
                renew(host.as_ref(), interval),
            )?;
            Ok::<(), AgentdError>(())
        } => result,
    }
}

async fn observe(host: &AgentdProductionWriterHost, interval: Duration) -> Result<(), AgentdError> {
    loop {
        host.reconcile(/*limit*/ 256).await?;
        tokio::time::sleep(interval).await;
    }
}

async fn renew(host: &AgentdProductionWriterHost, interval: Duration) -> Result<(), AgentdError> {
    loop {
        // Only an internally proved pre-boundary rejection can be discovered
        // here. Source-unknown effects stay on the independent observer path.
        host.reauthorize_pending(/*limit*/ 256).await?;
        tokio::time::sleep(interval).await;
    }
}
