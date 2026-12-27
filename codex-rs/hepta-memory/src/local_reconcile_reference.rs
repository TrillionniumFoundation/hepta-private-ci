//! Frozen original transaction-control body; original helpers remain shared.
use super::EventInsert;
use super::LocalLeaseOutbox;
use super::LocalLeaseOutboxError;
use super::LocalOutcomeReceipt;
use super::LocalOutcomeState;
use super::LocalReconcileOutcome;
use super::Sha256Digest;
use super::corrupt;
use super::current_outcome;
use super::ensure_current_active;
use super::event_digest;
use super::event_head;
use super::find_admission;
use super::find_outbox;
use super::find_transition;
use super::insert_event;
use super::journal_row_id;
use super::latest_occurrence_event;
use super::lease_fence_is_terminal;
use super::next_event_sequence;
use super::validate_text;
use super::verify_occurrence_pair_incremental;

impl LocalLeaseOutbox {
    pub(crate) async fn frozen_original_reconcile_with_payload(
        &self,
        occurrence_key: String,
        outcome: LocalReconcileOutcome,
        payload: String,
    ) -> Result<LocalOutcomeReceipt, LocalLeaseOutboxError> {
        validate_text(&occurrence_key, "occurrence key", /*max_bytes*/ 512)?;
        validate_text(
            &payload,
            "reconciliation payload",
            /*max_bytes*/ 65_536,
        )?;
        let (kind, resulting_state) = match outcome {
            LocalReconcileOutcome::Committed => {
                ("reconcile_committed", LocalOutcomeState::Committed)
            }
            LocalReconcileOutcome::Rejected => ("reconcile_rejected", LocalOutcomeState::Rejected),
            LocalReconcileOutcome::StillIndeterminate => (
                "reconcile_still_indeterminate",
                LocalOutcomeState::Indeterminate,
            ),
        };
        let payload_sha256 = Sha256Digest::for_bytes(payload.as_bytes());

        let mut transaction = self
            .store
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(crate::cognitive_store::unavailable)?;
        let lease = self.current_lease(&mut transaction).await?;
        ensure_current_active(&lease, self)?;
        let admission = find_admission(
            &mut transaction,
            &self.lease_id,
            &occurrence_key,
            &self.owner_agent_id,
        )
        .await?
        .ok_or_else(|| {
            LocalLeaseOutboxError::IllegalTransition(format!(
                "occurrence {occurrence_key} has no admitted event"
            ))
        })?;
        let outbox = find_outbox(
            &mut transaction,
            &self.lease_id,
            &occurrence_key,
            &self.owner_agent_id,
        )
        .await?
        .ok_or_else(|| corrupt("event admission has no paired outbox row"))?;
        verify_occurrence_pair_incremental(
            &self.lease_id,
            &self.owner_agent_id,
            &admission,
            &outbox,
        )?;

        let current = current_outcome(
            &mut transaction,
            &self.lease_id,
            &occurrence_key,
            &self.owner_agent_id,
        )
        .await?;
        if current != LocalOutcomeState::Indeterminate {
            return Err(LocalLeaseOutboxError::IllegalTransition(format!(
                "occurrence is already in {} state",
                current.as_str()
            )));
        }

        let latest = latest_occurrence_event(
            &mut transaction,
            &self.lease_id,
            &occurrence_key,
            &self.owner_agent_id,
        )
        .await?
        .ok_or_else(|| corrupt("occurrence event chain is missing"))?;
        let current_fence =
            latest.generation == self.generation && latest.fencing_token == self.fencing_token;
        let admission_fence = admission.generation == self.generation
            && admission.fencing_token == self.fencing_token
            && outbox.generation == self.generation
            && outbox.fencing_token == self.fencing_token;
        if !current_fence
            && !admission_fence
            && (latest.generation >= self.generation
                || !lease_fence_is_terminal(
                    &mut transaction,
                    &self.lease_id,
                    latest.generation,
                    &latest.fencing_token,
                )
                .await?)
        {
            return Err(LocalLeaseOutboxError::StaleFence(
                    "indeterminate occurrence source fence is not terminal for successor reconciliation"
                        .to_string(),
                ));
        }

        if let Some(existing) = find_transition(
            &mut transaction,
            &self.lease_id,
            &occurrence_key,
            kind,
            &self.owner_agent_id,
        )
        .await?
        {
            if existing.payload_sha256 != payload_sha256 {
                return Err(LocalLeaseOutboxError::CasConflict(
                    "reconciliation replay changed its outcome payload".to_string(),
                ));
            }
            transaction
                .commit()
                .await
                .map_err(crate::cognitive_store::unavailable)?;
            return Ok(LocalOutcomeReceipt {
                lease_id: self.lease_id.clone(),
                occurrence_key,
                state: resulting_state,
                event_id: existing.event_id.clone(),
                external_effect: false,
            });
        }

        let sequence = next_event_sequence(&mut transaction, &self.lease_id).await?;
        let previous = event_head(&mut transaction, &self.lease_id).await?;
        let event_id = journal_row_id("event", &self.lease_id, sequence);
        let digest = event_digest(
            &self.lease_id,
            sequence,
            &event_id,
            &occurrence_key,
            &self.owner_agent_id,
            self.generation,
            &self.fencing_token,
            kind,
            &payload_sha256,
            &previous,
        );
        insert_event(
            &mut transaction,
            EventInsert {
                lease_id: &self.lease_id,
                sequence,
                event_id: &event_id,
                occurrence_key: &occurrence_key,
                owner: &self.owner_agent_id,
                generation: self.generation,
                fencing_token: &self.fencing_token,
                kind,
                payload_json: &payload,
                payload_sha256: &payload_sha256,
                previous_sha256: &previous,
                event_sha256: &digest,
            },
        )
        .await?;
        transaction
            .commit()
            .await
            .map_err(crate::cognitive_store::unavailable)?;
        Ok(LocalOutcomeReceipt {
            lease_id: self.lease_id.clone(),
            occurrence_key,
            state: resulting_state,
            event_id,
            external_effect: false,
        })
    }
}
