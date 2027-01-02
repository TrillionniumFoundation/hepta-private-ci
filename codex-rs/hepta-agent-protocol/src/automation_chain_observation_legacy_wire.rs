//! Preserve the original read-only Chain wire without accepting V4 task claims.
//!
//! The public observation type is the V4 superset. This private codec keeps every
//! original field, its order and defaults, and serde's duplicate/unknown-field
//! rejection. Reading the original wire never creates a task-acceptance record.

use serde::Deserialize;
use serde::Deserializer;
use serde::Serialize;
use serde::Serializer;

use crate::AutomationEffectChainObservation;

/// Current read-only Chain observation attached to an already-owned effect.
///
/// This is not a provider acknowledgement, final-use token, confirmation/finality
/// certificate, or proof that another peer did not receive the packet.  It exists
/// so callers can distinguish an irreversible local submit fact from current
/// active-chain state after a reorganization.
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct AutomationEffectChainObservationV3Wire {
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
    /// Signed local confirmation policy result. This never represents
    /// consensus finality, execution authority, or model-install authority.
    pub confirmation_policy_min_depth: u64,
    pub confirmation_policy_min_work_depth_hex: String,
    pub confirmation_policy_satisfied: bool,
    /// Exact durable provider-effect occurrence whose original wire bytes were
    /// used for this observation. Older responses may omit this binding.
    #[serde(default)]
    pub provider_effect_key: Option<String>,
    /// SHA-256 of the exact durable provider wire bytes used by packet-status.
    /// This is an effect binding only; it grants no selection or final-use authority.
    #[serde(default)]
    pub payload_sha256: Option<String>,
    pub owner_generation: u64,
    pub local_target_only: bool,
    pub global_absence_authority: bool,
    pub confirmation_authority: bool,
    pub finality_authority: bool,
    pub execution_authority: bool,
}

pub(super) fn serialize<S>(
    observation: &Option<AutomationEffectChainObservation>,
    serializer: S,
) -> Result<S::Ok, S::Error>
where
    S: Serializer,
{
    let Some(observation) = observation else {
        return serializer.serialize_none();
    };
    if observation.accepted_task.is_some() {
        return Err(serde::ser::Error::custom(
            "task acceptance requires the explicit V4 reconcile response",
        ));
    }
    let wire = AutomationEffectChainObservationV3Wire {
        schema_version: observation.schema_version,
        block_id: observation.block_id.clone(),
        stored_exact: observation.stored_exact,
        block_height: observation.block_height,
        block_chainwork_hex: observation.block_chainwork_hex.clone(),
        active_tip: observation.active_tip.clone(),
        active_tip_height: observation.active_tip_height,
        active_tip_chainwork_hex: observation.active_tip_chainwork_hex.clone(),
        active_chain_member: observation.active_chain_member,
        active_depth: observation.active_depth,
        active_work_depth_hex: observation.active_work_depth_hex.clone(),
        active_membership_sql_lookups: observation.active_membership_sql_lookups,
        active_membership_sql_budget: observation.active_membership_sql_budget,
        confirmation_policy_min_depth: observation.confirmation_policy_min_depth,
        confirmation_policy_min_work_depth_hex: observation
            .confirmation_policy_min_work_depth_hex
            .clone(),
        confirmation_policy_satisfied: observation.confirmation_policy_satisfied,
        provider_effect_key: observation.provider_effect_key.clone(),
        payload_sha256: observation.payload_sha256.clone(),
        owner_generation: observation.owner_generation,
        local_target_only: observation.local_target_only,
        global_absence_authority: observation.global_absence_authority,
        confirmation_authority: observation.confirmation_authority,
        finality_authority: observation.finality_authority,
        execution_authority: observation.execution_authority,
    };
    serializer.serialize_some(&wire)
}

pub(super) fn deserialize<'de, D>(
    deserializer: D,
) -> Result<Option<AutomationEffectChainObservation>, D::Error>
where
    D: Deserializer<'de>,
{
    let wire = Option::<AutomationEffectChainObservationV3Wire>::deserialize(deserializer)?;
    Ok(wire.map(|wire| AutomationEffectChainObservation {
        schema_version: wire.schema_version,
        block_id: wire.block_id,
        stored_exact: wire.stored_exact,
        block_height: wire.block_height,
        block_chainwork_hex: wire.block_chainwork_hex,
        active_tip: wire.active_tip,
        active_tip_height: wire.active_tip_height,
        active_tip_chainwork_hex: wire.active_tip_chainwork_hex,
        active_chain_member: wire.active_chain_member,
        active_depth: wire.active_depth,
        active_work_depth_hex: wire.active_work_depth_hex,
        active_membership_sql_lookups: wire.active_membership_sql_lookups,
        active_membership_sql_budget: wire.active_membership_sql_budget,
        confirmation_policy_min_depth: wire.confirmation_policy_min_depth,
        confirmation_policy_min_work_depth_hex: wire.confirmation_policy_min_work_depth_hex,
        confirmation_policy_satisfied: wire.confirmation_policy_satisfied,
        provider_effect_key: wire.provider_effect_key,
        payload_sha256: wire.payload_sha256,
        accepted_task: None,
        owner_generation: wire.owner_generation,
        local_target_only: wire.local_target_only,
        global_absence_authority: wire.global_absence_authority,
        confirmation_authority: wire.confirmation_authority,
        finality_authority: wire.finality_authority,
        execution_authority: wire.execution_authority,
    }))
}
