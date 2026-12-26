//! Explicit local-operator Replay control. These wire values are not use tokens.
//!
//! On Unix the Agentd control socket authenticates its local operating-system peer. This
//! is not proof of a human's identity or consent from a remote tenant. Ordinary
//! capture, provider admission and Recall never issue these requests implicitly.
//! Other platforms reject this profile until the same peer boundary is available.

use crate::MemoryFederationScopeKind;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;

/// Consent to Replay one existing verified Memory revision for one consumer.
/// Absolute expiry is intentional: an exact retry must not renew a grant.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SharedReplayGrantRequestV1 {
    pub memory_id: String,
    pub memory_revision: u64,
    #[serde(deserialize_with = "deserialize_sha256_digest")]
    pub content_sha256: Sha256Digest,
    pub owner_scope: MemoryFederationScopeKind,
    pub consumer_agent_id: AgentId,
    #[serde(deserialize_with = "deserialize_sha256_digest")]
    pub consumer_workspace_sha256: Sha256Digest,
    pub parameter_scope: String,
    pub artifact_consumer: AgentId,
    pub expires_at_unix_seconds: i64,
    pub expected_policy_revision: u64,
}

/// Withdraw a specific policy head, even after its source or use has expired.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SharedReplayRevokeRequestV1 {
    #[serde(deserialize_with = "deserialize_sha256_digest")]
    pub policy_id: Sha256Digest,
    pub expected_policy_revision: u64,
    /// Exact source scope, checked against the stored Memory in the CAS transaction.
    pub owner_scope: MemoryFederationScopeKind,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum SharedReplayMutationV1 {
    Granted,
    Revoked,
}

/// Historical acknowledgement of a committed owner transaction, not a current
/// source capability. Consumers must use the existing Memory owner read and
/// revalidation APIs. Replay permission does not grant training signatures,
/// model execution, publication, or FinalUse. A false generation flag preserves
/// the known acknowledgement when the owner became fenced after committing.
/// True describes only the final generation/admission observation; it does not
/// make the Memory commit atomic with the independent Fleet generation fence.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SharedReplayAcknowledgementV1 {
    #[serde(deserialize_with = "deserialize_sha256_digest")]
    pub policy_id: Sha256Digest,
    pub policy_revision: u64,
    pub mutation: SharedReplayMutationV1,
    pub owner_generation_current: bool,
}

fn deserialize_sha256_digest<'de, D>(deserializer: D) -> Result<Sha256Digest, D::Error>
where
    D: serde::Deserializer<'de>,
{
    let value = String::deserialize(deserializer)?;
    Sha256Digest::parse(value).map_err(serde::de::Error::custom)
}

#[cfg(test)]
#[path = "shared_replay_tests.rs"]
mod tests;
