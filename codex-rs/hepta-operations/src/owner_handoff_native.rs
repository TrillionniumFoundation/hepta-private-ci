//! Pure HIA handoff decisions at the two original database observation points.
//! The existing store remains the only owner of its transaction and SQL effects.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::DurableOperationError;
use super::DurableOperationRecord;
use super::OWNER_HANDOFF_UNKNOWN_DIGEST_DOMAIN;
use super::StandaloneSqliteOperationStore;
use super::encode_u64;
use super::ensure_clock_not_behind;
use super::load_operation_tx;
use super::load_outbox_tx;
use super::next_revision;
use super::now_millis;
use super::sqlx_error;
use super::to_i64;

#[path = "owner_handoff_codec.rs"]
pub(super) mod codec;

impl StandaloneSqliteOperationStore {
    pub(super) async fn adopt_hia_with<B: codec::Boundary>(
        &self,
        scope_id: &StableId,
        operation_id: &StableId,
        owner_generation: Generation,
        boundary: &mut B,
    ) -> Result<DurableOperationRecord, DurableOperationError> {
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        ensure_clock_not_behind(&mut tx, now).await?;
        let operation = load_operation_tx(&mut tx, scope_id, operation_id)
            .await?
            .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
        let mark_operation_indeterminate = match codec::operation(
            boundary,
            operation.state,
            operation.intent.owner_generation,
            owner_generation,
        )? {
            codec::OperationAction::Replay => {
                tx.commit().await.map_err(sqlx_error)?;
                return Ok(operation);
            }
            codec::OperationAction::HandoffUnknown => true,
            codec::OperationAction::HandoffPreserve => false,
        };

        let status = load_outbox_tx(
            &mut tx,
            &operation.intent.destination,
            scope_id,
            operation_id,
        )
        .await?
        .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
        let write = codec::outbox(
            boundary,
            status.state,
            operation.writer_fence,
            status.fence,
            operation_id,
        )?;
        let next_fence = write.next_fence;
        let revision = next_revision(operation.revision)?;
        if mark_operation_indeterminate {
            let unknown = Digest32::of_bytes(OWNER_HANDOFF_UNKNOWN_DIGEST_DOMAIN);
            sqlx::query(
                "UPDATE operation_ledger SET owner_generation = ?, writer_fence = ?,
                 state = 'indeterminate', indeterminate_digest = ?, revision = ?, updated_at_ms = ?
                 WHERE scope_id = ? AND operation_id = ?",
            )
            .bind(encode_u64(owner_generation.get()))
            .bind(to_i64(next_fence)?)
            .bind(unknown.as_array().as_slice())
            .bind(to_i64(revision)?)
            .bind(now)
            .bind(scope_id.as_str())
            .bind(operation_id.as_str())
            .execute(&mut *tx)
            .await
            .map_err(sqlx_error)?;
        } else {
            sqlx::query(
                "UPDATE operation_ledger SET owner_generation = ?, writer_fence = ?,
                 revision = ?, updated_at_ms = ?
                 WHERE scope_id = ? AND operation_id = ?",
            )
            .bind(encode_u64(owner_generation.get()))
            .bind(to_i64(next_fence)?)
            .bind(to_i64(revision)?)
            .bind(now)
            .bind(scope_id.as_str())
            .bind(operation_id.as_str())
            .execute(&mut *tx)
            .await
            .map_err(sqlx_error)?;
        }

        if write.mark_outbox_indeterminate {
            sqlx::query(
                "UPDATE cross_owner_outbox SET state = 'indeterminate', owner_generation = ?,
                 fence = ?, worker_id = NULL, lease_until_ms = NULL, updated_at_ms = ?,
                 terminal_at_ms = COALESCE(terminal_at_ms, ?)
                 WHERE destination = ? AND scope_id = ? AND operation_id = ?",
            )
            .bind(encode_u64(owner_generation.get()))
            .bind(to_i64(next_fence)?)
            .bind(now)
            .bind(now)
            .bind(operation.intent.destination.as_str())
            .bind(scope_id.as_str())
            .bind(operation_id.as_str())
            .execute(&mut *tx)
            .await
            .map_err(sqlx_error)?;
        } else {
            sqlx::query(
                "UPDATE cross_owner_outbox SET owner_generation = ?, fence = ?, updated_at_ms = ?
                 WHERE destination = ? AND scope_id = ? AND operation_id = ?",
            )
            .bind(encode_u64(owner_generation.get()))
            .bind(to_i64(next_fence)?)
            .bind(now)
            .bind(operation.intent.destination.as_str())
            .bind(scope_id.as_str())
            .bind(operation_id.as_str())
            .execute(&mut *tx)
            .await
            .map_err(sqlx_error)?;
        }

        let adopted = load_operation_tx(&mut tx, scope_id, operation_id)
            .await?
            .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
        tx.commit().await.map_err(sqlx_error)?;
        Ok(adopted)
    }
}
