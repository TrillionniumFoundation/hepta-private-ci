//! Read the real lifecycle owner for pre-dispatch and terminal capture.

use super::*;

/// Process capture retains the existing local lifecycle/run locks through its
/// synchronous append. The legacy in-process path carries no retained locks.
pub(crate) struct NativeTerminalRunGuardV1<'a> {
    binding: crate::NativeTerminalRunBindingV1,
    _owners: Option<(
        std::sync::MutexGuard<'a, RuntimeState>,
        std::sync::MutexGuard<'a, AgentRunCoordinator>,
    )>,
}

impl NativeTerminalRunGuardV1<'_> {
    pub(crate) fn binding(&self) -> &crate::NativeTerminalRunBindingV1 {
        &self.binding
    }
}

// The process owner checks these fields while retaining both local owners.
// A preceding readiness read cannot authorize an append after lock waiting.
fn capture_admission_ready(runtime: &RuntimeState, runs: &AgentRunCoordinator) -> bool {
    runtime.lifecycle == AgentLifecycle::Running
        && runtime.app_server_ready
        && runtime.critical_stores_ready
        && runtime.revocation_ready
        && runtime.required_ports_ready
        && runtime.admission_open
        && !runtime.drain_requested
        && !runtime.fenced
        && runs.admissions_open()
}

impl AgentdState {
    /// Called only while the sole learning writer is borrowed. Retain the
    /// actual lifecycle and run owners until the synchronous append completes;
    /// a request cannot replace their immutable snapshot with a supplied claim.
    pub(crate) fn with_native_capture_decision_run<T>(
        &self,
        request: &crate::NativeCaptureDecisionAdmissionV1,
        append: impl FnOnce(u64) -> Result<T, crate::SharedTerminalRuntimeErrorV1>,
    ) -> Result<T, crate::SharedTerminalRuntimeErrorV1> {
        use crate::SharedTerminalRuntimeErrorV1 as Error;
        self.refresh_generation()?;
        let runtime = self.runtime.lock().map_err(poisoned_state)?;
        let runs = self.runs.lock().map_err(poisoned_state)?;
        let admission = (|| -> Result<u64, Error> {
            if !capture_admission_ready(&runtime, &runs) {
                return Err(Error::NotReady);
            }
            let (receipt, pin) = runs
                .run_with_snapshot(request.run_id.as_str())
                .ok_or(Error::Binding("capture Decision actual run missing"))?;
            let snapshot = &pin.snapshot;
            let original = &request.decision.original.decision;
            let now = unix_now_ms()?;
            if request.agent_id != self.identity.agent_id
                || request.spawn_generation != self.identity.spawn_generation
                || request.spawn_generation == 0
                || request.handoff_revision == 0
                || request.ledger_binding.is_zero()
                || request.context_digest.is_zero()
                || request.envelope_digest.is_zero()
                || receipt.phase != crate::RunPhase::ContextAttached
                || receipt.terminal_observed
                || receipt.generation != runtime.current_generation
                || receipt.revision != request.handoff_revision
                || receipt.context_digest.as_deref()
                    != Some(request.context_digest.to_string().as_str())
                || receipt.compilation_receipt_digest.as_deref()
                    != Some(request.envelope_digest.to_string().as_str())
                || original.episode_id != request.run_id
                || snapshot.run_id != request.run_id.as_str()
                || snapshot.objective_digest != original.objective_digest.to_string()
                || snapshot.artifact_set_digest != original.run_snapshot_digest.to_string()
                || snapshot.authority_epoch != receipt.authority_epoch
                || snapshot.generation != receipt.generation
                || snapshot.fence_digest != receipt.fence_digest
                || request.deadline_ms <= now
                || request.deadline_ms > snapshot.deadline_ms
                || request.deadline_ms.saturating_sub(now) > 180_000
            {
                return Err(Error::Binding(
                    "capture Decision actual snapshot/handoff/deadline",
                ));
            }
            Ok(now)
        })();
        let now = admission.map_err(|error| Error::CaptureRefused(Box::new(error)))?;
        // Both guards remain in scope through this call. In particular no
        // RunMarkDispatched can race between the readback and Decision append.
        let result = append(now);
        drop(runs);
        drop(runtime);
        result
    }

    /// A current handoff, observed before physical dispatch. This does not mark
    /// a run dispatched and cannot substitute for the terminal owner check.
    pub(crate) fn native_capture_preflight_run(
        &self,
        request: &crate::NativeCapturePreflightV1,
    ) -> Result<crate::lane_b_runtime::RunSnapshotPinV1, AgentdError> {
        let invalid = || AgentdError::Invalid("native capture preflight run binding".to_string());
        if request.agent_id != self.identity.agent_id
            || request.spawn_generation != self.identity.spawn_generation
        {
            return Err(invalid());
        }
        self.refresh_generation()?;
        let runtime = self.runtime.lock().map_err(poisoned_state)?;
        let runs = self.runs.lock().map_err(poisoned_state)?;
        if !capture_admission_ready(&runtime, &runs) {
            return Err(invalid());
        }
        let generation = runtime.current_generation;
        let (receipt, pin) = runs
            .run_with_snapshot(request.run_id.as_str())
            .ok_or_else(invalid)?;
        let decision = &request.decision.original.decision;
        if receipt.phase != crate::RunPhase::ContextAttached
            || receipt.terminal_observed
            || receipt.generation != generation
            || receipt.revision != request.handoff_revision
            || receipt.context_digest.as_deref()
                != Some(request.context_digest.to_string().as_str())
            || receipt.compilation_receipt_digest.as_deref()
                != Some(request.envelope_digest.to_string().as_str())
            || request.deadline_ms > receipt.deadline_ms
            || decision.episode_id != request.run_id
            || pin.snapshot.objective_digest != decision.objective_digest.to_string()
            || pin.snapshot.artifact_set_digest != decision.run_snapshot_digest.to_string()
        {
            return Err(invalid());
        }
        Ok(pin)
    }

    /// Read the actual lifecycle owner; a caller-supplied receipt is insufficient.
    pub(crate) fn native_terminal_capture_run(
        &self,
        observation: &crate::NativeTerminalObservationV1,
        original: Option<&crate::lane_b_runtime::RunSnapshotPinV1>,
    ) -> Result<NativeTerminalRunGuardV1<'_>, AgentdError> {
        use crate::NativeTerminalPhysicalStatusV1;
        let invalid = || AgentdError::Invalid("native capture run binding".to_string());
        if observation.agent_id != self.identity.agent_id
            || observation.spawn_generation != self.identity.spawn_generation
        {
            return Err(invalid());
        }
        let runtime = self.runtime.lock().map_err(poisoned_state)?;
        let generation = runtime.current_generation;
        let runtime = if original.is_some() {
            Some(runtime)
        } else {
            None
        };
        let runs = self.runs.lock().map_err(poisoned_state)?;
        if runtime
            .as_ref()
            .is_some_and(|runtime| !capture_admission_ready(runtime, &runs))
        {
            return Err(AgentdError::Invalid(
                "native capture process admission is closed".into(),
            ));
        }
        let (receipt, pin) = runs
            .run_with_snapshot(observation.run_id.as_str())
            .ok_or_else(invalid)?;
        if original.is_some_and(|original| !pin.same_instance(original)) {
            return Err(AgentdError::Invalid(
                "native capture original run snapshot/incarnation".into(),
            ));
        }
        let phase = match observation.physical_status {
            NativeTerminalPhysicalStatusV1::Completed => crate::RunPhase::Succeeded,
            NativeTerminalPhysicalStatusV1::Failed => crate::RunPhase::Failed,
            NativeTerminalPhysicalStatusV1::Interrupted => crate::RunPhase::Cancelled,
        };
        if !receipt.terminal_observed
            || receipt.phase != phase
            || receipt.generation != generation
            || receipt.revision <= observation.handoff_revision
            || receipt.context_digest.as_deref()
                != Some(observation.context_digest.to_string().as_str())
            || receipt.compilation_receipt_digest.as_deref()
                != Some(observation.envelope_digest.to_string().as_str())
        {
            return Err(invalid());
        }
        let binding = crate::NativeTerminalRunBindingV1 {
            terminal_revision: receipt.revision,
            generation: receipt.generation,
            authority_epoch: receipt.authority_epoch,
            fence_digest: receipt.fence_digest.parse().map_err(|_| invalid())?,
            deadline_ms: receipt.deadline_ms,
        };
        let owners = runtime.map(|runtime| (runtime, runs));
        Ok(NativeTerminalRunGuardV1 {
            binding,
            _owners: owners,
        })
    }
}
