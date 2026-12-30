// One sync for the contiguous feature observation and ordinary settlement.
// A durable first line without the second remains an unsettled observation.
impl DurableInferenceControl {
    pub fn settle_feature_group_fixture(
        &mut self,
        request: &NeuronFeatureRequestV1,
        runtime: NeuronModelRuntimeTupleV1,
        observation: NeuronFeatureObservationV1,
        units: u64,
    ) -> Result<NeuronFeatureReceiptV1, Error> {
        self.require_neuron_writer()?;
        let id = request.request_id.as_str();
        let fact = self
            .neuron_feature_record(request)?
            .ok_or(Error::RequestNotFound)?;
        if fact.receipt.is_some()
            || fact.runtime != runtime
            || observation.status != NeuronFeatureTerminalStatusV1::Succeeded
        {
            return Err(Error::Conflict);
        }
        let row = self.records.get(id).ok_or(Error::RequestNotFound)?;
        validate_binding(fact, row)?;
        if row.state != RequestState::Assigned {
            return Err(Error::InvalidTransition);
        }
        let res = row.reservation.as_ref().ok_or(Error::ReservationMismatch)?;
        let worker = row.assignment.as_ref().ok_or(Error::AssignmentMismatch)?;
        if units == 0 || units > res.quota_units {
            return Err(Error::UsageExceeded);
        }
        let receipt = build_neuron_feature_receipt_v1(request, runtime, observation)
            .map_err(|_| Error::InvalidDigest("neuron observation"))?;
        crate::verify_neuron_feature_receipt_v1(request, &receipt)
            .map_err(|_| Error::InvalidDigest("neuron receipt"))?;
        let a = Event::observation(id, &receipt);
        let mut text = format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&a).map_err(|_| Error::CorruptJournal("neuron encode"))?
        );
        if text.len() > MAX_EVENT_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let mut next = self.neuron.clone();
        next.apply(a, &self.records)?;
        let obs = super::TerminalObservation {
            request_id: id.into(),
            reservation_id: res.reservation_id.clone(),
            worker_id: worker.worker_id.clone(),
            worker_generation: worker.worker_generation,
            model_digest: row.request.model_digest.clone(),
            payload_digest: row.request.payload_digest.clone(),
            terminal_observed: true,
            terminal_status: Some(RequestState::Completed),
            output_digest: Some(receipt.output_digest.to_string()),
            consumed_tokens: 0,
            usage_units: units,
        };
        super::validate_observation(&obs)?;
        super::validate_digest(&receipt.receipt_digest.to_string(), "observation")?;
        let b = super::Event::Settle {
            request_id: id.into(),
            expected_revision: row.revision,
            observation_digest: receipt.receipt_digest.to_string(),
            observation: obs,
        };
        let mut records = self.records.clone();
        super::apply_event(&mut records, &b, false)?;
        let updated = records.get(id).ok_or(Error::RequestNotFound)?;
        if updated.state != RequestState::Completed
            || updated.usage_units != units
            || updated.terminal_observation_digest != Some(receipt.receipt_digest.to_string())
        {
            return Err(Error::Conflict);
        }
        text.push_str(&super::encode_event(&b));
        text.push('\n');
        let reserved = self
            .capture
            .pending_response_bytes()
            .checked_add(next.pending_receipt_bytes())
            .ok_or(Error::ArithmeticOverflow)?;
        self.append_with_reserved_bytes(&text, reserved)?;
        self.neuron = next;
        self.records = records;
        Ok(receipt)
    }
}
