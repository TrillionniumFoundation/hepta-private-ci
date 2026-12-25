//! Keep proof-only renewal and observer-only recovery independently progressing.

use std::sync::Arc;
use std::time::Duration;

use tokio_util::sync::CancellationToken;

use crate::AgentdError;
use crate::AgentdProductionWriterHost;

// The fixture selects a quiescent cancellation point after all observer-owned
// retirement awaits have returned. No task outside this explicit test scope
// pauses, and the production cancellation branch remains unchanged.
#[cfg(test)]
tokio::task_local! {
    pub(super) static DESTINATION_OBSERVER_RENDEZVOUS:
        (Arc<tokio::sync::Notify>, Arc<tokio::sync::Notify>);
}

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

/// Keep the deployment-fixed Notes destination on the same independent
/// observer and proof-renewal schedule as the original product reconciler.
pub(super) async fn run_for_destination(
    host: Arc<AgentdProductionWriterHost>,
    destination: &str,
    interval: Duration,
    cancellation: CancellationToken,
) -> Result<(), AgentdError> {
    tokio::select! {
        biased;
        () = cancellation.cancelled() => Ok(()),
        result = async {
            tokio::try_join!(
                observe_destination(host.as_ref(), destination, interval),
                renew_destination(host.as_ref(), destination, interval),
            )?;
            Ok::<(), AgentdError>(())
        } => result,
    }
}

async fn observe_destination(
    host: &AgentdProductionWriterHost,
    destination: &str,
    interval: Duration,
) -> Result<(), AgentdError> {
    loop {
        host.reconcile_for_destination(destination, /*limit*/ 256)
            .await?;
        #[cfg(test)]
        if let Ok((completed, resume)) = DESTINATION_OBSERVER_RENDEZVOUS.try_with(Clone::clone) {
            // Committed status alone precedes retirement ACK and rollback.
            // Notify only after the complete reconciliation future returned.
            completed.notify_one();
            resume.notified().await;
        }
        tokio::time::sleep(interval).await;
    }
}

async fn renew_destination(
    host: &AgentdProductionWriterHost,
    destination: &str,
    interval: Duration,
) -> Result<(), AgentdError> {
    loop {
        host.reauthorize_pending_for_destination(destination, /*limit*/ 256)
            .await?;
        tokio::time::sleep(interval).await;
    }
}
