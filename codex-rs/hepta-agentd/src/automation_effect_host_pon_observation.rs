//! Read-only, bounded Chain observations do not grant execution or finality.
use super::pon_task_acceptance;
use codex_hepta_contracts::ProviderEffectIntent;
use serde_json::Value;

pub(super) fn chain_observation_matches_intent(
    observation: &crate::AutomationEffectChainObservation,
    intent: &ProviderEffectIntent,
) -> bool {
    observation.provider_effect_key.as_deref() == Some(intent.key.as_str())
        && observation.payload_sha256.as_deref() == Some(intent.payload_sha256.as_str())
}

fn lower_hex_32(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

pub(super) fn lower_hex_64(value: &str) -> bool {
    value.len() == 128
        && value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

fn work_bytes(value: &str) -> Option<[u8; 64]> {
    if !lower_hex_64(value) {
        return None;
    }
    let mut bytes = [0_u8; 64];
    for (index, byte) in bytes.iter_mut().enumerate() {
        let offset = index * 2;
        *byte = u8::from_str_radix(&value[offset..offset + 2], 16).ok()?;
    }
    Some(bytes)
}

fn work_difference_hex(tip: &str, block: &str) -> Option<String> {
    let tip = work_bytes(tip)?;
    let block = work_bytes(block)?;
    if tip < block {
        return None;
    }
    let mut out = [0_u8; 64];
    let mut borrow = 0_u16;
    for index in (0..64).rev() {
        let left = u16::from(tip[index]);
        let right = u16::from(block[index]) + borrow;
        if left >= right {
            out[index] = (left - right) as u8;
            borrow = 0;
        } else {
            out[index] = (256 + left - right) as u8;
            borrow = 1;
        }
    }
    if borrow != 0 {
        return None;
    }
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut encoded = String::with_capacity(128);
    for byte in out {
        encoded.push(char::from(HEX[usize::from(byte >> 4)]));
        encoded.push(char::from(HEX[usize::from(byte & 0x0f)]));
    }
    Some(encoded)
}

pub(super) fn parse_pon_chain_observation(
    value: &Value,
    min_confirmation_depth: u64,
    min_confirmation_work_depth_hex: &str,
) -> Option<crate::AutomationEffectChainObservation> {
    if !(1..=4096).contains(&min_confirmation_depth)
        || !lower_hex_64(min_confirmation_work_depth_hex)
        || min_confirmation_work_depth_hex
            .bytes()
            .all(|byte| byte == b'0')
    {
        return None;
    }
    let result = value.get("result")?;
    if result.get("schema")?.as_str()? != "pon-native-exact-packet-observation-v3"
        || !result.get("local_target_only")?.as_bool()?
        || result.get("global_absence_authority")?.as_bool()?
        || result.get("confirmation_authority")?.as_bool()?
        || result.get("finality_authority")?.as_bool()?
        || result.get("execution_authority")?.as_bool()?
        || result.get("production_activation")?.as_bool()?
    {
        return None;
    }
    let block_id = result.get("block")?.as_str()?.to_string();
    let active_tip = result.get("active_tip")?.as_str()?.to_string();
    let active_tip_chainwork_hex = result
        .get("active_tip_chainwork_hex")?
        .as_str()?
        .to_string();
    if !lower_hex_32(&block_id)
        || !lower_hex_32(&active_tip)
        || !lower_hex_64(&active_tip_chainwork_hex)
    {
        return None;
    }
    let stored_exact = result.get("stored_exact")?.as_bool()?;
    let active_chain_member = result.get("active_chain_member")?.as_bool()?;
    let block_height = match result.get("block_height")? {
        Value::Null => None,
        value => Some(value.as_u64()?),
    };
    let block_chainwork_hex = match result.get("block_chainwork_hex")? {
        Value::Null => None,
        value => {
            let value = value.as_str()?.to_string();
            if !lower_hex_64(&value) {
                return None;
            }
            Some(value)
        }
    };
    let active_depth = match result.get("active_depth")? {
        Value::Null => None,
        value => Some(value.as_u64()?),
    };
    let active_work_depth_hex = match result.get("active_work_depth_hex")? {
        Value::Null => None,
        value => {
            let value = value.as_str()?.to_string();
            if !lower_hex_64(&value) {
                return None;
            }
            Some(value)
        }
    };
    let active_tip_height = result.get("active_tip_height")?.as_u64()?;
    let active_membership_sql_budget = result.get("active_membership_sql_budget")?.as_u64()?;
    let active_membership_sql_lookups = match result.get("active_membership_sql_lookups")? {
        Value::Null => None,
        value => Some(value.as_u64()?),
    };
    let owner_generation = result.get("generation")?.as_u64()?;
    if owner_generation == 0
        || active_membership_sql_budget != 1024
        || (!stored_exact
            && (block_height.is_some()
                || block_chainwork_hex.is_some()
                || active_chain_member
                || active_depth.is_some()
                || active_work_depth_hex.is_some()
                || active_membership_sql_lookups.is_some()))
        || (stored_exact
            && (block_height.is_none()
                || block_chainwork_hex.is_none()
                || !active_membership_sql_lookups
                    .is_some_and(|lookups| (2..=active_membership_sql_budget).contains(&lookups))))
        || (active_chain_member != active_depth.is_some())
        || (active_chain_member != active_work_depth_hex.is_some())
        || block_height.is_some_and(|height| height > active_tip_height && active_chain_member)
    {
        return None;
    }
    // Height, identity and work are distinct checked facts. A plausible depth
    // must not bypass the signed consumer's minimum-height policy.
    let expected_depth = if active_chain_member {
        Some(active_tip_height.checked_sub(block_height?)?)
    } else {
        None
    };
    if active_depth != expected_depth
        || (block_id == active_tip && !active_chain_member)
        || (active_chain_member
            && ((block_id == active_tip) != (block_height == Some(active_tip_height))))
    {
        return None;
    }
    if active_chain_member {
        let expected =
            work_difference_hex(&active_tip_chainwork_hex, block_chainwork_hex.as_deref()?)?;
        if active_work_depth_hex.as_deref()? != expected
            || (expected.bytes().all(|byte| byte == b'0') != (active_depth == Some(0)))
        {
            return None;
        }
    }
    let confirmation_policy_satisfied = active_chain_member
        && active_depth.is_some_and(|depth| depth >= min_confirmation_depth)
        && active_work_depth_hex
            .as_deref()
            .is_some_and(|depth| depth >= min_confirmation_work_depth_hex);
    let accepted_task = pon_task_acceptance::parse(result)?;
    if accepted_task.is_some() && (!stored_exact || !active_chain_member) {
        return None;
    }
    Some(crate::AutomationEffectChainObservation {
        schema_version: codex_hepta_agent_protocol::AUTOMATION_EFFECT_CHAIN_OBSERVATION_VERSION,
        block_id,
        stored_exact,
        block_height,
        block_chainwork_hex,
        active_tip,
        active_tip_height,
        active_tip_chainwork_hex,
        active_chain_member,
        active_depth,
        active_work_depth_hex,
        active_membership_sql_lookups,
        active_membership_sql_budget,
        confirmation_policy_min_depth: min_confirmation_depth,
        confirmation_policy_min_work_depth_hex: min_confirmation_work_depth_hex.to_string(),
        confirmation_policy_satisfied,
        provider_effect_key: None,
        payload_sha256: None,
        accepted_task,
        owner_generation,
        local_target_only: true,
        global_absence_authority: false,
        confirmation_authority: false,
        finality_authority: false,
        execution_authority: false,
    })
}
