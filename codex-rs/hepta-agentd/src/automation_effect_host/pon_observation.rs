//! Strict current Chain CLI v3/task1 observations. These are local facts only.

use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Deserializer;

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct CliObservationV1 {
    result: NativeObservationV3,
    clock_scope: String,
    production_activation: bool,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct NativeObservationV3 {
    schema: String,
    pub(super) block: String,
    pub(super) stored_exact: bool,
    #[serde(deserialize_with = "required_option")]
    block_height: Option<u64>,
    #[serde(deserialize_with = "required_option")]
    block_chainwork_hex: Option<String>,
    active_tip: String,
    active_tip_height: u64,
    active_tip_chainwork_hex: String,
    active_chain_member: bool,
    #[serde(deserialize_with = "required_option")]
    active_depth: Option<u64>,
    #[serde(deserialize_with = "required_option")]
    active_work_depth_hex: Option<String>,
    #[serde(deserialize_with = "required_option")]
    active_membership_sql_lookups: Option<u64>,
    active_membership_sql_budget: u64,
    generation: u64,
    #[serde(deserialize_with = "required_option")]
    accepted_task: Option<AcceptedTaskV1>,
    local_target_only: bool,
    global_absence_authority: bool,
    confirmation_authority: bool,
    finality_authority: bool,
    execution_authority: bool,
    production_activation: bool,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct AcceptedTaskV1 {
    schema_version: u32,
    task_id: String,
    owner: String,
    provider: String,
    output_sha256: String,
    accept_tx_id: String,
    accepted_in_exact_packet: bool,
    current_status: String,
}

fn required_option<'de, D, T>(deserializer: D) -> Result<Option<T>, D::Error>
where
    D: Deserializer<'de>,
    T: Deserialize<'de>,
{
    Option::deserialize(deserializer)
}

pub(super) fn lower_hex(value: &str, bytes: usize) -> bool {
    value.len() == bytes * 2
        && value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

/// Decode the exact ordinary CLI wrapper, never a resource-owned wrapper.
/// The pinned binary and original stdin packet remain the producer binding.
pub(super) fn parse(bytes: &[u8]) -> Option<NativeObservationV3> {
    if bytes.is_empty() || bytes.len() > 65_536 {
        return None;
    }
    let envelope: CliObservationV1 = serde_json::from_slice(bytes).ok()?;
    let value = envelope.result;
    if envelope.clock_scope != "local-wall"
        || envelope.production_activation
        || value.schema != "pon-native-exact-packet-observation-v3"
        || !value.local_target_only
        || value.global_absence_authority
        || value.confirmation_authority
        || value.finality_authority
        || value.execution_authority
        || value.production_activation
        || !lower_hex(&value.block, 32)
        || !lower_hex(&value.active_tip, 32)
        || !lower_hex(&value.active_tip_chainwork_hex, 64)
        || value.generation > i64::MAX as u64
        || value.active_tip_height > i64::MAX as u64
        || value.active_membership_sql_budget != 1024
    {
        return None;
    }
    if value.stored_exact != value.block_height.is_some()
        || value.stored_exact != value.block_chainwork_hex.is_some()
        || value.stored_exact != value.active_membership_sql_lookups.is_some()
        || value
            .block_height
            .is_some_and(|height| height > i64::MAX as u64)
        || value
            .block_chainwork_hex
            .as_ref()
            .is_some_and(|work| !lower_hex(work, 64))
        || value
            .active_membership_sql_lookups
            .is_some_and(|used| used > value.active_membership_sql_budget)
        || (value.active_chain_member && !value.stored_exact)
        || value.active_chain_member != value.active_depth.is_some()
        || value.active_chain_member != value.active_work_depth_hex.is_some()
        || (!value.active_chain_member && value.accepted_task.is_some())
    {
        return None;
    }
    if value.active_chain_member {
        let height = value.block_height?;
        if value.active_tip_height.checked_sub(height) != value.active_depth
            || (value.block == value.active_tip) != (value.active_depth == Some(0))
        {
            return None;
        }
        let block_work = value.block_chainwork_hex.as_ref()?;
        let depth = value.active_work_depth_hex.as_ref()?;
        if !lower_hex(depth, 64)
            || work_difference(&value.active_tip_chainwork_hex, block_work).as_deref()
                != Some(depth.as_str())
        {
            return None;
        }
    }
    if let Some(task) = &value.accepted_task
        && (task.schema_version != 1
            || !task.accepted_in_exact_packet
            || task.current_status != "settled"
            || [
                &task.task_id,
                &task.owner,
                &task.provider,
                &task.output_sha256,
                &task.accept_tx_id,
            ]
            .iter()
            .any(|digest| !lower_hex(digest, 32)))
    {
        return None;
    }
    Some(value)
}

// Chain Work::bytes is fixed-width big endian. This checks only consistency
// of a reported integer difference; it grants no probabilistic finality.
fn work_difference(left: &str, right: &str) -> Option<String> {
    if !lower_hex(left, 64) || !lower_hex(right, 64) {
        return None;
    }
    let mut output = [0_u8; 64];
    let mut borrow = 0_i16;
    for index in (0..64).rev() {
        let a = i16::from(u8::from_str_radix(&left[index * 2..index * 2 + 2], 16).ok()?);
        let b = i16::from(u8::from_str_radix(&right[index * 2..index * 2 + 2], 16).ok()?);
        let difference = a - b - borrow;
        borrow = i16::from(difference < 0);
        output[index] = difference.rem_euclid(256) as u8;
    }
    if borrow != 0 {
        return None;
    }
    Some(output.iter().map(|byte| format!("{byte:02x}")).collect())
}

impl NativeObservationV3 {
    pub(super) fn operation_digest(&self) -> Sha256Digest {
        let mut bytes = b"hepta.pon.native-packet.local-retention.v1\0".to_vec();
        bytes.extend_from_slice(self.block.as_bytes());
        Sha256Digest::for_bytes(&bytes)
    }
}

#[cfg(test)]
#[path = "pon_observation_tests.rs"]
mod tests;
