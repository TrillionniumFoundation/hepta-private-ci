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
        if Instant::now() >= deadline {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        let mut worker = self.spawn_observed_owner_work_until(deadline, move |timeout_state| {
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

    /// Run a potentially durable operation on the same bounded owner pool.
    /// Unlike pure cognition, a late value may contain a committed receipt and
    /// must survive the request deadline. A timeout returns only an observation
    /// of that original operation; it cannot dispatch or repeat the operation.
    pub(crate) async fn run_retained_owner_work_until<F, T>(
        &self,
        deadline: Instant,
        work: F,
    ) -> Result<T, super::AgentdIntelligenceIoErrorV1<T>>
    where
        F: FnOnce() -> T + Send + 'static,
        T: Send + 'static,
    {
        use super::AgentdIntelligenceIoErrorV1 as IoError;
        use super::AgentdIntelligenceIoObservationV1;

        // Keep the original learning-I/O 30-second cap as well as the caller's
        // narrower cutoff. A new worker never renews either window.
        let started = Instant::now();
        let io_deadline = started
            .checked_add(std::time::Duration::from_secs(/*secs*/ 30))
            .ok_or(IoError::NotStarted(AgentdIntelligenceProductError::Clock))?;
        let deadline = deadline.min(io_deadline);
        if started >= deadline {
            return Err(IoError::NotStarted(
                AgentdIntelligenceProductError::TimedOut,
            ));
        }
        let worker = self
            .spawn_observed_owner_work_until(deadline, move |_| {
                if Instant::now() >= deadline {
                    return Err(AgentdIntelligenceProductError::TimedOut);
                }
                // The operation itself rechecks current authority under its actual
                // writer lock. Never replace a late committed value with TimedOut.
                Ok(work())
            })
            .map_err(IoError::NotStarted)?;
        let timeout_state = Arc::clone(&worker.timeout_state);
        let telemetry = Arc::clone(&self.worker_telemetry);
        let (mut observation, completed) = AgentdIntelligenceIoObservationV1::channel();
        // An independent supervisor owns the JoinHandle. Cancelling the request
        // drops only its observation, not a running/queued writer or its permit.
        tokio::spawn(async move {
            let result = worker.await.unwrap_or_else(|_| {
                telemetry.record_worker_crash();
                Err(AgentdIntelligenceProductError::WorkerCrashed)
            });
            // A dropped request may no longer consume the local result. The
            // actual durable owner/outbox remains the source of recovery facts.
            let _ = completed.send(result);
        });
        match tokio::time::timeout_at(
            tokio::time::Instant::from_std(deadline),
            observation.wait_result(),
        )
        .await
        {
            Ok(result) => result.map_err(IoError::WorkerFailed),
            Err(_) => {
                timeout_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Request);
                Err(IoError::Pending(observation))
            }
        }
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
        self.spawn_observed_owner_work_until(deadline, move |_| work())
    }

    fn spawn_observed_owner_work_until<F, T>(
        &self,
        deadline: Instant,
        work: F,
    ) -> Result<AgentdIntelligenceWorkerV1<T>, AgentdIntelligenceProductError>
    where
        F: FnOnce(&AgentdIntelligenceWorkerTimeoutStateV1) -> T + Send + 'static,
        T: Send + 'static,
    {
        let admission_started = Instant::now();
        let permit = Arc::clone(&self.worker_slots).try_acquire_owned();
        self.worker_telemetry.record_queue_wait(
            u64::try_from(admission_started.elapsed().as_micros()).unwrap_or(u64::MAX),
        );
        let permit = permit.map_err(|_| {
            self.worker_telemetry.record_busy();
            AgentdIntelligenceProductError::Busy
        })?;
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
