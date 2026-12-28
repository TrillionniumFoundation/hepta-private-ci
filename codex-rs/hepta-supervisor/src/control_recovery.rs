//! Rehydrate termination before a restart, without bypassing current exit ownership.

use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;

use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::ProcessDriverError;
use crate::ProcessObservation;
use crate::ProcessState;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::control_intent;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::DeferredAgentAction;
use crate::runtime::DeferredAgentActionKind;
use crate::runtime::MatrixRuntimePhase;
use crate::runtime::RuntimePhase;
use crate::runtime::bounded_message;
use crate::runtime::driver_error;

use super::owner::acknowledge_durable_request;
use super::owner::control_is_urgent;
use super::pending;
use super::pending::PendingControl;

pub(crate) enum ControlProgress {
    Unchanged,
    Deferred,
    Handled,
}

impl<D: ProcessDriver> Supervisor<D> {
    /// Cancel a crash-retained restart before the existing budget hydrator runs.
    /// Exact adopted ownership is staged for the normal tick, never signaled here.
    pub(crate) fn recover_operator_control(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<bool, SupervisorError> {
        let record = self.record(agent_id)?;
        let durable = if let Some(runtime) = slot.runtime.as_ref() {
            control_intent::recover_pending(
                record.layout.run_root(),
                agent_id,
                runtime.spawn_generation,
                &runtime.identity,
                now,
            )
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        } else {
            None
        };
        if !control_intent::cancel_restart_if_unresolved(record.layout.run_root(), agent_id)
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        {
            return Ok(false);
        }
        slot.restart_pending = false;
        slot.restart_not_before = None;
        if let Some(runtime) = slot.runtime.as_ref() {
            if !runtime.fenced
                && let Some(control) = durable
            {
                pending::stage_runtime(runtime, &mut slot.pending_control, control)?;
            }
        } else if matches!(
            record.lifecycle.lifecycle,
            AgentLifecycle::Stopped | AgentLifecycle::Failed
        ) && crate::lease::read_lease(record.layout.run_root())?.is_none()
        {
            control_intent::reconcile_absent(
                record.layout.run_root(),
                agent_id,
                record.lifecycle.lifecycle,
            )
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        }
        Ok(true)
    }

    /// Reconcile durable control against the actual poll result. Terminal
    /// observations retain restart cancellation without another process signal.
    pub(crate) fn retry_operator_control(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &mut AgentRuntime<D::Process>,
        now: Instant,
        observation: &Result<ProcessObservation, ProcessDriverError>,
    ) -> Result<ControlProgress, SupervisorError> {
        if runtime.fenced {
            slot.pending_control = None;
            return Ok(ControlProgress::Unchanged);
        }
        let record = self.record(agent_id)?;
        let durable = control_intent::recover_pending(
            record.layout.run_root(),
            agent_id,
            runtime.spawn_generation,
            &runtime.identity,
            now,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        let terminal_observed = matches!(
            observation,
            Ok(ProcessObservation {
                state: ProcessState::Exited(_) | ProcessState::ExitedPendingLogs(_),
                ..
            })
        );
        let mut urgent = false;
        if let Some(control) = durable {
            self.cancel_pending_restart(agent_id, slot)?;
            if terminal_observed {
                return Ok(ControlProgress::Handled);
            }
            urgent = control_is_urgent(control, now);
            if !urgent && slot.matrix.runtime.is_some() {
                // Keep the existing companion-first continuation, bounded by the
                // durable Stop deadline, including across a supervisor restart.
                slot.deferred_agent_action = Some(DeferredAgentAction {
                    kind: DeferredAgentActionKind::Stop,
                    spawn_generation: runtime.spawn_generation,
                });
                // Recovery may occur before the original companion stop call.
                // Start that existing continuation without extending either budget.
                let limit = match control {
                    PendingControl::Drain { deadline, .. }
                    | PendingControl::Stop { deadline, .. } => deadline,
                    PendingControl::Kill { .. } => now,
                };
                let companion_deadline =
                    crate::runtime::deadline(now, self.config.stop_grace)?.min(limit);
                let matrix = slot.matrix.runtime.as_mut().ok_or_else(|| {
                    SupervisorError::Invalid("deferred control lost its companion".to_owned())
                })?;
                if !matches!(
                    matrix.phase,
                    MatrixRuntimePhase::Stopping { .. } | MatrixRuntimePhase::Killing
                ) {
                    matrix.phase = MatrixRuntimePhase::Stopping {
                        deadline: companion_deadline,
                    };
                    matrix
                        .process
                        .request_stop()
                        .map_err(|error| driver_error(agent_id, error))?;
                    let generation = matrix.attached_agent_generation;
                    slot.event(generation, SupervisorEventKind::MatrixStopRequested);
                }
                return Ok(ControlProgress::Deferred);
            }
            slot.deferred_agent_action = None;
            if record.lifecycle.lifecycle == AgentLifecycle::Running {
                let next = self.registry.compare_and_transition(
                    agent_id,
                    runtime.generation,
                    AgentLifecycle::Draining,
                )?;
                runtime.generation = next.generation;
                slot.event(
                    next.generation,
                    SupervisorEventKind::Lifecycle(AgentLifecycle::Draining),
                );
            }
            if slot.pending_control.is_none()
                && (matches!(runtime.phase, RuntimePhase::Killing)
                    || matches!(runtime.phase, RuntimePhase::Stopping { deadline } if now < deadline && !urgent))
            {
                acknowledge_durable_request(record.layout.run_root(), durable)?;
                return Ok(ControlProgress::Handled);
            }
            pending::stage_runtime(runtime, &mut slot.pending_control, control)?;
        }
        if terminal_observed || slot.pending_control.is_none() {
            return Ok(ControlProgress::Unchanged);
        }
        let main = pending::apply(
            agent_id,
            runtime,
            &mut slot.pending_control,
            now,
            self.config.stop_grace,
        )
        .map(|event| {
            if let Some(event) = event {
                slot.events.push(event);
            }
        });
        // Retain both results so a companion failure cannot suppress the main signal.
        let companion = if urgent {
            self.kill_matrix_now(agent_id, slot)
        } else {
            Ok(())
        };
        let acknowledgement = if main.is_ok() {
            acknowledge_durable_request(record.layout.run_root(), durable)
        } else {
            Ok(())
        };
        if let Err(error) = &companion {
            slot.event(
                runtime.generation,
                SupervisorEventKind::DriverFault(bounded_message(error.to_string())),
            );
        }
        main.and(acknowledgement).and(companion)?;
        Ok(ControlProgress::Handled)
    }

    /// Complete only after the current owner has removed the main lease and
    /// committed its terminal lifecycle. This does not dispose signed intents.
    pub(crate) fn complete_operator_control(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        if slot.runtime.is_some() {
            return Ok(());
        }
        slot.pending_control = None;
        let record = self.record(agent_id)?;
        if control_intent::has_unresolved(record.layout.run_root())
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        {
            slot.restart_pending = false;
            slot.restart_not_before = None;
        }
        control_intent::reconcile_absent(
            record.layout.run_root(),
            agent_id,
            record.lifecycle.lifecycle,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))
    }
}
