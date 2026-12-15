//! Original independent owner acknowledgement interface and exact writer binding.
//!
//! Shared by the protected coordinator and the original Objective sender. The
//! sender retention ledger is integrated separately; this module creates no
//! sender, grant, default provider, database schema or production startup.

use std::future::Future;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;

use crate::CognitiveRecoveryAnchor;

/// Independent protected host acknowledgement, not a SQLite or journal anchor
/// constructor. An implementation must durably authenticate and retain the exact
/// CURRENT owner/schema/state cut and fence stale publishers. There is no default
/// implementation. Never re-enter this CognitiveStore: the future runs while its
/// original BEGIN IMMEDIATE write lock is held. Cancellation must release
/// caller-owned resources and invalidate the transport. Already accepted host
/// I/O may finish only under the protected publisher CAS while the entire owner
/// remains fenced; it must never publish a stale cut. No hard cancellation of
/// external filesystem sync is implied.
/// Each future poll must be bounded and nonblocking. The Tokio deadline is
/// cooperative, not a preemptive wall-clock limit.
/// An uncertain result also fences every commit through this owner pool before
/// its SQLite write lock is released. This interlock is not an external durable
/// publisher fence and does not waive the provider's cancellation obligations.
pub trait ObjectiveSenderCheckpoint: Send + Sync {
    fn acknowledge_current<'a>(
        &'a self,
        committed: &'a CognitiveRecoveryAnchor,
        writer: &'a ObjectiveSenderWriterFence,
    ) -> impl Future<Output = Result<CognitiveRecoveryAnchor, ObjectiveSenderCheckpointError>> + Send + 'a;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, thiserror::Error)]
pub enum ObjectiveSenderCheckpointError {
    #[error("independent Objective sender checkpoint is unavailable")]
    Unavailable,
    #[error("independent Objective sender checkpoint was refused")]
    Refused,
}

/// Exact current original writer identity presented to the independent host.
/// These values are a binding, not a substitute for host authentication or a
/// fencing grant. The capability derives them from its checked original lease.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ObjectiveSenderWriterFence {
    pub owner_agent_id: AgentId,
    pub lease_id: String,
    pub lease_sha256: Sha256Digest,
    pub generation: u64,
    pub authority_epoch: u64,
    pub owner_epoch: u64,
    pub authority_grant_digest: Sha256Digest,
    pub fencing_token_digest: Sha256Digest,
    pub expires_at_unix_seconds: u64,
}
