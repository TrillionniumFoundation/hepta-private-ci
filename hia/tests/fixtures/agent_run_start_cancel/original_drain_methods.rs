// Method bodies are exact slices of the separately pinned original owner.
impl OriginalCoordinator {
    pub fn begin_drain(&mut self, now_ms: u64, reason: &str) -> Result<usize, AgentRunError> {
        validate_cancel_reason(reason)?;
        self.accepting_runs = false;
        for record in self.runs.values_mut() {
            if expire_record(record, now_ms)? {
                continue;
            }
            match record.phase {
                RunPhase::Admitted | RunPhase::ContextAttached => {
                    record.phase = RunPhase::Cancelled;
                    record.cancel_reason = Some(reason.to_string());
                    advance_revision(record)?;
                }
                RunPhase::Dispatched => {
                    record.phase = RunPhase::Cancelling;
                    record.cancel_reason = Some(reason.to_string());
                    record.cancel_ack_deadline_ms = Some(cancel_ack_deadline(now_ms)?);
                    advance_revision(record)?;
                }
                RunPhase::Cancelling
                | RunPhase::Cancelled
                | RunPhase::Succeeded
                | RunPhase::Failed
                | RunPhase::Indeterminate => {}
            }
        }
        Ok(self.unresolved_run_count())
    }

    pub fn unresolved_run_count(&self) -> usize {
        self.runs
            .values()
            .filter(|record| record.phase.unresolved_after_dispatch())
            .count()
    }
}
