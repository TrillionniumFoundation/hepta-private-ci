//! Chain observations from immutable provider bytes under the private owner boundary.
use super::AgentdAutomationEffectHost;
use super::pon_provider::AgentdProviderEffectAdapter;
use crate::AgentdError;
use codex_hepta_agent_protocol::AutomationEffectChainSnapshotV1;
use codex_hepta_automation::AuthorizedEffectPending;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::TaskFlowRun;
use codex_hepta_automation::TaskFlowRunState;
use codex_hepta_automation::TaskFlowStepReceipt;
use std::time::Instant;

#[cfg(test)]
#[derive(Clone, Copy, Eq, PartialEq)]
pub(super) enum ObservationReadPhase {
    Entry,
    PostQuery,
}

#[cfg(test)]
pub(super) struct ObservationReadPause {
    pub(super) phase: ObservationReadPhase,
    pub(super) entered: tokio::sync::Notify,
    pub(super) release: tokio::sync::Notify,
}

impl AgentdAutomationEffectHost {
    pub(crate) fn supports_chain_observation(&self) -> bool {
        matches!(&self.adapter, AgentdProviderEffectAdapter::Pon(_))
    }

    pub(crate) async fn observe_chain_v1(
        &self,
        store: &AutomationStore,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        now_ms: u64,
    ) -> Result<AutomationEffectChainSnapshotV1, AgentdError> {
        if !self.supports_chain_observation() {
            return Err(AgentdError::Invalid(
                "configured effect provider does not expose native Chain observations".to_string(),
            ));
        }
        if store.owner_agent_id() != &self.agent_id {
            return Err(AgentdError::GenerationFenced(
                "Chain observation store belongs to another Agent".to_string(),
            ));
        }
        let started = Instant::now();
        let pending = self.chain_attempt(store, run_id, step_id, attempt).await?;
        if pending.destination_id != self.destination_id {
            return Err(AgentdError::GenerationFenced(
                "Chain observation destination differs from the configured provider".to_string(),
            ));
        }
        let run = self.chain_run(store, run_id).await?;
        if run.owner_agent_id != self.agent_id {
            return Err(AgentdError::GenerationFenced(
                "Chain observation run belongs to another Agent".to_string(),
            ));
        }
        let terminal = self.terminal_chain_receipt(store, &run, &pending).await?;
        #[cfg(test)]
        self.pause_observation_read(ObservationReadPhase::Entry)
            .await;
        // Completion clears the execution lease. A verified historical receipt
        // permits this read only; an active run still needs its live owner fence.
        let fence = if terminal.is_some() {
            None
        } else {
            Some(self.current_fence(&run, observation_time_ms(now_ms, started)?)?)
        };
        let intent = self.provider_intent(&pending)?;
        // Only immutable bytes loaded from the private dispatch barrier enter
        // packet-status. No caller supplies a payload, binary or store here.
        let observation = self
            .adapter
            .current_chain_observation(&intent, pending.wire_payload.as_deref())
            .await;
        let current_pending = self.chain_attempt(store, run_id, step_id, attempt).await?;
        let current_terminal = self
            .terminal_chain_receipt(store, &run, &current_pending)
            .await?;
        if current_pending != pending || current_terminal != terminal {
            return Err(AgentdError::GenerationFenced(
                "durable effect evidence changed during Chain observation".to_string(),
            ));
        }
        #[cfg(test)]
        self.pause_observation_read(ObservationReadPhase::PostQuery)
            .await;
        // Read the owner last, after every awaited durable-evidence read. Lease
        // currentness uses the time after that read; neither a stalled store
        // nor a lifecycle transition may publish an obsolete observation.
        let current = self.chain_run(store, run_id).await?;
        let observed_at = observation_time_ms(now_ms, started)?;
        if current != run {
            return Err(AgentdError::GenerationFenced(
                "TaskFlow owner or state changed during Chain observation".to_string(),
            ));
        }
        if let Some(fence) = fence
            && self.current_fence(&current, observed_at)? != fence
        {
            return Err(AgentdError::GenerationFenced(
                "TaskFlow owner changed during Chain observation".to_string(),
            ));
        }
        Ok(AutomationEffectChainSnapshotV1 {
            run_id: pending.run_id,
            step_id: pending.step_id,
            attempt: pending.attempt,
            observation,
        })
    }

    #[cfg(test)]
    async fn pause_observation_read(&self, phase: ObservationReadPhase) {
        if let Some(pause) = &self.observation_read_pause
            && pause.phase == phase
        {
            pause.entered.notify_one();
            pause.release.notified().await;
        }
    }

    async fn chain_attempt(
        &self,
        store: &AutomationStore,
        run_id: &str,
        step_id: &str,
        attempt: u32,
    ) -> Result<AuthorizedEffectPending, AgentdError> {
        store
            .authorized_taskflow_effect_attempt(run_id, step_id, attempt)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!(
                    "read durable effect for Chain observation: {error}"
                ))
            })?
            .ok_or_else(|| {
                AgentdError::Invalid("effect has no durable provider attempt".to_string())
            })
    }

    async fn chain_run(
        &self,
        store: &AutomationStore,
        run_id: &str,
    ) -> Result<TaskFlowRun, AgentdError> {
        store
            .taskflow_run(run_id)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("read Chain observation TaskFlow owner: {error}"))
            })?
            .ok_or_else(|| AgentdError::Invalid("effect TaskFlow run does not exist".to_string()))
    }

    async fn terminal_chain_receipt(
        &self,
        store: &AutomationStore,
        run: &TaskFlowRun,
        pending: &AuthorizedEffectPending,
    ) -> Result<Option<TaskFlowStepReceipt>, AgentdError> {
        if !matches!(
            run.state,
            TaskFlowRunState::Succeeded | TaskFlowRunState::Failed
        ) {
            return Ok(None);
        }
        let receipt = store
            .read_terminal_authorized_taskflow_effect_receipt(
                &pending.run_id,
                &pending.step_id,
                pending.attempt,
            )
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!(
                    "read terminal effect for Chain observation: {error}"
                ))
            })?
            .ok_or_else(|| {
                AgentdError::GenerationFenced(
                    "completed run has no verified terminal provider receipt".to_string(),
                )
            })?;
        if receipt.owner_agent_id != self.agent_id
            || receipt.run_id != pending.run_id
            || receipt.step_id != pending.step_id
            || receipt.attempt != pending.attempt
            || receipt.intent_digest != pending.intent_digest
            || receipt.payload_digest != pending.payload_digest
        {
            return Err(AgentdError::GenerationFenced(
                "terminal provider receipt differs from the observed effect".to_string(),
            ));
        }
        Ok(Some(receipt))
    }
}

fn observation_time_ms(now_ms: u64, started: Instant) -> Result<u64, AgentdError> {
    u64::try_from(started.elapsed().as_millis())
        .ok()
        .and_then(|elapsed| now_ms.checked_add(elapsed))
        .ok_or_else(|| AgentdError::Protocol("Chain observation clock overflow".to_string()))
}
