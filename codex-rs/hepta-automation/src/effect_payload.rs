//! Opt-in exact public packet recovery material, owned by AutomationStore.
//!
//! Bytes commit with the original dispatch barrier. They never create a second
//! operation state or authorize dispatch. Old digest-only attempts stay absent.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::Transaction;

use crate::AuthorizedEffectPending;
use crate::AutomationStore;
use crate::TaskFlowError;
use crate::TaskFlowFence;

/// Upper bound shared by exact-packet ingress and the original durable owner.
pub const MAX_AUTHORIZED_EFFECT_PUBLIC_PACKET_BYTES: usize = 1_048_576;
const MAX_RETAINED_BYTES: i64 = 64 * 1_048_576;
const MAX_RETAINED_PACKETS: i64 = 4_096;

#[cfg(test)]
#[path = "effect_payload_tests.rs"]
mod tests;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AuthorizedEffectPayloadRetentionV1 {
    /// Original transport behavior; do not retain request bodies.
    DigestOnly,
    /// Explicit public native packet, at most 1 MiB, for exact read-only recovery.
    ExactPublicPacket,
}

impl AuthorizedEffectPayloadRetentionV1 {
    pub(crate) fn select(self, bytes: &[u8]) -> Result<Option<&[u8]>, TaskFlowError> {
        match self {
            Self::DigestOnly => Ok(None),
            Self::ExactPublicPacket
                if !bytes.is_empty()
                    && bytes.len() <= MAX_AUTHORIZED_EFFECT_PUBLIC_PACKET_BYTES =>
            {
                Ok(Some(bytes))
            }
            Self::ExactPublicPacket => Err(TaskFlowError::Invalid(
                "exact effect packet must contain 1..=1048576 bytes".to_string(),
            )),
        }
    }
}

#[allow(clippy::too_many_arguments)]
pub(crate) async fn insert_packet(
    transaction: &mut Transaction<'_, Sqlite>,
    owner: &AgentId,
    run: &str,
    step: &str,
    attempt: u32,
    digest: &Sha256Digest,
    payload: &[u8],
) -> Result<(), TaskFlowError> {
    AuthorizedEffectPayloadRetentionV1::ExactPublicPacket.select(payload)?;
    if Sha256Digest::for_bytes(payload) != *digest {
        return Err(TaskFlowError::Conflict(
            "exact packet digest changed".to_string(),
        ));
    }
    // The preceding attempt INSERT has already obtained the write lock. A
    // concurrent writer cannot spend the same retained-byte allowance.
    let (rows, bytes): (i64, i64) = sqlx::query_as(
        "SELECT COUNT(*), COALESCE(SUM(length(payload)), 0)
         FROM taskflow_effect_packet_payload_v1 WHERE owner_agent_id = ?",
    )
    .bind(owner.as_str())
    .fetch_one(&mut **transaction)
    .await
    .map_err(|_| TaskFlowError::Unavailable)?;
    if rows >= MAX_RETAINED_PACKETS
        || bytes < 0
        || bytes
            .checked_add(payload.len() as i64)
            .is_none_or(|sum| sum > MAX_RETAINED_BYTES)
    {
        return Err(TaskFlowError::Conflict(
            "exact packet recovery capacity exhausted".to_string(),
        ));
    }
    sqlx::query(
        "INSERT INTO taskflow_effect_packet_payload_v1
         (owner_agent_id, run_id, step_id, attempt, payload_digest, payload)
         VALUES (?, ?, ?, ?, ?, ?)",
    )
    .bind(owner.as_str())
    .bind(run)
    .bind(step)
    .bind(i64::from(attempt))
    .bind(digest.as_str())
    .bind(payload)
    .execute(&mut **transaction)
    .await
    .map_err(|_| TaskFlowError::Unavailable)?;
    Ok(())
}

impl AutomationStore {
    /// Read original public packet bytes for one already-existing attempt.
    ///
    /// The original TaskFlow owner fence is required; the result is historical data for
    /// read-only reconciliation, never permission to dispatch. Missing legacy
    /// material returns None, and supplied pending fields are fully rebound.
    pub async fn authorized_taskflow_effect_packet(
        &self,
        pending: &AuthorizedEffectPending,
        fence: &TaskFlowFence,
    ) -> Result<Option<Vec<u8>>, TaskFlowError> {
        let step = self
            .read_taskflow_step(&pending.run_id, &pending.step_id, pending.attempt, fence)
            .await?
            .ok_or_else(|| TaskFlowError::Conflict("effect step is absent".to_string()))?;
        if step.intent_digest != pending.intent_digest
            || step.payload_digest != pending.payload_digest
        {
            return Err(TaskFlowError::Conflict(
                "packet recovery step binding differs".to_string(),
            ));
        }
        let row = sqlx::query(
            "SELECT a.intent_digest, a.payload_digest, a.binding_digest,
                    a.destination_id, a.authority_epoch, a.grant_id,
                    a.provider_effect_key, a.started_at_ms,
                    p.payload_digest AS retained_digest,
                    CASE WHEN typeof(p.payload) = 'blob'
                          AND length(p.payload) BETWEEN 1 AND 1048576
                         THEN p.payload ELSE NULL END AS payload
             FROM taskflow_effect_dispatch_attempts a
             JOIN taskflow_effect_packet_payload_v1 p
               ON p.owner_agent_id = a.owner_agent_id AND p.run_id = a.run_id
              AND p.step_id = a.step_id AND p.attempt = a.attempt
             WHERE a.owner_agent_id = ? AND a.run_id = ? AND a.step_id = ? AND a.attempt = ?",
        )
        .bind(self.taskflow_owner_agent_id().as_str())
        .bind(&pending.run_id)
        .bind(&pending.step_id)
        .bind(i64::from(pending.attempt))
        .fetch_optional(self.taskflow_pool())
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
        let Some(row) = row else {
            return Ok(None);
        };
        let bad_row =
            || TaskFlowError::Corrupt("exact packet recovery binding or bytes differ".to_string());
        let payload: Option<Vec<u8>> = row.try_get("payload").map_err(|_| bad_row())?;
        let payload = payload.ok_or_else(bad_row)?;
        let key: Option<String> = row.try_get("provider_effect_key").map_err(|_| bad_row())?;
        let epoch: i64 = row.try_get("authority_epoch").map_err(|_| bad_row())?;
        let started: i64 = row.try_get("started_at_ms").map_err(|_| bad_row())?;
        for (field, expected) in [
            ("intent_digest", pending.intent_digest.as_str()),
            ("payload_digest", pending.payload_digest.as_str()),
            ("retained_digest", pending.payload_digest.as_str()),
            ("binding_digest", pending.binding_digest.as_str()),
            ("destination_id", pending.destination_id.as_str()),
            ("grant_id", pending.grant_id.as_str()),
        ] {
            let actual: String = row.try_get(field).map_err(|_| bad_row())?;
            if actual != expected {
                return Err(bad_row());
            }
        }
        if key.as_deref()
            != pending
                .provider_effect_key
                .as_ref()
                .map(codex_hepta_contracts::ProviderEffectKey::as_str)
            || u64::try_from(epoch).ok() != Some(pending.authority_epoch)
            || u64::try_from(started).ok() != Some(pending.started_at_ms)
            || Sha256Digest::for_bytes(&payload) != pending.payload_digest
        {
            return Err(bad_row());
        }
        Ok(Some(payload))
    }
}
