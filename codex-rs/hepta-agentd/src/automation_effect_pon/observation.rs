//! PNH1 identity and the explicit temporary-root native observation wrapper.
//! The inner local observation remains the complete native v3 contract.
//! Decoding here never verifies work, admits packets, or grants authority.

use codex_hepta_agent_protocol::PonNativeObservationV3 as NativeObservationV3;
use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use sha2::Digest;
use sha2::Sha256;

const HEADER_BYTES: usize = 318;
const MIN_PACKET_BYTES: usize = 49_508;
const MEMBERSHIP_SQL_BUDGET: u64 = 1_024;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct PacketIdentity {
    pub(crate) packet_sha256: Sha256Digest,
    pub(crate) block: Sha256Digest,
    pub(crate) height: u64,
}

/// Corresponds only to PNH1 Header::block_id and Packet::id. The native owner
/// remains responsible for the complete codec and validation; no work-proof
/// algorithm is implemented here.
pub(crate) fn packet_identity(
    bytes: &[u8],
    network: &Sha256Digest,
    parameters: &Sha256Digest,
    maximum_bytes: usize,
) -> Option<PacketIdentity> {
    if !(MIN_PACKET_BYTES..=maximum_bytes).contains(&bytes.len())
        || bytes.get(..6)? != b"PNH1\x01\x00"
        || hex(&bytes[6..38]) != network.as_str()
        || hex(&bytes[38..70]) != parameters.as_str()
    {
        return None;
    }
    let height = u64::from_le_bytes(bytes[102..110].try_into().ok()?);
    if height == 0 {
        return None;
    }
    let mut digest = Sha256::new();
    digest.update(b"TRNM-PON1\0");
    digest.update(5_u16.to_le_bytes());
    digest.update(b"block");
    digest.update((HEADER_BYTES as u32).to_le_bytes());
    digest.update(&bytes[..HEADER_BYTES]);
    digest.update(32_u32.to_le_bytes());
    digest.update(&bytes[bytes.len() - 32..]);
    Some(PacketIdentity {
        packet_sha256: Sha256Digest::for_bytes(bytes),
        block: Sha256Digest::parse(hex(&digest.finalize())).ok()?,
        height,
    })
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ResponseV3 {
    result: NativeObservationV3,
    clock_scope: String,
    production_activation: bool,
    observation_temp_root_bound: bool,
}

pub(super) fn parse_observation(
    bytes: &[u8],
    expected: &PacketIdentity,
) -> Option<NativeObservationV3> {
    let response: ResponseV3 = serde_json::from_slice(bytes).ok()?;
    if response.clock_scope != "local-wall"
        || response.production_activation
        || !response.observation_temp_root_bound
    {
        return None;
    }
    validate_observation(response.result, expected)
}

pub(crate) fn validate_observation(
    value: NativeObservationV3,
    expected: &PacketIdentity,
) -> Option<NativeObservationV3> {
    if value.schema != "pon-native-exact-packet-observation-v3"
        || value.block != expected.block
        || !value.local_target_only
        || value.global_absence_authority
        || value.confirmation_authority
        || value.finality_authority
        || value.execution_authority
        || value.production_activation
        || value.active_membership_sql_budget != MEMBERSHIP_SQL_BUDGET
        || !digest_hex(&value.active_tip)
        || !work_hex(&value.active_tip_chainwork_hex)
    {
        return None;
    }
    if !value.stored_exact {
        return (value.block != value.active_tip
            && value.block_height.is_none()
            && value.block_chainwork_hex.is_none()
            && !value.active_chain_member
            && value.active_depth.is_none()
            && value.active_work_depth_hex.is_none()
            && value.active_membership_sql_lookups.is_none()
            && value.accepted_task.is_none())
        .then_some(value);
    }
    let height = value.block_height?;
    let work = value.block_chainwork_hex.as_deref()?;
    if height != expected.height
        || !work_hex(work)
        || value
            .active_membership_sql_lookups
            .is_none_or(|used| used > MEMBERSHIP_SQL_BUDGET)
    {
        return None;
    }
    if value.active_chain_member {
        let depth = value.active_tip_height.checked_sub(height)?;
        let work_depth = subtract_work(&value.active_tip_chainwork_hex, work)?;
        if value.active_depth != Some(depth)
            || value.active_work_depth_hex.as_deref() != Some(work_depth.as_str())
            || (depth == 0) != (value.block == value.active_tip)
        {
            return None;
        }
    } else if value.active_depth.is_some()
        || value.active_work_depth_hex.is_some()
        || value.block == value.active_tip
        || value.accepted_task.is_some()
    {
        return None;
    }
    if let Some(task) = &value.accepted_task
        && (task.schema_version != 1
            || ![
                &task.task_id,
                &task.owner,
                &task.provider,
                &task.output_sha256,
                &task.accept_tx_id,
            ]
            .into_iter()
            .all(digest_hex)
            || !task.accepted_in_exact_packet
            || task.current_status != "settled")
    {
        return None;
    }
    Some(value)
}

// Sha256Digest's existing derived Deserialize retains a string without calling
// its parse constructor. Native response identities therefore require an
// explicit canonical check at this trust boundary.
pub(crate) fn digest_hex(value: &Sha256Digest) -> bool {
    value.as_str().len() == 64
        && value
            .as_str()
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

fn work_hex(value: &str) -> bool {
    value.len() == 128
        && value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

fn subtract_work(left: &str, right: &str) -> Option<String> {
    if !work_hex(left) || !work_hex(right) {
        return None;
    }
    let mut output = [b'0'; 128];
    let mut borrow = 0_i16;
    for index in (0..128).rev() {
        let digit = |byte: u8| {
            i16::from(if byte <= b'9' {
                byte - b'0'
            } else {
                byte - b'a' + 10
            })
        };
        let difference = digit(left.as_bytes()[index]) - digit(right.as_bytes()[index]) - borrow;
        borrow = i16::from(difference < 0);
        output[index] = b"0123456789abcdef"[(difference + borrow * 16) as usize];
    }
    if borrow != 0 {
        return None;
    }
    String::from_utf8(output.to_vec()).ok()
}

pub(crate) fn hex(bytes: &[u8]) -> String {
    let mut output = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        output.push(char::from(b"0123456789abcdef"[usize::from(byte >> 4)]));
        output.push(char::from(b"0123456789abcdef"[usize::from(byte & 15)]));
    }
    output
}

#[cfg(test)]
#[path = "observation_tests.rs"]
mod tests;
