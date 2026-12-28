//! Explicit client opt-in; ordinary effect calls retain the original limits.

use codex_hepta_agent_protocol::AGENTD_CAPABILITY_PON_CLOSED_LOCAL_V1;
use codex_hepta_agent_protocol::MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES;
use codex_hepta_agent_protocol::MAX_PON_CLOSED_LOCAL_PACKET_BYTES;
use codex_hepta_automation::AuthorizedEffectIntent;
use codex_hepta_contracts::SignedFinalUseGrant;

use super::AgentdClient;
use super::encode_hex;
use super::unexpected;
use crate::AgentdError;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::AutomationEffectSnapshot;

impl AgentdClient {
    /// Deliver to the separately pinned live owner. An unavailable/uncertain
    /// response never falls back to the closed-local profile or sends twice.
    pub async fn automation_execute_pon_native_live_packet(
        &self,
        intent: AuthorizedEffectIntent,
        packet: &[u8],
        signed_grant: SignedFinalUseGrant,
        command_id: String,
    ) -> Result<AutomationEffectSnapshot, AgentdError> {
        use codex_hepta_agent_protocol::AGENTD_CAPABILITY_PON_NATIVE_LIVE_V1;
        use codex_hepta_agent_protocol::MAX_PON_NATIVE_LIVE_CONTROL_FRAME_BYTES;
        use codex_hepta_agent_protocol::MAX_PON_NATIVE_LIVE_PACKET_BYTES;
        if !(49_508..=MAX_PON_NATIVE_LIVE_PACKET_BYTES).contains(&packet.len()) {
            return Err(AgentdError::Invalid(
                "PoN native live packet is outside its explicit byte bound".to_string(),
            ));
        }
        let capabilities = self.capabilities().await?;
        if !capabilities.capabilities.iter().any(|capability| {
            capability.id == AGENTD_CAPABILITY_PON_NATIVE_LIVE_V1 && capability.major == 1
        }) {
            return Err(AgentdError::Protocol(
                "agentd does not advertise the native live PoN profile".to_string(),
            ));
        }
        let request = AgentdRequest::automation_execute_effect(
            self.request_id(),
            self.spawn_generation,
            intent,
            encode_hex(packet),
            signed_grant,
            command_id,
        );
        match self
            .send_with_bound(request, MAX_PON_NATIVE_LIVE_CONTROL_FRAME_BYTES)
            .await?
            .payload
        {
            AgentdPayload::AutomationEffect(receipt) => Ok(receipt),
            payload => unexpected(payload),
        }
    }

    /// Deliver one already authorized packet to the separately configured
    /// closed-local native provider. Success records durable delivery only.
    pub async fn automation_execute_pon_closed_local_packet(
        &self,
        intent: AuthorizedEffectIntent,
        packet: &[u8],
        signed_grant: SignedFinalUseGrant,
        command_id: String,
    ) -> Result<AutomationEffectSnapshot, AgentdError> {
        if !(49_508..=MAX_PON_CLOSED_LOCAL_PACKET_BYTES).contains(&packet.len()) {
            return Err(AgentdError::Invalid(
                "PoN closed-local packet is outside its explicit byte bound".to_string(),
            ));
        }
        let capabilities = self.capabilities().await?;
        if !capabilities.capabilities.iter().any(|capability| {
            capability.id == AGENTD_CAPABILITY_PON_CLOSED_LOCAL_V1 && capability.major == 1
        }) {
            return Err(AgentdError::Protocol(
                "agentd does not advertise the closed-local PoN profile".to_string(),
            ));
        }
        let request = AgentdRequest::automation_execute_effect(
            self.request_id(),
            self.spawn_generation,
            intent,
            encode_hex(packet),
            signed_grant,
            command_id,
        );
        match self
            .send_with_bound(request, MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES)
            .await?
            .payload
        {
            AgentdPayload::AutomationEffect(receipt) => Ok(receipt),
            payload => unexpected(payload),
        }
    }
}
