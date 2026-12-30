//! One worker permit and one clock across provider and owner preparation.

use std::sync::Arc;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_learning_ledger::RunStartRecordV1;
use tokio::sync::OwnedSemaphorePermit;
use tokio::task::JoinHandle;
use tokio::time::Instant;
use tokio::time::timeout_at;

use super::AgentdIntelligenceProductError;
use super::AgentdIntelligenceProductRunnerV1;

enum InvocationLimit {
    Published {
        objective_micros: u64,
        authentication_millis: u64,
    },
    Preparation {
        total_micros: u64,
    },
}

/// Non-clone ownership of the admission slot and its original time bounds.
pub(crate) struct AgentdInvocationBudgetV1 {
    _permit: OwnedSemaphorePermit,
    started: Instant,
    started_unix_micros: u64,
    deadline: Instant,
    deadline_unix_micros: u64,
}

impl AgentdInvocationBudgetV1 {
    pub(crate) fn reserve_published(
        runner: &AgentdIntelligenceProductRunnerV1,
        record: &RunStartRecordV1,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        let mut budget = Self::reserve(
            runner,
            InvocationLimit::Published {
                objective_micros: record.admission.deadline_unix_micros,
                authentication_millis: record.authentication.expires_at_ms,
            },
        )?;
        let (monotonic, millis) = super::deadline::run_start_window(record)?;
        budget.deadline = budget.deadline.min(Instant::from_std(monotonic));
        budget.deadline_unix_micros = budget.deadline_unix_micros.min(
            millis
                .checked_mul(1_000)
                .ok_or(AgentdIntelligenceProductError::Clock)?,
        );
        budget.require_live()?;
        Ok(budget)
    }

    pub(super) fn reserve_preparation(
        runner: &AgentdIntelligenceProductRunnerV1,
        total_micros: u64,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        Self::reserve(runner, InvocationLimit::Preparation { total_micros })
    }

    fn reserve(
        runner: &AgentdIntelligenceProductRunnerV1,
        limit: InvocationLimit,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        let started = Instant::now();
        let started_unix_micros = wall_clock_micros()?;
        let deadline_unix_micros = match limit {
            InvocationLimit::Published {
                objective_micros,
                authentication_millis,
            } => objective_micros.min(
                authentication_millis
                    .checked_mul(1_000)
                    .ok_or(AgentdIntelligenceProductError::Clock)?,
            ),
            InvocationLimit::Preparation { total_micros } => started_unix_micros
                .checked_add(total_micros)
                .ok_or(AgentdIntelligenceProductError::Clock)?,
        };
        let remaining = deadline_unix_micros
            .checked_sub(started_unix_micros)
            .filter(|value| *value > 0)
            .ok_or(AgentdIntelligenceProductError::TimedOut)?;
        let deadline = started
            .checked_add(Duration::from_micros(remaining))
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        let permit = Arc::clone(&runner.worker_slots)
            .try_acquire_owned()
            .map_err(|_| AgentdIntelligenceProductError::Busy)?;
        let budget = Self {
            _permit: permit,
            started,
            started_unix_micros,
            deadline,
            deadline_unix_micros,
        };
        budget.require_live()?;
        Ok(budget)
    }

    /// The provider's total is unavailable before it returns. Once known, it
    /// limits the original start, including provider time; no clock restarts.
    pub(crate) fn cap_total(
        &mut self,
        total_micros: u64,
    ) -> Result<(), AgentdIntelligenceProductError> {
        let duration = Duration::from_micros(total_micros);
        let total_deadline = self
            .started
            .checked_add(duration)
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        let total_wall = self
            .started_unix_micros
            .checked_add(total_micros)
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        self.deadline = self.deadline.min(total_deadline);
        self.deadline_unix_micros = self.deadline_unix_micros.min(total_wall);
        self.require_live()
    }

    pub(super) fn require_live(&self) -> Result<(), AgentdIntelligenceProductError> {
        if Instant::now() >= self.deadline || wall_clock_micros()? >= self.deadline_unix_micros {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(())
    }

    /// Sample actual admission time under the same permit and original cutoff.
    /// A caller must invoke this after acquiring its owner lock, before mutation.
    pub(crate) fn admission_clock_ms(&self) -> Result<u64, crate::AgentdError> {
        self.require_live().map_err(invocation_error)?;
        let now = super::wall_clock_ms().map_err(invocation_error)?;
        self.require_live().map_err(invocation_error)?;
        Ok(now)
    }

    #[cfg(test)]
    pub(super) fn deadline(&self) -> Instant {
        self.deadline
    }

    pub(super) fn runtime_deadline_ms(&self) -> Result<u64, AgentdIntelligenceProductError> {
        self.require_live()?;
        // A millisecond runtime deadline is rounded down, never beyond its cap.
        let deadline_ms = self.deadline_unix_micros / 1_000;
        if super::wall_clock_ms()? >= deadline_ms {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(deadline_ms)
    }

    pub(crate) async fn run<F, T>(
        self,
        work: F,
    ) -> Result<(T, Self), AgentdIntelligenceProductError>
    where
        F: FnOnce() -> Result<T, AgentdIntelligenceProductError> + Send + 'static,
        T: Send + 'static,
    {
        self.require_live()?;
        let deadline = self.deadline;
        let worker = tokio::task::spawn_blocking(move || {
            self.require_live()?;
            let output = work()?;
            self.require_live()?;
            Ok((output, self))
        });
        await_owner_work(worker, deadline).await?
    }
}

pub(super) async fn await_owner_work<T>(
    mut worker: JoinHandle<T>,
    deadline: Instant,
) -> Result<T, AgentdIntelligenceProductError> {
    if Instant::now() >= deadline {
        worker.abort();
        return Err(AgentdIntelligenceProductError::TimedOut);
    }
    let output = timeout_at(deadline, &mut worker)
        .await
        .map_err(|_| {
            worker.abort();
            AgentdIntelligenceProductError::TimedOut
        })?
        .map_err(|_| AgentdIntelligenceProductError::WorkerCrashed)?;
    // timeout_at may poll a ready worker before its ready timer.
    if Instant::now() >= deadline {
        return Err(AgentdIntelligenceProductError::TimedOut);
    }
    Ok(output)
}

impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) async fn build_invocation_from_published(
        &self,
        identity: &crate::AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &crate::AgentdCanonicalObjectiveMaterialV1<'_>,
        provider: Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>,
    ) -> Result<
        (
            crate::AgentdIntelligenceInvocationV1,
            AgentdInvocationBudgetV1,
        ),
        crate::AgentdError,
    > {
        let budget =
            AgentdInvocationBudgetV1::reserve_published(self, record).map_err(invocation_error)?;
        objective.require_record(record)?;
        let owned = objective.to_owned_work();
        let identity = identity.clone();
        let (invocation, mut budget) = budget
            .run(move || {
                Ok(owned
                    .view()
                    .build_invocation(provider.as_ref(), &identity, owned.record()))
            })
            .await
            .map_err(invocation_error)?;
        let invocation = invocation?;
        budget
            .cap_total(invocation.request.budget.total_micros)
            .map_err(invocation_error)?;
        Ok((invocation, budget))
    }

    #[cfg(test)]
    pub(crate) fn occupy_worker_slots_for_test(
        &self,
        count: u32,
    ) -> Result<OwnedSemaphorePermit, AgentdIntelligenceProductError> {
        Arc::clone(&self.worker_slots)
            .try_acquire_many_owned(count)
            .map_err(|_| AgentdIntelligenceProductError::Busy)
    }
}

fn invocation_error(error: AgentdIntelligenceProductError) -> crate::AgentdError {
    crate::AgentdError::Protocol(format!("canonical invocation failed: {error}"))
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
