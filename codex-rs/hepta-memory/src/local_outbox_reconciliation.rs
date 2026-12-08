//! Original reconciliation transaction with typed HOS2 evidence and unchanged generic payloads.

use super::*;
use crate::production_hos2::Hos2ProtocolConflict;
use crate::production_hos2::Hos2TerminalReceipt;

#[derive(Clone, Copy)]
enum ReconciliationEvidence<'a> {
    General(LocalReconcileOutcome),
    Hos2Terminal(&'a Hos2TerminalReceipt),
    Hos2ProtocolConflict(&'a Hos2ProtocolConflict),
}

impl LocalLeaseOutbox {
    /// Reconcile an indeterminate local intent.
    ///
    /// Reconciliation is the only outcome transition allowed to cross a lease
    /// generation.  A successor may settle an occurrence admitted by an older
    /// generation only after that exact source fence is terminal in the
    /// verified append-only lease chain.  This deliberately does *not* make an
    /// inherited queued occurrence dispatchable: unknown external effects are
    /// reconciled, never blindly resent.
    ///
    /// `StillIndeterminate` remains an idempotent observation. If an earlier
    /// generation already recorded that observation, a successor may return
    /// the existing receipt and later record the terminal observation under
    /// its current fence.
    pub async fn reconcile(
        &self,
        occurrence_key: impl Into<String>,
        outcome: LocalReconcileOutcome,
    ) -> Result<LocalOutcomeReceipt, LocalLeaseOutboxError> {
        self.reconcile_with_payload(occurrence_key.into(), outcome, outcome.as_str().to_string())
            .await
    }

    /// Retain an owner-validated observation in the same event and transaction
    /// as its outcome. The ordinary reconciliation API keeps its legacy payload.
    pub(crate) async fn reconcile_with_payload(
        &self,
        occurrence_key: String,
        outcome: LocalReconcileOutcome,
        payload: String,
    ) -> Result<LocalOutcomeReceipt, LocalLeaseOutboxError> {
        self.append_reconciliation(
            occurrence_key,
            ReconciliationEvidence::General(outcome),
            payload,
        )
        .await
    }

    pub(crate) async fn reconcile_hos2_terminal(
        &self,
        occurrence_key: &str,
        receipt: &Hos2TerminalReceipt,
    ) -> Result<LocalOutcomeReceipt, LocalLeaseOutboxError> {
        self.append_reconciliation(
            occurrence_key.to_string(),
            ReconciliationEvidence::Hos2Terminal(receipt),
            receipt.to_json().map_err(LocalLeaseOutboxError::Invalid)?,
        )
        .await
    }

    pub(crate) async fn record_hos2_protocol_conflict(
        &self,
        occurrence_key: &str,
        evidence: &Hos2ProtocolConflict,
    ) -> Result<LocalOutcomeReceipt, LocalLeaseOutboxError> {
        self.append_reconciliation(
            occurrence_key.to_string(),
            ReconciliationEvidence::Hos2ProtocolConflict(evidence),
            evidence.to_json().map_err(LocalLeaseOutboxError::Invalid)?,
        )
        .await
    }

    async fn append_reconciliation(
        &self,
        occurrence_key: String,
        evidence: ReconciliationEvidence<'_>,
        payload: String,
    ) -> Result<LocalOutcomeReceipt, LocalLeaseOutboxError> {
        validate_text(&occurrence_key, "occurrence key", /*max_bytes*/ 512)?;
        validate_text(
            &payload,
            "reconciliation payload",
            /*max_bytes*/ 65_536,
        )?;
        let outcome = match evidence {
            ReconciliationEvidence::General(outcome) => outcome,
            ReconciliationEvidence::Hos2Terminal(receipt) => receipt.outcome(),
            ReconciliationEvidence::Hos2ProtocolConflict(_) => {
                LocalReconcileOutcome::StillIndeterminate
            }
        };
        let (kind, resulting_state) =
            if matches!(evidence, ReconciliationEvidence::Hos2ProtocolConflict(_)) {
                // Disable only the original local intent; this never claims that
                // an external effect has been undone or is terminal.
                ("rolled_back", LocalOutcomeState::RolledBack)
            } else {
                match outcome {
                    LocalReconcileOutcome::Committed => {
                        ("reconcile_committed", LocalOutcomeState::Committed)
                    }
                    LocalReconcileOutcome::Rejected => {
                        ("reconcile_rejected", LocalOutcomeState::Rejected)
                    }
                    LocalReconcileOutcome::StillIndeterminate => (
                        "reconcile_still_indeterminate",
                        LocalOutcomeState::Indeterminate,
                    ),
                }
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

        if outbox.topic == crate::HOS2_INSTALL_TOPIC_V1 {
            match evidence {
                ReconciliationEvidence::Hos2Terminal(receipt) => receipt
                    .matches(&outbox.payload_json)
                    .map_err(LocalLeaseOutboxError::Invalid)?,
                ReconciliationEvidence::Hos2ProtocolConflict(conflict) => conflict
                    .matches(&occurrence_key, &outbox.payload_json)
                    .map_err(LocalLeaseOutboxError::Invalid)?,
                ReconciliationEvidence::General(LocalReconcileOutcome::StillIndeterminate) => {}
                ReconciliationEvidence::General(
                    LocalReconcileOutcome::Committed | LocalReconcileOutcome::Rejected,
                ) => {
                    return Err(LocalLeaseOutboxError::AccessDenied(
                        "HOS2 terminal settlement requires the native observation owner"
                            .to_string(),
                    ));
                }
            }
        } else if !matches!(evidence, ReconciliationEvidence::General(_)) {
            return Err(LocalLeaseOutboxError::Invalid(
                "HOS2 observation targets a different outbox".to_string(),
            ));
        }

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
