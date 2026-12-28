//! Explicit signed-endpoint observations of an existing native development owner.
//! A verified transport response is still local-target delivery/observation, not
//! model execution, global absence, finality or permission to repeat a packet.

use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;

use crate::PonLocalCurrentStateV1;
use crate::PonLocalSettlementModeV1;
use crate::PonNativeObservationV3;

pub const AGENTD_CAPABILITY_PON_NATIVE_LIVE_V1: &str = "automation.pon_native_live_v1";
pub const MAX_PON_NATIVE_LIVE_PACKET_BYTES: usize = 65_536;
/// This profile uses the same bounded request envelope as closed-local v1.
pub const MAX_PON_NATIVE_LIVE_CONTROL_FRAME_BYTES: u64 = 180_168;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum PonLiveProfileV1 {
    NativeLiveOwner,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PonLiveEndpointV1 {
    pub transport_profile: String,
    pub peer: String,
    pub server_public: String,
    pub resource_profile_sha256: Sha256Digest,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PonLiveReconcileSnapshotV1 {
    pub schema_version: u32,
    pub profile: PonLiveProfileV1,
    pub provider_contract_sha256: Sha256Digest,
    pub packet_sha256: Sha256Digest,
    pub endpoint: PonLiveEndpointV1,
    pub query_started_at_unix_ms: u64,
    pub settlement: PonLocalSettlementModeV1,
    pub current: PonLocalCurrentStateV1,
    /// The pinned native CLI verified its signed response. The Host does not
    /// independently reverify or retain the complete signed wire transcript.
    pub verified_transport_response: bool,
    pub observation: Option<PonNativeObservationV3>,
}
