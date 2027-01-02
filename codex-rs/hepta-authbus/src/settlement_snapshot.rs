//! Read-only quota settlement evidence from one authority database snapshot.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::StableId;
use sqlx::Sqlite;
use sqlx::Transaction;

use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityStore;
use crate::QuotaReservation;
use crate::QuotaSnapshot;
use crate::authority_store::storage;
use crate::quota_store::load_quota;
use crate::quota_store::load_reservation_by_operation;

/// Original reservation and its quota registry row from the same read transaction.
///
/// All reservation states and optional settlement fields are retained. Missing or
/// pending evidence is not zero cost. The reservation's period is historical;
/// the quota's period and totals may have advanced since that operation settled.
/// The quota unit is immutable for its key, but is not inherently currency or
/// model usage. This observation grants no authority and proves no model cohort
/// completeness, price conversion, current authorization or external payment.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OperationSettlementSnapshot {
    pub reservation: QuotaReservation,
    pub quota: QuotaSnapshot,
    pub authority: AuthorityPosture,
}

impl AuthBusAuthorityStore {
    /// Observe one live or archived operation without renewing or settling it.
    ///
    /// The registry key is taken from the stored reservation, never from a
    /// separately supplied unit or quota. A missing operation returns None;
    /// storage/decoding errors remain errors. This does not advance trusted time,
    /// reconcile recovery, refresh an external checkpoint or authorize dispatch.
    pub async fn operation_settlement_snapshot(
        &self,
        operation_id: &StableId,
    ) -> Result<Option<OperationSettlementSnapshot>, AuthBusAuthorityError> {
        let mut tx = self.pool.begin().await.map_err(storage)?;
        let snapshot = read_snapshot(&mut tx, operation_id).await?;
        tx.commit().await.map_err(storage)?;
        Ok(snapshot)
    }
}

pub(crate) async fn read_snapshot(
    tx: &mut Transaction<'_, Sqlite>,
    operation_id: &StableId,
) -> Result<Option<OperationSettlementSnapshot>, AuthBusAuthorityError> {
    let Some(reservation) = load_reservation_by_operation(tx, operation_id).await? else {
        return Ok(None);
    };
    let quota = load_quota(tx, &reservation.quota_key).await?;
    if reservation.operation_id != *operation_id
        || reservation.quota_key != quota.quota_key
        || reservation.principal != quota.principal
    {
        return Err(AuthBusAuthorityError::CorruptState(
            "operation settlement snapshot identity mismatch",
        ));
    }
    Ok(Some(OperationSettlementSnapshot {
        reservation,
        quota,
        authority: AuthorityPosture::DENY_ALL,
    }))
}
