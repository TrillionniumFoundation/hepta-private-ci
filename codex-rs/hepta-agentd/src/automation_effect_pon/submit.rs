//! The existing native CLI submit acknowledgement, pinned to original bytes.

use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;

use super::config::PonProfileV1;
use super::observation::PacketIdentity;
use super::observation::digest_hex;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Submit {
    result: Accepted,
    clock_scope: String,
    production_activation: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Accepted {
    block: Sha256Digest,
    state: State,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct State {
    network: Sha256Digest,
    parameters: Sha256Digest,
    genesis: Sha256Digest,
    tip: Sha256Digest,
    height: u64,
    chainwork_hex: String,
    state_root: Sha256Digest,
    generation: u64,
    state_keys: u64,
    stored_blocks: u64,
    events: u64,
    authenticated_sessions: u64,
    authenticated_pending: u64,
    authenticated_audit_rows: u64,
    authenticated_outbox_sessions: u64,
    authenticated_outbox_pending: u64,
    production_activation: bool,
}

pub(super) fn accepted(bytes: &[u8], expected: &PacketIdentity, profile: &PonProfileV1) -> bool {
    let Ok(value) = serde_json::from_slice::<Submit>(bytes) else {
        return false;
    };
    let state = value.result.state;
    if !digest_hex(&state.tip) || !digest_hex(&state.state_root) {
        return false;
    }
    // Consume all typed diagnostic fields without treating any as authorization.
    let _ = (
        state.tip,
        state.height,
        state.state_root,
        state.generation,
        state.state_keys,
        state.stored_blocks,
        state.events,
        state.authenticated_sessions,
        state.authenticated_pending,
        state.authenticated_audit_rows,
        state.authenticated_outbox_sessions,
        state.authenticated_outbox_pending,
    );
    value.result.block == expected.block
        && value.clock_scope == "local-wall"
        && !value.production_activation
        && !state.production_activation
        && state.network == profile.network
        && state.parameters == profile.parameters
        && state.genesis == profile.genesis
        && state.chainwork_hex.len() == 128
        && state
            .chainwork_hex
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}
