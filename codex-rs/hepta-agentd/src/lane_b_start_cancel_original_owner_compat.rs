// Agentd test-only adapter of the frozen HIA oracle; only the new, unused
// RunRecord incarnation initializer is added. HIA fixtures remain unchanged.
// Reduced container only; method/helper slices below are exact original bytes.
pub(super) struct OriginalCoordinator {
    pub(super) runs: BTreeMap<String, RunRecord>,
    pub(super) accepting_runs: bool,
    pub(super) max_active_runs: usize,
}

impl OriginalCoordinator {
    pub fn start_run(
        &mut self,
        now_ms: u64,
        snapshot: RunSnapshot,
    ) -> Result<RunReceipt, AgentRunError> {
        validate_snapshot(now_ms, &snapshot)?;
        if let Some(current) = self.runs.get(&snapshot.run_id) {
            if current.snapshot == snapshot {
                return Ok(receipt(current, /*idempotent*/ true));
            }
            return Err(AgentRunError::Conflict);
        }
        if !self.accepting_runs {
            return Err(AgentRunError::AdmissionClosed);
        }
        if self.active_run_count() >= self.max_active_runs || self.runs.len() >= MAX_RETAINED_RUNS {
            return Err(AgentRunError::CapacityExceeded);
        }
        let record = RunRecord {
            approved_memory_input: None,
            incarnation: 1,
            snapshot: snapshot.clone(),
            revision: 1,
            phase: RunPhase::Admitted,
            context_digest: None,
            compilation_receipt_digest: None,
            cancel_reason: None,
            cancel_ack_deadline_ms: None,
        };
        let result = receipt(&record, /*idempotent*/ false);
        self.runs.insert(snapshot.run_id, record);
        Ok(result)
    }

    pub fn cancel_run(
        &mut self,
        now_ms: u64,
        run_id: &str,
        expected_revision: u64,
        reason: &str,
    ) -> Result<(CancellationDisposition, RunReceipt), AgentRunError> {
        validate_identity(run_id, "run")?;
        validate_cancel_reason(reason)?;
        let record = self
            .runs
            .get_mut(run_id)
            .ok_or(AgentRunError::RunNotFound)?;
        require_revision(record, expected_revision)?;
        let expired = expire_record(record, now_ms)?;
        if expired {
            let disposition = match record.phase {
                RunPhase::Cancelled => CancellationDisposition::AlreadyTerminal,
                RunPhase::Cancelling => CancellationDisposition::CancellingAfterDispatch,
                _ => return Err(AgentRunError::InvalidTransition),
            };
            return Ok((disposition, receipt(record, /*idempotent*/ false)));
        }

        let disposition = match record.phase {
            RunPhase::Admitted | RunPhase::ContextAttached => {
                record.phase = RunPhase::Cancelled;
                record.cancel_reason = Some(reason.to_string());
                advance_revision(record)?;
                CancellationDisposition::CancelledBeforeDispatch
            }
            RunPhase::Dispatched => {
                record.phase = RunPhase::Cancelling;
                record.cancel_reason = Some(reason.to_string());
                record.cancel_ack_deadline_ms = Some(cancel_ack_deadline(now_ms)?);
                advance_revision(record)?;
                CancellationDisposition::CancellingAfterDispatch
            }
            RunPhase::Cancelling => {
                if record.cancel_reason.as_deref() != Some(reason) {
                    return Err(AgentRunError::Conflict);
                }
                return Ok((
                    CancellationDisposition::CancellingAfterDispatch,
                    receipt(record, /*idempotent*/ true),
                ));
            }
            RunPhase::Cancelled | RunPhase::Succeeded | RunPhase::Failed => {
                return Ok((
                    CancellationDisposition::AlreadyTerminal,
                    receipt(record, /*idempotent*/ true),
                ));
            }
            RunPhase::Indeterminate => return Err(AgentRunError::TerminalObservationRequired),
        };
        Ok((disposition, receipt(record, /*idempotent*/ false)))
    }

    pub fn active_run_count(&self) -> usize {
        self.runs
            .values()
            .filter(|record| !record.phase.closed())
            .count()
    }
}

fn validate_snapshot(now_ms: u64, value: &RunSnapshot) -> Result<(), AgentRunError> {
    validate_snapshot_fields(value)?;
    if value.deadline_ms <= now_ms {
        return Err(AgentRunError::InvalidDeadline);
    }
    Ok(())
}

fn validate_snapshot_fields(value: &RunSnapshot) -> Result<(), AgentRunError> {
    validate_identity(&value.run_id, "run")?;
    for (digest, field) in [
        (&value.request_digest, "request"),
        (&value.objective_digest, "objective"),
        (&value.body_digest, "body"),
        (&value.artifact_set_digest, "artifact set"),
        (&value.fence_digest, "fence"),
    ] {
        validate_digest(digest, field)?;
    }
    if value.authority_epoch == 0 || value.generation == 0 {
        return Err(AgentRunError::InvalidGeneration);
    }
    if value.deadline_ms == 0 {
        return Err(AgentRunError::InvalidDeadline);
    }
    Ok(())
}

fn validate_identity(value: &str, field: &'static str) -> Result<(), AgentRunError> {
    if value.is_empty()
        || value.len() > 128
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"._:-".contains(&byte))
    {
        return Err(AgentRunError::InvalidIdentity(field));
    }
    Ok(())
}

fn validate_digest(value: &str, field: &'static str) -> Result<(), AgentRunError> {
    if value.len() != 64
        || value.bytes().all(|byte| byte == b'0')
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(AgentRunError::InvalidDigest(field));
    }
    Ok(())
}

fn validate_cancel_reason(reason: &str) -> Result<(), AgentRunError> {
    if reason.trim().is_empty()
        || reason.len() > MAX_CANCEL_REASON_BYTES
        || reason.as_bytes().contains(&0)
    {
        return Err(AgentRunError::InvalidCancelReason);
    }
    Ok(())
}

fn require_revision(record: &RunRecord, expected_revision: u64) -> Result<(), AgentRunError> {
    if record.revision != expected_revision {
        return Err(AgentRunError::StaleRevision);
    }
    Ok(())
}

fn expire_record(record: &mut RunRecord, now_ms: u64) -> Result<bool, AgentRunError> {
    if record.phase == RunPhase::Cancelling
        && record
            .cancel_ack_deadline_ms
            .is_some_and(|deadline| deadline <= now_ms)
    {
        record.phase = RunPhase::Indeterminate;
        record.cancel_ack_deadline_ms = None;
        advance_revision(record)?;
        return Ok(true);
    }
    if record.snapshot.deadline_ms > now_ms {
        return Ok(false);
    }
    match record.phase {
        RunPhase::Admitted | RunPhase::ContextAttached => {
            record.phase = RunPhase::Cancelled;
            record.cancel_reason = Some(DEADLINE_CANCEL_REASON.to_string());
            advance_revision(record)?;
            Ok(true)
        }
        RunPhase::Dispatched => {
            record.phase = RunPhase::Cancelling;
            record.cancel_reason = Some(DEADLINE_CANCEL_REASON.to_string());
            record.cancel_ack_deadline_ms = Some(cancel_ack_deadline(now_ms)?);
            advance_revision(record)?;
            Ok(true)
        }
        RunPhase::Cancelling
        | RunPhase::Cancelled
        | RunPhase::Succeeded
        | RunPhase::Failed
        | RunPhase::Indeterminate => Ok(false),
    }
}

fn cancel_ack_deadline(now_ms: u64) -> Result<u64, AgentRunError> {
    now_ms
        .checked_add(CANCEL_ACK_TIMEOUT_MS)
        .ok_or(AgentRunError::ArithmeticOverflow)
}

fn advance_revision(record: &mut RunRecord) -> Result<(), AgentRunError> {
    record.revision = record
        .revision
        .checked_add(1)
        .ok_or(AgentRunError::ArithmeticOverflow)?;
    Ok(())
}

fn receipt(record: &RunRecord, idempotent: bool) -> RunReceipt {
    RunReceipt {
        run_id: record.snapshot.run_id.clone(),
        revision: record.revision,
        phase: record.phase,
        context_digest: record.context_digest.clone(),
        authority_epoch: record.snapshot.authority_epoch,
        generation: record.snapshot.generation,
        fence_digest: record.snapshot.fence_digest.clone(),
        deadline_ms: record.snapshot.deadline_ms,
        cancel_reason: record.cancel_reason.clone(),
        cancel_ack_deadline_ms: record.cancel_ack_deadline_ms,
        compilation_receipt_digest: record.compilation_receipt_digest.clone(),
        terminal_observed: record.phase.terminal_observed(),
        idempotent,
    }
}
