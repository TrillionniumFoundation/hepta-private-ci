//! Capacity and supervision belong to the actual blocking worker.

use super::AgentdIntelligenceProductError;
use super::AgentdIntelligenceProductRunnerV1;
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::task::Context;
use std::task::Poll;
use std::time::Instant;

use crate::intelligence_observability::AgentdIntelligenceTimeoutSourceV1;
use crate::intelligence_observability::AgentdIntelligenceWorkerGuardV1;
use crate::intelligence_observability::AgentdIntelligenceWorkerSnapshotV1;
use crate::intelligence_observability::AgentdIntelligenceWorkerTimeoutStateV1;

#[path = "intelligence_worker_watchdog.rs"]
mod watchdog;

// Fields drop in declaration order even if Tokio cancels queued work before the
// closure starts: join the observer, settle counters, then release capacity.
struct WorkerLifetimeV1 {
    _completion: watchdog::WorkerCompletionV1,
    _guard: AgentdIntelligenceWorkerGuardV1,
    _permit: tokio::sync::OwnedSemaphorePermit,
}

pub(super) struct AgentdIntelligenceWorkerV1<T> {
    handle: tokio::task::JoinHandle<T>,
    timeout_state: Arc<AgentdIntelligenceWorkerTimeoutStateV1>,
}

impl<T> AgentdIntelligenceWorkerV1<T> {
    pub(super) fn abort(&self) {
        self.handle.abort();
    }

    pub(super) fn observe_request_timeout(&self) {
        self.timeout_state
            .observe_timeout(AgentdIntelligenceTimeoutSourceV1::Request);
    }
}

impl<T> Future for AgentdIntelligenceWorkerV1<T> {
    type Output = Result<T, tokio::task::JoinError>;

    fn poll(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<Self::Output> {
        Pin::new(&mut self.handle).poll(context)
    }
}

impl AgentdIntelligenceProductRunnerV1 {
    /// Worker observations only; these counters neither certify owner freshness
    /// nor authorize a prepared result.
    pub fn worker_telemetry(&self) -> AgentdIntelligenceWorkerSnapshotV1 {
        self.worker_telemetry.snapshot()
    }

    pub(super) fn spawn_owner_work_until<F, T>(
        &self,
        deadline: Instant,
        work: F,
    ) -> Result<AgentdIntelligenceWorkerV1<T>, AgentdIntelligenceProductError>
    where
        F: FnOnce() -> T + Send + 'static,
        T: Send + 'static,
    {
        let permit = Arc::clone(&self.worker_slots)
            .try_acquire_owned()
            .map_err(|_| {
                self.worker_telemetry.record_busy();
                AgentdIntelligenceProductError::Busy
            })?;
        let guard = self.worker_telemetry.worker_started();
        let timeout_state = guard.timeout_state();
        let completion =
            watchdog::WorkerCompletionV1::supervise(deadline, Arc::clone(&timeout_state)).map_err(
                |_| {
                    self.worker_telemetry.record_worker_crash();
                    AgentdIntelligenceProductError::WorkerCrashed
                },
            )?;
        let lifetime = WorkerLifetimeV1 {
            _completion: completion,
            _guard: guard,
            _permit: permit,
        };
        let handle = tokio::task::spawn_blocking(move || {
            let _lifetime = lifetime;
            work()
        });
        Ok(AgentdIntelligenceWorkerV1 {
            handle,
            timeout_state,
        })
    }

    #[cfg(test)]
    pub(super) fn spawn_owner_work<F, T>(
        &self,
        work: F,
    ) -> Result<AgentdIntelligenceWorkerV1<T>, AgentdIntelligenceProductError>
    where
        F: FnOnce() -> T + Send + 'static,
        T: Send + 'static,
    {
        self.spawn_owner_work_until(Instant::now() + std::time::Duration::from_secs(300), work)
    }
}
