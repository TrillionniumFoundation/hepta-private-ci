//! Append the exact source-era exclusion row for migration fixtures only.
//! This module is absent from production builds. The current permission path
//! remains strict and cannot append a new exclusion from a raw observation.

use super::*;

pub(crate) async fn append_source_era_notes_exclusion(
    handle: &LocalLeaseOutbox,
    proof: &crate::production_notes::NotesFenceProof,
) -> Result<(), LocalLeaseOutboxError> {
    let mut transaction = handle.store.begin_write_transaction().await?;
    handle
        .verify_current_in_transaction(&mut transaction)
        .await?;
    let original = find_outbox(
        &mut transaction,
        &handle.lease_id,
        proof.original_operation_id(),
        &handle.owner_agent_id,
    )
    .await?
    .ok_or_else(|| corrupt("source fixture original outbox is absent"))?;
    let cancellation = find_outbox(
        &mut transaction,
        &handle.lease_id,
        proof.cancellation_operation_id(),
        &handle.owner_agent_id,
    )
    .await?
    .ok_or_else(|| corrupt("source fixture cancellation outbox is absent"))?;
    let terminal = find_transition(
        &mut transaction,
        &handle.lease_id,
        proof.cancellation_operation_id(),
        "reconcile_committed",
        &handle.owner_agent_id,
    )
    .await?
    .ok_or_else(|| corrupt("source fixture cancellation is not committed"))?;
    if original.topic != crate::NOTES_REPLACE_TOPIC_V1
        || cancellation.topic != crate::NOTES_FENCE_TOPIC_V1
        || current_outcome(
            &mut transaction,
            &handle.lease_id,
            proof.original_operation_id(),
            &handle.owner_agent_id,
        )
        .await?
            != LocalOutcomeState::Indeterminate
    {
        return Err(corrupt(
            "source fixture does not have its original source states",
        ));
    }
    let payload = proof
        .settlement_json()
        .map_err(LocalLeaseOutboxError::Invalid)?;
    // Source16d verified the unchanged raw cancellation receipt against these
    // exact event/outbox bindings before appending this causal exclusion.
    crate::production_notes::verify_fence_settlement(
        &payload,
        proof.original_operation_id(),
        &original.payload_json,
        proof.cancellation_operation_id(),
        &cancellation.payload_json,
        crate::production_notes::NotesFenceTerminalEvent {
            event_id: &terminal.event_id,
            event_sha256: &terminal.event_sha256,
            receipt: &terminal.payload_json,
        },
    )
    .map_err(corrupt)?;
    let sequence = next_event_sequence(&mut transaction, &handle.lease_id).await?;
    let previous = event_head(&mut transaction, &handle.lease_id).await?;
    let event_id = journal_row_id("event", &handle.lease_id, sequence);
    let payload_sha256 = Sha256Digest::for_bytes(payload.as_bytes());
    let event_sha256 = event_digest(
        &handle.lease_id,
        sequence,
        &event_id,
        proof.original_operation_id(),
        &handle.owner_agent_id,
        handle.generation,
        &handle.fencing_token,
        "notes_fence_excluded",
        &payload_sha256,
        &previous,
    );
    insert_event(
        &mut transaction,
        EventInsert {
            lease_id: &handle.lease_id,
            sequence,
            event_id: &event_id,
            occurrence_key: proof.original_operation_id(),
            owner: &handle.owner_agent_id,
            generation: handle.generation,
            fencing_token: &handle.fencing_token,
            kind: "notes_fence_excluded",
            payload_json: &payload,
            payload_sha256: &payload_sha256,
            previous_sha256: &previous,
            event_sha256: &event_sha256,
        },
    )
    .await?;
    transaction
        .commit()
        .await
        .map_err(crate::cognitive_store::unavailable)?;
    Ok(())
}
