//! Transaction-local operation result transitions shared by the durable owner.

use std::time::Duration;

use codex_hepta_types::Digest32;
use sqlx::Sqlite;
use sqlx::Transaction;

use super::load_operation_tx;
use super::load_outbox_tx;
use super::next_revision;
use super::require_current_lease;
use super::sqlx_error;
use super::to_i64;
use crate::DispatchClaim;
use crate::DurableOperationError;
use crate::DurableOperationRecord;
use crate::DurableOperationState;
use crate::DurableOutboxState;
use crate::MAX_DURABLE_LEASE_MS;

pub(super) async fn record_dispatch_tx(
    tx: &mut Transaction<'_, Sqlite>,
    claim: &DispatchClaim,
    dispatch_digest: Digest32,
    now: i64,
) -> Result<DurableOperationRecord, DurableOperationError> {
    if dispatch_digest.is_zero() {
        return Err(DurableOperationError::Invalid("dispatch digest"));
    }
    require_current_lease(tx, claim, now).await?;
    let operation = load_operation_tx(tx, &claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    if operation.state == DurableOperationState::Dispatched
        && operation.dispatch_digest == Some(dispatch_digest)
    {
        return Ok(operation);
    }
    if operation.state != DurableOperationState::Dispatching {
        return Err(DurableOperationError::InvalidTransition {
            from: operation.state,
            to: "dispatched",
        });
    }
    let revision = next_revision(operation.revision)?;
    sqlx::query(
        "UPDATE operation_ledger SET state = 'dispatched', dispatch_digest = ?,
         revision = ?, updated_at_ms = ? WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(dispatch_digest.as_array().as_slice())
    .bind(to_i64(revision)?)
    .bind(now)
    .bind(claim.intent.scope_id.as_str())
    .bind(claim.intent.operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    let operation = load_operation_tx(tx, &claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    Ok(operation)
}

pub(super) async fn acknowledge_outbox_tx(
    tx: &mut Transaction<'_, Sqlite>,
    claim: &DispatchClaim,
    acknowledgement_digest: Digest32,
    now: i64,
) -> Result<(), DurableOperationError> {
    if acknowledgement_digest.is_zero() {
        return Err(DurableOperationError::Invalid("acknowledgement digest"));
    }
    let status = load_outbox_tx(
        tx,
        &claim.intent.destination,
        &claim.intent.scope_id,
        &claim.intent.operation_id,
    )
    .await?
    .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    if status.state == DurableOutboxState::Acknowledged {
        if status.acknowledgement_digest == Some(acknowledgement_digest) {
            return Ok(());
        }
        return Err(DurableOperationError::Conflict(
            claim.intent.operation_id.clone(),
        ));
    }
    require_current_lease(tx, claim, now).await?;
    let operation = load_operation_tx(tx, &claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    if operation.state != DurableOperationState::Dispatched {
        return Err(DurableOperationError::InvalidTransition {
            from: operation.state,
            to: "outbox_acknowledged",
        });
    }
    let fence = status
        .fence
        .checked_add(1)
        .ok_or(DurableOperationError::Capacity)?;
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'acked', fence = ?, worker_id = NULL,
         lease_until_ms = NULL, acknowledgement_digest = ?, updated_at_ms = ?, terminal_at_ms = ?
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(to_i64(fence)?)
    .bind(acknowledgement_digest.as_array().as_slice())
    .bind(now)
    .bind(now)
    .bind(claim.intent.destination.as_str())
    .bind(claim.intent.scope_id.as_str())
    .bind(claim.intent.operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    Ok(())
}

pub(super) async fn mark_indeterminate_tx(
    tx: &mut Transaction<'_, Sqlite>,
    claim: &DispatchClaim,
    reason_digest: Digest32,
    now: i64,
) -> Result<DurableOperationRecord, DurableOperationError> {
    if reason_digest.is_zero() {
        return Err(DurableOperationError::Invalid("indeterminate digest"));
    }
    let operation = load_operation_tx(tx, &claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    if operation.state == DurableOperationState::Indeterminate
        && operation.indeterminate_digest == Some(reason_digest)
    {
        return Ok(operation);
    }
    require_current_lease(tx, claim, now).await?;
    if !matches!(
        operation.state,
        DurableOperationState::Dispatching | DurableOperationState::Dispatched
    ) {
        return Err(DurableOperationError::InvalidTransition {
            from: operation.state,
            to: "indeterminate",
        });
    }
    let revision = next_revision(operation.revision)?;
    let status = load_outbox_tx(
        tx,
        &claim.intent.destination,
        &claim.intent.scope_id,
        &claim.intent.operation_id,
    )
    .await?
    .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    let fence = status
        .fence
        .checked_add(1)
        .ok_or(DurableOperationError::Capacity)?;
    sqlx::query(
        "UPDATE operation_ledger SET state = 'indeterminate', indeterminate_digest = ?,
         revision = ?, updated_at_ms = ? WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(reason_digest.as_array().as_slice())
    .bind(to_i64(revision)?)
    .bind(now)
    .bind(claim.intent.scope_id.as_str())
    .bind(claim.intent.operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'indeterminate', fence = ?, worker_id = NULL,
         lease_until_ms = NULL, updated_at_ms = ?, terminal_at_ms = ?
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(to_i64(fence)?)
    .bind(now)
    .bind(now)
    .bind(claim.intent.destination.as_str())
    .bind(claim.intent.scope_id.as_str())
    .bind(claim.intent.operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    let operation = load_operation_tx(tx, &claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    Ok(operation)
}

pub(super) async fn release_not_dispatched_tx(
    tx: &mut Transaction<'_, Sqlite>,
    claim: &DispatchClaim,
    reason_digest: Digest32,
    retry_after: Duration,
    now: i64,
) -> Result<(), DurableOperationError> {
    if reason_digest.is_zero() {
        return Err(DurableOperationError::Invalid(
            "not-dispatched reason digest",
        ));
    }
    let retry_ms = u64::try_from(retry_after.as_millis())
        .map_err(|_| DurableOperationError::Invalid("retry duration"))?;
    if retry_ms > MAX_DURABLE_LEASE_MS {
        return Err(DurableOperationError::Invalid("retry duration"));
    }
    let next_eligible = now
        .checked_add(i64::try_from(retry_ms).map_err(|_| DurableOperationError::Capacity)?)
        .ok_or(DurableOperationError::Capacity)?;
    require_current_lease(tx, claim, now).await?;
    let operation = load_operation_tx(tx, &claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    if operation.state != DurableOperationState::Dispatching {
        return Err(DurableOperationError::InvalidTransition {
            from: operation.state,
            to: "prepared",
        });
    }
    let revision = next_revision(operation.revision)?;
    let status = load_outbox_tx(
        tx,
        &claim.intent.destination,
        &claim.intent.scope_id,
        &claim.intent.operation_id,
    )
    .await?
    .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    let fence = status
        .fence
        .checked_add(1)
        .ok_or(DurableOperationError::Capacity)?;
    sqlx::query(
        "UPDATE operation_ledger SET state = 'prepared', authority_epoch = NULL,
         authority_digest = NULL, dispatch_digest = NULL, indeterminate_digest = NULL,
         revision = ?, writer_fence = ?, updated_at_ms = ?
         WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(to_i64(revision)?)
    .bind(to_i64(fence)?)
    .bind(now)
    .bind(claim.intent.scope_id.as_str())
    .bind(claim.intent.operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'queued', fence = ?, worker_id = NULL,
         lease_until_ms = NULL, next_eligible_at_ms = ?, updated_at_ms = ?
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(to_i64(fence)?)
    .bind(next_eligible)
    .bind(now)
    .bind(claim.intent.destination.as_str())
    .bind(claim.intent.scope_id.as_str())
    .bind(claim.intent.operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    Ok(())
}
