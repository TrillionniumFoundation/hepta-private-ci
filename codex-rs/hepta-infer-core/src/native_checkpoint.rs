//! Read original inline native checkpoints through the current owner.
//! The active writer remains the modern content-addressed checkpoint protocol.
use super::*;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct NativeCheckpoint {
    maximum_in_flight: usize,
    record: NativeRunRecord,
}

impl NativeJournal {
    pub(in crate::durable_control) fn replay_checkpoint(
        &mut self,
        json: &str,
    ) -> Result<String, Error> {
        let checkpoint: NativeCheckpoint = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("native checkpoint decode"))?;
        validate_checkpoint_record(&checkpoint.record, checkpoint.maximum_in_flight)?;
        self.install_checkpoint(checkpoint)
    }

    pub(in crate::durable_control) fn replay_legacy_checkpoint(
        &mut self,
        json: &str,
    ) -> Result<String, Error> {
        let mut value: serde_json::Value = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("legacy native checkpoint decode"))?;
        let record = value
            .get_mut("record")
            .and_then(serde_json::Value::as_object_mut)
            .ok_or(Error::CorruptJournal("legacy native checkpoint record"))?;
        if record.contains_key("prepared_input_v2")
            || record
                .get("prepared_input")
                .is_some_and(|input| !input.is_null())
        {
            // A run-id-only V1 input is not a complete V3 snapshot. Do not
            // invent fields or turn it into a resumable current input.
            return Err(Error::CorruptJournal(
                "legacy native checkpoint input version",
            ));
        }
        record.remove("prepared_input");
        let checkpoint: NativeCheckpoint = serde_json::from_value(value)
            .map_err(|_| Error::CorruptJournal("legacy native checkpoint decode"))?;
        validate_checkpoint_record(&checkpoint.record, checkpoint.maximum_in_flight)?;
        self.install_checkpoint(checkpoint)
    }

    fn install_checkpoint(&mut self, checkpoint: NativeCheckpoint) -> Result<String, Error> {
        // Inline images precede the current content-addressed lineage. Mixing
        // a retained modern reference with an inline state would invent a cut.
        if self.checkpoint_generation != 0
            || self.archive_chain_digest.is_some()
            || self.checkpoint_digest.is_some()
            || !self.ndu_final_use.is_empty()
        {
            return Err(Error::CorruptJournal("mixed native checkpoint formats"));
        }
        if self
            .maximum_in_flight
            .is_some_and(|value| value != checkpoint.maximum_in_flight)
        {
            return Err(Error::CorruptJournal("native checkpoint limit"));
        }
        let request_id = checkpoint.record.request.request_id.clone();
        if self.records.contains_key(&request_id) {
            return Err(Error::CorruptJournal("duplicate native checkpoint"));
        }
        let in_flight_count = self
            .in_flight_count
            .checked_add(usize::from(
                checkpoint.record.state != NativeReservationState::Released,
            ))
            .ok_or(Error::ArithmeticOverflow)?;
        if in_flight_count > checkpoint.maximum_in_flight {
            return Err(Error::CapacityExceeded);
        }
        let pending_headroom_bytes = self
            .pending_headroom_bytes
            .checked_add(record_headroom(&checkpoint.record))
            .ok_or(Error::ArithmeticOverflow)?;
        self.maximum_in_flight = Some(checkpoint.maximum_in_flight);
        self.in_flight_count = in_flight_count;
        self.pending_headroom_bytes = pending_headroom_bytes;
        self.records.insert(request_id.clone(), checkpoint.record);
        Ok(request_id)
    }
}

pub(super) fn validate_checkpoint_record(
    record: &NativeRunRecord,
    maximum_in_flight: usize,
) -> Result<(), Error> {
    super::validate_checkpoint_record(record)?;
    let events = checkpoint_events(record, maximum_in_flight)?;
    let mut replayed = NativeJournal::default();
    for event in events {
        replayed.apply(event)?;
    }
    let current = replayed
        .records
        .get_mut(&record.request.request_id)
        .ok_or(Error::CorruptJournal("native checkpoint missing"))?;
    if current.revision > record.revision
        || (current.revision < record.revision && record.observation.is_none())
    {
        return Err(Error::CorruptJournal("native checkpoint revision"));
    }
    // Repeated observations can refine usage without changing the state shape.
    // Keep the exact durable revision, but never replay revision-count copies.
    current.revision = record.revision;
    if current != record || replayed.records.len() != 1 {
        return Err(Error::CorruptJournal("native checkpoint state"));
    }
    Ok(())
}

fn checkpoint_events(
    record: &NativeRunRecord,
    maximum_in_flight: usize,
) -> Result<Vec<Event>, Error> {
    let request_id = record.request.request_id.clone();
    let initial = match &record.prepared_input_v2 {
        Some(input) => Event::ReservePreparedV2 {
            request: record.request.clone(),
            maximum_in_flight,
            input: Box::new(/*data*/ input.clone()),
        },
        None => Event::Reserve {
            request: record.request.clone(),
            maximum_in_flight,
        },
    };
    let mut events = vec![initial];
    if let Some(binding) = &record.execution_binding {
        events.push(Event::BindExecution {
            request_id: request_id.clone(),
            binding: binding.clone(),
        });
    }
    if (record.protected_output.is_some() || record.reconciliation.is_some())
        && record.observation.is_none()
    {
        return Err(Error::CorruptJournal(
            "native checkpoint extension observation",
        ));
    }
    if record.reconciliation.is_some() && record.retirement.is_some() {
        return Err(Error::CorruptJournal(
            "native checkpoint incompatible settlements",
        ));
    }
    if let Some(dispatch) = &record.dispatch {
        events.push(Event::Dispatch {
            request_id: request_id.clone(),
            dispatch: dispatch.clone(),
        });
    } else {
        if record.turn_id.is_some()
            || record.dispatch_rejection.is_some()
            || record.observation.is_some()
            || record.cancel_requested
            || record.protected_output.is_some()
            || record.reconciliation.is_some()
            || record.retirement.is_some()
        {
            return Err(Error::CorruptJournal("native checkpoint without dispatch"));
        }
        if let Some(reason) = &record.pre_dispatch_stop {
            events.push(Event::Stop {
                request_id,
                reason: reason.clone(),
            });
        }
        return Ok(events);
    }
    if let Some(reason) = &record.pre_dispatch_stop {
        if record.turn_id.is_some()
            || record.dispatch_rejection.is_some()
            || record.observation.is_some()
            || record.cancel_requested
            || record.protected_output.is_some()
            || record.reconciliation.is_some()
            || record.retirement.is_some()
        {
            return Err(Error::CorruptJournal("native checkpoint stopped dispatch"));
        }
        events.push(Event::AbortBeforeEffect {
            request_id,
            reason: reason.clone(),
        });
        return Ok(events);
    }
    if let Some(rejection) = &record.dispatch_rejection {
        events.push(Event::RejectBeforeStart {
            request_id: request_id.clone(),
            rejection: rejection.clone(),
        });
    }
    if let Some(output) = &record.observation {
        let append_observation = |events: &mut Vec<Event>| -> Result<(), Error> {
            if let Some(audit) = &record.reconciliation {
                if let Some(protected) = &record.protected_output {
                    // Reachability validation reconstructs the earlier nonterminal
                    // protected observation whose metadata survived reconciliation.
                    // It is not written as a historical event or a terminal claim.
                    let mut preceding = output.clone();
                    preceding.status = NativeRunStatus::Indeterminate;
                    preceding.boundary_status = NativeBoundaryStatus::Indeterminate;
                    preceding.terminal_observed = false;
                    preceding.observed_output_tokens = None;
                    preceding.stop_reason = None;
                    preceding.owner_authority = NativeOwnerAuthority::Unverified;
                    preceding.codex_terminal_correlation_digest = None;
                    preceding.output = protected
                        .journal_marker()
                        .map_err(|_| Error::CorruptJournal("native checkpoint protected output"))?;
                    events.push(Event::Observe {
                        request_id: request_id.clone(),
                        output: preceding,
                        protected_output: Some(protected.clone()),
                    });
                }
                events.push(Event::Reconcile {
                    request_id: request_id.clone(),
                    output: output.clone(),
                    audit: audit.clone(),
                });
            } else {
                events.push(Event::Observe {
                    request_id: request_id.clone(),
                    output: output.clone(),
                    protected_output: record.protected_output.clone(),
                });
            }
            Ok(())
        };
        if record.state == NativeReservationState::Cancelling {
            append_observation(&mut events)?;
            events.push(Event::Cancel {
                request_id: request_id.clone(),
            });
        } else {
            if record.cancel_requested {
                events.push(Event::Cancel {
                    request_id: request_id.clone(),
                });
            }
            append_observation(&mut events)?;
        }
    } else {
        match record.state {
            NativeReservationState::Dispatching => {}
            NativeReservationState::Running => {
                events.push(Event::Started {
                    request_id: request_id.clone(),
                    turn_id: record
                        .turn_id
                        .clone()
                        .ok_or(Error::CorruptJournal("native checkpoint turn"))?,
                });
            }
            NativeReservationState::Cancelling => {
                if let Some(turn_id) = &record.turn_id {
                    events.push(Event::Started {
                        request_id: request_id.clone(),
                        turn_id: turn_id.clone(),
                    });
                }
                events.push(Event::Cancel {
                    request_id: request_id.clone(),
                });
            }
            NativeReservationState::Indeterminate
                if record
                    .dispatch_rejection
                    .as_ref()
                    .is_some_and(|rejection| !rejection.retry_safe_before_admission) => {}
            NativeReservationState::Released
                if record
                    .dispatch_rejection
                    .as_ref()
                    .is_some_and(|rejection| rejection.retry_safe_before_admission) => {}
            NativeReservationState::Released
                if record.retirement.is_some()
                    && record
                        .dispatch_rejection
                        .as_ref()
                        .is_some_and(|rejection| !rejection.retry_safe_before_admission) => {}
            _ => return Err(Error::CorruptJournal("native checkpoint state")),
        }
    }
    if let Some(audit) = &record.retirement {
        events.push(Event::Retire {
            request_id,
            audit: audit.clone(),
        });
    }
    Ok(events)
}

// Keep the modern writer. When a validated old inline set is maintained, remove
// its native identities from the retained set count before inserting the actual
// content-addressed native reference. Non-native record lines remain unchanged.
pub(super) fn legacy_journal_lines(bytes: &[u8]) -> Result<Vec<u8>, Error> {
    let mut output = Vec::new();
    let mut inline_records = 0_usize;
    for line in bytes.split_inclusive(|byte| *byte == b'\n') {
        if !line.ends_with(b"\n") {
            return Err(Error::CorruptJournal("incomplete line"));
        }
        let content = &line[..line.len() - 1];
        if content.starts_with(CHECKPOINT_PREFIX.as_bytes())
            || content.starts_with(LEGACY_CHECKPOINT_PREFIX.as_bytes())
        {
            inline_records = inline_records
                .checked_add(/*rhs*/ 1)
                .ok_or(Error::ArithmeticOverflow)?;
        } else if !content.starts_with(JOURNAL_PREFIX.as_bytes()) {
            output.extend_from_slice(line);
        }
    }
    if inline_records != 0 {
        let mut offset = 0_usize;
        let mut header = None;
        for line in output.split_inclusive(|byte| *byte == b'\n') {
            let end = offset
                .checked_add(line.len())
                .ok_or(Error::ArithmeticOverflow)?;
            let content = &line[..line.len() - 1];
            let content = content.strip_suffix(b"\r").unwrap_or(content);
            if content.is_empty() {
                offset = end;
                continue;
            }
            let text = std::str::from_utf8(content)
                .map_err(|_| Error::CorruptJournal("native inline checkpoint header utf8"))?;
            let count = text
                .strip_prefix(super::super::checkpoint_frame::HEADER)
                .ok_or(Error::CorruptJournal("native inline checkpoint header"))?;
            let count: usize = count
                .parse()
                .map_err(|_| Error::CorruptJournal("native inline checkpoint count"))?;
            let count = count
                .checked_sub(inline_records)
                .ok_or(Error::CorruptJournal("native inline checkpoint count"))?;
            header = Some((offset, end, count));
            break;
        }
        let (start, end, count) =
            header.ok_or(Error::CorruptJournal("native inline checkpoint header"))?;
        let replacement = format!("{}{count}\n", super::super::checkpoint_frame::NATIVE_HEADER);
        drop(output.splice(start..end, replacement.bytes()));
    }
    Ok(output)
}
