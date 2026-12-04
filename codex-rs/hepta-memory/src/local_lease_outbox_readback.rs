//! Read one committed semantic occurrence through the original lease owner.

use super::*;

pub(crate) struct CommittedOccurrenceReadback {
    pub generation: u64,
    pub intent_json: String,
    pub commit_json: String,
    pub event_id: String,
    pub outbox_id: String,
    pub commit_event_id: String,
}

impl LocalLeaseOutbox {
    pub(crate) async fn read_committed_occurrence_in_transaction(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        occurrence_key: &str,
        expected_topic: &str,
    ) -> Result<Option<CommittedOccurrenceReadback>, LocalLeaseOutboxError> {
        validate_text(occurrence_key, "occurrence key", /*max_bytes*/ 512)?;
        let lease = self.current_lease(transaction).await?;
        ensure_current_active(&lease, self)?;
        let Some(admission) = find_admission(
            transaction,
            &self.lease_id,
            occurrence_key,
            &self.owner_agent_id,
        )
        .await?
        else {
            return Ok(None);
        };
        let outbox = find_outbox(
            transaction,
            &self.lease_id,
            occurrence_key,
            &self.owner_agent_id,
        )
        .await?
        .ok_or_else(|| corrupt("semantic admission has no paired outbox"))?;
        verify_occurrence_pair_incremental(
            &self.lease_id,
            &self.owner_agent_id,
            &admission,
            &outbox,
        )?;
        ensure_occurrence_readable(transaction, self, &admission, &outbox).await?;
        if outbox.topic != expected_topic
            || current_outcome(
                transaction,
                &self.lease_id,
                occurrence_key,
                &self.owner_agent_id,
            )
            .await?
                != LocalOutcomeState::Committed
        {
            return Err(LocalLeaseOutboxError::IllegalTransition(
                "semantic occurrence is not a committed mutation of the requested kind".into(),
            ));
        }
        let terminal = find_transition(
            transaction,
            &self.lease_id,
            occurrence_key,
            "reconcile_committed",
            &self.owner_agent_id,
        )
        .await?
        .ok_or_else(|| corrupt("semantic commit marker is missing"))?;
        // Exact journal linkage alone does not prove an atomic domain mutation.
        // The semantic reader separately requires the private same-tx marker.
        if terminal.generation != admission.generation
            || terminal.fencing_token != admission.fencing_token
            || terminal.sequence
                != admission
                    .sequence
                    .checked_add(1)
                    .ok_or_else(|| corrupt("semantic event sequence overflow"))?
            || terminal.previous_sha256 != admission.event_sha256
        {
            return Err(corrupt(
                "semantic commit does not follow its original admission",
            ));
        }
        Ok(Some(CommittedOccurrenceReadback {
            generation: admission.generation,
            intent_json: admission.payload_json,
            commit_json: terminal.payload_json,
            event_id: admission.event_id,
            outbox_id: outbox.outbox_id,
            commit_event_id: terminal.event_id,
        }))
    }
}
