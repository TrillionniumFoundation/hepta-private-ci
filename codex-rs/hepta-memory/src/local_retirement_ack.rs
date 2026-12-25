//! Typed application receipt retirement in the original append-only journal.

use super::*;
use crate::ProductionRetirementAck;
use crate::production_writer::RecordedRetirementAck;

pub(super) const RETIREMENT_ACK_KIND: &str = "retirement_acknowledged";

fn checked_terminal_destination(
    topic: &str,
    payload: &str,
    terminal: &str,
    operation: &DurableOperationRow,
    lease_id: &str,
) -> Result<(String, Sha256Digest), LocalLeaseOutboxError> {
    let semantic =
        Sha256Digest::parse(&operation.semantic_sha256).map_err(LocalLeaseOutboxError::Invalid)?;
    let payload_sha256 =
        Sha256Digest::parse(&operation.payload_sha256).map_err(LocalLeaseOutboxError::Invalid)?;
    let receipt = match crate::production_writer::committed_terminal_observation_for_binding(
        lease_id,
        &operation.operation_id,
        &operation.destination_id,
        &semantic,
        &payload_sha256,
        terminal,
    ) {
        Ok(retained) => retained.receipt,
        Err(_) if crate::production_notes::is_notes_topic(topic) => {
            crate::production_notes::legacy_terminal_receipt(
                topic,
                &semantic,
                &operation.subject_id,
                operation.policy_generation,
                payload,
                terminal,
            )
            .map_err(LocalLeaseOutboxError::Invalid)?
            .as_str()
            .to_string()
        }
        Err(_) if topic == crate::CALCULATOR_EVALUATE_TOPIC_V1 => {
            crate::production_calculator::legacy_terminal_receipt(
                topic,
                &semantic,
                &operation.subject_id,
                operation.policy_generation,
                payload,
                terminal,
            )
            .map_err(LocalLeaseOutboxError::Invalid)?
            .as_str()
            .to_string()
        }
        Err(error) => return Err(corrupt(error.to_string())),
    };
    let terminal = receipt.as_str();
    let value: serde_json::Value = serde_json::from_str(payload)
        .map_err(|_| corrupt("retirement original payload is invalid"))?;
    let target = value
        .get("target")
        .ok_or_else(|| corrupt("retirement payload has no target"))?;
    let (outcome, destination) = match topic {
        crate::NOTES_REPLACE_TOPIC_V1 | crate::NOTES_FENCE_TOPIC_V1 => {
            let checked =
                crate::production_notes::NotesTerminalReceipt::from_json(payload, terminal)
                    .map_err(LocalLeaseOutboxError::Invalid)?;
            let target: crate::NotesTargetIdentity = serde_json::from_value(target.clone())
                .map_err(|_| corrupt("retirement Notes target is invalid"))?;
            (checked.outcome(), target.destination_id())
        }
        crate::CALCULATOR_EVALUATE_TOPIC_V1 => {
            let checked = crate::production_calculator::CalculatorTerminalReceipt::from_json(
                payload, terminal,
            )
            .map_err(LocalLeaseOutboxError::Invalid)?;
            let target: crate::CalculatorTargetIdentity = serde_json::from_value(target.clone())
                .map_err(|_| corrupt("retirement Calculator target is invalid"))?;
            (checked.outcome(), target.destination_id())
        }
        _ => return Err(corrupt("retirement ACK targets another topic")),
    };
    if outcome != LocalReconcileOutcome::Committed {
        return Err(corrupt("retirement ACK has no applied original terminal"));
    }
    if operation.lease_id != lease_id || operation.destination_id != destination {
        return Err(corrupt(
            "retirement target differs from the selected original operation",
        ));
    }
    Ok((destination, Sha256Digest::for_bytes(terminal.as_bytes())))
}

fn checked_record(
    event: &EventRow,
    outbox: &OutboxRow,
    terminal: &EventRow,
    operation: &DurableOperationRow,
    lease_id: &str,
) -> Result<RecordedRetirementAck, LocalLeaseOutboxError> {
    let record: RecordedRetirementAck = serde_json::from_str(&event.payload_json)
        .map_err(|_| corrupt("invalid typed retirement ACK event"))?;
    let (destination, terminal_receipt_sha256) = checked_terminal_destination(
        &outbox.topic,
        &outbox.payload_json,
        &terminal.payload_json,
        operation,
        lease_id,
    )?;
    if record.schema_version != 1
        || record.lease_id != lease_id
        || record.operation_id != event.occurrence_key
        || record.operation_id != outbox.occurrence_key
        || record.destination_id != destination
        || record.topic != outbox.topic
        || record.payload_sha256 != outbox.payload_sha256
        || record.terminal_receipt_sha256 != terminal_receipt_sha256
        || terminal.kind != "reconcile_committed"
        || event.sequence <= terminal.sequence
        || event.generation < terminal.generation
        || (event.generation == terminal.generation
            && event.fencing_token != terminal.fencing_token)
    {
        return Err(corrupt(
            "retirement ACK differs from the original committed operation",
        ));
    }
    Ok(record)
}

/// Full-chain replay must reject a neutral metadata event with a fabricated or
/// foreign application binding, even though it leaves Committed unchanged.
pub(super) async fn verify_retirement_pairing(
    transaction: &mut Transaction<'_, Sqlite>,
    lease_id: &str,
    expected_owner: &AgentId,
    events: &[EventRow],
    outboxes: &[OutboxRow],
) -> Result<(), LocalLeaseOutboxError> {
    verify_retirement_lease(lease_id, events)?;
    for event in events
        .iter()
        .filter(|event| event.kind == RETIREMENT_ACK_KIND)
    {
        let outbox = outboxes
            .iter()
            .find(|row| row.occurrence_key == event.occurrence_key)
            .ok_or_else(|| corrupt("retirement ACK has no original outbox"))?;
        let terminal = events
            .iter()
            .find(|row| {
                row.occurrence_key == event.occurrence_key && row.kind == "reconcile_committed"
            })
            .ok_or_else(|| corrupt("retirement ACK has no original terminal"))?;
        let admission = events
            .iter()
            .find(|row| row.occurrence_key == event.occurrence_key && row.kind == "admitted")
            .ok_or_else(|| corrupt("retirement ACK has no original admission"))?;
        let stored = find_operation(transaction, &event.occurrence_key)
            .await?
            .ok_or_else(|| corrupt("retirement ACK has no selected original operation"))?;
        verify_operation_row_incremental(&stored, lease_id, expected_owner, admission, outbox)?;
        checked_record(event, outbox, terminal, &stored, lease_id)?;
    }
    Ok(())
}

pub(super) fn verify_retirement_lease(
    lease_id: &str,
    events: &[EventRow],
) -> Result<(), LocalLeaseOutboxError> {
    for event in events
        .iter()
        .filter(|event| event.kind == RETIREMENT_ACK_KIND)
    {
        let record: RecordedRetirementAck = serde_json::from_str(&event.payload_json)
            .map_err(|_| corrupt("invalid typed retirement ACK event"))?;
        if record.lease_id != lease_id {
            return Err(corrupt("retirement ACK targets another source lease"));
        }
    }
    Ok(())
}

impl LocalLeaseOutbox {
    pub(crate) async fn retained_application_retirement_ack_transaction(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        operation_id: &str,
        topic: &str,
    ) -> Result<Option<RecordedRetirementAck>, LocalLeaseOutboxError> {
        validate_text(operation_id, "operation id", /*max_bytes*/ 512)?;
        self.verify_current_in_transaction(transaction).await?;
        let admission = find_admission(
            transaction,
            &self.lease_id,
            operation_id,
            &self.owner_agent_id,
        )
        .await?
        .ok_or_else(|| corrupt("retirement has no original operation admission"))?;
        let outbox = find_outbox(
            transaction,
            &self.lease_id,
            operation_id,
            &self.owner_agent_id,
        )
        .await?
        .ok_or_else(|| corrupt("retirement admission has no original outbox"))?;
        let stored = find_operation(transaction, operation_id)
            .await?
            .ok_or_else(|| corrupt("retirement admission has no original operation"))?;
        let operation = verify_operation_row_incremental(
            &stored,
            &self.lease_id,
            &self.owner_agent_id,
            &admission,
            &outbox,
        )?;
        if outbox.topic != topic {
            return Err(corrupt(
                "retirement observation targets another application",
            ));
        }
        ensure_occurrence_readable(transaction, self, &admission, &outbox).await?;
        let events = verify_event_chain(transaction, &self.lease_id, &self.owner_agent_id).await?;
        let outboxes =
            verify_outbox_chain(transaction, &self.lease_id, &self.owner_agent_id).await?;
        verify_event_outbox_pairing(&events, &outboxes)?;
        if current_outcome(
            transaction,
            &self.lease_id,
            operation_id,
            &self.owner_agent_id,
        )
        .await?
            != LocalOutcomeState::Committed
        {
            return Err(LocalLeaseOutboxError::IllegalTransition(
                "retirement observation requires the original Committed operation".into(),
            ));
        }
        let terminal = find_transition(
            transaction,
            &self.lease_id,
            operation_id,
            "reconcile_committed",
            &self.owner_agent_id,
        )
        .await?
        .ok_or_else(|| corrupt("retirement original terminal disappeared"))?;
        let (destination, _) = checked_terminal_destination(
            topic,
            &outbox.payload_json,
            &terminal.payload_json,
            &stored,
            &self.lease_id,
        )?;
        if operation.destination_id().as_str() != destination {
            return Err(corrupt(
                "retirement target differs from original operation destination",
            ));
        }
        let Some(event) = find_transition(
            transaction,
            &self.lease_id,
            operation_id,
            RETIREMENT_ACK_KIND,
            &self.owner_agent_id,
        )
        .await?
        else {
            return Ok(None);
        };
        let record = checked_record(&event, &outbox, &terminal, &stored, &self.lease_id)?;
        if record.lease_id != self.lease_id {
            return Err(corrupt("retirement ACK belongs to another source lease"));
        }
        Ok(Some(record))
    }

    pub(crate) async fn record_application_retirement_ack(
        &self,
        acknowledgement: &ProductionRetirementAck,
        live_check: impl Fn() -> Result<(), String>,
    ) -> Result<(), LocalLeaseOutboxError> {
        let record = acknowledgement.record();
        if record.lease_id != self.lease_id {
            return Err(LocalLeaseOutboxError::AccessDenied(
                "retirement ACK belongs to another writer".into(),
            ));
        }
        let attempt = self.store.commit_gate.transition_attempt();
        // The original guarded writable checkout durably invalidates Current.
        // A completed lock-only observation is never upgraded to a writer.
        let mut acquisition = Box::pin(self.store.begin_write_transaction());
        let acquisition_attempt = attempt;
        let mut transaction = acquisition.as_mut().await?;
        drop(acquisition);
        let settlement = acquisition_attempt;
        let append = async {
            let existing = self
                .retained_application_retirement_ack_transaction(
                    &mut transaction,
                    &record.operation_id,
                    &record.topic,
                )
                .await?;
            if let Some(existing) = existing {
                if existing != *record {
                    return Err(corrupt("retirement replay changed its source binding"));
                }
                return Ok(false);
            }
            let outbox = find_outbox(
                &mut transaction,
                &self.lease_id,
                &record.operation_id,
                &self.owner_agent_id,
            )
            .await?
            .ok_or_else(|| corrupt("retirement original outbox disappeared"))?;
            let terminal = find_transition(
                &mut transaction,
                &self.lease_id,
                &record.operation_id,
                "reconcile_committed",
                &self.owner_agent_id,
            )
            .await?
            .ok_or_else(|| corrupt("retirement original terminal disappeared"))?;
            let stored = find_operation(&mut transaction, &record.operation_id)
                .await?
                .ok_or_else(|| corrupt("retirement original operation disappeared"))?;
            // The earlier retained lookup verified this selected row with its
            // admission/outbox in this same immediate transaction.
            let (destination, terminal_receipt_sha256) = checked_terminal_destination(
                &outbox.topic,
                &outbox.payload_json,
                &terminal.payload_json,
                &stored,
                &self.lease_id,
            )?;
            if record.schema_version != 1
                || record.destination_id != destination
                || record.payload_sha256 != outbox.payload_sha256
                || record.terminal_receipt_sha256 != terminal_receipt_sha256
            {
                return Err(corrupt(
                    "validated target ACK changed before its source COMMIT",
                ));
            }
            let payload = serde_json::to_string(record)
                .map_err(|error| LocalLeaseOutboxError::Invalid(error.to_string()))?;
            let payload_sha256 = Sha256Digest::for_bytes(payload.as_bytes());
            let sequence = next_event_sequence(&mut transaction, &self.lease_id).await?;
            let previous = event_head(&mut transaction, &self.lease_id).await?;
            let event_id = journal_row_id("event", &self.lease_id, sequence);
            let digest = event_digest(
                &self.lease_id,
                sequence,
                &event_id,
                &record.operation_id,
                &self.owner_agent_id,
                self.generation,
                &self.fencing_token,
                RETIREMENT_ACK_KIND,
                &payload_sha256,
                &previous,
            );
            insert_event(
                &mut transaction,
                EventInsert {
                    lease_id: &self.lease_id,
                    sequence,
                    event_id: &event_id,
                    occurrence_key: &record.operation_id,
                    owner: &self.owner_agent_id,
                    generation: self.generation,
                    fencing_token: &self.fencing_token,
                    kind: RETIREMENT_ACK_KIND,
                    payload_json: &payload,
                    payload_sha256: &payload_sha256,
                    previous_sha256: &previous,
                    event_sha256: &digest,
                },
            )
            .await?;
            live_check().map_err(LocalLeaseOutboxError::AccessDenied)?;
            self.verify_current_in_transaction(&mut transaction).await?;
            live_check().map_err(LocalLeaseOutboxError::AccessDenied)?;
            Ok::<_, LocalLeaseOutboxError>(true)
        }
        .await;
        match append {
            Ok(true) => {
                let mut pending = Box::pin(transaction.commit());
                let commit_attempt = settlement;
                pending
                    .as_mut()
                    .await
                    .map_err(crate::cognitive_store::unavailable)?;
                commit_attempt.acknowledge();
                Ok(())
            }
            result => {
                let mut pending = Box::pin(transaction.rollback());
                let rollback_attempt = settlement;
                pending
                    .as_mut()
                    .await
                    .map_err(crate::cognitive_store::unavailable)?;
                rollback_attempt.acknowledge();
                result.map(|_| ())
            }
        }
    }
}
