//! One original clock and one worker permit for an authenticated ObjectiveStart.

use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_learning_ledger::RunStartRecordV1;
use tokio::sync::OwnedSemaphorePermit;
use tokio::task::JoinHandle;

use super::AgentdIntelligenceProductError;
use super::AgentdIntelligenceProductRunnerV1;

/// Captured at ObjectiveRuntime entry, before publication or observation work.
/// This time bound grants no authority and is never reconstructed from a digest.
#[derive(Clone, Copy)]
pub(crate) struct AgentdInvocationStartV1 {
    monotonic: Instant,
    unix_micros: u64,
}

impl AgentdInvocationStartV1 {
    pub(crate) fn capture() -> Result<Self, AgentdIntelligenceProductError> {
        Ok(Self {
            monotonic: Instant::now(),
            unix_micros: wall_clock_micros()?,
        })
    }
}

/// A cloneable time bound contains no worker permit or admission capability.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct AgentdInvocationDeadlineV1 {
    monotonic: Instant,
    unix_micros: u64,
}

impl AgentdInvocationDeadlineV1 {
    pub(crate) fn require_live(&self) -> Result<(), AgentdIntelligenceProductError> {
        if Instant::now() >= self.monotonic || wall_clock_micros()? >= self.unix_micros {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(())
    }

    pub(super) fn runtime_deadline_ms(&self) -> Result<u64, AgentdIntelligenceProductError> {
        self.require_live()?;
        // Runtime snapshots retain a conservative millisecond boundary.
        let deadline_ms = self.unix_micros / 1_000;
        if super::wall_clock_ms()? >= deadline_ms {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(deadline_ms)
    }
}

/// Non-clone ownership keeps abandoned blocking work inside the same slot.
pub(crate) struct AgentdInvocationBudgetV1 {
    _permit: OwnedSemaphorePermit,
    started: AgentdInvocationStartV1,
    deadline: AgentdInvocationDeadlineV1,
}

impl AgentdInvocationBudgetV1 {
    pub(crate) fn reserve_published(
        runner: &AgentdIntelligenceProductRunnerV1,
        record: &RunStartRecordV1,
        started: AgentdInvocationStartV1,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        let (monotonic, deadline_ms) = super::deadline::run_start_window(record)?;
        let deadline = AgentdInvocationDeadlineV1 {
            monotonic,
            unix_micros: deadline_ms
                .checked_mul(1_000)
                .ok_or(AgentdIntelligenceProductError::Clock)?,
        };
        Self::reserve(runner, started, deadline)
    }

    pub(super) fn reserve_preparation(
        runner: &AgentdIntelligenceProductRunnerV1,
        total_micros: u64,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        let started = AgentdInvocationStartV1::capture()?;
        let deadline = total_deadline(started, total_micros)?;
        Self::reserve(runner, started, deadline)
    }

    fn reserve(
        runner: &AgentdIntelligenceProductRunnerV1,
        started: AgentdInvocationStartV1,
        deadline: AgentdInvocationDeadlineV1,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        deadline.require_live()?;
        let permit = Arc::clone(&runner.worker_slots)
            .try_acquire_owned()
            .map_err(|_| AgentdIntelligenceProductError::Busy)?;
        let budget = Self {
            _permit: permit,
            started,
            deadline,
        };
        budget.require_live()?;
        Ok(budget)
    }

    /// A provider reveals its total only when it returns. Charge that total from
    /// the original ObjectiveStart entry, including input capture and provider I/O.
    pub(crate) fn cap_total(
        &mut self,
        total_micros: u64,
    ) -> Result<(), AgentdIntelligenceProductError> {
        let total = total_deadline(self.started, total_micros)?;
        self.deadline.monotonic = self.deadline.monotonic.min(total.monotonic);
        self.deadline.unix_micros = self.deadline.unix_micros.min(total.unix_micros);
        self.require_live()
    }

    pub(crate) fn require_live(&self) -> Result<(), AgentdIntelligenceProductError> {
        self.deadline.require_live()
    }

    pub(super) fn deadline(&self) -> Instant {
        self.deadline.monotonic
    }

    pub(super) fn time_bound(&self) -> AgentdInvocationDeadlineV1 {
        self.deadline
    }

    pub(super) fn runtime_deadline_ms(&self) -> Result<u64, AgentdIntelligenceProductError> {
        self.deadline.runtime_deadline_ms()
    }

    /// The worker owns the budget until it exits. Cancellation or timeout drops
    /// late output but cannot create another slot while that work is still running.
    pub(crate) async fn run<F, T>(
        self,
        work: F,
    ) -> Result<(T, Self), AgentdIntelligenceProductError>
    where
        F: FnOnce() -> T + Send + 'static,
        T: Send + 'static,
    {
        self.require_live()?;
        let deadline = self.deadline();
        let worker = tokio::task::spawn_blocking(move || {
            self.require_live()?;
            let output = work();
            self.require_live()?;
            Ok((output, self))
        });
        await_owner_work(worker, deadline).await?
    }
}

fn total_deadline(
    started: AgentdInvocationStartV1,
    total_micros: u64,
) -> Result<AgentdInvocationDeadlineV1, AgentdIntelligenceProductError> {
    Ok(AgentdInvocationDeadlineV1 {
        monotonic: started
            .monotonic
            .checked_add(Duration::from_micros(total_micros))
            .ok_or(AgentdIntelligenceProductError::Clock)?,
        unix_micros: started
            .unix_micros
            .checked_add(total_micros)
            .ok_or(AgentdIntelligenceProductError::Clock)?,
    })
}

pub(super) async fn await_owner_work<T>(
    mut worker: JoinHandle<T>,
    deadline: Instant,
) -> Result<T, AgentdIntelligenceProductError> {
    if Instant::now() >= deadline {
        worker.abort();
        return Err(AgentdIntelligenceProductError::TimedOut);
    }
    let output = tokio::time::timeout_at(tokio::time::Instant::from_std(deadline), &mut worker)
        .await
        .map_err(|_| {
            worker.abort();
            AgentdIntelligenceProductError::TimedOut
        })?
        .map_err(|_| AgentdIntelligenceProductError::WorkerCrashed)?;
    // A ready worker may be polled before an already-ready timer.
    if Instant::now() >= deadline {
        return Err(AgentdIntelligenceProductError::TimedOut);
    }
    Ok(output)
}

fn wall_clock_micros() -> Result<u64, AgentdIntelligenceProductError> {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| AgentdIntelligenceProductError::Clock)?
        .as_micros()
        .try_into()
        .map_err(|_| AgentdIntelligenceProductError::Clock)
}

#[cfg(test)]
#[path = "intelligence_invocation_budget_tests.rs"]
mod tests;

#[cfg(test)]
impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) fn available_slots_for_test(&self) -> usize {
        self.worker_slots.available_permits()
    }
}

#[cfg(test)]
impl AgentdInvocationDeadlineV1 {
    pub(super) fn monotonic_for_test(&self) -> Instant {
        self.monotonic
    }
}
