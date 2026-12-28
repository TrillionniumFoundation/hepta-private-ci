//! Budgeted cache integrity maintenance; federation grants and results remain
//! freshly resolved by their original owners on every actual read.
use super::*;
const BUDGET: Duration = Duration::from_secs(5);
const INTERVAL: Duration = Duration::from_secs(60);

pub(super) async fn maintain_once(
    state: &AgentdState,
    runtime: &CognitiveRuntime,
) -> Result<(), AgentdError> {
    state.refresh_generation()?;
    let maintenance = runtime.maintain_federation_integrity(BUDGET);
    match tokio::time::timeout(BUDGET, maintenance).await {
        Ok(Ok(_)) => {}
        Ok(Err(error)) => {
            // Integrity failures quarantine the affected reader. Contention may
            // defer maintenance; stale sources expire at the memory read boundary.
            tracing::warn!(error = %error, "cognitive federation integrity maintenance deferred or isolated a peer");
        }
        Err(_) => {
            tracing::warn!("cognitive federation integrity maintenance reached its host budget")
        }
    }
    state.refresh_generation()?;
    Ok(())
}

pub(super) async fn run(
    state: Arc<AgentdState>,
    runtime: CognitiveRuntime,
    cancellation: CancellationToken,
) -> Result<(), AgentdError> {
    let mut interval = tokio::time::interval_at(Instant::now() + INTERVAL, INTERVAL);
    interval.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Skip);
    loop {
        tokio::select! {
            _ = cancellation.cancelled() => return Ok(()),
            _ = interval.tick() => {}
        }
        // Admission leases retain quarantine and retirement state when the
        // host budget or RuntimeTasks retirement cancels this read-only work.
        maintain_once(&state, &runtime).await?;
        if cancellation.is_cancelled() {
            return Ok(());
        }
    }
}
