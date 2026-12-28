//! Closed source-only Calculator rejection records. They prove that FinalUse refused
//! the exact durable dispatch claim before the application was entered; they
//! are never application receipts.

use super::*;

const NAMESPACE: &str = "calculator_source_pre_entry_rejection";

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct RecordedRejection {
    schema_version: u32,
    namespace: String,
    lease_id: String,
    owner_agent_id: String,
    operation_id: String,
    topic: String,
    payload_sha256: String,
    operation_digest: String,
    dispatch_event_id: String,
    dispatch_event_sha256: String,
    dispatch_generation: u64,
    dispatch_fencing_token: String,
    reason: String,
}

fn decode(payload: &str) -> Result<Option<RecordedRejection>, LocalLeaseOutboxError> {
    let Ok(value) = serde_json::from_str::<serde_json::Value>(payload) else {
        return Ok(None);
    };
    if value.get("namespace").and_then(serde_json::Value::as_str) != Some(NAMESPACE) {
        return Ok(None);
    }
    let record: RecordedRejection = serde_json::from_str(payload).map_err(|error| {
        corrupt(format!(
            "invalid Calculator source rejection record: {error}"
        ))
    })?;
    if record.schema_version != 1 {
        return Err(corrupt("unsupported Calculator source rejection schema"));
    }
    validate_text(
        &record.reason,
        "Calculator source rejection reason",
        /*max_bytes*/ 65_536,
    )?;
    Sha256Digest::parse(&record.operation_digest).map_err(corrupt)?;
    Ok(Some(record))
}

pub(super) fn record_payload(
    proof: &crate::production_writer::CalculatorPreDispatchRejection,
    owner: &AgentId,
    claim: &EventRow,
) -> Result<String, LocalLeaseOutboxError> {
    let (request, claim_id, reason) = proof.parts();
    if request.topic != crate::CALCULATOR_EVALUATE_TOPIC_V1
        || claim.event_id != claim_id
        || claim.occurrence_key != request.occurrence_key
        || claim.owner_agent_id != *owner
        || claim.kind != "indeterminate"
        || request.payload_sha256 != Sha256Digest::for_bytes(request.payload_json.as_bytes())
        || claim.payload_json
            != format!(
                "dispatch_started_pending_ack:{}",
                request.operation_digest.as_str()
            )
    {
        return Err(LocalLeaseOutboxError::AccessDenied(
            "Calculator pre-entry proof does not bind the original dispatch claim".to_string(),
        ));
    }
    let record = RecordedRejection {
        schema_version: 1,
        namespace: NAMESPACE.to_string(),
        lease_id: request.lease_id.clone(),
        owner_agent_id: owner.as_str().to_string(),
        operation_id: request.occurrence_key.clone(),
        topic: request.topic.clone(),
        payload_sha256: request.payload_sha256.as_str().to_string(),
        operation_digest: request.operation_digest.as_str().to_string(),
        dispatch_event_id: claim.event_id.clone(),
        dispatch_event_sha256: claim.event_sha256.as_str().to_string(),
        dispatch_generation: claim.generation,
        dispatch_fencing_token: claim.fencing_token.clone(),
        reason: reason.to_string(),
    };
    serde_json::to_string(&record)
        .map_err(|error| LocalLeaseOutboxError::Invalid(error.to_string()))
}

fn verify_record(
    record: &RecordedRejection,
    terminal: &EventRow,
    claim: &EventRow,
    outbox: &OutboxRow,
) -> Result<(), LocalLeaseOutboxError> {
    if terminal.kind != "reconcile_rejected"
        || outbox.topic != crate::CALCULATOR_EVALUATE_TOPIC_V1
        || record.operation_id != terminal.occurrence_key
        || record.operation_id != outbox.occurrence_key
        || record.operation_id != claim.occurrence_key
        || record.owner_agent_id != terminal.owner_agent_id.as_str()
        || record.owner_agent_id != claim.owner_agent_id.as_str()
        || record.owner_agent_id != outbox.owner_agent_id.as_str()
        || record.topic != outbox.topic
        || record.payload_sha256 != outbox.payload_sha256.as_str()
        || record.dispatch_event_id != claim.event_id
        || record.dispatch_event_sha256 != claim.event_sha256.as_str()
        || record.dispatch_generation != claim.generation
        || record.dispatch_fencing_token != claim.fencing_token
        || terminal.generation != claim.generation
        || terminal.fencing_token != claim.fencing_token
        || claim.sequence >= terminal.sequence
        || claim.kind != "indeterminate"
        || claim.payload_json != format!("dispatch_started_pending_ack:{}", record.operation_digest)
    {
        return Err(corrupt(
            "Calculator source rejection does not bind its original dispatch claim",
        ));
    }
    Ok(())
}

pub(super) fn verify_event_lease(
    lease_id: &str,
    events: &[EventRow],
) -> Result<(), LocalLeaseOutboxError> {
    for event in events
        .iter()
        .filter(|event| event.kind == "reconcile_rejected")
    {
        if let Some(record) = decode(&event.payload_json)?
            && record.lease_id != lease_id
        {
            return Err(corrupt(
                "Calculator source rejection belongs to another lease",
            ));
        }
    }
    Ok(())
}

pub(super) fn verify_pairing(
    events: &[EventRow],
    outboxes: &[OutboxRow],
) -> Result<(), LocalLeaseOutboxError> {
    if !events
        .iter()
        .any(|event| event.kind == "reconcile_rejected")
    {
        return Ok(());
    }
    let outboxes: BTreeMap<&str, &OutboxRow> = outboxes
        .iter()
        .map(|outbox| (outbox.occurrence_key.as_str(), outbox))
        .collect();
    let mut prior: BTreeMap<&str, &EventRow> = BTreeMap::new();
    for event in events {
        if event.kind == "reconcile_rejected"
            && let Some(record) = decode(&event.payload_json)?
        {
            let outbox = outboxes
                .get(event.occurrence_key.as_str())
                .ok_or_else(|| corrupt("Calculator source rejection has no original outbox"))?;
            let claim = prior.get(event.occurrence_key.as_str()).ok_or_else(|| {
                corrupt("Calculator source rejection has no prior dispatch claim")
            })?;
            verify_record(&record, event, claim, outbox)?;
        }
        prior.insert(event.occurrence_key.as_str(), event);
    }
    Ok(())
}

impl LocalLeaseOutbox {
    pub(crate) async fn has_retained_calculator_pre_entry_rejection(
        &self,
        occurrence_key: &str,
        expected_payload: &str,
    ) -> Result<bool, LocalLeaseOutboxError> {
        let Some(record) = decode(expected_payload)? else {
            return Ok(false);
        };
        if record.lease_id != self.lease_id || record.owner_agent_id != self.owner_agent_id.as_str()
        {
            return Err(corrupt(
                "Calculator source rejection belongs to another source owner",
            ));
        }
        // This pool is physically read-only. This observation cannot grant
        // mutation permission or settle a write transaction.
        let mut transaction = self
            .store
            .observation_pool()
            .begin()
            .await
            .map_err(crate::cognitive_store::unavailable)?;
        let rows = sqlx::query(
            "SELECT event_sequence, event_id, occurrence_key, owner_agent_id,
                    generation, fencing_token, event_kind, payload_json,
                    payload_sha256, previous_sha256, event_sha256
             FROM cognitive_local_events
             WHERE lease_id = ? AND occurrence_key = ? ORDER BY event_sequence",
        )
        .bind(&self.lease_id)
        .bind(occurrence_key)
        .fetch_all(&mut *transaction)
        .await
        .map_err(crate::cognitive_store::unavailable)?;
        let events = rows
            .iter()
            .map(|row| checked_event_row(&self.lease_id, row))
            .collect::<Result<Vec<_>, _>>()?;
        let terminal_index = events
            .iter()
            .position(|event| event.kind == "reconcile_rejected")
            .ok_or_else(|| corrupt("Calculator source rejection terminal event disappeared"))?;
        let terminal = &events[terminal_index];
        if terminal.payload_json != expected_payload {
            return Err(corrupt("Calculator source rejection observation changed"));
        }
        let claim = terminal_index
            .checked_sub(1)
            .and_then(|index| events.get(index))
            .ok_or_else(|| corrupt("Calculator source rejection dispatch claim disappeared"))?;
        let outbox = find_outbox(
            &mut transaction,
            &self.lease_id,
            occurrence_key,
            &self.owner_agent_id,
        )
        .await?
        .ok_or_else(|| corrupt("Calculator source rejection original outbox disappeared"))?;
        verify_record(&record, terminal, claim, &outbox)?;
        transaction
            .rollback()
            .await
            .map_err(crate::cognitive_store::unavailable)?;
        Ok(true)
    }
}
