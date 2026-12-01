//! Separate dev operator authority. These frames never represent live capture,
//! user training consent, FinalUse, or an authenticated execution receipt.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveRecoveryAnchor;
use serde::Deserialize;
use serde::Serialize;
use std::path::PathBuf;

pub(super) const DOMAIN: &str = "hepta.dev.native-record-memory.owner.v1";
pub(super) const MAX_FRAME: usize = 16_384;

#[derive(Clone, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Lease {
    pub agent_id: AgentId,
    pub authority_epoch: u64,
    pub owner_epoch: u64,
    pub lease_id: String,
    pub generation: u64,
    pub expires_at_unix_seconds: u64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Config {
    pub domain: String,
    pub owner_uid: u32,
    pub client_uid: u32,
    pub socket_gid: u32,
    pub socket: PathBuf,
    pub verifying_key: [u8; 32],
    pub lease: Lease,
    pub initial_cut: CognitiveRecoveryAnchor,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
pub(super) enum Mutation {
    Bootstrap,
    RememberNativeRecord,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Pending {
    pub kind: Mutation,
    pub operation_digest: Sha256Digest,
    pub begin_nonce: [u8; 32],
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
pub(super) enum Phase {
    Ready,
    Pending(Pending),
    Revoked { interrupted: Option<Pending> },
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Head {
    pub revision: u64,
    pub cut: CognitiveRecoveryAnchor,
    pub phase: Phase,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct State {
    pub config_sha256: Sha256Digest,
    // Owner-private material. Never derive Debug or include it in receipts/logs.
    pub token: String,
    pub head: Head,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Signed<T> {
    pub body: T,
    pub signature: Vec<u8>,
}

pub(super) fn signing_bytes<T: Serialize>(purpose: &str, body: &T) -> anyhow::Result<Vec<u8>> {
    let mut bytes = DOMAIN.as_bytes().to_vec();
    bytes.push(0);
    bytes.extend_from_slice(purpose.as_bytes());
    bytes.push(0);
    bytes.extend_from_slice(&serde_json::to_vec(body)?);
    anyhow::ensure!(
        bytes.len() <= MAX_FRAME,
        "dev owner signing frame exceeds bound"
    );
    Ok(bytes)
}
