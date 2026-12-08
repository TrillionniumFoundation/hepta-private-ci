//! Bounded references to a signed host-owned PoN packet directory.
use codex_hepta_automation::AuthorizedEffectIntent;
use codex_hepta_automation::MAX_EFFECT_RECONCILIATION_PAYLOAD_BYTES;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::SignedFinalUseGrant;
use serde::Deserialize;
use serde::Serialize;

pub const AGENTD_CAPABILITY_AUTOMATION_PON_PACKET_V1: &str = "automation.effect.pon_packet.v1";

/// A transport reference, never a provider selection or an authorization grant.
/// The signed host contract supplies the root. Slash-separated components are
/// opened relative to directory descriptors; absolute and ambiguous paths fail.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AutomationPonPacketV1 {
    pub relative_path: String,
    pub byte_length: u64,
    pub payload_sha256: Sha256Digest,
}

impl AutomationPonPacketV1 {
    pub fn validate(&self) -> Result<(), String> {
        if self.relative_path.is_empty()
            || self.relative_path.len() > 4096
            || self.relative_path.contains(['\\', '\0', ':'])
            || self
                .relative_path
                .split('/')
                .any(|part| part.is_empty() || part == "." || part == "..")
            || self.byte_length == 0
            || self.byte_length > MAX_EFFECT_RECONCILIATION_PAYLOAD_BYTES as u64
        {
            return Err("PoN packet reference has an invalid relative path or length".to_string());
        }
        Ok(())
    }
}

impl crate::AgentdMethod {
    /// The source packet operation permits two host-bounded provider calls and
    /// five seconds for durable owners. Frame I/O retains its separate 2s bound.
    /// This is cooperative: expiry never establishes provider absence or grants
    /// permission to submit again. Legacy inline methods retain their old bound.
    pub fn pon_packet_control_timeout_ms(&self) -> Option<u64> {
        matches!(self, Self::AutomationResumePonPacketV1 { .. }).then_some(2 * 30_000 + 5_000)
    }
}

impl crate::AgentdRequest {
    pub fn automation_resume_pon_packet_v1(
        request_id: u64,
        spawn_generation: u64,
        intent: AuthorizedEffectIntent,
        packet: AutomationPonPacketV1,
        signed_grant: SignedFinalUseGrant,
        command_id: String,
    ) -> Self {
        Self {
            schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
            request_id,
            spawn_generation,
            method: crate::AgentdMethod::AutomationResumePonPacketV1 {
                intent,
                packet,
                signed_grant: Box::new(signed_grant),
                command_id,
            },
        }
    }
}

#[cfg(test)]
#[path = "automation_pon_packet_tests.rs"]
mod tests;
