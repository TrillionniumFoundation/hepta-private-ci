//! Managed internal destination entry. Its effect is an atomic mutation of the
//! SAME installed store generation, not an external future under a second lock.

use super::*;
use crate::CognitiveSourceOutboxTarget;
use crate::production_cognitive_source_target::CognitiveSourceWriteTransaction;

pub(super) struct BoundCognitiveDispatch<'a> {
    pub(super) target: &'a CognitiveSourceOutboxTarget,
    pub(super) final_use: &'a FinalUseAuthority,
    pub(super) signed: &'a SignedFinalUseGrant,
    pub(super) expected: &'a FinalUseBinding,
    pub(super) receipt: &'a ProductionQueuedReceipt,
    pub(super) request: &'a ProductionDispatchRequest,
    pub(super) entered: &'a DurableDispatchClaim,
    pub(super) dispatch_event_id: &'a str,
}

impl ProductionDurableWriter {
    pub(super) async fn dispatch_bound_cognitive_entry(
        &self,
        input: BoundCognitiveDispatch<'_>,
    ) -> Result<ProductionTargetOutcome, ProductionWriterError> {
        let BoundCognitiveDispatch {
            target,
            final_use: authority,
            signed,
            expected: binding,
            receipt,
            request,
            entered,
            dispatch_event_id,
        } = input;
        // Path/owner equality alone does not identify the installed pool gate.
        target.protected_entry().require_compatible(
            &self.store,
            &request.operation_destination_id,
            &request.topic,
        )?;
        let mut write = CognitiveSourceWriteTransaction::begin(&self.store)
            .await
            .map_err(ProductionWriterError::Durability)?;
        let checked = async {
            operation_claims::require_entered_transaction(
                &mut write.transaction,
                &self.store,
                entered,
            )
            .await?;
            self.lease
                .require_dispatch_entry_transaction(
                    &mut write.transaction,
                    &request.occurrence_key,
                    dispatch_event_id,
                    &request.operation_digest,
                )
                .await?;
            self.effect_entry_live_check(entered)
        }
        .await;
        if let Err(error) = checked {
            write
                .settle(/*commit*/ false)
                .await
                .map_err(ProductionWriterError::Durability)?;
            return Err(error);
        }
        // BeginWrites has acknowledged Dirty under THIS transaction. Publishing
        // Current here would close commits and holding another barrier would
        // self-deadlock. Claim once, retaining the opaque token until the actual
        // SQL settlement entry. Staged destination rows are not yet visible.
        let token = match FinalUseAuthority::claim(authority, signed, binding) {
            Ok(token) => token,
            Err(error) => {
                write
                    .settle(/*commit*/ false)
                    .await
                    .map_err(ProductionWriterError::Durability)?;
                return self
                    .reject_cognitive_entry(
                        receipt,
                        request,
                        entered,
                        dispatch_event_id,
                        error,
                        "claim",
                    )
                    .await;
            }
        };
        let result = target
            .apply_transaction(&mut write.transaction, request)
            .await;
        #[cfg(all(test, unix))]
        if let Ok(pause) = BEFORE_COGNITIVE_SETTLEMENT.try_with(Arc::clone) {
            pause.reached.notify_one();
            pause.resume.notified().await;
        }
        // All destination writes remain private to this transaction. A revoked,
        // expired or fenced owner rolls them back instead of publishing a row.
        if let Err(error) = self.effect_entry_live_check(entered) {
            write
                .settle(/*commit*/ false)
                .await
                .map_err(ProductionWriterError::Durability)?;
            return Err(error);
        }
        // Keep the original once-claimed token until all asynchronous staging
        // has finished. This existing authority API revalidates grant/head/time
        // at entry and retains its revocation fence across REAL SQL settlement.
        // The Option is borrowed, not moved into a possibly uncalled closure:
        // entry rejection must retain the transaction for an acknowledged rollback.
        let mut pending = Some(write);
        let pending_transaction = &mut pending;
        let settled = FinalUseAuthority::with_verified_use_async(
            authority,
            token,
            binding,
            move || async move {
                let write = pending_transaction.take().ok_or_else(|| {
                    ProductionWriterError::Durability(
                        "cognitive settlement transaction was already consumed".to_string(),
                    )
                })?;
                #[cfg(all(test, unix))]
                if let Ok(pause) = DURING_COGNITIVE_SETTLEMENT.try_with(Arc::clone) {
                    pause.reached.notify_one();
                    pause.resume.notified().await;
                }
                // The final-use guard does not replace the independent live
                // operation/owner check or the irreversible SQLite commit gate.
                if let Err(error) = self.effect_entry_live_check(entered) {
                    write
                        .settle(/*commit*/ false)
                        .await
                        .map_err(ProductionWriterError::Durability)?;
                    return Err(error);
                }
                write
                    .settle(result.commit)
                    .await
                    .map_err(ProductionWriterError::Durability)?;
                Ok(result.outcome)
            },
        )
        .await;
        match settled {
            Ok(result) => result,
            Err(error) => {
                let write = pending.take().ok_or_else(|| {
                    ProductionWriterError::Durability(
                        "rejected cognitive entry lost its unsettled transaction".to_string(),
                    )
                })?;
                write
                    .settle(/*commit*/ false)
                    .await
                    .map_err(ProductionWriterError::Durability)?;
                self.reject_cognitive_entry(
                    receipt,
                    request,
                    entered,
                    dispatch_event_id,
                    error,
                    "settlement entry",
                )
                .await
            }
        }
    }

    async fn reject_cognitive_entry(
        &self,
        receipt: &ProductionQueuedReceipt,
        request: &ProductionDispatchRequest,
        entered: &DurableDispatchClaim,
        dispatch_event_id: &str,
        error: FinalUseError,
        stage: &str,
    ) -> Result<ProductionTargetOutcome, ProductionWriterError> {
        // Only the original FinalUse error after a completed SQL rollback may
        // produce the existing non-entry rejection. An owner/SQL/cancel error
        // never comes here and leaves the durable entered claim Indeterminate.
        if self
            .settle_pre_dispatch_rejection(
                request,
                dispatch_event_id,
                receipt.inherited_from_generation.is_some(),
                format!("final-use {stage} rejected: {error}"),
            )
            .await
            .is_ok()
        {
            let _ =
                operation_claims::mark_settled(&self.store, entered, now_unix_ms().unwrap_or(1))
                    .await;
        }
        Err(ProductionWriterError::FinalUse(error))
    }
}

#[cfg(all(test, unix))]
pub(super) struct CognitiveEntryTestPause {
    pub(super) reached: tokio::sync::Notify,
    pub(super) resume: tokio::sync::Notify,
}

#[cfg(all(test, unix))]
tokio::task_local! {
    pub(super) static BEFORE_COGNITIVE_SETTLEMENT: Arc<CognitiveEntryTestPause>;
    pub(super) static DURING_COGNITIVE_SETTLEMENT: Arc<CognitiveEntryTestPause>;
}
