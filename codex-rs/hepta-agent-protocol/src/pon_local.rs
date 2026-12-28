//! Explicit closed-local PoN transport and diagnostic observation projection.
//!
//! These values grant no execution or finality authority. A historical effect
//! receipt records packet delivery; `current` describes a separate fresh read.

use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Deserializer;
use serde::Serialize;

pub const AGENTD_CAPABILITY_PON_CLOSED_LOCAL_V1: &str = "automation.pon_closed_local_v1";
pub const MAX_PON_CLOSED_LOCAL_PACKET_BYTES: usize = 65_536;
/// 131,072 hex bytes plus a conservative 49,096-byte canonical JSON envelope,
/// including 128 dependencies, bounded identifiers, a 64-byte signature and LF.
/// This limit is enabled only by the pinned closed-local provider at startup.
pub const MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES: u64 = 180_168;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum PonLocalCurrentStateV1 {
    /// No complete fresh observation exists. This never proves global absence.
    Unknown,
    /// A complete current local observation, which may describe an inactive or
    /// locally absent packet. Inspect the observation's exact membership flags.
    Current,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PonLocalReconcileSnapshotV1 {
    pub schema_version: u32,
    pub profile: PonLocalProfileV1,
    pub provider_contract_sha256: Sha256Digest,
    pub packet_sha256: Sha256Digest,
    pub query_started_at_unix_ms: u64,
    pub settlement: PonLocalSettlementModeV1,
    pub current: PonLocalCurrentStateV1,
    pub observation: Option<PonNativeObservationV3>,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum PonLocalSettlementModeV1 {
    ReadOnly,
    CurrentTaskflowFence,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum PonLocalProfileV1 {
    ClosedLocalOwner,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PonAcceptedTaskObservationV1 {
    pub schema_version: u32,
    pub task_id: Sha256Digest,
    pub owner: Sha256Digest,
    pub provider: Sha256Digest,
    pub output_sha256: Sha256Digest,
    pub accept_tx_id: Sha256Digest,
    pub accepted_in_exact_packet: bool,
    pub current_status: String,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PonNativeObservationV3 {
    pub schema: String,
    pub block: Sha256Digest,
    pub stored_exact: bool,
    #[serde(deserialize_with = "required_option")]
    pub block_height: Option<u64>,
    #[serde(deserialize_with = "required_option")]
    pub block_chainwork_hex: Option<String>,
    pub active_tip: Sha256Digest,
    pub active_tip_height: u64,
    pub active_tip_chainwork_hex: String,
    pub active_chain_member: bool,
    #[serde(deserialize_with = "required_option")]
    pub active_depth: Option<u64>,
    #[serde(deserialize_with = "required_option")]
    pub active_work_depth_hex: Option<String>,
    #[serde(deserialize_with = "required_option")]
    pub active_membership_sql_lookups: Option<u64>,
    pub active_membership_sql_budget: u64,
    pub generation: u64,
    #[serde(deserialize_with = "required_option")]
    pub accepted_task: Option<PonAcceptedTaskObservationV1>,
    pub local_target_only: bool,
    pub global_absence_authority: bool,
    pub confirmation_authority: bool,
    pub finality_authority: bool,
    pub execution_authority: bool,
    pub production_activation: bool,
}

fn required_option<'de, D, T>(deserializer: D) -> Result<Option<T>, D::Error>
where
    D: Deserializer<'de>,
    T: Deserialize<'de>,
{
    Option::deserialize(deserializer)
}

#[cfg(test)]
#[path = "pon_local_tests.rs"]
mod tests;
