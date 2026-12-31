//! Resource bounds for the additive exact-public-packet capability.
//! This profile changes transport capacity only; the original effect intent,
//! FinalUse grant, TaskFlow fence and durable owner still authorize every byte.

use crate::AgentdMethod;
use crate::AgentdRequest;
use crate::MAX_AUTOMATION_EFFECT_WIRE_BYTES;
use crate::MAX_CONTROL_FRAME_BYTES;
use codex_hepta_automation::MAX_AUTHORIZED_EFFECT_PUBLIC_PACKET_BYTES;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AutomationEffectWireProfile {
    /// Original bounded HTTP/generic effect contract.
    InlineV1,
    /// Explicit configured original-packet owner, advertised as an additive capability.
    ExactPublicPacketV1,
}

impl AutomationEffectWireProfile {
    pub fn maximum_payload_bytes(self) -> usize {
        match self {
            Self::InlineV1 => MAX_AUTOMATION_EFFECT_WIRE_BYTES,
            Self::ExactPublicPacketV1 => MAX_AUTHORIZED_EFFECT_PUBLIC_PACKET_BYTES,
        }
    }

    /// Absolute pre-deserialization read ceiling for one authenticated connection.
    pub fn maximum_request_frame_bytes(self) -> u64 {
        match self {
            Self::InlineV1 => MAX_CONTROL_FRAME_BYTES,
            Self::ExactPublicPacketV1 => {
                MAX_CONTROL_FRAME_BYTES + 2 * MAX_AUTHORIZED_EFFECT_PUBLIC_PACKET_BYTES as u64
            }
        }
    }

    /// Only exact effect bodies receive extra bytes. Their JSON metadata retains
    /// the original frame budget; all other methods retain the original ceiling.
    pub fn request_frame_bytes(self, request: &AgentdRequest) -> u64 {
        match (self, &request.method) {
            (
                Self::ExactPublicPacketV1,
                AgentdMethod::AutomationExecuteEffect {
                    wire_payload_hex, ..
                },
            ) if wire_payload_hex.len() <= 2 * MAX_AUTHORIZED_EFFECT_PUBLIC_PACKET_BYTES => {
                MAX_CONTROL_FRAME_BYTES + wire_payload_hex.len() as u64
            }
            _ => MAX_CONTROL_FRAME_BYTES,
        }
    }
}
