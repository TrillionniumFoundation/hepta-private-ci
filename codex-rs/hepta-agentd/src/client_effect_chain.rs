//! Capability-negotiated read-only Chain observations.
use super::AgentdClient;
use super::unexpected;
use crate::AGENTD_CAPABILITY_AUTOMATION_EFFECT_CHAIN_OBSERVATION_V1;
use crate::AgentdError;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::AutomationEffectChainSnapshotV1;

impl AgentdClient {
    /// Observe an existing durable packet without dispatching or changing its
    /// terminal receipt. Missing local observations never authorize a retry.
    pub async fn automation_observe_effect_chain_v1(
        &self,
        run_id: String,
        step_id: String,
        attempt: u32,
    ) -> Result<AutomationEffectChainSnapshotV1, AgentdError> {
        let capabilities = self.capabilities().await?;
        if !capabilities.capabilities.iter().any(|capability| {
            capability.id == AGENTD_CAPABILITY_AUTOMATION_EFFECT_CHAIN_OBSERVATION_V1
                && capability.major == 1
        }) {
            return Err(AgentdError::Protocol(
                "agentd does not advertise native Chain observation V1".to_string(),
            ));
        }
        match self
            .send(AgentdRequest::automation_observe_effect_chain_v1(
                self.request_id(),
                self.spawn_generation,
                run_id.clone(),
                step_id.clone(),
                attempt,
            ))
            .await?
            .payload
        {
            AgentdPayload::AutomationEffectChainV1(snapshot)
                if snapshot.run_id == run_id
                    && snapshot.step_id == step_id
                    && snapshot.attempt == attempt =>
            {
                Ok(snapshot)
            }
            AgentdPayload::AutomationEffectChainV1(_) => Err(AgentdError::Protocol(
                "Chain observation belongs to a different durable effect".to_string(),
            )),
            payload => unexpected(payload),
        }
    }
}
