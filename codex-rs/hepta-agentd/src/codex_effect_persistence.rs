//! Persistence adapter for admission and effect mutations of the existing coordinator.
//! The original state machine plans each mutation. The effect journal remains
//! its sole production writer; qualification-only snapshot storage is unchanged.

use super::*;

impl RunRecord {
    pub(crate) fn effect_receipt(&self, idempotent: bool) -> RunReceipt {
        receipt(self, idempotent)
    }

    pub(crate) fn validate_admission_record(&self) -> Result<(), AgentRunError> {
        validate_snapshot_fields(&self.snapshot)?;
        if self.incarnation == 0 || self.pre_effect_aborted || self.cancel_ack_deadline_ms.is_some()
        {
            return Err(AgentRunError::EffectFrontierCorrupt);
        }
        let attached = match (&self.context_digest, &self.compilation_receipt_digest) {
            (None, None) => false,
            (Some(context), Some(compilation)) => {
                validate_digest(context, "context")?;
                validate_digest(compilation, "compilation receipt")?;
                true
            }
            _ => return Err(AgentRunError::EffectFrontierCorrupt),
        };
        match self.phase {
            RunPhase::Admitted
                if self.revision == 1 && !attached && self.cancel_reason.is_none() => {}
            RunPhase::ContextAttached
                if self.revision == 2 && attached && self.cancel_reason.is_none() => {}
            RunPhase::Cancelled if matches!((attached, self.revision), (false, 2) | (true, 3)) => {
                validate_cancel_reason(
                    self.cancel_reason
                        .as_deref()
                        .ok_or(AgentRunError::EffectFrontierCorrupt)?,
                )?;
            }
            _ => return Err(AgentRunError::EffectFrontierCorrupt),
        }
        Ok(())
    }

    pub(crate) fn validate_lifecycle_record(&self) -> Result<(), AgentRunError> {
        if matches!(self.phase, RunPhase::Admitted | RunPhase::ContextAttached)
            || self.context_digest.is_none()
        {
            self.validate_admission_record()
        } else {
            self.validate_effect_record()
        }
    }

    pub(crate) fn validate_effect_record(&self) -> Result<(), AgentRunError> {
        validate_snapshot_fields(&self.snapshot)?;
        if self.incarnation == 0 || self.revision == 0 {
            return Err(AgentRunError::EffectFrontierCorrupt);
        }
        let (Some(context), Some(compilation)) =
            (&self.context_digest, &self.compilation_receipt_digest)
        else {
            return Err(AgentRunError::EffectFrontierCorrupt);
        };
        validate_digest(context, "context")?;
        validate_digest(compilation, "compilation receipt")?;
        if self.cancel_ack_deadline_ms == Some(0)
            || self.cancel_ack_deadline_ms.is_some() != (self.phase == RunPhase::Cancelling)
            || (self.phase == RunPhase::Dispatched && self.cancel_reason.is_some())
            || (self.phase == RunPhase::Cancelling && self.cancel_reason.is_none())
            || matches!(self.phase, RunPhase::Admitted | RunPhase::ContextAttached)
            || (self.pre_effect_aborted
                && (self.phase != RunPhase::Cancelled || self.cancel_reason.is_none()))
        {
            return Err(AgentRunError::EffectFrontierCorrupt);
        }
        if let Some(reason) = &self.cancel_reason {
            validate_cancel_reason(reason)?;
        }
        Ok(())
    }
}

impl AgentRunCoordinator {
    pub(super) fn uses_effect_frontier(&self) -> bool {
        self.effects.is_some() || self.effect_path.is_some()
    }

    pub(super) fn install_effect_frontier(
        &mut self,
        effects: crate::codex_effect_journal::CodexEffectJournal,
    ) -> Result<(), AgentRunError> {
        let retained = effects.restored_runs()?;
        for (run_id, record) in &self.runs {
            if retained.get(run_id) != Some(record) {
                return Err(AgentRunError::Conflict);
            }
        }
        let next = retained;
        for record in next.values() {
            record.validate_lifecycle_record()?;
        }
        if next.len() > MAX_RETAINED_RUNS
            || next
                .values()
                .filter(|record| !record.phase.closed())
                .count()
                > self.max_active_runs
        {
            return Err(AgentRunError::CapacityExceeded);
        }
        self.admission_sequence = self.admission_sequence.max(effects.maximum_incarnation());
        self.runs = next;
        self.effects = Some(effects);
        Ok(())
    }

    pub(crate) fn reconciled_run_status(
        &mut self,
        run_id: &str,
    ) -> Result<Option<RunReceipt>, AgentRunError> {
        validate_identity(run_id, "run")?;
        self.ensure_effect_frontier()?;
        Ok(self.run(run_id))
    }

    fn staged_effect_owner(&self) -> Self {
        Self {
            composition: self.composition.clone(),
            runs: self.runs.clone(),
            accepting_runs: self.accepting_runs,
            max_active_runs: self.max_active_runs,
            admission_sequence: self.admission_sequence,
            effects: None,
            effect_path: None,
            #[cfg(all(test, unix))]
            journal: None,
            #[cfg(all(test, unix))]
            instances: self.instances.clone(),
            #[cfg(all(test, unix))]
            instance_permit: None,
        }
    }

    pub(super) fn transact_effects<T>(
        &mut self,
        operation: impl FnOnce(&mut Self) -> Result<T, AgentRunError>,
    ) -> Result<T, AgentRunError> {
        self.ensure_effect_frontier()?;
        let mut staged = self.staged_effect_owner();
        // Bulk methods deliberately retain a completed prefix on a later
        // arithmetic error. Persist exactly that prefix, including on Err.
        let outcome = operation(&mut staged);
        let persisted = self
            .effects
            .as_mut()
            .ok_or(AgentRunError::EffectFrontierUnavailable)?
            .commit_run_changes(&self.runs, &staged.runs);
        if let Err(error) = persisted {
            self.accepting_runs = false;
            return Err(error);
        }
        self.runs = staged.runs;
        self.accepting_runs = staged.accepting_runs;
        self.admission_sequence = staged.admission_sequence;
        outcome
    }

    pub(super) fn observe_terminal_persisted(
        &mut self,
        run_id: &str,
        expected_revision: u64,
        phase: RunPhase,
        terminal_observed: bool,
    ) -> Result<RunReceipt, AgentRunError> {
        validate_identity(run_id, "run")?;
        self.ensure_effect_frontier()?;
        if let Some(saved) = self
            .effects
            .as_ref()
            .ok_or(AgentRunError::EffectFrontierUnavailable)?
            .replay_terminal(run_id, expected_revision, phase, terminal_observed)?
        {
            // Return this exact request's original receipt, not a newer
            // retained phase that happened to arrive before the retry.
            return Ok(saved);
        }
        let current = self.runs.get(run_id).ok_or(AgentRunError::RunNotFound)?;
        require_revision(current, expected_revision)?;
        if current.pre_effect_aborted || !current.phase.unresolved_after_dispatch() {
            return Err(AgentRunError::InvalidTransition);
        }
        let mut staged = self.staged_effect_owner();
        let planned =
            staged.observe_terminal(run_id, expected_revision, phase, terminal_observed)?;
        let record = staged
            .runs
            .get_mut(run_id)
            .ok_or(AgentRunError::RunNotFound)?;
        // Every first durable request consumes one CAS revision. A legacy
        // unchanged Indeterminate phase is not evidence of an exact ACK.
        if planned.idempotent {
            advance_revision(record)?;
        }
        let result = receipt(record, /*idempotent*/ false);
        let persisted = self
            .effects
            .as_mut()
            .ok_or(AgentRunError::EffectFrontierUnavailable)?
            .commit_terminal(run_id, expected_revision, phase, terminal_observed, record);
        if let Err(error) = persisted {
            self.accepting_runs = false;
            return Err(error);
        }
        self.runs = staged.runs;
        Ok(result)
    }
}
