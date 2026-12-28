//! Bind Notes fence evidence to the current typed journal and exact operation rows.
//! Every caller holds the same SQLite snapshot used to verify these source rows.

use super::*;

pub(super) async fn selected_operation(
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

pub(super) fn committed_receipt(
    lease_id: &str,
    operation: &DurableOperationRow,
    terminal: &EventRow,
) -> Result<String, LocalLeaseOutboxError> {
    if terminal.kind != "reconcile_committed" || terminal.occurrence_key != operation.operation_id {
        return Err(corrupt("Notes fence has no matching committed event"));
    }
    if !crate::production_writer::is_typed_terminal_observation(&terminal.payload_json)
        .map_err(|error| corrupt(error.to_string()))?
    {
        return Ok(terminal.payload_json.clone());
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
        let proof = {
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
            self.verify_current_in_transaction(&mut transaction).await?;
            let original = find_outbox(
                &mut transaction,
                &self.lease_id,
                original_operation_id,
                &self.owner_agent_id,
            )
            .await?
            .ok_or_else(|| corrupt("Notes fence original outbox is absent"))?;
            let cancellation = find_outbox(
                &mut transaction,
                &self.lease_id,
                cancellation_operation_id,
                &self.owner_agent_id,
            )
            .await?
            .ok_or_else(|| corrupt("Notes fence cancellation outbox is absent"))?;
            if original.topic != crate::NOTES_REPLACE_TOPIC_V1
                || cancellation.topic != crate::NOTES_FENCE_TOPIC_V1
            {
                return Err(corrupt("Notes fence original/cancellation topics mismatch"));
            }
            let original_operation = selected_operation(
                &mut transaction,
                &self.lease_id,
                &self.owner_agent_id,
                &original,
            )
            .await?;
            let cancellation_operation = selected_operation(
                &mut transaction,
                &self.lease_id,
                &self.owner_agent_id,
                &cancellation,
            )
            .await?;
            if original_operation.destination_id != cancellation_operation.destination_id {
                return Err(corrupt("Notes fence destinations differ"));
            }
            if current_outcome(
                &mut transaction,
                &self.lease_id,
                original_operation_id,
                &self.owner_agent_id,
            )
            .await?
                != LocalOutcomeState::Indeterminate
                || current_outcome(
                    &mut transaction,
                    &self.lease_id,
                    cancellation_operation_id,
                    &self.owner_agent_id,
                )
                .await?
                    != LocalOutcomeState::Committed
            {
                return Err(LocalLeaseOutboxError::IllegalTransition(
                    "Notes fence source states do not permit original settlement".to_string(),
                ));
            }
            let terminal = find_transition(
                &mut transaction,
                &self.lease_id,
                cancellation_operation_id,
                "reconcile_committed",
                &self.owner_agent_id,
            )
            .await?
            .ok_or_else(|| corrupt("committed Notes fence event is absent"))?;
            let receipt = committed_receipt(&self.lease_id, &cancellation_operation, &terminal)?;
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
        }?;
        transaction
            .rollback()
            .await
            .map_err(crate::cognitive_store::unavailable)?;
        Ok(proof)
    }

    pub(crate) async fn verify_notes_history_lease_in_transaction(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        lease_id: &str,
    ) -> Result<(), LocalLeaseOutboxError> {
        let verified_events =
            VerifiedEvents::read(transaction, lease_id, &self.owner_agent_id).await?;
        let payloads = verified_events.payloads();
        let events = &verified_events.0;
        let outboxes = verify_outbox_chain_with_payloads(
            transaction,
            lease_id,
            &self.owner_agent_id,
            Some(&payloads),
        )
        .await?;
        verify_event_outbox_pairing(events, &outboxes)?;
        verify_operation_ledger(
            transaction,
            lease_id,
            &self.owner_agent_id,
            events,
            &outboxes,
        )
        .await
    }
}
