use sqlx::Row;

use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityStore;
use crate::AuthBusOperationalSnapshot;
use crate::authority_store::storage;
use crate::authority_store::u64_bytes;

impl AuthBusAuthorityStore {
    pub(crate) async fn maintenance_snapshot(
        &self,
        expiry_cutoff_ms: u64,
    ) -> Result<AuthBusOperationalSnapshot, AuthBusAuthorityError> {
        let mut tx = self.pool.begin().await.map_err(storage)?;
        let checkpoint_generation = required_blob_u64(
            sqlx::query_scalar::<_, Option<Vec<u8>>>(
                "SELECT generation FROM authbus_authority_checkpoint WHERE singleton = 1",
            )
            .fetch_one(&mut *tx)
            .await
            .map_err(storage)?,
            "missing authority checkpoint generation",
        )?;
        let checkpoint_dirty: i64 = sqlx::query_scalar(
            "SELECT dirty FROM authbus_authority_checkpoint_dirty WHERE singleton = 1",
        )
        .fetch_one(&mut *tx)
        .await
        .map_err(storage)?;
        let recovery_required: i64 = sqlx::query_scalar(
            "SELECT recovery_required FROM authbus_recovery_state WHERE singleton = 1",
        )
        .fetch_one(&mut *tx)
        .await
        .map_err(storage)?;
        let active_reservations = count(
            sqlx::query_scalar::<_, i64>(
                "SELECT COUNT(*) FROM authbus_quota_reservation
                 WHERE state IN ('held','dispatch_attempted','indeterminate')",
            )
            .fetch_one(&mut *tx)
            .await
            .map_err(storage)?,
        )?;
        let expired_active_reservations = count(
            sqlx::query_scalar::<_, i64>(
                "SELECT COUNT(*) FROM authbus_quota_reservation
                 WHERE state IN ('held','dispatch_attempted') AND expires_at_ms <= ?",
            )
            .bind(u64_bytes(expiry_cutoff_ms).as_slice())
            .fetch_one(&mut *tx)
            .await
            .map_err(storage)?,
        )?;
        let indeterminate_reservations = count(
            sqlx::query_scalar::<_, i64>(
                "SELECT COUNT(*) FROM authbus_quota_reservation WHERE state = 'indeterminate'",
            )
            .fetch_one(&mut *tx)
            .await
            .map_err(storage)?,
        )?;
        let oldest_created = sqlx::query_scalar::<_, Option<Vec<u8>>>(
            "SELECT MIN(created_at_ms) FROM authbus_quota_reservation
             WHERE state IN ('held','dispatch_attempted','indeterminate')",
        )
        .fetch_one(&mut *tx)
        .await
        .map_err(storage)?
        .map(|value| blob_u64(&value, "invalid reservation creation time"))
        .transpose()?;
        let oldest_active_reservation_age_ms = oldest_created
            .map(|created| expiry_cutoff_ms.saturating_sub(created))
            .unwrap_or(/*default*/ 0);
        let mut quota_available = 0_u64;
        let mut quota_reserved = 0_u64;
        let mut quota_consumed = 0_u64;
        for row in sqlx::query(
            "SELECT available, reserved, consumed FROM authbus_quota_registry ORDER BY quota_key",
        )
        .fetch_all(&mut *tx)
        .await
        .map_err(storage)?
        {
            quota_available = checked_sum(
                quota_available,
                blob_u64(
                    &row.try_get::<Vec<u8>, _>("available").map_err(storage)?,
                    "invalid available quota",
                )?,
            )?;
            quota_reserved = checked_sum(
                quota_reserved,
                blob_u64(
                    &row.try_get::<Vec<u8>, _>("reserved").map_err(storage)?,
                    "invalid reserved quota",
                )?,
            )?;
            quota_consumed = checked_sum(
                quota_consumed,
                blob_u64(
                    &row.try_get::<Vec<u8>, _>("consumed").map_err(storage)?,
                    "invalid consumed quota",
                )?,
            )?;
        }
        let quota_endowment = checked_sum(
            checked_sum(quota_available, quota_reserved)?,
            quota_consumed,
        )?;
        let quota_used = checked_sum(quota_reserved, quota_consumed)?;
        let quota_utilization_basis_points = if quota_endowment == 0 {
            0
        } else {
            u64::try_from((u128::from(quota_used) * 10_000) / u128::from(quota_endowment))
                .map_err(|_| AuthBusAuthorityError::CapacityExceeded)?
        };
        let mut active_issuer_epochs = 0_u64;
        let mut revoked_issuer_epochs = 0_u64;
        let mut retired_issuer_epochs = 0_u64;
        for row in sqlx::query(
            "SELECT state, COUNT(*) AS count FROM authbus_issuer_registry GROUP BY state",
        )
        .fetch_all(&mut *tx)
        .await
        .map_err(storage)?
        {
            let state: String = row.try_get("state").map_err(storage)?;
            let value = count(row.try_get::<i64, _>("count").map_err(storage)?)?;
            match state.as_str() {
                "active" => active_issuer_epochs = value,
                "revoked" => revoked_issuer_epochs = value,
                "retired" => retired_issuer_epochs = value,
                _ => {
                    return Err(AuthBusAuthorityError::CorruptState(
                        "invalid issuer lifecycle state",
                    ));
                }
            }
        }
        tx.commit().await.map_err(storage)?;
        Ok(AuthBusOperationalSnapshot {
            observed_at_ms: expiry_cutoff_ms,
            checkpoint_generation,
            checkpoint_dirty: checkpoint_dirty != 0,
            recovery_required: recovery_required != 0,
            active_reservations,
            expired_active_reservations,
            indeterminate_reservations,
            oldest_active_reservation_age_ms,
            quota_available,
            quota_reserved,
            quota_consumed,
            quota_utilization_basis_points,
            active_issuer_epochs,
            revoked_issuer_epochs,
            retired_issuer_epochs,
        })
    }
}

fn count(value: i64) -> Result<u64, AuthBusAuthorityError> {
    u64::try_from(value).map_err(|_| AuthBusAuthorityError::CorruptState("negative row count"))
}

fn checked_sum(left: u64, right: u64) -> Result<u64, AuthBusAuthorityError> {
    left.checked_add(right)
        .ok_or(AuthBusAuthorityError::CapacityExceeded)
}

fn required_blob_u64(
    value: Option<Vec<u8>>,
    missing: &'static str,
) -> Result<u64, AuthBusAuthorityError> {
    blob_u64(
        &value.ok_or(AuthBusAuthorityError::CorruptState(missing))?,
        missing,
    )
}

fn blob_u64(value: &[u8], invalid: &'static str) -> Result<u64, AuthBusAuthorityError> {
    let bytes: [u8; 8] = value
        .try_into()
        .map_err(|_| AuthBusAuthorityError::CorruptState(invalid))?;
    Ok(u64::from_be_bytes(bytes))
}
