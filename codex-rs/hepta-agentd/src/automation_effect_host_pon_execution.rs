//! Existing effect execution with a separately bounded packet material profile.
use super::*;
use codex_hepta_automation::TaskFlowRun;
use codex_hepta_automation::TaskFlowRunState;
use std::time::Instant;

#[cfg(test)]
#[path = "automation_effect_host_pon_execution_test_support.rs"]
mod test_support;
#[cfg(test)]
pub(super) use test_support::ProviderEntryGate;

#[derive(Clone, Copy)]
pub(super) enum EffectMaterialProfile {
    Inline,
    PonPacket,
}

#[derive(Clone, Copy)]
pub(super) enum ProviderDispatchBudget {
    ConfiguredProvider,
    ControlDeadline(Instant),
}

#[derive(Clone, Copy)]
pub(super) struct ProviderDispatchOwner<'a> {
    pub state: &'a crate::AgentdState,
    pub store: &'a AutomationStore,
    pub run: &'a TaskFlowRun,
}

impl ProviderDispatchOwner<'_> {
    pub(super) fn require_entry(self) -> Result<(), AuthorizedEffectDriverError> {
        self.state
            .require_effect_ready()
            .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
        let now = super::pon_packet::now_ms()
            .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
        if self.store.owner_agent_id() != &self.state.identity().agent_id
            || self.run.owner_agent_id != self.state.identity().agent_id
            || self.run.state != TaskFlowRunState::Running
            || self.run.cancel_requested
            || self
                .run
                .lease_expires_at_ms
                .is_none_or(|expires| expires <= now)
        {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        Ok(())
    }

    pub(super) async fn require_current_entry(self) -> Result<(), AuthorizedEffectDriverError> {
        let current = self
            .store
            .taskflow_run(&self.run.run_id)
            .await
            .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
        if current.as_ref() != Some(self.run) {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        // This is the last awaited owner read. Recheck readiness and the real
        // lease clock afterward so a delayed read cannot extend authority.
        self.require_entry()
    }
}

impl ProviderDispatchBudget {
    pub(super) fn require_remaining(
        self,
        adapter: &AgentdProviderEffectAdapter,
    ) -> Result<(), AuthorizedEffectDriverError> {
        let timeout = match adapter {
            #[cfg(test)]
            AgentdProviderEffectAdapter::Hcsn(provider) => provider.deadline(),
            AgentdProviderEffectAdapter::Http(adapter) => adapter.config().timeout,
            AgentdProviderEffectAdapter::Pon(adapter) => adapter.timeout,
        };
        self.require_timeout(timeout)
    }

    pub(super) fn require_timeout(
        self,
        timeout: Duration,
    ) -> Result<(), AuthorizedEffectDriverError> {
        let Self::ControlDeadline(deadline) = self else {
            return Ok(());
        };
        // This includes the native owner's 250ms kill/reap grace and thread
        // handoff. It is admission, not a guarantee of OS-level preemption.
        if deadline.saturating_duration_since(Instant::now()) < timeout + Duration::from_secs(1) {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        Ok(())
    }
}

pub(super) struct AgentdEffectExecution<'a> {
    pub intent: &'a AuthorizedEffectIntent,
    pub wire_payload: &'a [u8],
    pub material_profile: EffectMaterialProfile,
    pub signed_grant: &'a SignedFinalUseGrant,
    pub command_id: &'a str,
    pub now_ms: u64,
    pub dispatch_budget: ProviderDispatchBudget,
    pub control_state: Option<&'a crate::AgentdState>,
    #[cfg(test)]
    pub provider_entry_gate: Option<&'a ProviderEntryGate>,
    #[cfg(test)]
    pub provider_spawn_gate: Option<&'a ProviderEntryGate>,
}

impl AgentdAutomationEffectHost {
    pub(super) async fn execute_with_budget(
        &self,
        store: &AutomationStore,
        input: AgentdEffectExecution<'_>,
    ) -> Result<TaskFlowStepReceipt, AgentdError> {
        let AgentdEffectExecution {
            intent,
            wire_payload,
            material_profile,
            signed_grant,
            command_id,
            now_ms,
            dispatch_budget,
            control_state,
            #[cfg(test)]
            provider_entry_gate,
            #[cfg(test)]
            provider_spawn_gate,
        } = input;
        self.validate_material(intent, wire_payload, material_profile)?;
        self.refresh_revocations()?;
        if let Some(receipt) = store
            .read_authorized_taskflow_effect_receipt(intent, command_id)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("read terminal effect receipt: {error}"))
            })?
        {
            return Ok(receipt);
        }
        let run = store
            .taskflow_run(&intent.run_id)
            .await
            .map_err(|error| AgentdError::Protocol(format!("read effect TaskFlow run: {error}")))?
            .ok_or_else(|| {
                AgentdError::Invalid("effect TaskFlow run does not exist".to_string())
            })?;
        let fence = self.current_fence(&run, now_ms)?;
        let binding = intent
            .final_use_binding()
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        if let Some(state) = control_state {
            state.require_effect_ready()?;
        }
        dispatch_budget
            .require_remaining(&self.adapter)
            .map_err(|_| {
                AgentdError::Protocol("effect deadline cannot cover provider dispatch".to_string())
            })?;
        let mut driver = AgentdAuthorizedEffectDriver {
            adapter: self.adapter.clone(),
            provider_scope: self.provider_scope.clone(),
            destination_id: self.destination_id.clone(),
            dispatch_budget,
            control_owner: control_state.map(|state| ProviderDispatchOwner {
                state,
                store,
                run: &run,
            }),
            #[cfg(test)]
            provider_entry_gate,
            #[cfg(test)]
            provider_spawn_gate,
        };
        let receipt = store
            .execute_authorized_taskflow_effect(
                &self.authority,
                &mut driver,
                intent,
                wire_payload,
                &fence,
                signed_grant,
                &binding,
                command_id,
                now_ms,
            )
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("automation authorized effect dispatch: {error}"))
            })?;
        if let Some(state) = control_state {
            // A provider may already have been contacted. Keep the original
            // durable evidence; never translate a lost owner into absence.
            state.require_effect_ready()?;
        }
        Ok(receipt)
    }

    pub(super) fn validate_material(
        &self,
        intent: &AuthorizedEffectIntent,
        wire_payload: &[u8],
        profile: EffectMaterialProfile,
    ) -> Result<(), AgentdError> {
        let limit = match profile {
            EffectMaterialProfile::Inline => crate::MAX_AUTOMATION_EFFECT_WIRE_BYTES,
            EffectMaterialProfile::PonPacket if self.supports_pon_packets() => {
                codex_hepta_automation::MAX_EFFECT_RECONCILIATION_PAYLOAD_BYTES
            }
            EffectMaterialProfile::PonPacket => {
                return Err(AgentdError::Invalid(
                    "signed PoN packet transport is disabled".to_string(),
                ));
            }
        };
        if wire_payload.is_empty() || wire_payload.len() > limit {
            return Err(AgentdError::Invalid(
                "automation effect wire payload is empty or too large".to_string(),
            ));
        }
        self.validate_subject(intent)?;
        #[cfg(test)]
        if let AgentdProviderEffectAdapter::Hcsn(provider) = &self.adapter {
            // Refuse an unregistered operation or stale deployment before consuming final use.
            let _prepared = provider.driver(&intent.operation_id, || Ok(()))?;
        }
        if Sha256Digest::for_bytes(wire_payload) != intent.payload_digest {
            return Err(AgentdError::Invalid(
                "automation effect wire payload digest mismatch".to_string(),
            ));
        }
        if matches!(profile, EffectMaterialProfile::Inline)
            && crate::automation_effect_payload::requires_action_skill_host(wire_payload)
        {
            return Err(AgentdError::Invalid(
                "action skill invocation requires a registered goal-checking host".to_string(),
            ));
        }
        Ok(())
    }

    pub(super) fn validate_subject(
        &self,
        intent: &AuthorizedEffectIntent,
    ) -> Result<(), AgentdError> {
        if intent.subject_id != self.agent_id.as_str()
            || intent.destination_id != self.destination_id
            || intent.final_use_scope_digest != self.final_use_scope_digest
        {
            return Err(AgentdError::GenerationFenced(
                "automation effect intent is outside the host-owned subject/destination/scope"
                    .to_string(),
            ));
        }
        Ok(())
    }
}

#[cfg(all(
    test,
    target_os = "linux",
    any(target_arch = "x86_64", target_arch = "aarch64")
))]
#[path = "automation_effect_host_pon_execution_tests.rs"]
mod tests;
