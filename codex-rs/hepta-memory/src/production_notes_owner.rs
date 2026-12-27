//! Notes receipt retirement belongs to the original recovered source writer.
//! Reuses its immutable outbox and event chain; no additional ledger or signer.

use super::*;
use crate::production_notes::NotesTerminalReceipt;

#[cfg(test)]
tokio::task_local! {
    pub(super) static NOTES_RETIREMENT_SQL_SETTLEMENT_PAUSE:
        (Arc<tokio::sync::Notify>, Arc<tokio::sync::Notify>);
}

/// Non-serializable evidence created only by the original writer when FinalUse
/// rejects synchronously before the target is entered. This is not an
/// application receipt and cannot be supplied by a target or public caller.
pub(crate) struct NotesPreDispatchRejection {
    request: ProductionDispatchRequest,
    dispatch_event_id: String,
    reason: String,
}

impl NotesPreDispatchRejection {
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

/// Non-serializable permission to discard one exact application
/// receipt. Only a live original writer can construct this after verifying the
/// existing durable terminal event and its immutable operation binding.
pub struct NotesRetirementPermit {
    request: ProductionDispatchRequest,
    receipt: String,
}

impl NotesRetirementPermit {
    pub(crate) fn request(&self) -> &ProductionDispatchRequest {
        &self.request
    }
    pub(crate) fn receipt(&self) -> &str {
        &self.receipt
    }
}

impl ProductionDurableWriter {
    pub async fn retained_notes_terminal_receipt(
        &self,
        operation_id: &str,
    ) -> Result<Option<String>, ProductionWriterError> {
        let original = self
            .retained_operation(operation_id)
            .await?
            .ok_or_else(|| {
                ProductionWriterError::Invalid(
                    "Notes observation has no original operation".to_string(),
                )
            })?;
        if !crate::production_notes::is_notes_topic(&original.topic) {
            return Err(ProductionWriterError::Invalid(
                "not a Notes operation".to_string(),
            ));
        }
        let Some((request, expected, receipt)) = self
            .retained_application_terminal_observation(operation_id, &original.topic)
            .await?
        else {
            return Ok(None);
        };
        let checked = NotesTerminalReceipt::from_json(&request.payload_json, &receipt)
            .map_err(ProductionWriterError::Invalid)?;
        if checked.outcome() != expected {
            return Err(ProductionWriterError::Invalid(
                "terminal disposition mismatch".to_string(),
            ));
        }
        Ok(Some(receipt))
    }

    /// Settle an indeterminate replacement from a distinct, committed fence.
    /// Both selected operations and the typed terminal are verified in one
    /// source snapshot, then reverified under the actual append transaction.
    /// The new event is source exclusion evidence, never an application receipt.
    pub async fn settle_notes_original_from_fence(
        &self,
        original_operation_id: &str,
        cancellation_operation_id: &str,
    ) -> Result<ProductionOutcomeReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        if original_operation_id == cancellation_operation_id {
            return Err(ProductionWriterError::Invalid(
                "Notes fence must be a distinct operation".to_string(),
            ));
        }
        let original = self
            .retained_operation(original_operation_id)
            .await?
            .ok_or_else(|| {
                ProductionWriterError::Invalid(
                    "Notes fence has no retained original operation".to_string(),
                )
            })?;
        let cancellation = self
            .retained_operation(cancellation_operation_id)
            .await?
            .ok_or_else(|| {
                ProductionWriterError::Invalid(
                    "Notes fence has no retained cancellation operation".to_string(),
                )
            })?;
        if original.topic != crate::NOTES_REPLACE_TOPIC_V1
            || original.state != LocalOutcomeState::Indeterminate
            || cancellation.topic != crate::NOTES_FENCE_TOPIC_V1
            || cancellation.state != LocalOutcomeState::Committed
        {
            return Err(ProductionWriterError::Invalid(
                "Notes fence source states do not permit original settlement".to_string(),
            ));
        }
        let proof = self
            .lease
            .observe_notes_fence_proof(original_operation_id, cancellation_operation_id)
            .await?;
        self.verify_authority().await?;
        Ok(self
            .lease
            .reconcile_notes_fenced_original(&proof)
            .await?
            .into())
    }

    pub(super) async fn settle_notes_terminal(
        &self,
        request: &ProductionDispatchRequest,
        evidence: &str,
        expected: LocalReconcileOutcome,
    ) -> Result<ProductionOutcomeReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        if !crate::production_notes::is_notes_topic(&request.topic) {
            return Err(ProductionWriterError::Invalid(
                "Notes evidence targets another topic".to_string(),
            ));
        }
        let receipt = NotesTerminalReceipt::from_json(&request.payload_json, evidence)
            .map_err(ProductionWriterError::Invalid)?;
        if receipt.outcome() != expected {
            return Err(ProductionWriterError::Invalid(
                "Notes disposition differs from terminal evidence".to_string(),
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
                    "Notes terminal evidence is not an unknown observation".to_string(),
                ));
            }
        };
        let (_, payload) = terminal_journal::encode_terminal_observation(request, observation)?;
        Ok(self
            .lease
            .reconcile_notes_terminal(&request.occurrence_key, &receipt, &payload)
            .await?
            .into())
    }

    /// Retry only receipt retirement, never application dispatch. Failure does
    /// not undo a durable source result; the application keeps its pending
    /// receipt until it accepts this exact ACK. A lost ACK is safely repeatable.
    pub async fn retire_notes_receipt<T: FinalUseProductionOutboxTarget + ?Sized>(
        &self,
        target: &T,
        operation_id: &str,
    ) -> Result<(), ProductionWriterError> {
        self.verify_authority().await?;
        // Both retirement paths below audit the complete lease, event, outbox
        // and operation history in the transaction that reads the receipt.
        // A separate earlier snapshot repeats that audit without protecting
        // the later receipt read or the destination acknowledgement.
        let mut request = self
            .reconciliation_request(operation_id, target.destination_id())
            .await?;
        if !crate::production_notes::is_notes_topic(&request.topic) {
            return Err(ProductionWriterError::Invalid(
                "Notes retirement targets another topic".to_string(),
            ));
        }
        if !self.store.commit_gate.is_managed() {
            return self.retire_unmanaged_notes_receipt(target, request).await;
        }
        // Hold the original lock-only BEGIN IMMEDIATE through publication and
        // the synchronous, typed metadata ACK. Never upgrade it to a writer.
        let attempt = self.store.commit_gate.transition_attempt();
        let mut transaction = self
            .store
            .begin_checkpoint_barrier()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let settlement = attempt;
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
                ProductionWriterError::Invalid("Notes terminal event is absent".to_string())
            })?;
            if kind != "reconcile_committed"
                || Sha256Digest::for_bytes(receipt.as_bytes()).as_str() != digest
            {
                return Err(ProductionWriterError::Invalid(
                    "Notes terminal receipt is not durably committed".to_string(),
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
            let checked = NotesTerminalReceipt::from_json(&request.payload_json, &receipt)
                .map_err(ProductionWriterError::Invalid)?;
            if checked.outcome() != LocalReconcileOutcome::Committed {
                return Err(ProductionWriterError::Invalid(
                    "Notes terminal event is not applied".to_string(),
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
            let permit = NotesRetirementPermit { request, receipt };
            self.retirement_live_check()?;
            let acknowledgement = target
                .retire_notes_receipt_ack(&permit)
                .map_err(ProductionWriterError::Durability)?;
            acknowledgement.matches(permit.request(), permit.receipt())?;
            Ok::<_, ProductionWriterError>((acknowledgement, already_recorded))
        }
        .await;
        #[cfg(test)]
        if retired.is_ok()
            && let Ok((arrived, release)) =
                NOTES_RETIREMENT_SQL_SETTLEMENT_PAUSE.try_with(Clone::clone)
        {
            arrived.notify_one();
            release.notified().await;
        }
        // A known publication or target error still requires actual rollback.
        // Cancellation at any await fences before SQLite queues its rollback.
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        settlement.acknowledge();
        let (acknowledgement, already_recorded) = retired?;
        self.finish_application_retirement(&acknowledgement, already_recorded)
            .await
    }

    async fn retire_unmanaged_notes_receipt<T: FinalUseProductionOutboxTarget + ?Sized>(
        &self,
        target: &T,
        mut request: ProductionDispatchRequest,
    ) -> Result<(), ProductionWriterError> {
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
            ProductionWriterError::Invalid("Notes terminal event is absent".to_string())
        })?;
        if kind != "reconcile_committed"
            || Sha256Digest::for_bytes(receipt.as_bytes()).as_str() != digest
        {
            return Err(ProductionWriterError::Invalid(
                "Notes terminal receipt is not durably committed".to_string(),
            ));
        }
        let receipt = if terminal_journal::is_typed_terminal_observation(&receipt)? {
            let retained = terminal_journal::committed_terminal_observation(&request, &receipt)?;
            request.operation_digest = retained.operation_digest;
            retained.receipt
        } else {
            receipt
        };
        let checked = NotesTerminalReceipt::from_json(&request.payload_json, &receipt)
            .map_err(ProductionWriterError::Invalid)?;
        if checked.outcome() != LocalReconcileOutcome::Committed {
            return Err(ProductionWriterError::Invalid(
                "Notes terminal event is not applied".to_string(),
            ));
        }
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        self.verify_authority().await?;
        let permit = NotesRetirementPermit { request, receipt };
        // Recheck the original verifier after all SQLite awaits and immediately
        // before the synchronous metadata-only destination call.
        self.authority
            .validate_for_agent(self.store.owner_agent_id())?;
        self.live_verifier
            .as_ref()
            .ok_or(ProductionWriterError::LiveVerifierRequired)?
            .verify(&self.authority, self.store.owner_agent_id())
            .map_err(ProductionWriterError::AuthorityRejected)?;
        target
            .retire_notes_receipt(&permit)
            .map_err(ProductionWriterError::Durability)
    }

    pub(super) async fn retry_notes_retirement<T: FinalUseProductionOutboxTarget + ?Sized>(
        &self,
        target: &T,
    ) -> Result<(), ProductionWriterError> {
        if !target.destination_id().starts_with("trill.notes:") {
            return Ok(());
        }
        // Capacity is one at the application. Its only potentially pending
        // applied receipt is therefore the latest committed operation for this
        // exact incarnation. Older source receipts remain in the same journal.
        let latest: Option<String> = sqlx::query_scalar(
            "SELECT e.occurrence_key FROM cognitive_local_events e
             JOIN cognitive_operation_ledger o ON o.lease_id = e.lease_id AND o.operation_id = e.occurrence_key
             JOIN cognitive_local_outbox b ON b.lease_id = e.lease_id AND b.occurrence_key = e.occurrence_key
             WHERE e.lease_id = ? AND o.destination_id = ? AND b.topic IN (?, ?)
               AND e.event_kind = 'reconcile_committed'
             ORDER BY e.event_sequence DESC LIMIT 1",
        ).bind(self.lease_id()).bind(target.destination_id()).bind(crate::NOTES_REPLACE_TOPIC_V1).bind(crate::NOTES_FENCE_TOPIC_V1)
            .fetch_optional(self.store.observation_pool()).await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        if let Some(operation_id) = latest {
            self.retire_notes_receipt(target, &operation_id).await?;
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "production_notes_owner_tests.rs"]
mod tests;
