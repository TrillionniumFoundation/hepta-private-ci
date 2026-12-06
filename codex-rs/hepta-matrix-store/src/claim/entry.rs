//! Serialize local scope revocation against the first authorized transport poll.

use sqlx::Sqlite;
use sqlx::Transaction;

use super::MatrixFencedOutboxClaim;
use super::sql::require_live_active_claim_tx;
use super::sql::to_i64;
use super::sql::unavailable;
use crate::MatrixDurableError;
use crate::MatrixDurableStore;

/// A short SQLite writer reservation for one already-proven transport entry.
///
/// Keep this guard only through synchronous adapter construction and its first
/// poll, then drop it before awaiting network progress. A competing quarantine
/// commits before the checked entry or after that entry. The first poll is an
/// authorization boundary, not proof of a network effect or delivery.
#[must_use]
pub struct MatrixOutboxEntryGuard {
    _transaction: Transaction<'static, Sqlite>,
}

impl MatrixDurableStore {
    /// Recheck the exact capability and scope after durable entered-use proof.
    /// The caller must retain the existing lease/deadline across this await.
    pub async fn guard_outbox_transport_entry(
        &self,
        claim: &MatrixFencedOutboxClaim,
        recorded_at_ms: u64,
    ) -> Result<MatrixOutboxEntryGuard, MatrixDurableError> {
        let mut transaction = self
            .sqlite_pool()
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(unavailable)?;
        let identity = claim.identity();
        let active =
            require_live_active_claim_tx(&mut transaction, &identity, recorded_at_ms).await?;
        if active.phase != "dispatching" {
            return Err(MatrixDurableError::Conflict);
        }
        let entered: bool = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM matrix_dispatch_use_entries
             WHERE stable_txn_id = ? AND attempt = ? AND lease_epoch = ?
               AND claim_token_sha256 = ?)",
        )
        .bind(identity.stable_txn_id.as_str())
        .bind(to_i64(identity.attempt)?)
        .bind(to_i64(identity.lease_epoch)?)
        .bind(identity.token_sha256)
        .fetch_one(&mut *transaction)
        .await
        .map_err(unavailable)?;
        if !entered {
            return Err(MatrixDurableError::Conflict);
        }
        Ok(MatrixOutboxEntryGuard {
            _transaction: transaction,
        })
    }
}
