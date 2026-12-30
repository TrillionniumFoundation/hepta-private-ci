// Explicit single-request group commit. The ordinary V1 entry points and line
// encodings are unchanged. Nothing is dispatched inside this operation.
impl DurableInferenceControl {
    pub fn admit_feature_group_fixture(
        &mut self,
        now_ms: u64,
        ordinary: super::InferenceRequest,
        reservation: super::Reservation,
        assignment: super::Assignment,
        request: NeuronFeatureRequestV1,
        runtime: NeuronModelRuntimeTupleV1,
    ) -> Result<(), Error> {
        use super::Event as E;
        self.require_neuron_writer()?;
        super::validate_request(now_ms, &ordinary)?;
        super::validate_reservation(now_ms, &reservation)?;
        super::validate_assignment(&assignment)?;
        let id = ordinary.request_id.clone();
        super::validate_identity(&id, "request")?;
        if self.records.contains_key(&id)
            || self.native.records.contains_key(&id)
            || id != request.request_id.as_str()
        {
            return Err(Error::Conflict);
        }
        if self.records.len() + self.native.records.len() >= self.capacity {
            return Err(Error::CapacityExceeded);
        }
        if reservation.maximum_tokens < ordinary.maximum_tokens {
            return Err(Error::UsageExceeded);
        }
        if now_ms >= ordinary.deadline_ms || now_ms >= reservation.valid_until_ms {
            return Err(Error::InvalidTransition);
        }
        let mut records = self.records.clone();
        let mut bytes = String::new();
        let mut push = |event: E| -> Result<u64, Error> {
            super::apply_event(&mut records, &event, false)?;
            bytes.push_str(&super::encode_event(&event));
            bytes.push('\n');
            Ok(records.get(&id).ok_or(Error::RequestNotFound)?.revision)
        };
        let revision = push(E::Submit(ordinary))?;
        let revision = push(E::Reserve {
            request_id: id.clone(),
            expected_revision: revision,
            reservation,
        })?;
        push(E::Assign {
            request_id: id.clone(),
            expected_revision: revision,
            assignment,
        })?;
        let fact = NeuronFeatureJournalRecordV1 {
            request,
            runtime,
            receipt: None,
        };
        let event = Event::begin(&fact);
        let encoded = format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&event).map_err(|_| Error::CorruptJournal("neuron encode"))?
        );
        if encoded.len() > MAX_EVENT_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let mut next = self.neuron.clone();
        next.apply(event, &records)?;
        let reserved = self
            .capture
            .pending_response_bytes()
            .checked_add(next.pending_receipt_bytes())
            .ok_or(Error::ArithmeticOverflow)?;
        bytes.push_str(&encoded);
        self.append_with_reserved_bytes(&bytes, reserved)?;
        self.neuron = next;
        self.records = records;
        Ok(())
    }
}
