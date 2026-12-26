//! Private persisted owner state, separate from client RPC frames.

use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;

use super::dev_memory_owner_protocol::Head;

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct State {
    pub config_sha256: Sha256Digest,
    // Owner-private material. Never derive Debug or include it in receipts/logs.
    pub token: String,
    pub head: Head,
}
