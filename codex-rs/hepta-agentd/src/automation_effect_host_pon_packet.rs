//! Packet transport over the existing prepared TaskFlow and FinalUse owner.
use super::*;
use crate::AutomationPonPacketV1;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

pub(crate) struct AgentdPonPacketExecutionV1<'a> {
    pub intent: &'a AuthorizedEffectIntent,
    pub packet: &'a AutomationPonPacketV1,
    pub signed_grant: &'a SignedFinalUseGrant,
    pub command_id: &'a str,
    pub deadline: Instant,
}

impl AgentdAutomationEffectHost {
    pub(crate) fn supports_pon_packets(&self) -> bool {
        self.supports_chain_observation() && self.pon_packet_root.is_some()
    }

    pub(crate) async fn resume_pon_packet_v1(
        &self,
        store: &AutomationStore,
        state: &crate::AgentdState,
        input: AgentdPonPacketExecutionV1<'_>,
    ) -> Result<AgentdAutomationEffectReconcileOutcome, AgentdError> {
        let AgentdPonPacketExecutionV1 {
            intent,
            packet,
            signed_grant,
            command_id,
            deadline,
        } = input;
        state.require_effect_ready()?;
        if state.identity().agent_id != self.agent_id || store.owner_agent_id() != &self.agent_id {
            return Err(AgentdError::GenerationFenced(
                "PoN packet owner differs from its private store".to_string(),
            ));
        }
        self.validate_subject(intent)?;
        packet.validate().map_err(AgentdError::Invalid)?;
        if !self.supports_pon_packets() || packet.payload_sha256 != intent.payload_digest {
            return Err(AgentdError::Invalid(
                "PoN packet is outside the signed material binding".to_string(),
            ));
        }
        let root = self.pon_packet_root.as_ref().ok_or_else(|| {
            AgentdError::Invalid("signed PoN packet root is unavailable".to_string())
        })?;
        root.verify_identity()?;
        self.refresh_revocations()?;
        // Even an in-flight attempt must match the exact original command and
        // FinalUse binding. This check does not consume another grant.
        let terminal = store
            .read_authorized_taskflow_effect_receipt(intent, command_id)
            .await
            .map_err(protocol)?;
        let run = store
            .taskflow_run(&intent.run_id)
            .await
            .map_err(protocol)?
            .ok_or_else(|| {
                AgentdError::Invalid("PoN packet needs an existing TaskFlow run".to_string())
            })?;
        if run.owner_agent_id != self.agent_id {
            return Err(AgentdError::GenerationFenced(
                "PoN packet TaskFlow owner differs".to_string(),
            ));
        }
        if let Some(pending) = store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await
            .map_err(protocol)?
        {
            let wire = pending.wire_payload.as_deref().ok_or_else(|| {
                AgentdError::Protocol("durable PoN attempt has no original payload".to_string())
            })?;
            self.validate_material(intent, wire, EffectMaterialProfile::PonPacket)?;
            let provider = self.provider_intent(&pending)?;
            if pending.intent_digest != intent.digest().map_err(protocol)?
                || pending.destination_id != self.destination_id
                || pending.payload_digest != packet.payload_sha256
                || wire.len() as u64 != packet.byte_length
                || pending.provider_effect_key.as_ref() != Some(&provider.key)
            {
                return Err(AgentdError::GenerationFenced(
                    "durable PoN attempt differs from exact packet input".to_string(),
                ));
            }
            state.require_effect_ready()?;
            if let Some(receipt) = terminal {
                // Completed effects only return the unchanged verified receipt.
                // No live lease is re-created and no file/provider is contacted.
                if store.taskflow_run(&intent.run_id).await.map_err(protocol)? != Some(run)
                    || store
                        .authorized_taskflow_effect_attempt(
                            &intent.run_id,
                            &intent.step_id,
                            intent.attempt,
                        )
                        .await
                        .map_err(protocol)?
                        != Some(pending)
                    || store
                        .read_authorized_taskflow_effect_receipt(intent, command_id)
                        .await
                        .map_err(protocol)?
                        != Some(receipt.clone())
                {
                    return Err(AgentdError::GenerationFenced(
                        "terminal PoN evidence changed during read".to_string(),
                    ));
                }
                state.require_effect_ready()?;
                return Ok(AgentdAutomationEffectReconcileOutcome::Observed(receipt));
            }
            // Keep the current mutation contract: historical attempts cannot
            // renew a lease or bypass the existing live TaskFlow fence.
            let now = now_ms()?;
            self.current_fence(&run, now)?;
            require_budget(self, deadline)?;
            state.require_effect_ready()?;
            let result = self
                .reconcile(store, &intent.run_id, &intent.step_id, intent.attempt, now)
                .await?;
            state.require_effect_ready()?;
            return Ok(result);
        }
        if terminal.is_some() {
            return Err(AgentdError::Protocol(
                "terminal PoN receipt has no durable attempt".to_string(),
            ));
        }
        self.current_fence(&run, now_ms()?)?;
        require_budget(self, deadline)?;
        let wire = root.read(packet, deadline)?;
        // Material IO must not carry a previous owner tuple across an await.
        if store.taskflow_run(&intent.run_id).await.map_err(protocol)? != Some(run) {
            return Err(AgentdError::GenerationFenced(
                "PoN TaskFlow changed during material admission".to_string(),
            ));
        }
        state.require_effect_ready()?;
        root.verify_identity()?;
        require_budget(self, deadline)?;
        let receipt = self
            .execute_with_budget(
                store,
                AgentdEffectExecution {
                    intent,
                    wire_payload: &wire,
                    material_profile: EffectMaterialProfile::PonPacket,
                    signed_grant,
                    command_id,
                    now_ms: now_ms()?,
                    dispatch_budget: ProviderDispatchBudget::ControlDeadline(deadline),
                    control_state: Some(state),
                    #[cfg(test)]
                    provider_entry_gate: None,
                    #[cfg(test)]
                    provider_spawn_gate: None,
                },
            )
            .await?;
        state.require_effect_ready()?;
        if receipt.observation == Some(TaskFlowStepObservation::Indeterminate) {
            Ok(AgentdAutomationEffectReconcileOutcome::Indeterminate)
        } else {
            Ok(AgentdAutomationEffectReconcileOutcome::Observed(receipt))
        }
    }
}

fn require_budget(host: &AgentdAutomationEffectHost, deadline: Instant) -> Result<(), AgentdError> {
    ProviderDispatchBudget::ControlDeadline(deadline)
        .require_remaining(&host.adapter)
        .map_err(|_| {
            AgentdError::Protocol(
                "effect deadline cannot cover the configured provider; outcome remains unknown"
                    .to_string(),
            )
        })
}

fn protocol(error: impl std::fmt::Display) -> AgentdError {
    AgentdError::Protocol(error.to_string())
}

pub(super) fn now_ms() -> Result<u64, AgentdError> {
    let elapsed = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(protocol)?;
    u64::try_from(elapsed.as_millis()).map_err(protocol)
}

#[cfg(all(
    test,
    target_os = "linux",
    any(target_arch = "x86_64", target_arch = "aarch64")
))]
#[path = "automation_effect_host_pon_packet_tests.rs"]
pub(in crate::automation_effect_host) mod tests;
