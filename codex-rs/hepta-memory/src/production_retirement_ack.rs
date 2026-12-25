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
        if !matches!(
            request.topic.as_str(),
            crate::NOTES_REPLACE_TOPIC_V1
                | crate::NOTES_FENCE_TOPIC_V1
                | crate::CALCULATOR_EVALUATE_TOPIC_V1
        ) || request.payload_sha256 != Sha256Digest::for_bytes(request.payload_json.as_bytes())
        {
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
    /// Read an original application observation in one verified source snapshot.
    /// This adds no event, permit or external effect. Unknown/foreign/malformed
    /// source data remains an error; a nonterminal original operation is None.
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
            .observation_request(operation_id, retained.operation.destination_id().as_str())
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
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        // Release this physical reader before the independent source-only
        // record verifier acquires a reader. Never wait for our own connection.
        let source_only_rejection = if kind == "reconcile_rejected"
            && retained.state == LocalOutcomeState::Rejected
        {
            match topic {
                crate::NOTES_REPLACE_TOPIC_V1 => {
                    self.lease
                        .has_retained_notes_pre_entry_rejection(operation_id, &event_payload)
                        .await?
                }
                crate::CALCULATOR_EVALUATE_TOPIC_V1 => {
                    self.lease
                        .has_retained_calculator_pre_entry_rejection(operation_id, &event_payload)
                        .await?
                }
                _ => false,
            }
        } else {
            false
        };
        let observation = if source_only_rejection {
            None
        } else if kind == "notes_fence_excluded" {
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
            let (outcome, receipt) =
                terminal_journal::application_terminal_observation(&request, &event_payload)
                    .or_else(|error| {
                        // Source-era application observations are data only.
                        // New retirement still requires the original envelope.
                        match request.topic.as_str() {
                            crate::NOTES_REPLACE_TOPIC_V1 | crate::NOTES_FENCE_TOPIC_V1 => {
                                let legacy = crate::production_notes::legacy_terminal_receipt(
                                    &request.topic,
                                    &request.operation_semantic_sha256,
                                    &request.operation_subject_id,
                                    request.operation_policy_generation,
                                    &request.payload_json,
                                    &event_payload,
                                )
                                .map_err(ProductionWriterError::Invalid)?;
                                Ok((legacy.outcome(), legacy.as_str().to_string()))
                            }
                            crate::CALCULATOR_EVALUATE_TOPIC_V1 => {
                                let legacy = crate::production_calculator::legacy_terminal_receipt(
                                    &request.topic,
                                    &request.operation_semantic_sha256,
                                    &request.operation_subject_id,
                                    request.operation_policy_generation,
                                    &request.payload_json,
                                    &event_payload,
                                )
                                .map_err(ProductionWriterError::Invalid)?;
                                Ok((legacy.outcome(), legacy.as_str().to_string()))
                            }
                            _ => Err(error),
                        }
                    })?;
            if outcome != expected {
                return Err(ProductionWriterError::Invalid(
                    "terminal disposition mismatch".to_string(),
                ));
            }
            Some((request, outcome, receipt))
        };
        self.verify_readonly_authority().await?;
        Ok(observation)
    }

    /// Observe one original Notes ACK under the original SQLite barrier and
    /// the actual bound protected Current. This cannot publish, dispatch or ACK.
    /// Missing ACK is false; unknown operation, non-Committed state, corruption
    /// and an unmanaged/Dirty/uncertain owner are errors.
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

    /// The Calculator counterpart of retained_notes_retirement_ack.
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
        self.require_protected_retirement_reader().await?;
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
        self.require_protected_retirement_reader().await?;
        observed
    }

    pub(super) async fn finish_application_retirement(
        &self,
        acknowledgement: &ProductionRetirementAck,
        already_recorded: bool,
    ) -> Result<(), ProductionWriterError> {
        self.retirement_live_check()?;
        // Re-ACK of the same original operation is metadata-only. It must not
        // append another event or dirty an already protected Current.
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
        // Publish the guarded write through the same settlement-aware Current
        // path. Unmanaged callers retain their original live-owner contract.
        if self.store.commit_gate.is_managed() {
            self.acknowledge_current().await
        } else {
            self.retirement_live_check()
        }
    }
}
