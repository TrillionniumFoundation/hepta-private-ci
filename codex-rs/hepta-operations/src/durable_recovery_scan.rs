//! Owner-scoped reconciliation with a stable cursor across handoffs.
use super::StandaloneSqliteOperationStore;
use super::parse_id;
use super::sqlx_error;
use crate::DurableOperationError;
use crate::MAX_DURABLE_CLAIM_BATCH;
use codex_hepta_types::StableId;

impl StandaloneSqliteOperationStore {
    /// Scan a single destination and owner on stable keys, excluding the cursor.
    /// A handoff can change the modification time without resolving the operation.
    /// New work behind the cursor is left for the next recovery pass.
    pub async fn unsettled_operation_ids_after(
        &self,
        destination: &StableId,
        scope_id: &StableId,
        after: Option<&StableId>,
        limit: u32,
    ) -> Result<Vec<StableId>, DurableOperationError> {
        if limit == 0 || limit > MAX_DURABLE_CLAIM_BATCH {
            return Err(DurableOperationError::Invalid("unsettled limit"));
        }
        let ids = sqlx::query_scalar::<_, String>(
            "SELECT operation_id FROM operation_ledger
             WHERE destination = ? AND scope_id = ? AND operation_id > ?
               AND state IN ('dispatching', 'dispatched', 'indeterminate')
             ORDER BY operation_id LIMIT ?",
        )
        .bind(destination.as_str())
        .bind(scope_id.as_str())
        .bind(after.map_or("", StableId::as_str))
        .bind(i64::from(limit))
        .fetch_all(&self.pool)
        .await
        .map_err(sqlx_error)?;
        ids.into_iter().map(parse_id).collect()
    }
}
