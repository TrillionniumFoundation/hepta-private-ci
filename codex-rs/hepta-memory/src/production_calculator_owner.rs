//! Calculator receipt retirement belongs to the original recovered source writer.
//! Reuses its immutable outbox and event chain; no additional ledger or signer.

use super::*;
use crate::production_calculator::CalculatorTerminalReceipt;

#[cfg(test)]
tokio::task_local! {
    pub(super) static CALCULATOR_RETIREMENT_SQL_SETTLEMENT_PAUSE:
        (Arc<tokio::sync::Notify>, Arc<tokio::sync::Notify>);
}

/// Non-serializable evidence created only by the original writer when FinalUse
/// rejects synchronously before the target is entered. This is not an
/// application receipt and cannot be supplied by a target or public caller.
pub(crate) struct CalculatorPreDispatchRejection {
    request: ProductionDispatchRequest,
    dispatch_event_id: String,
    reason: String,
}

impl CalculatorPreDispatchRejection {
    pub(super) fn at_rejected_entry(
        request: &ProductionDispatchRequest,
        dispatch_event_id: &str,
        reason: String,
    ) -> Self {
        Self {
            request: request.clone(),
            dispatch_event_id: dispatch_event_id.to_string(),
            reason,
        }
    }

    pub(crate) fn parts(&self) -> (&ProductionDispatchRequest, &str, &str) {
        (&self.request, &self.dispatch_event_id, &self.reason)
    }
}

/// Borrowed, non-serializable permission to discard one exact application
/// receipt. Only a live original writer can construct this after verifying the
/// existing durable terminal event and its immutable operation binding.
pub struct CalculatorRetirementPermit {
    request: ProductionDispatchRequest,
    receipt: String,
}

impl CalculatorRetirementPermit {
    pub(crate) fn request(&self) -> &ProductionDispatchRequest {
        &self.request
    }
    pub(crate) fn receipt(&self) -> &str {
        &self.receipt
    }
}

impl ProductionDurableWriter {
    /// Read an exact application receipt from this original writer's existing
    /// terminal event. This creates no permit, event, dispatch, or retirement.
    /// A source-side refusal without an application receipt returns `None`.
    pub async fn retained_calculator_terminal_receipt(
        &self,
        operation_id: &str,
    ) -> Result<Option<String>, ProductionWriterError> {
        let Some((request, expected, receipt)) = self
            .retained_application_terminal_observation(
                operation_id,
                crate::CALCULATOR_EVALUATE_TOPIC_V1,
            )
            .await?
        else {
            return Ok(None);
        };
        let checked = CalculatorTerminalReceipt::from_json(&request.payload_json, &receipt)
            .map_err(ProductionWriterError::Invalid)?;
        if checked.outcome() != expected {
            return Err(ProductionWriterError::Invalid(
                "terminal disposition mismatch".to_string(),
            ));
        }
        Ok(Some(receipt))
    }

    pub(super) async fn settle_calculator_terminal(
        &self,
        request: &ProductionDispatchRequest,
        evidence: &str,
        expected: LocalReconcileOutcome,
    ) -> Result<ProductionOutcomeReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        if request.topic != crate::CALCULATOR_EVALUATE_TOPIC_V1 {
            return Err(ProductionWriterError::Invalid(
                "Calculator evidence targets another topic".to_string(),
            ));
        }
        let receipt = CalculatorTerminalReceipt::from_json(&request.payload_json, evidence)
            .map_err(ProductionWriterError::Invalid)?;
        if receipt.outcome() != expected {
            return Err(ProductionWriterError::Invalid(
                "Calculator disposition differs from terminal evidence".to_string(),
            ));
        }
        let observation = match expected {
            LocalReconcileOutcome::Committed => TerminalObservation::Committed {
                receipt: receipt.as_str(),
            },
            LocalReconcileOutcome::Rejected => TerminalObservation::NotApplied {
                reason: receipt.as_str(),
            },
            LocalReconcileOutcome::StillIndeterminate => {
                return Err(ProductionWriterError::Invalid(
                    "Calculator terminal evidence is not an unknown observation".to_string(),
                ));
            }
        };
        let (_, payload) = terminal_journal::encode_terminal_observation(request, observation)?;
        Ok(self
            .lease
            .reconcile_calculator_terminal(&request.occurrence_key, &receipt, &payload)
            .await?
            .into())
    }

    /// Retry only receipt retirement, never application dispatch. Failure does
    /// not undo a durable source result; the application keeps its pending
    /// receipt until it accepts this exact ACK. A lost ACK is safely repeatable.
    pub async fn retire_calculator_receipt<T: FinalUseProductionOutboxTarget + ?Sized>(
        &self,
        target: &T,
        operation_id: &str,
    ) -> Result<(), ProductionWriterError> {
        self.verify_authority().await?;
        self.lease.verify_current().await?;
        let mut request = self
            .reconciliation_request(operation_id, target.destination_id())
            .await?;
        if request.topic != crate::CALCULATOR_EVALUATE_TOPIC_V1 {
            return Err(ProductionWriterError::Invalid(
                "Calculator retirement targets another topic".to_string(),
            ));
        }
        if !self.store.commit_gate.is_managed() {
            return self
                .retire_unmanaged_calculator_receipt(target, request)
                .await;
        }
        // Hold the original lock-only BEGIN IMMEDIATE through publication and
        // the synchronous, typed metadata ACK. Never upgrade it to a writer.
        let attempt = self.store.commit_gate.transition_attempt();
        let mut acquisition = Box::pin(self.store.begin_checkpoint_barrier());
        let acquisition_attempt = attempt;
        let mut transaction = acquisition
            .as_mut()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        drop(acquisition);
        let settlement = acquisition_attempt;
        let retired = async {
            self.lease
                .verify_current_in_transaction(&mut transaction)
                .await?;
            let (kind, receipt, digest): (String, String, String) = sqlx::query_as(
                "SELECT e.event_kind, e.payload_json, e.payload_sha256
                 FROM cognitive_local_events e
                 JOIN cognitive_operation_ledger o
                   ON o.lease_id = e.lease_id AND o.operation_id = e.occurrence_key
                 WHERE e.lease_id = ? AND e.occurrence_key = ?
                   AND o.destination_id = ? AND o.semantic_sha256 = ? AND o.payload_sha256 = ?
                   AND e.event_kind = 'reconcile_committed'
                 ORDER BY e.event_sequence DESC LIMIT 1",
            )
            .bind(self.lease_id())
            .bind(operation_id)
            .bind(request.operation_destination_id.as_str())
            .bind(request.operation_semantic_sha256.as_str())
            .bind(request.payload_sha256.as_str())
            .fetch_optional(&mut *transaction)
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?
            .ok_or_else(|| {
                ProductionWriterError::Invalid("Calculator terminal event is absent".to_string())
            })?;
            if kind != "reconcile_committed"
                || Sha256Digest::for_bytes(receipt.as_bytes()).as_str() != digest
            {
                return Err(ProductionWriterError::Invalid(
                    "Calculator terminal receipt is not durably committed".to_string(),
                ));
            }
            let receipt = if terminal_journal::is_typed_terminal_observation(&receipt)? {
                let retained =
                    terminal_journal::committed_terminal_observation(&request, &receipt)?;
                request.operation_digest = retained.operation_digest;
                retained.receipt
            } else {
                receipt
            };
            let checked = CalculatorTerminalReceipt::from_json(&request.payload_json, &receipt)
                .map_err(ProductionWriterError::Invalid)?;
            if checked.outcome() != LocalReconcileOutcome::Committed {
                return Err(ProductionWriterError::Invalid(
                    "Calculator terminal event is not applied".to_string(),
                ));
            }
            let already_recorded = self
                .lease
                .retained_application_retirement_ack_transaction(
                    &mut transaction,
                    operation_id,
                    &request.topic,
                )
                .await?
                .is_some();
            self.acknowledge_bound_owner_transaction(&mut transaction)
                .await?;
            let permit = CalculatorRetirementPermit { request, receipt };
            self.retirement_live_check()?;
            let acknowledgement = target
                .retire_calculator_receipt(&permit)
                .map_err(ProductionWriterError::Durability)?;
            acknowledgement.matches(permit.request(), permit.receipt())?;
            Ok::<_, ProductionWriterError>((acknowledgement, already_recorded))
        }
        .await;
        #[cfg(test)]
        if retired.is_ok()
            && let Ok((arrived, release)) =
                CALCULATOR_RETIREMENT_SQL_SETTLEMENT_PAUSE.try_with(Clone::clone)
        {
            arrived.notify_one();
            release.notified().await;
        }
        // A known publication or target error still requires actual rollback.
        // Cancellation at any await fences before SQLite queues its rollback.
        let mut pending = Box::pin(transaction.rollback());
        let rollback_attempt = settlement;
        pending
            .as_mut()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        rollback_attempt.acknowledge();
        let (acknowledgement, already_recorded) = retired?;
        self.finish_application_retirement(&acknowledgement, already_recorded)
            .await
    }

    async fn retire_unmanaged_calculator_receipt<T: FinalUseProductionOutboxTarget + ?Sized>(
        &self,
        target: &T,
        mut request: ProductionDispatchRequest,
    ) -> Result<(), ProductionWriterError> {
        // Compatibility stores have no protected coordinator. They still use
        // the exact typed application ACK and original durable event journal;
        // this path never claims a protected Current observation.
        let operation_id = &request.occurrence_key;
        let mut transaction = self
            .store
            .observation_pool()
            .begin()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        self.lease
            .verify_current_in_transaction(&mut transaction)
            .await?;
        let (kind, receipt, digest): (String, String, String) = sqlx::query_as(
            "SELECT e.event_kind, e.payload_json, e.payload_sha256
             FROM cognitive_local_events e
             JOIN cognitive_operation_ledger o
               ON o.lease_id = e.lease_id AND o.operation_id = e.occurrence_key
             WHERE e.lease_id = ? AND e.occurrence_key = ?
               AND o.destination_id = ? AND o.semantic_sha256 = ? AND o.payload_sha256 = ?
               AND e.event_kind = 'reconcile_committed'
             ORDER BY e.event_sequence DESC LIMIT 1",
        )
        .bind(self.lease_id())
        .bind(operation_id)
        .bind(request.operation_destination_id.as_str())
        .bind(request.operation_semantic_sha256.as_str())
        .bind(request.payload_sha256.as_str())
        .fetch_optional(&mut *transaction)
        .await
        .map_err(|error| ProductionWriterError::Durability(error.to_string()))?
        .ok_or_else(|| {
            ProductionWriterError::Invalid("Calculator terminal event is absent".to_string())
        })?;
        if kind != "reconcile_committed"
            || Sha256Digest::for_bytes(receipt.as_bytes()).as_str() != digest
        {
            return Err(ProductionWriterError::Invalid(
                "Calculator terminal receipt is not durably committed".to_string(),
            ));
        }
        let receipt = if terminal_journal::is_typed_terminal_observation(&receipt)? {
            let retained = terminal_journal::committed_terminal_observation(&request, &receipt)?;
            request.operation_digest = retained.operation_digest;
            retained.receipt
        } else {
            receipt
        };
        if CalculatorTerminalReceipt::from_json(&request.payload_json, &receipt)
            .map_err(ProductionWriterError::Invalid)?
            .outcome()
            != LocalReconcileOutcome::Committed
        {
            return Err(ProductionWriterError::Invalid(
                "Calculator terminal receipt is not durably committed".to_string(),
            ));
        }
        let already_recorded = self
            .lease
            .retained_application_retirement_ack_transaction(
                &mut transaction,
                operation_id,
                crate::CALCULATOR_EVALUATE_TOPIC_V1,
            )
            .await?
            .is_some();
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        self.verify_current_authority().await?;
        let permit = CalculatorRetirementPermit { request, receipt };
        self.retirement_live_check()?;
        let acknowledgement = target
            .retire_calculator_receipt(&permit)
            .map_err(ProductionWriterError::Durability)?;
        acknowledgement.matches(permit.request(), permit.receipt())?;
        if !already_recorded {
            self.lease
                .record_application_retirement_ack(&acknowledgement, || {
                    self.retirement_live_check()
                        .map_err(|error| error.to_string())
                })
                .await?;
        }
        self.retirement_live_check()
    }

    pub(super) async fn retry_calculator_retirement<T: FinalUseProductionOutboxTarget + ?Sized>(
        &self,
        target: &T,
    ) -> Result<(), ProductionWriterError> {
        if !target.destination_id().starts_with("trill.calculator:") {
            return Ok(());
        }
        // Capacity is one at the application. Its only potentially pending
        // applied receipt is therefore the latest committed operation for this
        // exact incarnation. Older source receipts remain in the same journal.
        let latest: Option<String> = sqlx::query_scalar(
            "SELECT e.occurrence_key FROM cognitive_local_events e
             JOIN cognitive_operation_ledger o ON o.lease_id = e.lease_id AND o.operation_id = e.occurrence_key
             JOIN cognitive_local_outbox b ON b.lease_id = e.lease_id AND b.occurrence_key = e.occurrence_key
             WHERE e.lease_id = ? AND o.destination_id = ? AND b.topic = ?
               AND e.event_kind = 'reconcile_committed'
             ORDER BY e.event_sequence DESC LIMIT 1",
        ).bind(self.lease_id()).bind(target.destination_id()).bind(crate::CALCULATOR_EVALUATE_TOPIC_V1)
            .fetch_optional(self.store.observation_pool()).await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        if let Some(operation_id) = latest {
            self.retire_calculator_receipt(target, &operation_id)
                .await?;
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "production_calculator_owner_tests.rs"]
mod tests;
