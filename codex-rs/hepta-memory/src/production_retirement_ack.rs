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
            crate::NOTES_REPLACE_TOPIC_V1 => {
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
    /// Read the original Notes ACK under the actual protected Current and the
    /// lock-only source barrier. Absence is false only for a verified Committed
    /// operation; unknown, foreign, Dirty and fenced observations are errors.
    pub async fn retained_notes_retirement_ack(
        &self,
        operation_id: &str,
    ) -> Result<bool, ProductionWriterError> {
        self.retained_application_retirement_ack(operation_id, crate::NOTES_REPLACE_TOPIC_V1)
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
        self.verify_authority().await?;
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
