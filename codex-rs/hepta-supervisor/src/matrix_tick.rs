//! Companion polling retains the exact owner through driver and cleanup faults.
//! Control acknowledgement and terminal observations are separate from ownership.

use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;

use super::control;
use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::ProcessObservation;
use crate::ProcessState;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::lease::MATRIX_PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::MatrixProcessLease;
use crate::lease::MatrixProcessLeaseRemoval;
use crate::runtime::AgentSlot;
use crate::runtime::DeferredAgentActionKind;
use crate::runtime::MatrixRuntimePhase;
use crate::runtime::bounded_message;
use crate::runtime::driver_error;

fn record_fault<P>(slot: &mut AgentSlot<P>, generation: u64, error: &SupervisorError) {
    slot.event(
        generation,
        SupervisorEventKind::DriverFault(bounded_message(error.to_string())),
    );
}

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn tick_matrix_companion(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        if let Some(runtime) = slot.matrix.runtime.as_mut() {
            runtime.healthy = false;
            let generation = runtime.attached_agent_generation;
            // Accepted main termination revokes serving readiness, but its exact
            // companion still retains the original Stop grace. This exception
            // cannot schedule a replacement while the deferred action remains.
            let awaiting_main_control = slot
                .deferred_agent_action
                .is_some_and(|action| action.spawn_generation == generation);
            let exact_agent = slot.runtime.as_ref().is_some_and(|agent| {
                !agent.fenced
                    && agent.spawn_generation == generation
                    && ((agent.healthy
                        && matches!(agent.phase, crate::runtime::RuntimePhase::Running))
                        || awaiting_main_control)
            });
            let terminal = slot.matrix.observed_exit;
            let log_tail = slot.matrix.exit_pending_logs;
            if terminal.is_none() && log_tail.is_none() && !exact_agent {
                runtime.fenced = true;
            }
            let control_result = if terminal.is_none() && log_tail.is_none() {
                control::apply(agent_id, runtime, now).map(|event| {
                    if let Some(event) = event {
                        slot.events.push(event);
                    }
                })
            } else {
                Ok(())
            };
            // Poll even after a failed signal. Once an exact final exit has
            // been observed, retry only the retained durable cleanup witness.
            let observation = match terminal {
                Some(exit) => ProcessObservation {
                    state: ProcessState::Exited(exit),
                    logs: Vec::new(),
                },
                None => match runtime
                    .process
                    .poll(self.config.driver_poll_batch)
                    .map_err(|error| driver_error(agent_id, error))
                {
                    Ok(observation) => observation,
                    Err(error) => {
                        if log_tail.is_none() {
                            match control::observe_unhealthy(
                                &mut slot.matrix,
                                now,
                                self.config.health_timeout,
                            ) {
                                Ok(Some(event)) => slot.events.push(event),
                                Ok(None) => {}
                                Err(health) => record_fault(slot, generation, &health),
                            }
                            match control::expire_health(
                                agent_id,
                                &mut slot.matrix,
                                now,
                                self.config.stop_grace,
                            ) {
                                Ok(Some(event)) => slot.events.push(event),
                                Ok(None) => {}
                                Err(control) => record_fault(slot, generation, &control),
                            }
                        }
                        if let Err(control) = &control_result {
                            record_fault(slot, generation, control);
                        }
                        return Err(error);
                    }
                },
            };
            for mut log in observation
                .logs
                .into_iter()
                .take(self.config.driver_poll_batch)
            {
                log.bytes.truncate(self.config.max_log_bytes);
                slot.logs.push(log);
            }
            if let Some(expected) = log_tail {
                let matches_terminal = match observation.state {
                    ProcessState::ExitedPendingLogs(exit) | ProcessState::Exited(exit) => {
                        exit == expected
                    }
                    ProcessState::Running { .. } => false,
                };
                if !matches_terminal {
                    return Err(SupervisorError::Invalid(
                        "Matrix terminal log tail changed or returned to running".to_string(),
                    ));
                }
            }
            if let ProcessState::ExitedPendingLogs(exit) = observation.state {
                slot.matrix.exit_pending_logs = Some(exit);
                if let Err(control) = &control_result {
                    record_fault(slot, generation, control);
                }
                return Ok(());
            }
            if let ProcessState::Exited(exit) = observation.state {
                slot.matrix.exit_pending_logs = None;
                slot.matrix.observed_exit = Some(exit);
                let record = match self.record(agent_id) {
                    Ok(record) => record,
                    Err(error) => {
                        if let Err(control) = &control_result {
                            record_fault(slot, generation, control);
                        }
                        return Err(error);
                    }
                };
                let lease = MatrixProcessLease {
                    schema_version: MATRIX_PROCESS_LEASE_SCHEMA_VERSION,
                    agent_id: agent_id.clone(),
                    attached_agent_generation: generation,
                    release_id: runtime.release_id.clone(),
                    binding_revision: runtime.binding_revision,
                    binding_digest: runtime.binding_digest.clone(),
                    process_incarnation: runtime.process_incarnation.clone(),
                    plane_epoch: runtime.plane_epoch,
                    identity: runtime.identity.clone(),
                };
                let path = record.layout.matrixd_process_lease();
                let removal = slot
                    .matrix
                    .exit_lease_removal
                    .get_or_insert_with(|| MatrixProcessLeaseRemoval::new(path, &lease));
                if let Err(error) = removal.finish(path, &lease) {
                    if let Err(control) = &control_result {
                        record_fault(slot, generation, control);
                    }
                    return Err(error);
                }
                let was_fenced = runtime.fenced;
                // Only an exact final exit and durable same-owner cleanup
                // permit the process handle to leave its slot.
                slot.matrix.runtime = None;
                slot.matrix.observed_exit = None;
                slot.matrix.exit_lease_removal = None;
                slot.event(generation, SupervisorEventKind::MatrixExited(exit));
                if let Err(control) = &control_result {
                    record_fault(slot, generation, control);
                }
                let should_restart = !was_fenced
                    && slot.deferred_agent_action.is_none()
                    && (slot.matrix.restart_after_exit || exact_agent);
                slot.matrix.restart_after_exit = false;
                if should_restart {
                    self.degrade_matrix(
                        agent_id,
                        slot,
                        generation,
                        "Matrix companion exited while its agent remained healthy".to_string(),
                        now,
                    );
                }
            } else {
                control_result?;
                if runtime.fenced {
                    return Ok(());
                }
                let ProcessState::Running { healthy, .. } = observation.state else {
                    unreachable!("Matrix terminal states returned above")
                };
                runtime.healthy = healthy
                    && runtime.pending_stop_deadline.is_none()
                    && !matches!(
                        runtime.phase,
                        MatrixRuntimePhase::Stopping { .. } | MatrixRuntimePhase::Killing
                    );
                match runtime.phase {
                    MatrixRuntimePhase::AwaitingHealth { .. }
                    | MatrixRuntimePhase::Unhealthy { .. }
                        if healthy && runtime.pending_stop_deadline.is_none() =>
                    {
                        runtime.phase = MatrixRuntimePhase::Running;
                        slot.matrix.degraded = false;
                        slot.matrix.retry_at = None;
                        slot.matrix.restart_exhausted = false;
                        slot.matrix.last_error = None;
                        slot.event(generation, SupervisorEventKind::MatrixHealthy);
                    }
                    MatrixRuntimePhase::Running if !healthy => {
                        if let Some(event) = control::observe_unhealthy(
                            &mut slot.matrix,
                            now,
                            self.config.health_timeout,
                        )? {
                            slot.events.push(event);
                        }
                    }
                    MatrixRuntimePhase::AwaitingHealth { deadline: limit }
                    | MatrixRuntimePhase::Unhealthy { deadline: limit }
                        if now >= limit =>
                    {
                        if let Some(event) = control::expire_health(
                            agent_id,
                            &mut slot.matrix,
                            now,
                            self.config.stop_grace,
                        )? {
                            slot.events.push(event);
                        }
                    }
                    MatrixRuntimePhase::AwaitingHealth { .. }
                    | MatrixRuntimePhase::Running
                    | MatrixRuntimePhase::Unhealthy { .. }
                    | MatrixRuntimePhase::Stopping { .. }
                    | MatrixRuntimePhase::Killing => {}
                }
            }
        }

        if slot.recovery_blocker.is_some() {
            return Ok(());
        }
        if slot.observed_exit.is_some() || slot.exit_pending_logs.is_some() {
            // Companion containment still ran above. Main terminal ownership
            // prevents an old deferred action from becoming a new signal.
            return Ok(());
        }
        if slot.matrix.runtime.is_none() {
            if let Some(action) = slot.deferred_agent_action {
                if slot.runtime.as_ref().is_some_and(|runtime| {
                    runtime.spawn_generation == action.spawn_generation
                        && matches!(runtime.phase, crate::runtime::RuntimePhase::Killing)
                }) {
                    slot.deferred_agent_action = None;
                    return Ok(());
                }
                let applies_to_runtime = slot
                    .runtime
                    .as_ref()
                    .is_some_and(|runtime| runtime.spawn_generation == action.spawn_generation);
                let lifecycle_allows_action = match action.kind {
                    DeferredAgentActionKind::Drain => matches!(
                        self.record(agent_id)?.lifecycle.lifecycle,
                        AgentLifecycle::Running | AgentLifecycle::Draining
                    ),
                    DeferredAgentActionKind::Stop => true,
                };
                if applies_to_runtime && lifecycle_allows_action {
                    let result = match action.kind {
                        DeferredAgentActionKind::Drain => {
                            self.drain_slot_until(agent_id, slot, now, action.deadline)
                        }
                        DeferredAgentActionKind::Stop => {
                            self.stop_runtime_slot_until(agent_id, slot, now, action.deadline)
                        }
                    };
                    if let Err(error) = result {
                        // The callee may clear its transient marker before a
                        // failed driver call. The original generation still owns it.
                        slot.deferred_agent_action = Some(action);
                        return Err(error);
                    }
                    slot.deferred_agent_action = None;
                    return Ok(());
                }
                slot.deferred_agent_action = None;
            }
            let retry_due = !slot.matrix.restart_exhausted
                && slot.matrix.retry_at.is_none_or(|retry_at| now >= retry_at);
            if retry_due {
                self.start_matrix_companion(agent_id, slot, now);
            }
        }
        Ok(())
    }
}
