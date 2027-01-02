//! Validate one retained native identity without replaying its entire history.
use super::*;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct NativeCheckpoint {
    maximum_in_flight: usize,
    record: NativeRunRecord,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    started_revision: Option<u64>,
}

#[derive(Serialize)]
struct NativeCheckpointRef<'a> {
    maximum_in_flight: usize,
    record: &'a NativeRunRecord,
    #[serde(skip_serializing_if = "Option::is_none")]
    started_revision: Option<u64>,
}

impl NativeJournal {
    pub(in crate::durable_control) fn same_retained_state(&self, other: &Self) -> bool {
        self.maximum_in_flight == other.maximum_in_flight
            && self.active_reservations == other.active_reservations
            && self.records == other.records
            && self.started_revisions == other.started_revisions
            && self.checkpoint_generation == other.checkpoint_generation
            && self.archive_chain_digest == other.archive_chain_digest
            && self.checkpoint_digest == other.checkpoint_digest
    }

    pub(in crate::durable_control) fn required_headroom_bytes(&self) -> Result<u64, Error> {
        self.records
            .values()
            .try_fold(/*init*/ 0_u64, |total, record| {
                total
                    .checked_add(record_headroom(record))
                    .ok_or(Error::ArithmeticOverflow)
            })
    }

    pub(in crate::durable_control) fn append_checkpoint_lines(
        &self,
        image: &mut Vec<u8>,
    ) -> Result<(), Error> {
        let maximum_in_flight = if self.records.is_empty() {
            if self.maximum_in_flight.is_some() || self.active_reservations != 0 {
                return Err(Error::CorruptJournal("native empty checkpoint counters"));
            }
            return Ok(());
        } else {
            self.maximum_in_flight
                .ok_or(Error::CorruptJournal("native checkpoint limit"))?
        };
        for record in self.records.values() {
            validate_checkpoint_record(record, maximum_in_flight)?;
            let started_revision = self
                .started_revisions
                .get(&record.request.request_id)
                .copied();
            validate_started_revision(record, started_revision)?;
            let checkpoint = NativeCheckpointRef {
                maximum_in_flight,
                record,
                started_revision,
            };
            let json = serde_json::to_string(&checkpoint)
                .map_err(|_| Error::CorruptJournal("native checkpoint encode"))?;
            super::super::push_image_line(image, CHECKPOINT_PREFIX, &json)?;
        }
        Ok(())
    }

    pub(in crate::durable_control) fn replay_checkpoint(
        &mut self,
        json: &str,
    ) -> Result<String, Error> {
        let checkpoint: NativeCheckpoint = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("native checkpoint decode"))?;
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
            || record.contains_key("prepared_input_v3")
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
        let checkpoint = serde_json::from_value(value)
            .map_err(|_| Error::CorruptJournal("legacy native checkpoint decode"))?;
        self.install_checkpoint(checkpoint)
    }

    fn install_checkpoint(&mut self, checkpoint: NativeCheckpoint) -> Result<String, Error> {
        validate_checkpoint_record(&checkpoint.record, checkpoint.maximum_in_flight)?;
        validate_started_revision(&checkpoint.record, checkpoint.started_revision)?;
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
        self.maximum_in_flight = Some(checkpoint.maximum_in_flight);
        if checkpoint.record.state != NativeReservationState::Released {
            self.active_reservations = self
                .active_reservations
                .checked_add(/*rhs*/ 1)
                .ok_or(Error::ArithmeticOverflow)?;
            if self.active_reservations > checkpoint.maximum_in_flight {
                return Err(Error::CapacityExceeded);
            }
        }
        self.records.insert(request_id.clone(), checkpoint.record);
        if let Some(revision) = checkpoint.started_revision {
            self.started_revisions.insert(request_id.clone(), revision);
        }
        Ok(request_id)
    }
}

/// Validate an explicitly retained Started event; absence is never inferred.
pub(super) fn validate_started_revision(
    record: &NativeRunRecord,
    started_revision: Option<u64>,
) -> Result<(), Error> {
    let Some(started_revision) = started_revision else {
        return Ok(());
    };
    // Before Started, the only possible events are Reserve, one optional
    // execution binding, and Dispatch. Other transitions make Started invalid.
    let expected_revision = 3 + u64::from(record.execution_binding.is_some());
    if started_revision != expected_revision
        || started_revision > record.revision
        || record.dispatch.is_none()
        || record.turn_id.as_ref().is_none_or(|turn| turn.is_empty())
        || record.pre_dispatch_stop.is_some()
        || record.dispatch_rejection.is_some()
        || matches!(
            record.state,
            NativeReservationState::Reserved | NativeReservationState::Dispatching
        )
    {
        return Err(Error::CorruptJournal("native checkpoint Started proof"));
    }
    Ok(())
}

pub(in crate::durable_control) fn record_headroom(record: &NativeRunRecord) -> u64 {
    match record.state {
        NativeReservationState::Reserved => TERMINAL_HEADROOM_BYTES,
        NativeReservationState::Dispatching => TERMINAL_HEADROOM_BYTES - 32 * 1024,
        NativeReservationState::Running | NativeReservationState::Indeterminate => {
            TERMINAL_HEADROOM_BYTES - 64 * 1024
        }
        NativeReservationState::Cancelling => TERMINAL_HEADROOM_BYTES - 96 * 1024,
        NativeReservationState::Released => {
            if record.observation.as_ref().is_some_and(|observation| {
                observation.terminal_observed && observation.observed_output_tokens.is_none()
            }) {
                // Execution is released, but the first real usage observation
                // still owns bounded persistence capacity. Never invent zero.
                USAGE_HEADROOM_BYTES
            } else {
                0
            }
        }
    }
}

pub(super) fn validate_checkpoint_record(
    record: &NativeRunRecord,
    maximum_in_flight: usize,
) -> Result<(), Error> {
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
    let initial = match (&record.prepared_input_v2, &record.prepared_input_v3) {
        (Some(input), None) => Event::ReservePreparedV2 {
            request: record.request.clone(),
            maximum_in_flight,
            input: Box::new(/*data*/ input.clone()),
        },
        (None, Some(input)) => Event::ReservePreparedV3 {
            request: record.request.clone(),
            maximum_in_flight,
            input: Box::new(/*data*/ input.clone()),
        },
        (None, None) => Event::Reserve {
            request: record.request.clone(),
            maximum_in_flight,
        },
        (Some(_), Some(_)) => {
            return Err(Error::CorruptJournal("native checkpoint input versions"));
        }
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
