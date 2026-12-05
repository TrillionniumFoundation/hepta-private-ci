//! Optional packet transport over the current private control owner.
use super::*;
use crate::automation_effect_host::AgentdAutomationEffectReconcileOutcome;
use crate::automation_effect_host::pon_packet::AgentdPonPacketExecutionV1;

impl AgentdState {
    pub(crate) fn require_effect_ready(&self) -> Result<(), AgentdError> {
        self.refresh_generation()?;
        let runtime = self.runtime.lock().map_err(poisoned_state)?;
        require_automation_ready(
            runtime.lifecycle,
            runtime.app_server_ready,
            runtime.critical_stores_ready,
            runtime.revocation_ready,
            runtime.required_ports_ready,
            runtime.admission_open,
            runtime.fenced,
        )
    }

    pub(super) async fn pon_packet_payload(
        &self,
        input: AgentdPonPacketExecutionV1<'_>,
    ) -> Result<AgentdPayload, AgentdError> {
        self.require_effect_ready()?;
        let Some(store) = self.automation.lock().map_err(poisoned_state)?.clone() else {
            return Ok(automation_unavailable());
        };
        let Some(host) = self.automation_effect_host() else {
            return Ok(automation_effect_unavailable());
        };
        let result = host.resume_pon_packet_v1(&store, self, input).await?;
        self.require_effect_ready()?;
        let snapshot = match result {
            AgentdAutomationEffectReconcileOutcome::Observed(receipt) => {
                crate::AutomationEffectReconcileSnapshot {
                    state: crate::AutomationEffectReconcileState::Terminal,
                    effect: Some(effect_snapshot(receipt)?),
                }
            }
            AgentdAutomationEffectReconcileOutcome::Indeterminate => {
                crate::AutomationEffectReconcileSnapshot {
                    state: crate::AutomationEffectReconcileState::Indeterminate,
                    effect: None,
                }
            }
            AgentdAutomationEffectReconcileOutcome::ProvenAbsent => {
                crate::AutomationEffectReconcileSnapshot {
                    state: crate::AutomationEffectReconcileState::ProvenAbsent,
                    effect: None,
                }
            }
        };
        Ok(AgentdPayload::AutomationEffectReconcile(snapshot))
    }
}
