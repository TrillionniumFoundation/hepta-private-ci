//! Ordinary signed ObjectiveStart → the original bounded Circuit/Cell owner.

use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_automation::AutomationStore;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::StableId;

use super::AgentdState;
use super::poisoned_state;
use crate::AgentdError;
use crate::CircuitTaskErrorV1;
use crate::CircuitTaskReceiptV1;

// HEPTA_A_EXEC_DIAGNOSTIC_BEGIN
fn original_a_execution_phase(phase: &'static str) {
    static START: std::sync::OnceLock<std::time::Instant> = std::sync::OnceLock::new();
    static EVENTS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    let event = EVENTS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    if event < 512 {
        eprintln!(
            "HEPTA_A_CIRCUIT_STATE phase={phase} elapsed_us={} event={event} pid={}",
            START
                .get_or_init(std::time::Instant::now)
                .elapsed()
                .as_micros(),
            std::process::id()
        );
    }
}
// HEPTA_A_EXEC_DIAGNOSTIC_END

struct AdmittedTask(Arc<AtomicUsize>);

impl Drop for AdmittedTask {
    fn drop(&mut self) {
        self.0.fetch_sub(/*val*/ 1, Ordering::AcqRel);
    }
}

impl AgentdState {
    /// Enable completion delivery only for the explicit learning bootstrap's
    /// sources. Ordinary tasks cannot fill a learning queue by default.
    #[cfg(test)]
    pub(crate) fn attach_circuit_learning_source(
        &self,
        source_run_id: StableId,
    ) -> Result<(), AgentdError> {
        self.attach_circuit_learning_sources(vec![source_run_id])
    }

    #[cfg(test)]
    pub(crate) fn attach_circuit_learning_sources(
        &self,
        sources: Vec<StableId>,
    ) -> Result<(), AgentdError> {
        self.attach_circuit_learning_delivery(
            sources,
            crate::learning_iteration::CircuitLearningSourceV1::HostStageOwners,
        )
    }

    pub(crate) fn attach_circuit_learning_delivery(
        &self,
        sources: Vec<StableId>,
        origin: crate::learning_iteration::CircuitLearningSourceV1,
    ) -> Result<(), AgentdError> {
        if sources.is_empty()
            || sources.len() > crate::learning_iteration::MAX_REGISTERED_CIRCUIT_LEARNING
            || sources
                .iter()
                .enumerate()
                .any(|(index, source)| sources[..index].contains(source))
        {
            return Err(AgentdError::Invalid(
                "Circuit learning source registry differs".into(),
            ));
        }
        self.circuit_learning_source
            .set(
                crate::circuit_task_learning::RegisteredCircuitLearningSourcesV1 {
                    sources,
                    origin,
                    #[cfg(target_os = "linux")]
                    retained_source: None,
                },
            )
            .map_err(|_| AgentdError::Invalid("Circuit learning source already attached".into()))
    }

    #[cfg(test)]
    pub(crate) fn circuit_learning_source(&self) -> Option<&StableId> {
        self.circuit_learning_sources().first()
    }

    pub(crate) fn circuit_learning_sources(&self) -> &[StableId] {
        self.circuit_learning_source
            .get()
            .map(|registry| registry.sources.as_slice())
            .unwrap_or_default()
    }

    pub(crate) fn circuit_learning_origin(
        &self,
        source: &StableId,
    ) -> Option<crate::learning_iteration::CircuitLearningSourceV1> {
        let registry = self.circuit_learning_source.get()?;
        registry.sources.contains(source).then_some(registry.origin)
    }

    pub(crate) fn circuit_task_enabled(&self) -> bool {
        self.circuit_task.get().is_some() || self.circuit_task_invocation.get().is_some()
    }

    pub(crate) fn circuit_task_store(&self) -> Result<AutomationStore, AgentdError> {
        self.automation
            .lock()
            .map_err(poisoned_state)?
            .clone()
            .ok_or_else(|| {
                AgentdError::Protocol("Circuit task AutomationStore is unavailable".into())
            })
    }

    pub(crate) fn circuit_task_pending_count(&self) -> usize {
        self.circuit_task_admissions
            .load(Ordering::Acquire)
            .saturating_add(
                self.circuit_task
                    .get()
                    .map_or(0, crate::CircuitTaskHandleV1::pending_count),
            )
    }

    /// Consult durable history even when this process did not enable a Circuit
    /// profile. A restarted owner cannot hide old work by dropping its handle.
    /// Drain callers close admission first. Count active work before opening
    /// the read snapshot so a concurrent late commit cannot disappear between
    /// an older snapshot and the worker dropping its final pending guard.
    pub(crate) async fn circuit_task_drain_blockers(&self) -> Result<u32, AgentdError> {
        let pending = self.circuit_task_pending_count();
        if pending != 0 {
            return u32::try_from(pending).map_err(|_| {
                AgentdError::Protocol("Circuit task pending count exceeds u32".into())
            });
        }
        let store = self.automation.lock().map_err(poisoned_state)?.clone();
        let durable = match store {
            Some(store) => store.circuit_drain_blockers().await.map_err(|error| {
                AgentdError::Protocol(format!("Circuit drain history unavailable: {error}"))
            })?,
            None => {
                return Err(AgentdError::Protocol(
                    "Circuit drain owner is unavailable".into(),
                ));
            }
        };
        let pending = u32::try_from(self.circuit_task_pending_count())
            .map_err(|_| AgentdError::Protocol("Circuit task pending count exceeds u32".into()))?;
        durable
            .checked_add(pending)
            .ok_or_else(|| AgentdError::Protocol("Circuit drain blocker count overflow".into()))
    }

    pub(crate) async fn execute_circuit_task_record(
        &self,
        record: &RunStartRecordV1,
    ) -> Result<Option<CircuitTaskReceiptV1>, AgentdError> {
        original_a_execution_phase("execute_begin"); // HEPTA_A_EXEC_PHASE_ONLY
        let (handle, provider) = match (self.circuit_task.get(), self.circuit_task_invocation.get())
        {
            (None, None) => return Ok(None),
            (Some(handle), Some(provider)) => (handle, provider),
            _ => {
                return Err(AgentdError::Protocol(
                    "incomplete Circuit task profile".into(),
                ));
            }
        };
        original_a_execution_phase("current_before"); // HEPTA_A_EXEC_PHASE_ONLY
        self.require_current_run_start(record)?;
        original_a_execution_phase("current_return"); // HEPTA_A_EXEC_PHASE_ONLY
        let _admitted = {
            // Serialize the entire ingress lifetime against admission close.
            // The worker's pending guard overlaps this guard and survives a
            // cancelled caller; this one also covers result publication.
            original_a_execution_phase("admission_lock_before"); // HEPTA_A_EXEC_PHASE_ONLY
            let runtime = self.runtime.lock().map_err(poisoned_state)?;
            original_a_execution_phase("admission_lock_acquired"); // HEPTA_A_EXEC_PHASE_ONLY
            if !runtime.admission_open
                || runtime.fenced
                || runtime.lifecycle != codex_hepta_fleet::AgentLifecycle::Running
                || runtime.current_generation != record.snapshot.generation
            {
                return Err(AgentdError::GenerationFenced(
                    "Circuit task admission closed".into(),
                ));
            }
            self.circuit_task_admissions
                .fetch_add(/*val*/ 1, Ordering::AcqRel);
            AdmittedTask(Arc::clone(&self.circuit_task_admissions))
        };
        original_a_execution_phase("provider_build_before"); // HEPTA_A_EXEC_PHASE_ONLY
        let request = provider.build(self.identity(), record)?;
        original_a_execution_phase("provider_build_return"); // HEPTA_A_EXEC_PHASE_ONLY
        request
            .validate_record(record, record.snapshot.generation)
            .map_err(task_error)?;
        original_a_execution_phase("current_before"); // HEPTA_A_EXEC_PHASE_ONLY
        self.require_current_run_start(record)?;
        original_a_execution_phase("current_return"); // HEPTA_A_EXEC_PHASE_ONLY
        original_a_execution_phase("handle_submit_before"); // HEPTA_A_EXEC_PHASE_ONLY
        let receipt = match handle.submit(request.clone(), record.clone()).await {
            Err(CircuitTaskErrorV1::CommitUncertain) => {
                // Observation only: never resubmit computation after ACK loss.
                self.require_current_run_start(record)?;
                crate::CircuitTaskHandleV1::readback(handle, request, record.clone())
                    .await
                    .map_err(task_error)?
            }
            result => result.map_err(task_error)?,
        };
        original_a_execution_phase("handle_submit_return"); // HEPTA_A_EXEC_PHASE_ONLY
        if receipt.trace().run().outcome().is_none() || receipt.trace().run().unresolved() != 0 {
            return Err(task_error(CircuitTaskErrorV1::ReconciliationRequired));
        }
        original_a_execution_phase("current_before"); // HEPTA_A_EXEC_PHASE_ONLY
        self.require_current_run_start(record)?;
        original_a_execution_phase("current_return"); // HEPTA_A_EXEC_PHASE_ONLY
        original_a_execution_phase("provider_publish_before"); // HEPTA_A_EXEC_PHASE_ONLY
        provider.publish_result(self.identity(), record, &receipt)?;
        original_a_execution_phase("provider_publish_return"); // HEPTA_A_EXEC_PHASE_ONLY
        original_a_execution_phase("current_before"); // HEPTA_A_EXEC_PHASE_ONLY
        self.require_current_run_start(record)?;
        original_a_execution_phase("current_return"); // HEPTA_A_EXEC_PHASE_ONLY
        // Task/source publication is already committed. Learning may await
        // independent business observation or original-owner reconciliation.
        // Never turn that state into another task execution or a reward label.
        original_a_execution_phase("learning_observe_before"); // HEPTA_A_EXEC_PHASE_ONLY
        let readiness = self.observe_circuit_learning(record, receipt.trace()).await;
        original_a_execution_phase("learning_observe_return"); // HEPTA_A_EXEC_PHASE_ONLY
        original_a_execution_phase("learning_enqueue_before"); // HEPTA_A_EXEC_PHASE_ONLY
        if let Err(error) = self
            .enqueue_original_circuit_learning(record, receipt.trace(), readiness)
            .await
        {
            eprintln!(
                "committed task learning publication remains pending (run_id={}, task_committed=true, learning_error={error})",
                record.snapshot.run_id
            );
        }
        original_a_execution_phase("current_before"); // HEPTA_A_EXEC_PHASE_ONLY
        self.require_current_run_start(record)?;
        original_a_execution_phase("current_return"); // HEPTA_A_EXEC_PHASE_ONLY
        original_a_execution_phase("execution_complete"); // HEPTA_A_EXEC_PHASE_ONLY
        Ok(Some(receipt))
    }
}

fn task_error(error: CircuitTaskErrorV1) -> AgentdError {
    AgentdError::Protocol(format!("Circuit task execution failed: {error}"))
}
