//! Explicit owner control for an existing Replay policy, including cold withdrawal.

use super::MAX_POLICY_REVISIONS;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::StableMemoryId;
use crate::cognitive_store::unavailable;
use codex_hepta_contracts::Sha256Digest;
use sqlx::Row;

impl CognitiveStore {
    /// Withdraw an exact Replay policy head through the authenticated owner path.
    ///
    /// This does not require an unexpired use or a still-active source. The owner
    /// is checked against the actual Memory scope in the same CAS transaction.
    /// The access context selects the exact scope: workspace access cannot
    /// withdraw an agent-private policy through this explicit control profile.
    /// The returned revision acknowledges a durable withdrawal; it is not a live
    /// use capability, parameter unlearning, or permission to read source text.
    pub async fn revoke_shared_replay_policy(
        &self,
        owner: &CognitiveAccess,
        key: &Sha256Digest,
        expected_revision: u64,
    ) -> Result<u64, CognitiveStoreError> {
        if expected_revision == 0 || expected_revision > MAX_POLICY_REVISIONS as u64 {
            return Err(CognitiveStoreError::Invalid(
                "invalid Replay policy revision".into(),
            ));
        }
        let mut tx = self.begin_write_transaction().await?;
        let result = async {
            let row = sqlx::query("SELECT * FROM shared_experience_use_events WHERE policy_id = ? ORDER BY revision DESC LIMIT 1")
                .bind(key.as_str()).fetch_optional(tx.connection()).await.map_err(unavailable)?
                .ok_or_else(|| CognitiveStoreError::Invalid("Replay policy does not exist".into()))?;
            let memory_id =
                StableMemoryId::parse(row.try_get::<String, _>("memory_id").map_err(unavailable)?)
                    .map_err(CognitiveStoreError::Corrupt)?;
            let memory = self.latest_memory_tx(tx.transaction(), owner, &memory_id).await?;
            let expected_scope = match owner.workspace_sha256() {
                None => CognitiveScope::AgentPrivate,
                Some(workspace_sha256) => CognitiveScope::WorkspacePrivate {
                    workspace_sha256: workspace_sha256.clone(),
                },
            };
            if memory.scope != expected_scope {
                return Err(CognitiveStoreError::Conflict(
                    "Replay source scope differs from withdrawal".into(),
                ));
            }
            if row.try_get::<String, _>("purpose").map_err(unavailable)? != "replay" {
                return Err(CognitiveStoreError::Invalid(
                    "policy is not a Replay policy".into(),
                ));
            }
            let head = u64::try_from(row.try_get::<i64, _>("revision").map_err(unavailable)?)
                .map_err(unavailable)?;
            let revoked = row.try_get::<i64, _>("revoked").map_err(unavailable)?;
            if head == expected_revision + 1 && revoked == 1 {
                return Ok(head);
            }
            if head != expected_revision || revoked != 0 {
                return Err(CognitiveStoreError::Conflict(
                    "Replay policy predecessor".into(),
                ));
            }
            let inserted = sqlx::query("INSERT INTO shared_experience_use_events SELECT policy_id,revision+1,1,memory_id,memory_revision,content_sha256,consumer_agent_id,consumer_workspace_sha256,purpose,parameter_scope,artifact_consumer_id,expires_at FROM shared_experience_use_events WHERE policy_id=? AND revision=?")
                .bind(key.as_str()).bind(i64::try_from(head).map_err(unavailable)?)
                .execute(tx.connection()).await.map_err(unavailable)?;
            if inserted.rows_affected() != 1 {
                return Err(CognitiveStoreError::Corrupt(
                    "Replay policy withdrawal row missing".into(),
                ));
            }
            Ok(head + 1)
        }.await;
        tx.finish(result).await
    }
}

#[cfg(test)]
#[path = "shared_experience_control_tests.rs"]
mod tests;
