//! A new bounded Replay authorization after an exact historical predecessor.
//! This owner mutation does not widen ordinary reads or renew an old receipt.
//! Host callers must separately bind the new use to their current authority,
//! durable session, Dataset proofs and any required ModelUpdate permission.
use super::*;

/// A complete policy description, including its original expiry. Public fields
/// are untrusted pins, not a current or historical authorization token. Every
/// field is checked against the actual durable policy inside the write lock.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedReplayPredecessorV1 {
    pub policy_id: Sha256Digest,
    pub policy_revision: u64,
    pub owner_id: AgentId,
    pub original_request: SharedExperienceGrantV1,
    pub content_sha256: Sha256Digest,
}

impl SharedReplayPredecessorV1 {
    pub fn describe(original: &SharedExperienceUseV1) -> Self {
        Self {
            policy_id: original.policy_id.clone(),
            policy_revision: original.policy_revision,
            owner_id: original.owner_id.clone(),
            original_request: SharedExperienceGrantV1 {
                memory_id: original.memory.id.memory_id.clone(),
                memory_revision: original.memory.id.revision,
                consumer: original.consumer.clone(),
                purpose: original.purpose.clone(),
                expires_at_unix_seconds: original.expires_at_unix_seconds,
            },
            content_sha256: original.memory.content_sha256.clone(),
        }
    }
}

pub(super) enum GrantPredecessor<'a> {
    ExpectedRevision(u64),
    ReplaySuccessor(&'a SharedReplayPredecessorV1),
}

impl GrantPredecessor<'_> {
    pub(super) fn revision(&self) -> u64 {
        match self {
            Self::ExpectedRevision(revision) => *revision,
            Self::ReplaySuccessor(original) => original.policy_revision,
        }
    }

    pub(super) async fn require_current(
        &self,
        store: &CognitiveStore,
        tx: &mut Transaction<'_, Sqlite>,
        request: &SharedExperienceGrantV1,
        key: &Sha256Digest,
        memory: &MemoryRevisionRecord,
        previous: i64,
    ) -> Result<(), CognitiveStoreError> {
        let Self::ReplaySuccessor(original) = self else { return Ok(()); };
        let old = &original.original_request;
        let current = now()?;
        let (purpose, scope, recipient) = old.purpose.parts()?;
        if !matches!(old.purpose, SharedExperiencePurposeV1::Replay { .. })
            || original.owner_id != *store.owner_agent_id()
            || &original.policy_id != key || policy_id(store.owner_agent_id(), old)? != *key
            || old.memory_id != request.memory_id || old.memory_revision != request.memory_revision
            || old.consumer != request.consumer || old.purpose != request.purpose
            || original.policy_revision == 0 || i64::try_from(original.policy_revision).map_err(unavailable)? != previous
            || previous >= MAX_POLICY_REVISIONS - 1
            || original.content_sha256 != memory.content_sha256
            || !valid_memory(memory, current)
            || request.expires_at_unix_seconds <= current
            || request.expires_at_unix_seconds.saturating_sub(current) > 120
            || request.expires_at_unix_seconds <= old.expires_at_unix_seconds {
            return Err(CognitiveStoreError::Conflict("exact bounded new Replay authorization required".into()));
        }
        // Even a later manually issued grant cannot hide an earlier revocation
        // from this continuation protocol. Revoked lineages remain closed here.
        let tombstones: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM shared_experience_use_events WHERE policy_id=? AND revoked!=0")
            .bind(key.as_str()).fetch_one(&mut **tx).await.map_err(unavailable)?;
        let matching: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM shared_experience_use_events WHERE policy_id=? AND revision=? AND revoked=0 AND memory_id=? AND memory_revision=? AND content_sha256=? AND consumer_agent_id=? AND consumer_workspace_sha256=? AND purpose=? AND parameter_scope=? AND artifact_consumer_id=? AND expires_at=?")
            .bind(key.as_str()).bind(previous).bind(old.memory_id.as_str())
            .bind(i64::try_from(old.memory_revision).map_err(unavailable)?).bind(original.content_sha256.as_str())
            .bind(old.consumer.agent_id().as_str()).bind(old.consumer.workspace_sha256().as_str())
            .bind(purpose).bind(scope).bind(recipient).bind(old.expires_at_unix_seconds)
            .fetch_one(&mut **tx).await.map_err(unavailable)?;
        if tombstones != 0 || matching != 1 {
            return Err(CognitiveStoreError::AccessDenied("historical Replay predecessor changed or was revoked".into()));
        }
        Ok(())
    }
}

impl CognitiveStore {
    /// Append a NEW at-most-120-second Replay policy revision using the actual
    /// owner's current write access. Expiry of the old grant is permitted only
    /// as historical input to this mutation; it never makes that old use valid.
    /// A stale/uncertain result is not automatically replayed, and any tombstone
    /// forbids this route. Consumers still enter normal current Replay checks.
    pub async fn append_shared_replay_successor_v1(
        &self,
        owner: &CognitiveAccess,
        original: &SharedReplayPredecessorV1,
        request: &SharedExperienceGrantV1,
    ) -> Result<SharedExperienceUseV1, CognitiveStoreError> {
        self.grant_shared_experience_with_predecessor(owner, request, GrantPredecessor::ReplaySuccessor(original)).await
    }
}

#[cfg(test)]
#[path = "shared_experience_successor_tests.rs"]
mod tests;
