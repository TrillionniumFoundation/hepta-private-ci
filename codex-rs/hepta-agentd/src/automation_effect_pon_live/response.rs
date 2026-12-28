//! Strict decoding of the pinned native client's existing signed-response wrapper.
//! The CLI verifies the transport signature. These checks bind its typed result
//! to the selected endpoint, context, operation and original packet identity.

use codex_hepta_agent_protocol::MAX_PON_NATIVE_LIVE_PACKET_BYTES;
use codex_hepta_agent_protocol::PonNativeObservationV3;
use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::de::DeserializeOwned;

use super::config::NATIVE_LIVE_TRANSPORT_PROFILE;
use super::config::Operation;
use super::config::PonLiveProfileV1;
use crate::automation_effect_pon::PacketIdentity;
use crate::automation_effect_pon::digest_hex;
use crate::automation_effect_pon::validate_observation;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Response<T> {
    schema: String,
    transport_profile: String,
    resource_profile: Sha256Digest,
    server_public: String,
    network: Sha256Digest,
    parameters: Sha256Digest,
    genesis: Sha256Digest,
    operation: String,
    verified_signed_response: bool,
    response: Reply<T>,
    production_activation: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Reply<T> {
    ok: bool,
    value: T,
    solve_trials: u64,
    solve_elapsed_ns: u64,
    body_bytes_sent: usize,
    public_network_ready: bool,
    identity_authority: bool,
}

fn value<T: DeserializeOwned>(
    bytes: &[u8],
    profile: &PonLiveProfileV1,
    operation: Operation,
) -> Option<T> {
    let wrapper: Response<T> = serde_json::from_slice(bytes).ok()?;
    let reply = wrapper.response;
    if wrapper.schema != "pon-native-live-client-result-v1"
        || wrapper.transport_profile != NATIVE_LIVE_TRANSPORT_PROFILE
        || wrapper.resource_profile != profile.resource_profile_sha256
        || wrapper.server_public != profile.server_public
        || wrapper.network != profile.network
        || wrapper.parameters != profile.parameters
        || wrapper.genesis != profile.genesis
        || wrapper.operation != operation.response_name()
        || !wrapper.verified_signed_response
        || wrapper.production_activation
        || !reply.ok
        || reply.public_network_ready
        || reply.identity_authority
        || reply.solve_trials == 0
        || reply.body_bytes_sent > 2 * MAX_PON_NATIVE_LIVE_PACKET_BYTES + 128
    {
        return None;
    }
    // These client-local metrics never provide authorization or a performance
    // guarantee. The exact request binding was checked by the pinned CLI.
    let _ = reply.solve_elapsed_ns;
    Some(reply.value)
}

pub(super) fn observation(
    bytes: &[u8],
    expected: &PacketIdentity,
    profile: &PonLiveProfileV1,
) -> Option<PonNativeObservationV3> {
    validate_observation(value(bytes, profile, Operation::Status)?, expected)
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Accepted {
    block: Sha256Digest,
    active: Sha256Digest,
    generation: u64,
    physical_execution: bool,
}

pub(super) fn accepted(
    bytes: &[u8],
    expected: &PacketIdentity,
    profile: &PonLiveProfileV1,
) -> bool {
    let Some(value) = value::<Accepted>(bytes, profile, Operation::Submit) else {
        return false;
    };
    let _ = value.generation;
    value.block == expected.block && digest_hex(&value.active) && !value.physical_execution
}

#[cfg(test)]
#[path = "response_tests.rs"]
mod tests;
