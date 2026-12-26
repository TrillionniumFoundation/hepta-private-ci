//! A target-validated retirement ACK retained by the original source owner.
//! Public callers cannot construct or deserialize this observation.

use super::*;

#[derive(Clone, Debug)]
pub struct ProductionRetirementAck {
    record: RecordedRetirementAck,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct RecordedRetirementAck {
    pub(crate) schema_version: u16,
    pub(crate) lease_id: String,
    pub(crate) operation_id: String,
    pub(crate) destination_id: String,
    pub(crate) topic: String,
    pub(crate) payload_sha256: Sha256Digest,
    pub(crate) terminal_receipt_sha256: Sha256Digest,
}

impl ProductionRetirementAck {
    /// Called only after the original application adapter validated an actual
    /// ACK, or its exact process-local already-validated ACK cache.
    pub(crate) fn from_validated_target(
        request: &ProductionDispatchRequest,
        terminal: &str,
    ) -> Result<Self, String> {
        if request.payload_sha256 != Sha256Digest::for_bytes(request.payload_json.as_bytes()) {
            return Err("retirement ACK has invalid original application binding".into());
        }
        let outcome = match request.topic.as_str() {
            crate::NOTES_REPLACE_TOPIC_V1 | crate::NOTES_FENCE_TOPIC_V1 => {
                crate::production_notes::NotesTerminalReceipt::from_json(
                    &request.payload_json,
                    terminal,
                )?
                .outcome()
            }
            crate::CALCULATOR_EVALUATE_TOPIC_V1 => {
                crate::production_calculator::CalculatorTerminalReceipt::from_json(
                    &request.payload_json,
                    terminal,
                )?
                .outcome()
            }
            _ => return Err("retirement ACK has invalid original application binding".into()),
        };
        if outcome != LocalReconcileOutcome::Committed {
            return Err("retirement ACK has no applied original application terminal".into());
        }
        Ok(Self {
            record: RecordedRetirementAck {
                schema_version: 1,
                lease_id: request.lease_id.clone(),
                operation_id: request.occurrence_key.clone(),
                destination_id: request.operation_destination_id.clone(),
                topic: request.topic.clone(),
                payload_sha256: request.payload_sha256.clone(),
                terminal_receipt_sha256: Sha256Digest::for_bytes(terminal.as_bytes()),
            },
        })
    }

    pub(crate) fn record(&self) -> &RecordedRetirementAck {
        &self.record
    }

    pub(crate) fn matches(
        &self,
        request: &ProductionDispatchRequest,
        terminal: &str,
    ) -> Result<(), ProductionWriterError> {
        let expected = RecordedRetirementAck {
            schema_version: 1,
            lease_id: request.lease_id.clone(),
            operation_id: request.occurrence_key.clone(),
            destination_id: request.operation_destination_id.clone(),
            topic: request.topic.clone(),
            payload_sha256: request.payload_sha256.clone(),
            terminal_receipt_sha256: Sha256Digest::for_bytes(terminal.as_bytes()),
        };
        if self.record != expected
            || request.payload_sha256 != Sha256Digest::for_bytes(request.payload_json.as_bytes())
        {
            return Err(ProductionWriterError::Invalid(
                "target retirement ACK changed its original operation".into(),
            ));
        }

        Ok(())
    }
}

impl ProductionDurableWriter {
    pub(super) async fn retained_application_terminal_observation(
        &self,
        operation_id: &str,
        topic: &str,
    ) -> Result<
        Option<(ProductionDispatchRequest, LocalReconcileOutcome, String)>,
        ProductionWriterError,
    > {
        let retained = self
            .retained_operation(operation_id)
            .await?
            .ok_or_else(|| {
                ProductionWriterError::Invalid(
                    "application observation has no original operation".to_string(),
                )
            })?;
        if retained.topic != topic {
            return Err(ProductionWriterError::Invalid(
                "application observation targets another topic".to_string(),
            ));
        }
        if !matches!(
            retained.state,
            LocalOutcomeState::Committed | LocalOutcomeState::Rejected
        ) {
            return Ok(None);
        }
        let request = self
            .reconciliation_request(operation_id, retained.operation.destination_id().as_str())
            .await?;
        let mut transaction = self
            .store
            .observation_pool()
            .begin()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        self.lease
            .verify_current_in_transaction(&mut transaction)
            .await?;
        let (kind, event_payload, digest): (String, String, String) = sqlx::query_as(
            "SELECT e.event_kind, e.payload_json, e.payload_sha256
             FROM cognitive_local_events e
             JOIN cognitive_operation_ledger o
               ON o.lease_id = e.lease_id AND o.operation_id = e.occurrence_key
             WHERE e.lease_id = ? AND e.occurrence_key = ?
               AND o.destination_id = ? AND o.semantic_sha256 = ? AND o.payload_sha256 = ?
               AND e.event_kind IN ('reconcile_committed', 'reconcile_rejected', 'notes_fence_excluded')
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
            ProductionWriterError::Invalid("original terminal event disappeared".to_string())
        })?;
        if Sha256Digest::for_bytes(event_payload.as_bytes()).as_str() != digest {
            return Err(ProductionWriterError::Invalid(
                "terminal event digest mismatch".to_string(),
            ));
        }
        let observation = if kind == "notes_fence_excluded" {
            if topic != crate::NOTES_REPLACE_TOPIC_V1
                || retained.state != LocalOutcomeState::Rejected
            {
                return Err(ProductionWriterError::Invalid(
                    "Notes fence exclusion differs from the selected original".to_string(),
                ));
            }
            // Full-chain verification above rechecked the exact committed
            // cancellation and both selected rows in this same snapshot.
            None
        } else {
            let expected = match (retained.state, kind.as_str()) {
                (LocalOutcomeState::Committed, "reconcile_committed") => {
                    LocalReconcileOutcome::Committed
                }
                (LocalOutcomeState::Rejected, "reconcile_rejected") => {
                    LocalReconcileOutcome::Rejected
                }
                _ => {
                    return Err(ProductionWriterError::Invalid(
                        "terminal disposition mismatch".to_string(),
                    ));
                }
            };
            Some((request, expected, event_payload))
        };
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let Some((request, expected, event_payload)) = observation else {
            self.verify_authority().await?;
            self.verify_observation_live_authority()?;
            return Ok(None);
        };
        if expected == LocalReconcileOutcome::Rejected {
            let refused = if crate::production_notes::is_notes_topic(&request.topic) {
                self.lease
                    .has_retained_notes_pre_entry_rejection(operation_id, &event_payload)
                    .await?
            } else if request.topic == crate::CALCULATOR_EVALUATE_TOPIC_V1 {
                self.lease
                    .has_retained_calculator_pre_entry_rejection(operation_id, &event_payload)
                    .await?
            } else {
                return Err(ProductionWriterError::Invalid(
                    "application observation targets another topic".to_string(),
                ));
            };
            if refused {
                self.verify_authority().await?;
                self.verify_observation_live_authority()?;
                return Ok(None);
            }
        }
        let (outcome, receipt) = if terminal_journal::is_typed_terminal_observation(&event_payload)?
        {
            terminal_journal::application_terminal_observation(&request, &event_payload)?
        } else {
            // The actual application decoder at the Notes/Calculator
            // entry validates this raw receipt. No historical digest is
            // invented for the compatibility representation.
            (expected, event_payload)
        };
        if outcome != expected {
            return Err(ProductionWriterError::Invalid(
                "terminal disposition mismatch".to_string(),
            ));
        }
        self.verify_authority().await?;
        self.verify_observation_live_authority()?;
        Ok(Some((request, outcome, receipt)))
    }

    /// Read the original Notes ACK under the actual protected Current and the
    /// lock-only source barrier. Absence is false only for a verified Committed
    /// operation; unknown, foreign, Dirty and fenced observations are errors.
    pub async fn retained_notes_retirement_ack(
        &self,
        operation_id: &str,
    ) -> Result<bool, ProductionWriterError> {
        let original = self
            .retained_operation(operation_id)
            .await?
            .ok_or_else(|| {
                ProductionWriterError::Invalid(
                    "Notes ACK observation has no original operation".to_string(),
                )
            })?;
        if !crate::production_notes::is_notes_topic(&original.topic) {
            return Err(ProductionWriterError::Invalid(
                "not a Notes operation".to_string(),
            ));
        }
        self.retained_application_retirement_ack(operation_id, &original.topic)
            .await
    }

    /// The Calculator counterpart uses the same actual protected Current,
    /// physical lock-only barrier and transaction-settlement guard.
    pub async fn retained_calculator_retirement_ack(
        &self,
        operation_id: &str,
    ) -> Result<bool, ProductionWriterError> {
        self.retained_application_retirement_ack(operation_id, crate::CALCULATOR_EVALUATE_TOPIC_V1)
            .await
    }

    async fn retained_application_retirement_ack(
        &self,
        operation_id: &str,
        topic: &str,
    ) -> Result<bool, ProductionWriterError> {
        self.require_protected_checkpoint_reader().await?;
        let attempt = self.store.commit_gate.transition_attempt();
        let mut acquisition = Box::pin(self.store.begin_checkpoint_barrier());
        let acquisition_attempt = attempt;
        let mut transaction = acquisition
            .as_mut()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        drop(acquisition);
        let settlement = acquisition_attempt;
        let observed = async {
            let retained = self
                .lease
                .retained_application_retirement_ack_transaction(
                    &mut transaction,
                    operation_id,
                    topic,
                )
                .await?;
            self.observe_bound_current_transaction(&mut transaction)
                .await?;
            Ok::<_, ProductionWriterError>(retained.is_some())
        }
        .await;
        #[cfg(test)]
        if observed.is_ok() {
            checkpoint_observation::pause_observation_settlement().await;
        }
        let mut pending = Box::pin(transaction.rollback());
        let rollback_attempt = settlement;
        pending
            .as_mut()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        rollback_attempt.acknowledge();
        let observed = observed?;
        self.require_protected_checkpoint_reader().await?;
        self.retirement_live_check()?;
        Ok(observed)
    }

    pub(super) async fn finish_application_retirement(
        &self,
        acknowledgement: &ProductionRetirementAck,
        already_recorded: bool,
    ) -> Result<(), ProductionWriterError> {
        self.retirement_live_check()?;
        // An exact repeated metadata ACK must not dirty an already Current cut.
        if already_recorded {
            return Ok(());
        }
        self.verify_authority().await?;
        self.lease
            .record_application_retirement_ack(acknowledgement, || {
                self.retirement_live_check()
                    .map_err(|error| error.to_string())
            })
            .await?;
        // This is the existing public path with its own SQL settlement guard,
        // not merely a successful protected protocol reply.
        self.acknowledge_current().await
    }
}
