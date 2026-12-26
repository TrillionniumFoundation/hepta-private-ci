//! Blocking host providers use the same supervised owner capacity and original cutoff.
//! This observes time and capacity; State retains all current-owner authentication.

use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_learning_ledger::RunStartRecordV1;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceProductError;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::intelligence_run_start::RunStartProvenance;
use crate::intelligence_run_start::wall_clock_micros;

const MAX_INVOCATION_MICROS: u64 = 30_000_000;

#[derive(Clone)]
struct InvocationWindow {
    original: RunStartProvenance,
    entered_wall_micros: u64,
    deadline: Instant,
}

impl InvocationWindow {
    fn new(record: &RunStartRecordV1) -> Result<Self, AgentdIntelligenceProductError> {
        let started = Instant::now();
        let original = RunStartProvenance::from_record(record)?;
        let entered_wall_micros = wall_clock_micros()?;
        let remaining = original.remaining_budget_at(entered_wall_micros, MAX_INVOCATION_MICROS)?;
        let deadline = started
            .checked_add(Duration::from_micros(remaining))
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        Ok(Self {
            original,
            entered_wall_micros,
            deadline,
        })
    }

    fn require_live(&self) -> Result<(), AgentdIntelligenceProductError> {
        let now = wall_clock_micros()?;
        if now < self.entered_wall_micros {
            return Err(AgentdIntelligenceProductError::Clock);
        }
        self.original.require_live_at(now)?;
        if Instant::now() >= self.deadline {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(())
    }
}

impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) async fn build_host_invocation(
        &self,
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        identity: AgentdIdentity,
        record: RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let window = InvocationWindow::new(&record).map_err(invocation_error)?;
        window.require_live().map_err(invocation_error)?;
        let worker_window = window.clone();
        let result = self
            .run_owner_work_until(window.deadline, move || {
                worker_window.require_live()?;
                let result = provider.build(&identity, &record);
                worker_window.require_live()?;
                // Preserve the provider's typed error while the original window is live.
                Ok(result)
            })
            .await
            .map_err(invocation_error)?;
        window.require_live().map_err(invocation_error)?;
        result
    }
}

fn invocation_error(error: AgentdIntelligenceProductError) -> AgentdError {
    AgentdError::Protocol(format!("canonical intelligence invocation failed: {error}"))
}

#[path = "intelligence_invocation_source16d_worker.rs"]
mod source16d_evaluation;

impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) async fn build_cell_host_invocation(
        &self,
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        identity: AgentdIdentity,
        record: RunStartRecordV1,
    ) -> Result<
        (
            AgentdIntelligenceInvocationV1,
            crate::intelligence_ingress::CellInvocationMaterialV1,
        ),
        AgentdError,
    > {
        let window = InvocationWindow::new(&record).map_err(invocation_error)?;
        window.require_live().map_err(invocation_error)?;
        let worker_window = window.clone();
        let result = self
            .run_owner_work_until(window.deadline, move || {
                worker_window.require_live()?;
                let result = (|| {
                    let invocation = provider.build(&identity, &record)?;
                    let stage = provider.canonical_cell_stage_v3(&identity, &record)?;
                    let scopes = stage.scopes();
                    let selected_evaluation = provider.selected_evaluation(&identity, &record)?;
                    Ok((
                        invocation,
                        crate::intelligence_ingress::CellInvocationMaterialV1 {
                            scopes,
                            stage,
                            selected_evaluation,
                        },
                    ))
                })();
                worker_window.require_live()?;
                Ok(result)
            })
            .await
            .map_err(invocation_error)?;
        window.require_live().map_err(invocation_error)?;
        result
    }
}

#[path = "intelligence_invocation_published_worker.rs"]
mod published;
