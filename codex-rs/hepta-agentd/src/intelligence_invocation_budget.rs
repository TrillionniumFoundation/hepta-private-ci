//! Bound the host-owned provider and canonical preparation by one worker permit.

use std::sync::Arc;

use codex_hepta_learning_ledger::RunStartRecordV1;

use super::*;

pub(crate) struct AgentdInvocationBudgetV1 {
    pub(super) permit: Arc<tokio::sync::OwnedSemaphorePermit>,
    started: tokio::time::Instant,
    started_micros: u64,
    pub(super) deadline: tokio::time::Instant,
    deadline_micros: u64,
    original: crate::intelligence_run_start::RunStartProvenance,
}

impl AgentdInvocationBudgetV1 {
    pub(super) fn reserve(
        runner: &AgentdIntelligenceProductRunnerV1,
        record: &RunStartRecordV1,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        let started = tokio::time::Instant::now();
        let original = crate::intelligence_run_start::RunStartProvenance::from_record(record)?;
        let started_micros = crate::intelligence_run_start::wall_clock_micros()?;
        let original_remaining = original.remaining_budget_at(started_micros, 30_000_000)?;
        let authentication_deadline = record
            .authentication
            .expires_at_ms
            .checked_mul(1_000)
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        let invocation_deadline = started_micros
            .checked_add(original_remaining)
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        let deadline_micros = record
            .admission
            .deadline_unix_micros
            .min(authentication_deadline)
            .min(invocation_deadline);
        let remaining = deadline_micros
            .checked_sub(started_micros)
            .filter(|remaining| *remaining > 0)
            .ok_or(AgentdIntelligenceProductError::TimedOut)?;
        let deadline = started
            .checked_add(Duration::from_micros(remaining))
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        let permit = runner.reserve_owner_capacity()?;
        Ok(Self {
            permit,
            started,
            started_micros,
            deadline,
            deadline_micros,
            original,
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
        self.require_live()?;
        Ok(self)
    }

    pub(super) fn require_live(&self) -> Result<(), AgentdIntelligenceProductError> {
        let now = crate::intelligence_run_start::wall_clock_micros()?;
        if now < self.started_micros {
            return Err(AgentdIntelligenceProductError::Clock);
        }
        self.original.require_live_at(now)?;
        if now >= self.deadline_micros || tokio::time::Instant::now() >= self.deadline {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(())
    }

    pub(super) fn require_provenance(
        &self,
        original: &crate::intelligence_run_start::RunStartProvenance,
    ) -> Result<(), AgentdIntelligenceProductError> {
        if &self.original != original {
            return Err(AgentdIntelligenceProductError::Run(
                crate::AgentRunError::MixedSnapshot,
            ));
        }
        self.require_live()
    }

    pub(super) fn deadline_ms(&self) -> u64 {
        self.deadline_micros / 1_000
    }
}

impl AgentdIntelligenceProductRunnerV1 {
    /// The provider and every subsequent owner phase retain this same capacity
    /// and the original, monotonically narrowed publication window.
    pub(super) async fn build_invocation_with_budget<F, T>(
        &self,
        record: &RunStartRecordV1,
        build: F,
        preparation_error: fn(AgentdIntelligenceProductError) -> crate::AgentdError,
    ) -> Result<(T, AgentdInvocationBudgetV1), crate::AgentdError>
    where
        F: FnOnce() -> Result<T, crate::AgentdError> + Send + 'static,
        T: Send + 'static,
    {
        let budget = AgentdInvocationBudgetV1::reserve(self, record).map_err(preparation_error)?;
        budget.require_live().map_err(preparation_error)?;
        let deadline = budget.deadline.into_std();
        let retained_capacity = Arc::clone(&budget.permit);
        self.run_reserved_owner_work_until(deadline, retained_capacity, move || {
            budget.require_live()?;
            let result = build();
            budget.require_live()?;
            Ok(result.map(|invocation| (invocation, budget)))
        })
        .await
        .map_err(preparation_error)?
    }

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
        self.run_owner_work_until(deadline.into_std(), move || {
            Ok(provider.memory_turn_input_from_admitted(&identity, &published.view(), &prepared))
        })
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
        let identity = identity.clone();
        let published = objective.to_owned_work();
        self.build_invocation_with_budget(
            objective.record(),
            move || provider.build_with_owner_sources(&identity, &published.view()),
            preparation_error,
        )
        .await
    }
}
