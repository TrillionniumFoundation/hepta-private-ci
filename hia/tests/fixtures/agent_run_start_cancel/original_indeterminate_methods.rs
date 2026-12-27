// Method bodies are exact slices of the separately pinned original owner.
impl OriginalCoordinator {
    pub fn mark_unresolved_indeterminate(&mut self, reason: &str) -> Result<usize, AgentRunError> {
        validate_cancel_reason(reason)?;
        let mut changed = 0usize;
        for record in self.runs.values_mut() {
            if matches!(record.phase, RunPhase::Dispatched | RunPhase::Cancelling) {
                record.phase = RunPhase::Indeterminate;
                record.cancel_ack_deadline_ms = None;
                if record.cancel_reason.is_none() {
                    record.cancel_reason = Some(reason.to_string());
                }
                advance_revision(record)?;
                changed = changed
                    .checked_add(1)
                    .ok_or(AgentRunError::ArithmeticOverflow)?;
            }
        }
        Ok(changed)
    }
}
