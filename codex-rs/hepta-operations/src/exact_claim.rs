use std::time::Duration;

use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use sqlx::Row;

use crate::DispatchClaim;
use crate::DurableOperationError;
use crate::DurableOperationState;
use crate::StandaloneSqliteOperationStore;
use crate::durable_store::ensure_clock_not_behind;
use crate::durable_store::now_millis;
use crate::durable_store::validate_lease;

impl StandaloneSqliteOperationStore {
    /// Claim one exact prepared operation rather than whichever destination row
    /// sorts first. Interactive product callers use this after `prepare_intent`
    /// so a final-use grant can never be accidentally consumed for an older
    /// queued operation.
    pub async fn claim_operation(
        &self,
        scope_id: &StableId,
        operation_id: &StableId,
        worker_id: &StableId,
        owner_generation: Generation,
        lease: Duration,
    ) -> Result<Option<DispatchClaim>, DurableOperationError> {
        let lease_ms = validate_lease(lease)?;
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(unavailable)?;
        let now = now_millis()?;
        ensure_clock_not_behind(&mut tx, now).await?;
        let candidate = sqlx::query(
            "SELECT l.destination, l.state AS operation_state, l.owner_generation AS ledger_generation,
                    l.revision, o.state AS outbox_state, o.owner_generation AS outbox_generation,
                    o.fence, o.attempts, o.next_eligible_at_ms
             FROM operation_ledger l
             JOIN cross_owner_outbox o ON o.scope_id = l.scope_id AND o.operation_id = l.operation_id
             WHERE l.scope_id = ? AND l.operation_id = ?",
        )
        .bind(scope_id.as_str())
        .bind(operation_id.as_str())
        .fetch_optional(&mut *tx)
        .await
        .map_err(unavailable)?;
        let Some(candidate) = candidate else {
            return Err(DurableOperationError::Missing(operation_id.clone()));
        };
        let operation_state: String = candidate.try_get("operation_state").map_err(unavailable)?;
        let operation_state = DurableOperationState::parse(&operation_state)?;
        let outbox_state: String = candidate.try_get("outbox_state").map_err(unavailable)?;
        let next_eligible: i64 = candidate
            .try_get("next_eligible_at_ms")
            .map_err(unavailable)?;
        if !crate::claim_transition::eligible(operation_state, &outbox_state, next_eligible, now)? {
            tx.commit().await.map_err(unavailable)?;
            return Ok(None);
        }
        let ledger_generation = decode_u64(
            candidate
                .try_get::<Vec<u8>, _>("ledger_generation")
                .map_err(unavailable)?,
        )?;
        let outbox_generation = decode_u64(
            candidate
                .try_get::<Vec<u8>, _>("outbox_generation")
                .map_err(unavailable)?,
        )?;
        crate::claim_transition::generation(
            owner_generation.get(),
            ledger_generation,
            outbox_generation,
        )?;
        let attempts: i64 = candidate.try_get("attempts").map_err(unavailable)?;
        let attempts = u32::try_from(attempts)
            .map_err(|_| DurableOperationError::Corrupt("invalid outbox attempts".to_owned()))?;
        let next_attempts = crate::claim_transition::next_attempt(attempts)?
            .ok_or(DurableOperationError::Capacity)?;
        let fence: i64 = candidate.try_get("fence").map_err(unavailable)?;
        let fence = crate::claim_transition::next_counter(
            u64::try_from(fence)
                .map_err(|_| DurableOperationError::Corrupt("invalid outbox fence".to_owned()))?,
        )?;
        let revision: i64 = candidate.try_get("revision").map_err(unavailable)?;
        let revision =
            crate::claim_transition::next_counter(u64::try_from(revision).map_err(|_| {
                DurableOperationError::Corrupt("invalid operation revision".to_owned())
            })?)?;
        let lease_until = crate::claim_transition::deadline(now, lease_ms)?;
        let destination: String = candidate.try_get("destination").map_err(unavailable)?;
        sqlx::query(
            "UPDATE cross_owner_outbox SET state = 'leased', fence = ?, attempts = ?, worker_id = ?,
                    owner_generation = ?, lease_until_ms = ?, updated_at_ms = ?
             WHERE destination = ? AND scope_id = ? AND operation_id = ? AND state = 'queued'",
        )
        .bind(to_i64(fence)?)
        .bind(i64::from(next_attempts))
        .bind(worker_id.as_str())
        .bind(owner_generation.get().to_be_bytes().to_vec())
        .bind(lease_until)
        .bind(now)
        .bind(&destination)
        .bind(scope_id.as_str())
        .bind(operation_id.as_str())
        .execute(&mut *tx)
        .await
        .map_err(unavailable)?;
        sqlx::query(
            "UPDATE operation_ledger SET owner_generation = ?, writer_fence = ?, revision = ?, updated_at_ms = ?
             WHERE scope_id = ? AND operation_id = ? AND state = 'prepared'",
        )
        .bind(owner_generation.get().to_be_bytes().to_vec())
        .bind(to_i64(fence)?)
        .bind(to_i64(revision)?)
        .bind(now)
        .bind(scope_id.as_str())
        .bind(operation_id.as_str())
        .execute(&mut *tx)
        .await
        .map_err(unavailable)?;
        tx.commit().await.map_err(unavailable)?;
        let operation = self
            .operation(scope_id, operation_id)
            .await?
            .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
        Ok(Some(DispatchClaim {
            intent: operation.intent,
            worker_id: worker_id.clone(),
            owner_generation,
            fence,
            attempts: next_attempts,
            expires_at_unix_ms: u64::try_from(lease_until)
                .map_err(|_| DurableOperationError::Capacity)?,
        }))
    }
}

fn decode_u64(value: Vec<u8>) -> Result<u64, DurableOperationError> {
    let bytes: [u8; 8] = value
        .try_into()
        .map_err(|_| DurableOperationError::Corrupt("invalid generation width".to_owned()))?;
    Ok(u64::from_be_bytes(bytes))
}

fn to_i64(value: u64) -> Result<i64, DurableOperationError> {
    i64::try_from(value).map_err(|_| DurableOperationError::Capacity)
}

fn unavailable(error: sqlx::Error) -> DurableOperationError {
    DurableOperationError::Unavailable(error.to_string())
}
