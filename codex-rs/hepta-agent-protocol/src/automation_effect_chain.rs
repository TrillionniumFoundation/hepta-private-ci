//! Versioned local Chain observations, separate from terminal effect receipts.
//! These observations never grant dispatch, absence, finality or activation authority.

use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;

/// Exact-packet facts produced by the pinned native observation-v3 contract.
/// The required occurrence and digest bind every observation to durable owner bytes.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AutomationEffectChainObservationV3 {
    pub schema_version: u32,
    pub block_id: String,
    pub stored_exact: bool,
    pub block_height: Option<u64>,
    pub block_chainwork_hex: Option<String>,
    pub active_tip: String,
    pub active_tip_height: u64,
    pub active_tip_chainwork_hex: String,
    pub active_chain_member: bool,
    pub active_depth: Option<u64>,
    pub active_work_depth_hex: Option<String>,
    pub active_membership_sql_lookups: Option<u64>,
    pub active_membership_sql_budget: u64,
    pub confirmation_policy_min_depth: u64,
    pub confirmation_policy_min_work_depth_hex: String,
    pub confirmation_policy_satisfied: bool,
    #[serde(deserialize_with = "deserialize_provider_effect_key")]
    pub provider_effect_key: ProviderEffectKey,
    #[serde(deserialize_with = "deserialize_payload_sha256")]
    pub payload_sha256: Sha256Digest,
    /// Native Chain owner generation, distinct from the Agentd/TaskFlow fence.
    pub owner_generation: u64,
    pub local_target_only: bool,
    pub global_absence_authority: bool,
    pub confirmation_authority: bool,
    pub finality_authority: bool,
    pub execution_authority: bool,
}

fn deserialize_provider_effect_key<'de, D>(deserializer: D) -> Result<ProviderEffectKey, D::Error>
where
    D: serde::Deserializer<'de>,
{
    let value = String::deserialize(deserializer)?;
    ProviderEffectKey::parse(value).map_err(|error| {
        serde::de::Error::custom(format!("invalid provider effect key: {error:?}"))
    })
}

fn deserialize_payload_sha256<'de, D>(deserializer: D) -> Result<Sha256Digest, D::Error>
where
    D: serde::Deserializer<'de>,
{
    Sha256Digest::parse(String::deserialize(deserializer)?).map_err(serde::de::Error::custom)
}

/// A read-only result for an existing durable effect. An unavailable observation
/// is not evidence of absence and does not authorize another physical send.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AutomationEffectChainSnapshotV1 {
    pub run_id: String,
    pub step_id: String,
    pub attempt: u32,
    pub observation: Option<AutomationEffectChainObservationV3>,
}

impl crate::AgentdRequest {
    pub fn automation_observe_effect_chain_v1(
        request_id: u64,
        spawn_generation: u64,
        run_id: String,
        step_id: String,
        attempt: u32,
    ) -> Self {
        Self {
            schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
            request_id,
            spawn_generation,
            method: crate::AgentdMethod::AutomationObserveEffectChainV1 {
                run_id,
                step_id,
                attempt,
            },
        }
    }
}

#[cfg(test)]
#[path = "automation_effect_chain_tests.rs"]
mod tests;
