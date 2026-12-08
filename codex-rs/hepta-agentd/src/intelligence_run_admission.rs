//! Atomic run/context publication under the existing owner. Complete durable
//! identities stay private; neither a wire snapshot nor a recovery authenticates
//! a record or grants physical dispatch.

use super::*;
use crate::intelligence_identity::AgentdRunEpochV1;
use crate::intelligence_identity::AgentdRunStartV1;

impl AgentRunCoordinator {
    pub(crate) fn bind_run_epoch(&mut self, epoch: AgentdRunEpochV1) -> Result<(), AgentRunError> {
        epoch.validate_composition(&self.composition)?;
        if let Some(current) = &self.run_epoch {
            if current != &epoch {
                return Err(AgentRunError::MixedSnapshot);
            }
            return Ok(());
        }
        if !self.runs.is_empty() {
            return Err(AgentRunError::InvalidTransition);
        }
        self.run_epoch = Some(epoch);
        Ok(())
    }

    fn require_composition_identity(&self, snapshot: &RunSnapshot) -> Result<(), AgentRunError> {
        if let Some(epoch) = &self.run_epoch {
            epoch.validate_composition(&self.composition)?;
            epoch.validate_snapshot(snapshot)?;
        }
        Ok(())
    }

    pub(super) fn start_run_with_identity(
        &mut self,
        now_ms: u64,
        snapshot: RunSnapshot,
        run_start_identity: Option<Digest32>,
    ) -> Result<RunReceipt, AgentRunError> {
        self.require_composition_identity(&snapshot)?;
        validate_snapshot(now_ms, &snapshot)?;
        if let Some(current) = self.runs.get_mut(&snapshot.run_id) {
            if current.snapshot != snapshot {
                return Err(AgentRunError::Conflict);
            }
            if let Some(identity) = run_start_identity {
                require_record_identity(current, identity)?;
                current.run_start_identity = Some(identity);
            }
            // A generic start replay observes the existing receipt; it neither
            // establishes nor erases a complete durable-record binding.
            return Ok(receipt(current, /*idempotent*/ true));
        }
        if !self.accepting_runs {
            return Err(AgentRunError::AdmissionClosed);
        }
        if self.active_run_count() >= self.max_active_runs || self.runs.len() >= MAX_RETAINED_RUNS {
            return Err(AgentRunError::CapacityExceeded);
        }
        let record = RunRecord {
            snapshot: snapshot.clone(),
            run_start_identity,
            revision: 1,
            phase: RunPhase::Admitted,
            context_digest: None,
            compilation_receipt_digest: None,
            dispatch_binding_digest: None,
            pre_effect_abort_digest: None,
            pre_effect_aborted: false,
            cancel_reason: None,
            cancel_ack_deadline_ms: None,
            cancel_ack_expired: false,
        };
        let result = receipt(&record, /*idempotent*/ false);
        self.runs.insert(snapshot.run_id, record);
        Ok(result)
    }

    pub(crate) fn admit_intelligence_context(
        &mut self,
        now_ms: u64,
        snapshot: RunSnapshot,
        context: ContextAttachment,
    ) -> Result<RunReceipt, AgentRunError> {
        self.admit_context_with_identity(
            now_ms, snapshot, context, /*run_start_identity*/ None,
        )
    }

    pub(crate) fn admit_revalidated_intelligence_context(
        &mut self,
        now_ms: u64,
        record: &RunStartRecordV1,
        snapshot: RunSnapshot,
        context: ContextAttachment,
    ) -> Result<RunReceipt, AgentRunError> {
        if self.run_epoch.is_none() {
            return Err(AgentRunError::InvalidGeneration);
        }
        let bound = AgentdRunStartV1::from_record(record)?;
        if snapshot != bound.snapshot {
            return Err(AgentRunError::MixedSnapshot);
        }
        self.admit_context_with_identity(now_ms, snapshot, context, Some(bound.identity_digest))
    }

    fn admit_context_with_identity(
        &mut self,
        now_ms: u64,
        snapshot: RunSnapshot,
        context: ContextAttachment,
        run_start_identity: Option<Digest32>,
    ) -> Result<RunReceipt, AgentRunError> {
        self.require_composition_identity(&snapshot)?;
        validate_snapshot_fields(&snapshot)?;
        validate_attachment(&context)?;
        if context.run_id != snapshot.run_id
            || context.request_digest != snapshot.request_digest
            || context.objective_digest != snapshot.objective_digest
            || context.body_digest != snapshot.body_digest
            || context.artifact_set_digest != snapshot.artifact_set_digest
            || context.authority_epoch != snapshot.authority_epoch
            || context.generation != snapshot.generation
            || context.fence_digest != snapshot.fence_digest
            || context.deadline_ms != snapshot.deadline_ms
        {
            return Err(AgentRunError::MixedSnapshot);
        }
        if let Some(existing) = self.runs.get_mut(&snapshot.run_id) {
            if existing.snapshot != snapshot {
                return Err(AgentRunError::Conflict);
            }
            match run_start_identity {
                Some(identity) => require_record_identity(existing, identity)?,
                None if existing.run_start_identity.is_some() => {
                    return Err(AgentRunError::Conflict);
                }
                None => {}
            }
            if existing.context_digest.as_deref() == Some(context.context_digest.as_str())
                && existing.compilation_receipt_digest.as_deref()
                    == Some(context.compilation_receipt_digest.as_str())
            {
                // Exact replay preserves the current phase and all dispatch,
                // abort, cancellation and deadline state, even after expiry.
                return Ok(receipt(existing, /*idempotent*/ true));
            }
            if existing.phase != RunPhase::Admitted
                || existing.context_digest.is_some()
                || existing.compilation_receipt_digest.is_some()
            {
                return Err(AgentRunError::Conflict);
            }
            require_live_deadline(existing, now_ms)?;
            advance_revision(existing)?;
            existing.run_start_identity = run_start_identity;
            existing.context_digest = Some(context.context_digest);
            existing.compilation_receipt_digest = Some(context.compilation_receipt_digest);
            existing.phase = RunPhase::ContextAttached;
            return Ok(receipt(existing, /*idempotent*/ false));
        }
        validate_snapshot(now_ms, &snapshot)?;
        if !self.accepting_runs {
            return Err(AgentRunError::AdmissionClosed);
        }
        if self.active_run_count() >= self.max_active_runs || self.runs.len() >= MAX_RETAINED_RUNS {
            return Err(AgentRunError::CapacityExceeded);
        }
        let record = RunRecord {
            snapshot: snapshot.clone(),
            run_start_identity,
            revision: 2,
            phase: RunPhase::ContextAttached,
            context_digest: Some(context.context_digest),
            compilation_receipt_digest: Some(context.compilation_receipt_digest),
            dispatch_binding_digest: None,
            pre_effect_abort_digest: None,
            pre_effect_aborted: false,
            cancel_reason: None,
            cancel_ack_deadline_ms: None,
            cancel_ack_expired: false,
        };
        let result = receipt(&record, /*idempotent*/ false);
        self.runs.insert(snapshot.run_id, record);
        Ok(result)
    }
}

fn require_record_identity(record: &RunRecord, identity: Digest32) -> Result<(), AgentRunError> {
    match record.run_start_identity {
        Some(current) if current == identity => Ok(()),
        // A live, revalidated record may complete the still-empty admitted
        // slot. Advanced or recovered records never acquire proof retroactively.
        None if record.phase == RunPhase::Admitted
            && record.context_digest.is_none()
            && record.compilation_receipt_digest.is_none() =>
        {
            Ok(())
        }
        Some(_) | None => Err(AgentRunError::Conflict),
    }
}

#[cfg(test)]
#[path = "intelligence_run_admission_tests.rs"]
mod tests;
