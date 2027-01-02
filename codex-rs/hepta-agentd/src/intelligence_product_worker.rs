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
    _permit: Arc<tokio::sync::OwnedSemaphorePermit>,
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
    /// Opt in to process exit code 70 when a worker outlives its original
    /// deadline and this additional grace period. The host must arrange process
    /// recovery; request data cannot enable this policy. It is disabled by default.
    pub fn with_hard_timeout_process_exit(
        mut self,
        grace: std::time::Duration,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        if grace.is_zero() || grace > std::time::Duration::from_secs(300) {
            return Err(AgentdIntelligenceProductError::InvalidWorkerPolicy);
        }
        self.hard_timeout_process_exit_grace = Some(grace);
        Ok(self)
    }

    /// Worker observations only; these counters neither certify owner freshness
    /// nor authorize a prepared result.
    pub fn worker_telemetry(&self) -> AgentdIntelligenceWorkerSnapshotV1 {
        self.worker_telemetry.snapshot()
    }

    /// Bound every blocking owner operation by the caller's original cutoff.
    /// A timeout drops the result, while the actual worker retains its permit.
    pub(super) async fn run_owner_work_until<F, T>(
        &self,
        deadline: Instant,
        work: F,
    ) -> Result<T, AgentdIntelligenceProductError>
    where
        F: FnOnce() -> Result<T, AgentdIntelligenceProductError> + Send + 'static,
        T: Send + 'static,
    {
        self.run_owner_work_with_capacity_until(deadline, None, work)
            .await
    }

    /// Continue an already admitted owner pipeline with the same capacity.
    /// The observed worker retains its own lease through watchdog completion,
    /// including when the caller times out or drops the remaining pipeline.
    pub(super) async fn run_reserved_owner_work_until<F, T>(
        &self,
        deadline: Instant,
        permit: Arc<tokio::sync::OwnedSemaphorePermit>,
        work: F,
    ) -> Result<T, AgentdIntelligenceProductError>
    where
        F: FnOnce() -> Result<T, AgentdIntelligenceProductError> + Send + 'static,
        T: Send + 'static,
    {
        self.run_owner_work_with_capacity_until(deadline, Some(permit), work)
            .await
    }

    async fn run_owner_work_with_capacity_until<F, T>(
        &self,
        deadline: Instant,
        permit: Option<Arc<tokio::sync::OwnedSemaphorePermit>>,
        work: F,
    ) -> Result<T, AgentdIntelligenceProductError>
    where
        F: FnOnce() -> Result<T, AgentdIntelligenceProductError> + Send + 'static,
        T: Send + 'static,
    {
        if Instant::now() >= deadline {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        let mut worker =
            self.spawn_observed_owner_work_until(deadline, permit, move |timeout_state| {
                let result = (|| {
                    if Instant::now() >= deadline {
                        return Err(AgentdIntelligenceProductError::TimedOut);
                    }
                    let result = work();
                    if Instant::now() >= deadline {
                        return Err(AgentdIntelligenceProductError::TimedOut);
                    }
                    result
                })();
                if matches!(&result, Err(AgentdIntelligenceProductError::TimedOut)) {
                    // Record an in-worker cutoff before completion settles the
                    // shared lifecycle; the request/watchdog transition is idempotent.
                    timeout_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Request);
                }
                result
            })?;
        let result = tokio::time::timeout_at(tokio::time::Instant::from_std(deadline), &mut worker)
            .await
            .map_err(|_| {
                worker.observe_request_timeout();
                worker.abort();
                AgentdIntelligenceProductError::TimedOut
            })?
            .map_err(|_| {
                self.worker_telemetry.record_worker_crash();
                AgentdIntelligenceProductError::WorkerCrashed
            })?;
        if Instant::now() >= deadline {
            // If completion already won, the original mutex state deliberately
            // refuses a retroactive active-worker timeout.
            worker.observe_request_timeout();
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        if matches!(&result, Err(AgentdIntelligenceProductError::TimedOut)) {
            worker.observe_request_timeout();
        }
        result
    }

    #[cfg(test)]
    pub(super) fn spawn_owner_work_until<F, T>(
        &self,
        deadline: Instant,
        work: F,
    ) -> Result<AgentdIntelligenceWorkerV1<T>, AgentdIntelligenceProductError>
    where
        F: FnOnce() -> T + Send + 'static,
        T: Send + 'static,
    {
        self.spawn_observed_owner_work_until(deadline, None, move |_| work())
    }

    pub(super) fn reserve_owner_capacity(
        &self,
    ) -> Result<Arc<tokio::sync::OwnedSemaphorePermit>, AgentdIntelligenceProductError> {
        let admission_started = Instant::now();
        let permit = Arc::clone(&self.worker_slots).try_acquire_owned();
        self.worker_telemetry.record_queue_wait(
            u64::try_from(admission_started.elapsed().as_micros()).unwrap_or(u64::MAX),
        );
        let permit = permit.map_err(|_| {
            self.worker_telemetry.record_busy();
            AgentdIntelligenceProductError::Busy
        })?;
        Ok(Arc::new(permit))
    }

    fn spawn_observed_owner_work_until<F, T>(
        &self,
        deadline: Instant,
        retained_permit: Option<Arc<tokio::sync::OwnedSemaphorePermit>>,
        work: F,
    ) -> Result<AgentdIntelligenceWorkerV1<T>, AgentdIntelligenceProductError>
    where
        F: FnOnce(&AgentdIntelligenceWorkerTimeoutStateV1) -> T + Send + 'static,
        T: Send + 'static,
    {
        let permit = match retained_permit {
            Some(permit) => permit,
            None => self.reserve_owner_capacity()?,
        };
        let guard = self.worker_telemetry.worker_started();
        let timeout_state = guard.timeout_state();
        let hard_exit = self.hard_timeout_process_exit_grace.map_or(
            watchdog::HardExitPolicyV1::ObserveOnly,
            watchdog::HardExitPolicyV1::ExitAfterGrace,
        );
        let completion = watchdog::WorkerCompletionV1::supervise(
            deadline,
            Arc::clone(&timeout_state),
            hard_exit,
        )
        .map_err(|_| {
            self.worker_telemetry.record_worker_crash();
            AgentdIntelligenceProductError::WorkerCrashed
        })?;
        let lifetime = WorkerLifetimeV1 {
            _completion: completion,
            _guard: guard,
            _permit: permit,
        };
        let worker_timeout = Arc::clone(&timeout_state);
        let handle = tokio::task::spawn_blocking(move || {
            let _lifetime = lifetime;
            work(&worker_timeout)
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
