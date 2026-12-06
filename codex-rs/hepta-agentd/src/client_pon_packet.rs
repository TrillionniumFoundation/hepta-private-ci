//! Versioned packet references with the original durable effect outcome types.
use super::AgentdClient;
use super::unexpected;
use crate::AGENTD_CAPABILITY_AUTOMATION_PON_PACKET_V1;
use crate::AgentdError;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::AutomationEffectReconcileSnapshot;
use crate::AutomationPonPacketV1;
use codex_hepta_automation::AuthorizedEffectIntent;
use codex_hepta_contracts::SignedFinalUseGrant;

impl AgentdClient {
    /// Submit a prepared effect once, or reconcile its exact durable attempt.
    /// Unknown outcomes never authorize a fresh attempt or another submission.
    pub async fn automation_resume_pon_packet_v1(
        &self,
        intent: AuthorizedEffectIntent,
        packet: AutomationPonPacketV1,
        signed_grant: SignedFinalUseGrant,
        command_id: String,
    ) -> Result<AutomationEffectReconcileSnapshot, AgentdError> {
        packet.validate().map_err(AgentdError::Invalid)?;
        if packet.payload_sha256 != intent.payload_digest {
            return Err(AgentdError::Invalid(
                "PoN packet differs from FinalUse payload binding".to_string(),
            ));
        }
        let capabilities = self.capabilities().await?;
        if !capabilities.capabilities.iter().any(|capability| {
            capability.id == AGENTD_CAPABILITY_AUTOMATION_PON_PACKET_V1 && capability.major == 1
        }) {
            return Err(AgentdError::Protocol(
                "agentd does not advertise signed PoN packet V1".to_string(),
            ));
        }
        let identity = (
            intent.run_id.clone(),
            intent.step_id.clone(),
            intent.attempt,
        );
        match self
            .send(AgentdRequest::automation_resume_pon_packet_v1(
                self.request_id(),
                self.spawn_generation,
                intent,
                packet,
                signed_grant,
                command_id,
            ))
            .await?
            .payload
        {
            AgentdPayload::AutomationEffectReconcile(snapshot) => {
                let coherent = match (snapshot.state, snapshot.effect.as_ref()) {
                    (crate::AutomationEffectReconcileState::Terminal, Some(effect)) => {
                        effect.observation != crate::AutomationEffectObservation::Indeterminate
                    }
                    (
                        crate::AutomationEffectReconcileState::Indeterminate
                        | crate::AutomationEffectReconcileState::ProvenAbsent,
                        None,
                    ) => true,
                    _ => false,
                };
                if !coherent {
                    return Err(AgentdError::Protocol(
                        "PoN response has inconsistent terminal evidence".to_string(),
                    ));
                }
                if snapshot.effect.as_ref().is_some_and(|effect| {
                    (&effect.run_id, &effect.step_id, effect.attempt)
                        != (&identity.0, &identity.1, identity.2)
                }) {
                    return Err(AgentdError::Protocol(
                        "PoN response belongs to another durable effect".to_string(),
                    ));
                }
                Ok(snapshot)
            }
            payload => unexpected(payload),
        }
    }
}
