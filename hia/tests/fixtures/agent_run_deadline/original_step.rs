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
