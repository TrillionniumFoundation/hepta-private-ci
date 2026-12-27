//! A clock fence for a single actual write transaction.
//!
//! The same borrowed operation clock spans the whole public operation. The
//! transaction pins the exact existing owner/root/manifest/token/epoch and its
//! exclusive lease endpoint and initial-open expiry floor; no time source or
//! authority is manufactured.

use sqlx::SqliteConnection;

use super::ClaimOperationClockV3;
use super::DurableCompactionError;
use super::PublicationFenceV2;
use super::conflict;
use super::to_i64;

const LOST_FENCE: &str = "durable operation lost its owner lease or active manifest";

pub(in crate::durable_v2) struct MutationClockFenceV1 {
    lease_expires_at_unix_seconds: u64,
}

impl MutationClockFenceV1 {
    pub(in crate::durable_v2) fn sample_seconds(
        &self,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<u64, DurableCompactionError> {
        let now = clock.sample_seconds()?;
        if now >= self.lease_expires_at_unix_seconds {
            return Err(conflict(LOST_FENCE));
        }
        Ok(now)
    }
}

/// Called only after BEGIN IMMEDIATE. The final sample follows the actual SQL
/// await; expiry during lock acquisition or the fence read therefore rejects.
/// Before commit callers sample this same endpoint without another SQL await.
pub(in crate::durable_v2) async fn verify_mutation_fence_with_clock(
    connection: &mut SqliteConnection,
    owner_id: &str,
    fence: &PublicationFenceV2,
    clock: &mut ClaimOperationClockV3<'_>,
) -> Result<MutationClockFenceV1, DurableCompactionError> {
    clock.sample_seconds()?;
    let deadline: Option<i64> = sqlx::query_scalar(
        "SELECT f.lease_expires_at_unix_seconds
         FROM compaction_owner_fence_v2 AS f
         JOIN active_compaction_manifest_v2 AS a ON a.owner_id = f.owner_id
         JOIN compaction_manifest_log_v2 AS m
           ON m.owner_id = a.owner_id AND m.manifest_digest = a.manifest_digest
          AND m.root_key_digest = f.root_key_digest
         WHERE f.owner_id = ? AND f.root_key_digest = ? AND a.manifest_digest = ?
           AND f.lease_token_digest = ? AND f.lease_epoch = ?
           AND f.lease_expires_at_unix_seconds >= ?",
    )
    .bind(owner_id)
    .bind(fence.root_key_digest.to_string())
    .bind(fence.manifest_digest.to_string())
    .bind(fence.lease_token_digest.to_string())
    .bind(to_i64(fence.lease_epoch, "lease epoch")?)
    .bind(to_i64(
        fence.minimum_expiry_unix_seconds,
        "minimum lease expiry",
    )?)
    .fetch_optional(connection)
    .await?;
    let deadline = deadline
        .and_then(|deadline| u64::try_from(deadline).ok())
        .ok_or_else(|| conflict(LOST_FENCE))?;
    let temporal = MutationClockFenceV1 {
        lease_expires_at_unix_seconds: deadline,
    };
    temporal.sample_seconds(clock)?;
    Ok(temporal)
}

#[cfg(test)]
#[path = "mutation_clock_tests.rs"]
mod tests;
