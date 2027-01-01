//! Bound the host-owned provider and canonical preparation by one worker permit.

use std::sync::Arc;

use codex_hepta_learning_ledger::RunStartRecordV1;

use super::*;

pub(crate) struct AgentdInvocationBudgetV1 {
    pub(super) permit: tokio::sync::OwnedSemaphorePermit,
    started: tokio::time::Instant,
    started_micros: u64,
    pub(super) deadline: tokio::time::Instant,
    deadline_micros: u64,
}

impl AgentdInvocationBudgetV1 {
    pub(super) fn reserve(
        runner: &AgentdIntelligenceProductRunnerV1,
        record: &RunStartRecordV1,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        let started = tokio::time::Instant::now();
        let started_micros = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| AgentdIntelligenceProductError::Clock)?
            .as_micros()
            .try_into()
            .map_err(|_| AgentdIntelligenceProductError::Clock)?;
        let authentication_deadline = record
            .authentication
            .expires_at_ms
            .checked_mul(1_000)
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        let deadline_micros = record
            .admission
            .deadline_unix_micros
            .min(authentication_deadline);
        let remaining = deadline_micros
            .checked_sub(started_micros)
            .filter(|remaining| *remaining > 0)
            .ok_or(AgentdIntelligenceProductError::TimedOut)?;
        let deadline = started
            .checked_add(Duration::from_micros(remaining))
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        let permit = Arc::clone(&runner.worker_slots)
            .try_acquire_owned()
            .map_err(|_| AgentdIntelligenceProductError::Busy)?;
        Ok(Self {
            permit,
            started,
            started_micros,
            deadline,
            deadline_micros,
        })
    }

    /// The canonical budget begins before provider work. A returned request
    /// can tighten the original deadline, but cannot restart or extend it.
    pub(super) fn constrain(
        mut self,
        total_micros: u64,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        let request_deadline = self
            .started
            .checked_add(Duration::from_micros(total_micros))
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        let request_deadline_micros = self
            .started_micros
            .checked_add(total_micros)
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        self.deadline = self.deadline.min(request_deadline);
        self.deadline_micros = self.deadline_micros.min(request_deadline_micros);
        if tokio::time::Instant::now() >= self.deadline {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(self)
    }

    pub(super) fn deadline_ms(&self) -> u64 {
        self.deadline_micros / 1_000
    }
}

impl AgentdIntelligenceProductRunnerV1 {
    /// Reuse the existing bounded owner-worker pool for the explicit downstream
    /// input producer. This receives the already-constrained original deadline;
    /// no fresh canonical or signed-Objective budget starts here.
    pub(crate) async fn build_admitted_memory_turn_input(
        &self,
        identity: &crate::AgentdIdentity,
        objective: &crate::AgentdPublishedObjectiveInputV1<'_>,
        prepared: &crate::PreparedAgentdIntelligenceRunV1,
        provider: Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>,
        deadline: tokio::time::Instant,
    ) -> Result<crate::AgentdObjectiveMemoryTurnInputV1, crate::AgentdError> {
        let preparation_error = |error| {
            crate::AgentdError::Protocol(format!(
                "canonical Objective Memory input preparation failed: {error}",
            ))
        };
        if tokio::time::Instant::now() >= deadline {
            return Err(preparation_error(AgentdIntelligenceProductError::TimedOut));
        }
        let identity = identity.clone();
        let published = objective.to_owned_work();
        let prepared = prepared.clone();
        let worker = self
            .spawn_owner_work(move |_permit| {
                provider.memory_turn_input_from_admitted(&identity, &published.view(), &prepared)
            })
            .map_err(preparation_error)?;
        Self::await_owner_work(deadline, worker)
            .await
            .map_err(preparation_error)?
    }

    /// Load optional selected Cells under the provider's original permit and
    /// deadline. The second blocking phase receives that same owned permit;
    /// cancellation cannot make an unfinished loader release its worker slot.
    pub(crate) async fn build_invocation_with_cells_from_published(
        &self,
        identity: &crate::AgentdIdentity,
        objective: &crate::AgentdPublishedObjectiveInputV1<'_>,
        provider: Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>,
    ) -> Result<
        (
            crate::AgentdIntelligenceInvocationV2,
            Option<Arc<crate::AgentdMemoryCellRunV1>>,
            AgentdInvocationBudgetV1,
        ),
        crate::AgentdError,
    > {
        let preparation_error = |error| {
            crate::AgentdError::Protocol(format!(
                "canonical intelligence preparation failed: {error}"
            ))
        };
        let (invocation, budget) = self
            .build_invocation_from_published(identity, objective, Arc::clone(&provider))
            .await?;
        let total_micros = match &invocation {
            crate::AgentdIntelligenceInvocationV2::Legacy(value) => {
                value.request.budget.total_micros
            }
            crate::AgentdIntelligenceInvocationV2::CurrentMemory(value) => {
                value.request.budget.total_micros
            }
            crate::AgentdIntelligenceInvocationV2::CurrentMemoryContext(value) => {
                value.request.budget.total_micros
            }
        };
        let budget = budget.constrain(total_micros).map_err(preparation_error)?;
        let deadline = budget.deadline;
        let identity = identity.clone();
        let record = objective.record().clone();
        let worker = tokio::task::spawn_blocking(move || {
            if tokio::time::Instant::now() >= deadline {
                return Err(preparation_error(AgentdIntelligenceProductError::TimedOut));
            }
            invocation.validate(&identity, &record)?;
            let cells = provider.memory_cells_for_run_start(&identity, &record)?;
            if let Some(cells) = &cells {
                let crate::AgentdIntelligenceInvocationV2::Legacy(value) = &invocation else {
                    return Err(crate::AgentdError::Protocol(
                        "selected Cell and current Memory sources cannot be combined".to_owned(),
                    ));
                };
                cells.require_invocation(&identity, &record, &value.request)?;
            }
            Ok::<_, crate::AgentdError>((invocation, cells, budget))
        });
        // A late or dropped await never reacquires a permit or restarts a clock.
        Self::await_owner_work(deadline, worker)
            .await
            .map_err(preparation_error)?
    }

    pub(crate) async fn build_invocation_from_published(
        &self,
        identity: &crate::AgentdIdentity,
        objective: &crate::AgentdPublishedObjectiveInputV1<'_>,
        provider: Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>,
    ) -> Result<
        (
            crate::AgentdIntelligenceInvocationV2,
            AgentdInvocationBudgetV1,
        ),
        crate::AgentdError,
    > {
        let preparation_error = |error| {
            crate::AgentdError::Protocol(format!(
                "canonical intelligence preparation failed: {error}"
            ))
        };
        let budget = AgentdInvocationBudgetV1::reserve(self, objective.record())
            .map_err(preparation_error)?;
        let deadline = budget.deadline;
        let identity = identity.clone();
        let published = objective.to_owned_work();
        let worker = tokio::task::spawn_blocking(move || {
            let invocation = provider.build_with_owner_sources(&identity, &published.view())?;
            Ok::<_, crate::AgentdError>((invocation, budget))
        });
        // The worker retains the permit after a timed-out or dropped caller.
        // No second worker may use that slot until the provider actually ends.
        Self::await_owner_work(deadline, worker)
            .await
            .map_err(preparation_error)?
    }
}
