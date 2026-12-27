impl NativeJournal {
    pub(super) fn replay(&mut self, json: &str) -> Result<(), Error> {
        let event =
            serde_json::from_str(json).map_err(|_| Error::CorruptJournal("native decode"))?;
        self.apply(event)
    }

    fn apply(&mut self, event: Event) -> Result<(), Error> {
        if let Event::CheckpointReference {
            generation,
            checkpoint_path,
            checkpoint_digest,
            archive_segment_digest,
            archive_chain_digest,
        } = event
        {
            return self.apply_checkpoint_reference(
                generation,
                &checkpoint_path,
                &checkpoint_digest,
                &archive_segment_digest,
                &archive_chain_digest,
            );
        }
        if let Event::Reserve {
            request,
            maximum_in_flight,
        } = event
        {
            validate_native_request(&request)?;
            if !(1..=256).contains(&maximum_in_flight) {
                return Err(Error::CapacityExceeded);
            }
            if self
                .maximum_in_flight
                .is_some_and(|limit| limit != maximum_in_flight)
                || self.records.contains_key(&request.request_id)
            {
                return Err(Error::Conflict);
            }
            if self.in_flight_count >= maximum_in_flight {
                return Err(Error::CapacityExceeded);
            }
            let record = NativeRunRecord {
                request,
                revision: 1,
                state: NativeReservationState::Reserved,
                dispatch: None,
                turn_id: None,
                cancel_requested: false,
                pre_dispatch_stop: None,
                owner_binding: None,
                owner_abort: None,
                terminal_owner: None,
                terminal_publication: None,
                dispatch_rejection: None,
                observation: None,
                execution_binding: None,
                protected_output: None,
                reconciliation: None,
                retirement: None,
            };
            let in_flight_count = self
                .in_flight_count
                .checked_add(1)
                .ok_or(Error::ArithmeticOverflow)?;
            let pending_headroom_bytes = self
                .pending_headroom_bytes
                .checked_add(record_headroom(&record))
                .ok_or(Error::ArithmeticOverflow)?;
            self.maximum_in_flight = Some(maximum_in_flight);
            self.in_flight_count = in_flight_count;
            self.pending_headroom_bytes = pending_headroom_bytes;
            self.records
                .insert(record.request.request_id.clone(), record);
            return Ok(());
        }
        let id = match &event {
            Event::Reserve { .. } | Event::CheckpointReference { .. } => {
                return Err(Error::InvalidTransition);
            }
            Event::BindExecution { request_id, .. }
            | Event::BindOwner { request_id, .. }
            | Event::BindTerminalOwner { request_id, .. }
            | Event::TerminalPublicationFailed { request_id, .. }
            | Event::TerminalPublicationAcknowledged { request_id, .. }
            | Event::TerminalStateWinner { request_id, .. }
            | Event::PrepareOwnerAbort { request_id, .. }
            | Event::AcknowledgeOwnerAbort { request_id, .. }
            | Event::Dispatch { request_id, .. }
            | Event::Started { request_id, .. }
            | Event::RejectBeforeStart { request_id, .. }
            | Event::Cancel { request_id }
            | Event::Stop { request_id, .. }
            | Event::AbortBeforeEffect { request_id, .. }
            | Event::Observe { request_id, .. }
            | Event::RefineUsage { request_id, .. }
            | Event::Reconcile { request_id, .. }
            | Event::Retire { request_id, .. } => request_id,
        };
        let record = self.records.get_mut(id).ok_or(Error::RequestNotFound)?;
        let was_in_flight = record.state != NativeReservationState::Released;
        let previous_headroom = record_headroom(record);
        match event {
            Event::Reserve { .. } | Event::CheckpointReference { .. } => {
                return Err(Error::InvalidTransition);
            }
            Event::BindExecution { binding, .. } => {
                if record.state != NativeReservationState::Reserved
                    || record.execution_binding.is_some()
                {
                    return Err(Error::InvalidTransition);
                }
                validate_execution_binding(record, &binding)?;
                record.execution_binding = Some(binding);
            }
            Event::BindOwner { binding, .. } => {
                if record.state != NativeReservationState::Reserved
                    || record.owner_binding.is_some()
                    || record.owner_abort.is_some()
                {
                    return Err(Error::InvalidTransition);
                }
                binding.validate()?;
                record.owner_binding = Some(binding);
            }
            Event::BindTerminalOwner { binding, .. } => {
                apply_terminal_owner(record, binding)?;
            }
            Event::TerminalPublicationFailed {
                publication_digest,
                error_digest,
                ..
            } => {
                apply_terminal_publication_failure(record, &publication_digest, &error_digest)?;
            }
            Event::TerminalPublicationAcknowledged {
                publication_digest,
                owner_revision,
                ..
            } => {
                apply_terminal_publication_ack(record, &publication_digest, owner_revision)?;
            }
            Event::TerminalStateWinner {
                publication_digest,
                winner,
                ..
            } => {
                apply_terminal_state_winner(record, &publication_digest, winner)?;
            }
            Event::PrepareOwnerAbort {
                binding, reason, ..
            } => {
                if record.state != NativeReservationState::Reserved {
                    return Err(Error::InvalidTransition);
                }
                prepare_owner_abort(record, binding, reason)?;
            }
            Event::AcknowledgeOwnerAbort {
                binding,
                reason,
                owner_revision,
                ..
            } => {
                if record.state != NativeReservationState::AbortPendingOwner {
                    return Err(Error::InvalidTransition);
                }
                let notice = record
                    .owner_abort
                    .as_mut()
                    .ok_or(Error::InvalidTransition)?;
                if notice.binding != binding
                    || notice.reason != reason
                    || notice.acknowledged_revision.is_some()
                    || binding.expected_revision.checked_add(/*rhs*/ 1) != Some(owner_revision)
                {
                    return Err(Error::Conflict);
                }
                notice.acknowledged_revision = Some(owner_revision);
                record.state = NativeReservationState::Released;
            }
            Event::Dispatch { dispatch, .. } => {
                if record.state != NativeReservationState::Reserved {
                    return Err(Error::InvalidTransition);
                }
                validate_dispatch(&dispatch)?;
                if let Some(binding) = &record.execution_binding
                    && dispatch.model_provider != binding.provider_id
                {
                    return Err(Error::AssignmentMismatch);
                }
                record.dispatch = Some(dispatch);
                record.state = NativeReservationState::Dispatching;
            }
            Event::Started { turn_id, .. } => {
                if record.state != NativeReservationState::Dispatching
                    || record.dispatch_rejection.is_some()
                {
                    return Err(Error::InvalidTransition);
                }
                validate_identity(&turn_id, "native turn")?;
                record.turn_id = Some(turn_id);
                record.state = NativeReservationState::Running;
            }
            Event::RejectBeforeStart { rejection, .. } => {
                if record.state != NativeReservationState::Dispatching
                    || record.turn_id.is_some()
                    || record.observation.is_some()
                    || rejection.reason.is_empty()
                    || rejection.reason.len() > 4096
                {
                    return Err(Error::InvalidTransition);
                }
                validate_digest(&rejection.response_digest, "native dispatch rejection")?;
                if rejection.retry_safe_before_admission
                    && !matches!(
                        rejection.status,
                        NativeDispatchRejectionStatus::Overloaded
                            | NativeDispatchRejectionStatus::Unavailable
                    )
                {
                    return Err(Error::InvalidTransition);
                }
                let safe_before_admission = rejection.retry_safe_before_admission;
                record.dispatch_rejection = Some(rejection);
                record.state = if safe_before_admission {
                    NativeReservationState::Released
                } else {
                    NativeReservationState::Indeterminate
                };
            }
            Event::Cancel { .. } => {
                if record.state == NativeReservationState::Released
                    || record.state == NativeReservationState::Reserved
                    || record.state == NativeReservationState::AbortPendingOwner
                {
                    return Err(Error::InvalidTransition);
                }
                record.cancel_requested = true;
                record.state = NativeReservationState::Cancelling;
            }
            Event::Stop { reason, .. } => {
                if record.state != NativeReservationState::Reserved
                    || record.turn_id.is_some()
                    || reason.is_empty()
                    || reason.len() > 4096
                {
                    return Err(Error::InvalidTransition);
                }
                if let Some(binding) = record.owner_binding.clone() {
                    prepare_owner_abort(record, binding, reason)?;
                } else {
                    record.pre_dispatch_stop = Some(reason);
                    record.state = NativeReservationState::Released;
                }
            }
            Event::AbortBeforeEffect { reason, .. } => {
                if record.state != NativeReservationState::Dispatching
                    || record.turn_id.is_some()
                    || record.observation.is_some()
                    || record.dispatch_rejection.is_some()
                    || record.cancel_requested
                    || reason.is_empty()
                    || reason.len() > 4096
                {
                    return Err(Error::InvalidTransition);
                }
                if let Some(binding) = record.owner_binding.clone() {
                    prepare_owner_abort(record, binding, reason)?;
                } else {
                    record.pre_dispatch_stop = Some(reason);
                    record.state = NativeReservationState::Released;
                }
            }
            Event::Observe {
                output,
                protected_output,
                ..
            } => {
                if record.dispatch_rejection.is_some() || record.owner_abort.is_some() {
                    return Err(Error::InvalidTransition);
                }
                // Empty execution facts, including terminals, do not invent a
                // data object. Any persisted content still requires protection.
                if record.execution_binding.is_some()
                    && protected_output.is_none()
                    && !output.output.is_empty()
                {
                    return Err(Error::InvalidIdentity("native protected output"));
                }
                apply_observation(record, output)?;
                record.protected_output = protected_output;
            }
            Event::RefineUsage {
                expected_revision,
                observed_output_tokens,
                ..
            } => {
                if record.revision != expected_revision {
                    return Err(Error::StaleRevision);
                }
                if record.state != NativeReservationState::Released {
                    return Err(Error::InvalidTransition);
                }
                if record
                    .execution_binding
                    .as_ref()
                    .is_some_and(|binding| observed_output_tokens > binding.maximum_output_tokens)
                {
                    return Err(Error::AssignmentMismatch);
                }
                let observation = record
                    .observation
                    .as_mut()
                    .ok_or(Error::TerminalObservationMissing)?;
                if !observation.terminal_observed {
                    return Err(Error::TerminalObservationMissing);
                }
                if observation
                    .observed_output_tokens
                    .is_some_and(|previous| observed_output_tokens < previous)
                {
                    return Err(Error::Conflict);
                }
                observation.observed_output_tokens = Some(observed_output_tokens);
            }
            Event::Reconcile { output, audit, .. } => {
                if !matches!(
                    record.state,
                    NativeReservationState::Dispatching
                        | NativeReservationState::Running
                        | NativeReservationState::Cancelling
                        | NativeReservationState::Indeterminate
                ) || record.execution_binding.is_none()
                    || record.dispatch_rejection.is_some()
                {
                    return Err(Error::InvalidTransition);
                }
                validate_digest(&audit.receipt_digest, "native reconciliation receipt")?;
                validate_identity(&audit.authenticated_key_id, "native reconciliation key")?;
                if audit.terminal_sequence == 0 {
                    return Err(Error::InvalidIdentity(
                        "native reconciliation terminal sequence",
                    ));
                }
                if let Some(digest) = &audit.output_digest {
                    validate_digest(digest, "native reconciliation output")?;
                }
                apply_observation(record, output)?;
                record.reconciliation = Some(audit);
            }
            Event::Retire { audit, .. } => {
                if record.state != NativeReservationState::Indeterminate
                    || record.retirement.is_some()
                    || audit.reason.is_empty()
                    || audit.reason.len() > 4096
                {
                    return Err(Error::InvalidTransition);
                }
                validate_digest(&audit.retirement_digest, "native retirement")?;
                validate_identity(&audit.operator_ids[0], "native retirement operator")?;
                validate_identity(&audit.operator_ids[1], "native retirement operator")?;
                validate_identity(&audit.key_ids[0], "native retirement key")?;
                validate_identity(&audit.key_ids[1], "native retirement key")?;
                if audit.operator_ids[0] == audit.operator_ids[1]
                    || audit.key_ids[0] == audit.key_ids[1]
                {
                    return Err(Error::InvalidTransition);
                }
                record.retirement = Some(audit);
                record.state = NativeReservationState::Released;
            }
        }
        validate_owner_state(record)?;
        validate_terminal_state(record)?;
        record.revision = record
            .revision
            .checked_add(1)
            .ok_or(Error::ArithmeticOverflow)?;
        let is_in_flight = record.state != NativeReservationState::Released;
        let in_flight_count = match (was_in_flight, is_in_flight) {
            (true, false) => self
                .in_flight_count
                .checked_sub(1)
                .ok_or(Error::ArithmeticOverflow)?,
            (false, true) => self
                .in_flight_count
                .checked_add(1)
                .ok_or(Error::ArithmeticOverflow)?,
            _ => self.in_flight_count,
        };
        let pending_headroom_bytes = self
            .pending_headroom_bytes
            .checked_sub(previous_headroom)
            .and_then(|bytes| bytes.checked_add(record_headroom(record)))
            .ok_or(Error::ArithmeticOverflow)?;
        self.in_flight_count = in_flight_count;
        self.pending_headroom_bytes = pending_headroom_bytes;
        Ok(())
    }

    fn apply_checkpoint_reference(
        &mut self,
        generation: u64,
        checkpoint_path: &str,
        checkpoint_digest: &str,
        archive_segment_digest: &str,
        archive_chain_digest: &str,
    ) -> Result<(), Error> {
        if generation == 0
            || generation <= self.checkpoint_generation
            || !self.records.is_empty()
            || self.maximum_in_flight.is_some()
            || !Path::new(checkpoint_path).is_absolute()
        {
            return Err(Error::CorruptJournal("native checkpoint generation"));
        }
        validate_digest(checkpoint_digest, "native checkpoint")?;
        validate_digest(archive_segment_digest, "native archive segment")?;
        validate_digest(archive_chain_digest, "native archive chain")?;
        let path = Path::new(checkpoint_path);
        if path
            .file_name()
            .and_then(|name| name.to_str())
            .is_none_or(|name| name != format!("{checkpoint_digest}.json"))
        {
            return Err(Error::CorruptJournal("native checkpoint path"));
        }
        let bytes = read_native_private_file(path, MAX_CHECKPOINT_BYTES)?;
        if sha256_hex(b"hepta.inference-control.checkpoint.v1\0", &bytes) != checkpoint_digest {
            return Err(Error::CorruptJournal("native checkpoint digest"));
        }
        let checkpoint: NativeCheckpoint = serde_json::from_slice(&bytes)
            .map_err(|_| Error::CorruptJournal("native checkpoint decode"))?;
        if checkpoint.schema_version != CHECKPOINT_SCHEMA_VERSION
            || checkpoint.generation != generation
            || checkpoint.archive_segment_digest != archive_segment_digest
            || checkpoint.archive_chain_digest != archive_chain_digest
            || checkpoint.records.len() > super::MAX_RECORDS
            || checkpoint
                .maximum_in_flight
                .is_some_and(|limit| !(1..=256).contains(&limit))
        {
            return Err(Error::CorruptJournal("native checkpoint binding"));
        }
        let mut in_flight_count = 0_usize;
        let mut pending_headroom_bytes = 0_u64;
        for (id, record) in &checkpoint.records {
            if id != &record.request.request_id {
                return Err(Error::CorruptJournal("native checkpoint request key"));
            }
            validate_checkpoint_record(record)?;
            if record.state != NativeReservationState::Released {
                in_flight_count = in_flight_count
                    .checked_add(1)
                    .ok_or(Error::ArithmeticOverflow)?;
            }
            pending_headroom_bytes = pending_headroom_bytes
                .checked_add(record_headroom(record))
                .ok_or(Error::ArithmeticOverflow)?;
        }
        if let Some(limit) = checkpoint.maximum_in_flight
            && in_flight_count > limit
        {
            return Err(Error::CorruptJournal("native checkpoint capacity"));
        }
        self.maximum_in_flight = checkpoint.maximum_in_flight;
        self.in_flight_count = in_flight_count;
        self.pending_headroom_bytes = pending_headroom_bytes;
        self.records = checkpoint.records;
        self.checkpoint_generation = generation;
        self.archive_chain_digest = Some(archive_chain_digest.to_string());
        self.checkpoint_digest = Some(checkpoint_digest.to_string());
        Ok(())
    }
}
