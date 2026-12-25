//! Final dispatch admission and result transitions under one SQLite writer.
//!
//! The earlier committed dispatching row remains the crash boundary. The
//! transaction fences competing lease/recovery writers through the bounded
//! synchronous local effect entry and its result write.

use std::sync::Arc;
use std::time::Duration;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_types::Digest32;

use super::ACK_LOST_DIGEST_DOMAIN;
use super::AUTHORITY_REJECTED_DIGEST_DOMAIN;
use super::StandaloneAuthorizedDispatch;
use super::acknowledge_outbox_tx;
use super::ensure_clock_not_behind;
use super::load_operation_tx;
use super::mark_indeterminate_tx;
use super::now_millis;
use super::record_dispatch_tx;
use super::release_not_dispatched_tx;
use super::require_current_lease;
use super::sqlx_error;
use super::to_u64;
use super::validate_claim_snapshot;
use super::validated_retry_ms;
use crate::DispatchEffect;
use crate::DurableOperationError;
use crate::DurableOperationState;
use crate::StandaloneSqliteOperationIntentV1 as OperationIntentV1;
use crate::StandaloneSqliteOperationStore;

impl StandaloneSqliteOperationStore {
    pub(super) async fn execute_authorized_in_transaction<T>(
        &self,
        mut authorized: StandaloneAuthorizedDispatch,
        effect: impl FnOnce(&OperationIntentV1) -> DispatchEffect<T>,
    ) -> Result<T, DurableOperationError> {
        if !Arc::ptr_eq(&self.dispatch_owner, &authorized.dispatch_owner) {
            return Err(DurableOperationError::Invalid("dispatch source owner"));
        }
        let claim = authorized.claim.clone();
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let entry_now = now_millis()?;
        ensure_clock_not_behind(&mut tx, entry_now).await?;
        let status = require_current_lease(&mut tx, &claim, entry_now).await?;
        let operation =
            load_operation_tx(&mut tx, &claim.intent.scope_id, &claim.intent.operation_id)
                .await?
                .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
        if operation.intent != claim.intent || operation.writer_fence != claim.fence {
            return Err(DurableOperationError::StaleLease);
        }
        if operation.state != DurableOperationState::Dispatching {
            return Err(DurableOperationError::InvalidTransition {
                from: operation.state,
                to: "effect_entry",
            });
        }
        let token = authorized
            .token
            .take()
            .ok_or(DurableOperationError::Unavailable(
                "final-use token already consumed".to_owned(),
            ))?;
        let authority: &FinalUseAuthority = &authorized.authority;
        let entry = authority.with_dispatch_boundary(token, &authorized.binding, || {
            // All awaited reads and the FinalUse check precede this fresh
            // lease check. No await or writer handoff can intervene before
            // the synchronous adapter entry.
            let admitted_at = now_millis()?;
            if admitted_at < entry_now {
                return Err(DurableOperationError::ClockRollback);
            }
            validate_claim_snapshot(&status, &claim, admitted_at)?;
            if operation.updated_at_unix_ms > to_u64(admitted_at)? {
                return Err(DurableOperationError::ClockRollback);
            }
            Ok((admitted_at, effect(&operation.intent)))
        });
        let (admitted_at, observation) = match entry {
            Ok(entry) => entry?,
            Err(error) => {
                let rejected_at = now_millis()?;
                if rejected_at < entry_now {
                    return Err(DurableOperationError::ClockRollback);
                }
                require_current_lease(&mut tx, &claim, rejected_at).await?;
                let retry_ms = validated_retry_ms(
                    Digest32::of_bytes(AUTHORITY_REJECTED_DIGEST_DOMAIN),
                    Duration::ZERO,
                )?;
                release_not_dispatched_tx(&mut tx, &claim, retry_ms, rejected_at).await?;
                tx.commit().await.map_err(sqlx_error)?;
                return Err(DurableOperationError::Authority(error));
            }
        };
        // The lease authorizes entry, not completion. Keep its admitted clock
        // for result persistence while this same transaction still excludes
        // successor writers; post-entry expiry cannot erase an observed effect.
        let result = match observation {
            DispatchEffect::Dispatched {
                value,
                dispatch_digest,
                acknowledgement_digest,
            } => {
                if dispatch_digest.is_zero()
                    || acknowledgement_digest.is_some_and(Digest32::is_zero)
                {
                    mark_indeterminate_tx(
                        &mut tx,
                        &claim,
                        operation,
                        Digest32::of_bytes(ACK_LOST_DIGEST_DOMAIN),
                        admitted_at,
                    )
                    .await?;
                    Err(DurableOperationError::Invalid("dispatch evidence digest"))
                } else {
                    let dispatched =
                        record_dispatch_tx(&mut tx, &claim, dispatch_digest, admitted_at).await?;
                    if let Some(acknowledgement) = acknowledgement_digest {
                        acknowledge_outbox_tx(&mut tx, &claim, acknowledgement, admitted_at)
                            .await?;
                    } else {
                        mark_indeterminate_tx(
                            &mut tx,
                            &claim,
                            dispatched,
                            Digest32::of_bytes(ACK_LOST_DIGEST_DOMAIN),
                            admitted_at,
                        )
                        .await?;
                    }
                    Ok(value)
                }
            }
            DispatchEffect::NotDispatched {
                value,
                reason_digest,
                retry_after,
            } => {
                let retry_ms = validated_retry_ms(reason_digest, retry_after)?;
                release_not_dispatched_tx(&mut tx, &claim, retry_ms, admitted_at).await?;
                Ok(value)
            }
            DispatchEffect::Indeterminate {
                value,
                reason_digest,
            } => {
                mark_indeterminate_tx(&mut tx, &claim, operation, reason_digest, admitted_at)
                    .await?;
                Ok(value)
            }
        };
        tx.commit().await.map_err(sqlx_error)?;
        result
    }
}
