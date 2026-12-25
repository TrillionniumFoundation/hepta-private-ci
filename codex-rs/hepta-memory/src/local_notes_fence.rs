//! Bind Notes fence evidence to the current typed journal and exact operation rows.
//! Every caller holds the same SQLite snapshot used to verify these source rows.

use super::*;

const NOTES_FENCE_EXCLUDED: &str = "notes_fence_excluded";

async fn selected_operation(
    transaction: &mut Transaction<'_, Sqlite>,
    lease_id: &str,
    owner: &AgentId,
    outbox: &OutboxRow,
) -> Result<DurableOperationRow, LocalLeaseOutboxError> {
    let admission = find_admission(transaction, lease_id, &outbox.occurrence_key, owner)
        .await?
        .ok_or_else(|| corrupt("Notes fence has no selected original admission"))?;
    let operation = find_operation(transaction, &outbox.occurrence_key)
        .await?
        .ok_or_else(|| corrupt("Notes fence has no selected original operation"))?;
    verify_operation_row_incremental(&operation, lease_id, owner, &admission, outbox)?;
    if operation.subject_id != owner.as_str() {
        return Err(corrupt("Notes fence operation has a foreign subject"));
    }
    Ok(operation)
}

fn committed_receipt(
    lease_id: &str,
    operation: &DurableOperationRow,
    terminal: &EventRow,
) -> Result<String, LocalLeaseOutboxError> {
    if terminal.kind != "reconcile_committed" || terminal.occurrence_key != operation.operation_id {
        return Err(corrupt("Notes fence has no matching committed event"));
    }
    let semantic =
        Sha256Digest::parse(&operation.semantic_sha256).map_err(LocalLeaseOutboxError::Invalid)?;
    let payload_sha256 =
        Sha256Digest::parse(&operation.payload_sha256).map_err(LocalLeaseOutboxError::Invalid)?;
    // The envelope's operation digest remains the historical observation
    // binding. It is never replaced by a recovered owner's new grant digest.
    Ok(
        crate::production_writer::committed_terminal_observation_for_binding(
            lease_id,
            &operation.operation_id,
            &operation.destination_id,
            &semantic,
            &payload_sha256,
            &terminal.payload_json,
        )
        .map_err(|error| corrupt(error.to_string()))?
        .receipt,
    )
}

async fn proof_in_transaction(
    transaction: &mut Transaction<'_, Sqlite>,
    handle: &LocalLeaseOutbox,
    original_operation_id: &str,
    cancellation_operation_id: &str,
) -> Result<crate::production_notes::NotesFenceProof, LocalLeaseOutboxError> {
    validate_text(
        original_operation_id,
        "original operation id",
        /*max_bytes*/ 512,
    )?;
    validate_text(
        cancellation_operation_id,
        "cancellation operation id",
        /*max_bytes*/ 512,
    )?;
    if original_operation_id == cancellation_operation_id {
        return Err(LocalLeaseOutboxError::Invalid(
            "Notes fence must be a distinct operation".to_string(),
        ));
    }
    handle.verify_current_in_transaction(transaction).await?;
    let original = find_outbox(
        transaction,
        &handle.lease_id,
        original_operation_id,
        &handle.owner_agent_id,
    )
    .await?
    .ok_or_else(|| corrupt("Notes fence original outbox is absent"))?;
    let cancellation = find_outbox(
        transaction,
        &handle.lease_id,
        cancellation_operation_id,
        &handle.owner_agent_id,
    )
    .await?
    .ok_or_else(|| corrupt("Notes fence cancellation outbox is absent"))?;
    if original.topic != crate::NOTES_REPLACE_TOPIC_V1
        || cancellation.topic != crate::NOTES_FENCE_TOPIC_V1
    {
        return Err(corrupt("Notes fence original/cancellation topics mismatch"));
    }
    let original_operation = selected_operation(
        transaction,
        &handle.lease_id,
        &handle.owner_agent_id,
        &original,
    )
    .await?;
    let cancellation_operation = selected_operation(
        transaction,
        &handle.lease_id,
        &handle.owner_agent_id,
        &cancellation,
    )
    .await?;
    if original_operation.destination_id != cancellation_operation.destination_id {
        return Err(corrupt("Notes fence destinations differ"));
    }
    if current_outcome(
        transaction,
        &handle.lease_id,
        original_operation_id,
        &handle.owner_agent_id,
    )
    .await?
        != LocalOutcomeState::Indeterminate
        || current_outcome(
            transaction,
            &handle.lease_id,
            cancellation_operation_id,
            &handle.owner_agent_id,
        )
        .await?
            != LocalOutcomeState::Committed
    {
        return Err(LocalLeaseOutboxError::IllegalTransition(
            "Notes fence source states do not permit original settlement".to_string(),
        ));
    }
    let terminal = find_transition(
        transaction,
        &handle.lease_id,
        cancellation_operation_id,
        "reconcile_committed",
        &handle.owner_agent_id,
    )
    .await?
    .ok_or_else(|| corrupt("committed Notes fence event is absent"))?;
    let receipt = committed_receipt(&handle.lease_id, &cancellation_operation, &terminal)?;
    crate::production_notes::NotesFenceProof::from_committed_event(
        original_operation_id,
        &original.payload_json,
        cancellation_operation_id,
        &cancellation.payload_json,
        &terminal.event_id,
        &terminal.event_sha256,
        &receipt,
    )
    .map_err(LocalLeaseOutboxError::Invalid)
}

pub(super) async fn verify_proof_in_transaction(
    transaction: &mut Transaction<'_, Sqlite>,
    handle: &LocalLeaseOutbox,
    original_operation_id: &str,
    original_outbox: &OutboxRow,
    proof: &crate::production_notes::NotesFenceProof,
) -> Result<(), LocalLeaseOutboxError> {
    if proof.original_operation_id() != original_operation_id
        || original_outbox.topic != crate::NOTES_REPLACE_TOPIC_V1
    {
        return Err(LocalLeaseOutboxError::AccessDenied(
            "Notes fence proof targets a different original operation".to_string(),
        ));
    }
    // Reconstruct from authoritative selected rows under the very write
    // transaction that appends the exclusion. The opaque carrier is not enough.
    let observed = proof_in_transaction(
        transaction,
        handle,
        original_operation_id,
        proof.cancellation_operation_id(),
    )
    .await?;
    if observed.cancellation_terminal_event_id() != proof.cancellation_terminal_event_id()
        || observed.cancellation_terminal_event_sha256()
            != proof.cancellation_terminal_event_sha256()
        || observed.cancellation_receipt() != proof.cancellation_receipt()
        || observed
            .settlement_json()
            .map_err(LocalLeaseOutboxError::Invalid)?
            != proof
                .settlement_json()
                .map_err(LocalLeaseOutboxError::Invalid)?
    {
        return Err(LocalLeaseOutboxError::AccessDenied(
            "Notes fence proof differs from the committed source event".to_string(),
        ));
    }
    Ok(())
}

pub(super) async fn verify_pairing(
    transaction: &mut Transaction<'_, Sqlite>,
    lease_id: &str,
    expected_owner: &AgentId,
    events: &[EventRow],
    outboxes: &[OutboxRow],
) -> Result<(), LocalLeaseOutboxError> {
    if !events
        .iter()
        .any(|event| event.kind == NOTES_FENCE_EXCLUDED)
    {
        return Ok(());
    }
    // This verifier consumes already checked chains and does not re-enter
    // verify_event_chain. Verify all present rows, then require both selected
    // rows explicitly; iterating existing ledger rows cannot prove existence.
    verify_operation_ledger(transaction, lease_id, expected_owner, events, outboxes).await?;
    for settlement in events
        .iter()
        .filter(|event| event.kind == NOTES_FENCE_EXCLUDED)
    {
        let (original_id, cancellation_id, terminal_id, terminal_sha256) =
            crate::production_notes::fence_settlement_reference(&settlement.payload_json)
                .map_err(corrupt)?;
        if original_id != settlement.occurrence_key || cancellation_id == original_id {
            return Err(corrupt(
                "Notes fence settlement occurrence identity mismatch",
            ));
        }
        let original = outboxes
            .iter()
            .find(|row| row.occurrence_key == original_id)
            .ok_or_else(|| corrupt("Notes fence settlement original outbox is absent"))?;
        let cancellation = outboxes
            .iter()
            .find(|row| row.occurrence_key == cancellation_id)
            .ok_or_else(|| corrupt("Notes fence settlement cancellation outbox is absent"))?;
        if original.topic != crate::NOTES_REPLACE_TOPIC_V1
            || cancellation.topic != crate::NOTES_FENCE_TOPIC_V1
        {
            return Err(corrupt("Notes fence settlement outbox topics mismatch"));
        }
        let original_operation =
            selected_operation(transaction, lease_id, expected_owner, original).await?;
        let cancellation_operation =
            selected_operation(transaction, lease_id, expected_owner, cancellation).await?;
        if original_operation.destination_id != cancellation_operation.destination_id {
            return Err(corrupt("Notes fence settlement destinations differ"));
        }
        let terminal = events
            .iter()
            .find(|event| {
                event.event_id == terminal_id
                    && event.occurrence_key == cancellation_id
                    && event.kind == "reconcile_committed"
            })
            .ok_or_else(|| corrupt("Notes fence settlement terminal event is absent"))?;
        if terminal.sequence >= settlement.sequence
            || terminal.event_sha256.as_str() != terminal_sha256
        {
            return Err(corrupt(
                "Notes fence settlement does not follow its exact terminal event",
            ));
        }
        let receipt =
            committed_receipt(lease_id, &cancellation_operation, terminal).or_else(|_| {
                // This is an already recorded exclusion, not permission to
                // append a new one. Keep proof_in_transaction envelope-only.
                let semantic = Sha256Digest::parse(&cancellation_operation.semantic_sha256)
                    .map_err(LocalLeaseOutboxError::Invalid)?;
                let legacy = crate::production_notes::legacy_terminal_receipt(
                    &cancellation.topic,
                    &semantic,
                    &cancellation_operation.subject_id,
                    cancellation_operation.policy_generation,
                    &cancellation.payload_json,
                    &terminal.payload_json,
                )
                .map_err(LocalLeaseOutboxError::Invalid)?;
                if legacy.outcome() != LocalReconcileOutcome::Committed {
                    return Err(corrupt("legacy Notes fence has no committed terminal"));
                }
                Ok(legacy.as_str().to_string())
            })?;
        crate::production_notes::verify_fence_settlement(
            &settlement.payload_json,
            &original_id,
            &original.payload_json,
            &cancellation_id,
            &cancellation.payload_json,
            crate::production_notes::NotesFenceTerminalEvent {
                event_id: &terminal.event_id,
                event_sha256: &terminal.event_sha256,
                receipt: &receipt,
            },
        )
        .map_err(corrupt)?;
    }
    Ok(())
}

impl LocalLeaseOutbox {
    pub(crate) async fn observe_notes_fence_proof(
        &self,
        original_operation_id: &str,
        cancellation_operation_id: &str,
    ) -> Result<crate::production_notes::NotesFenceProof, LocalLeaseOutboxError> {
        let mut transaction = self
            .store
            .observation_pool()
            .begin()
            .await
            .map_err(crate::cognitive_store::unavailable)?;
        let proof = proof_in_transaction(
            &mut transaction,
            self,
            original_operation_id,
            cancellation_operation_id,
        )
        .await?;
        transaction
            .rollback()
            .await
            .map_err(crate::cognitive_store::unavailable)?;
        Ok(proof)
    }

    pub(crate) async fn reconcile_notes_fenced_original(
        &self,
        proof: &crate::production_notes::NotesFenceProof,
    ) -> Result<LocalOutcomeReceipt, LocalLeaseOutboxError> {
        self.append_reconciliation(
            proof.original_operation_id().to_string(),
            ReconciliationEvidence::NotesFenceExcluded(proof),
        )
        .await
    }

    /// Verify a selected historical lease in the caller's read barrier. This
    /// grants no permission to dispatch, reclaim or mutate that old lease.
    pub(crate) async fn verify_notes_history_lease_in_transaction(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        lease_id: &str,
    ) -> Result<(), LocalLeaseOutboxError> {
        let events = verify_event_chain(transaction, lease_id, &self.owner_agent_id).await?;
        let outboxes = verify_outbox_chain(transaction, lease_id, &self.owner_agent_id).await?;
        verify_event_outbox_pairing(&events, &outboxes)?;
        verify_operation_ledger(
            transaction,
            lease_id,
            &self.owner_agent_id,
            &events,
            &outboxes,
        )
        .await
    }
}
