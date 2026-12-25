//! One entry clock for host input construction and canonical owner preparation.

use super::*;

#[derive(Clone, Copy)]
pub(crate) struct AgentdInvocationDeadlineV1 {
    started: Instant,
    pub(super) monotonic: Instant,
    wall: SystemTime,
}

impl AgentdInvocationDeadlineV1 {
    pub(crate) fn for_run_start(
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        let started = Instant::now();
        let now = SystemTime::now();
        let wall = UNIX_EPOCH
            .checked_add(Duration::from_micros(record.admission.deadline_unix_micros))
            .zip(UNIX_EPOCH.checked_add(Duration::from_millis(record.authentication.expires_at_ms)))
            .map(|(admission, signature)| admission.min(signature))
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        let remaining = wall
            .duration_since(now)
            .map_err(|_| AgentdIntelligenceProductError::TimedOut)?;
        Ok(Self {
            started,
            monotonic: started
                .checked_add(remaining)
                .ok_or(AgentdIntelligenceProductError::Clock)?,
            wall,
        })
    }

    pub(super) fn for_budget(total_micros: u64) -> Result<Self, AgentdIntelligenceProductError> {
        let started = Instant::now();
        let budget = Duration::from_micros(total_micros);
        Ok(Self {
            started,
            monotonic: started
                .checked_add(budget)
                .ok_or(AgentdIntelligenceProductError::Clock)?,
            wall: SystemTime::now()
                .checked_add(budget)
                .ok_or(AgentdIntelligenceProductError::Clock)?,
        })
    }

    pub(crate) fn limit_budget(
        mut self,
        total_micros: u64,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        // Preserve the canonical stage allocations; shrinking their containing
        // wire budget would invalidate sum(stages) == total. This host deadline
        // instead charges input construction against the same original total.
        let elapsed = u64::try_from(self.started.elapsed().as_nanos().div_ceil(1_000))
            .map_err(|_| AgentdIntelligenceProductError::Clock)?;
        let remaining = total_micros
            .checked_sub(elapsed)
            .filter(|remaining| *remaining > 0)
            .ok_or(AgentdIntelligenceProductError::TimedOut)?;
        self.monotonic = self.monotonic.min(
            self.started
                .checked_add(Duration::from_micros(total_micros))
                .ok_or(AgentdIntelligenceProductError::Clock)?,
        );
        self.wall = self.wall.min(
            SystemTime::now()
                .checked_add(Duration::from_micros(remaining))
                .ok_or(AgentdIntelligenceProductError::Clock)?,
        );
        self.require_current()?;
        tracing::debug!(elapsed_micros = elapsed, original_total_micros = total_micros,
            remaining_micros = remaining, host_deadline = ?self.monotonic,
            "canonical host time budget includes invocation construction");
        Ok(self)
    }

    pub(crate) fn require_current(&self) -> Result<(), AgentdIntelligenceProductError> {
        // A backward system-clock adjustment cannot renew monotonic time, and a
        // forward adjustment cannot renew the original authenticated expiry.
        if Instant::now() >= self.monotonic || SystemTime::now() >= self.wall {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(())
    }

    pub(super) fn wall_deadline_ms(&self) -> Result<u64, AgentdIntelligenceProductError> {
        let millis = self
            .wall
            .duration_since(UNIX_EPOCH)
            .map_err(|_| AgentdIntelligenceProductError::Clock)?
            .as_millis();
        // Floor the expiry, never grant an extra millisecond to dispatch.
        u64::try_from(millis).map_err(|_| AgentdIntelligenceProductError::Clock)
    }
}

impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) async fn build_invocation(
        &self,
        provider: std::sync::Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>,
        objective: &crate::AgentdAuthenticatedObjectiveHandoffV1<'_>,
        deadline: AgentdInvocationDeadlineV1,
    ) -> Result<crate::AgentdIntelligenceInvocationV1, crate::AgentdError> {
        deadline.require_current().map_err(invocation_error)?;
        let work = objective.owned_build_task(provider, deadline.monotonic);
        let mut worker = self
            .spawn_owner_work(move || {
                deadline.require_current().map_err(invocation_error)?;
                work()
            })
            .map_err(invocation_error)?;
        let result = tokio::time::timeout_at(deadline.monotonic.into(), &mut worker)
            .await
            .map_err(|_| {
                worker.abort();
                invocation_error(AgentdIntelligenceProductError::TimedOut)
            })?
            .map_err(|_| invocation_error(AgentdIntelligenceProductError::WorkerCrashed))?;
        deadline.require_current().map_err(invocation_error)?;
        result
    }
    pub(super) async fn prepare_with_run_fence(
        &self,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        generation: u64,
        fence_digest: String,
        deadline: AgentdInvocationDeadlineV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let authority_file = self.authority_file.clone();
        let authority_verifier = self.authority_verifier.clone();
        self.prepare_with_oracles(
            request,
            inputs,
            generation,
            fence_digest,
            deadline,
            move || {
                FileBackedFreshnessOracleV1::new(authority_file.clone(), authority_verifier.clone())
            },
        )
        .await
    }

    pub(super) async fn owner_work_before<F, T>(
        &self,
        deadline: AgentdInvocationDeadlineV1,
        work: F,
    ) -> Result<T, AgentdIntelligenceProductError>
    where
        F: FnOnce() -> Result<T, AgentdIntelligenceProductError> + Send + 'static,
        T: Send + 'static,
    {
        deadline.require_current()?;
        let mut worker = self.spawn_owner_work(move || {
            deadline.require_current()?;
            let result = work();
            deadline.require_current()?;
            result
        })?;
        let result = tokio::time::timeout_at(deadline.monotonic.into(), &mut worker)
            .await
            .map_err(|_| {
                // A running blocking worker retains its permit until it exits.
                worker.abort();
                AgentdIntelligenceProductError::TimedOut
            })?
            .map_err(|_| AgentdIntelligenceProductError::WorkerCrashed)?;
        deadline.require_current()?;
        result
    }
}

pub(crate) fn invocation_error(error: AgentdIntelligenceProductError) -> crate::AgentdError {
    crate::AgentdError::Protocol(format!("canonical intelligence invocation failed: {error}"))
}
