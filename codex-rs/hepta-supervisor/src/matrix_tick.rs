//! Retain the exact Matrix owner across driver and durable-cleanup failures.

use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;

use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::ProcessExit;
use crate::ProcessState;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::lease::MATRIX_PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::MatrixProcessLease;
use crate::lease::MatrixProcessLeaseRemoval;
use crate::runtime::AgentSlot;
use crate::runtime::DeferredAgentActionKind;
use crate::runtime::MatrixRuntime;
use crate::runtime::MatrixRuntimePhase;
use crate::runtime::RuntimePhase;
use crate::runtime::deadline;
use crate::runtime::driver_error;

enum MatrixTickOutcome {
    Keep,
    Exited,
}

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn tick_matrix_companion(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        if let Some(mut runtime) = slot.matrix.runtime.take() {
            match self.tick_matrix_runtime(agent_id, slot, &mut runtime, now) {
                Ok(MatrixTickOutcome::Exited) => {}
                Ok(MatrixTickOutcome::Keep) => slot.matrix.runtime = Some(runtime),
                Err(error) => {
                    runtime.healthy = false;
                    slot.matrix.runtime = Some(runtime);
                    return Err(error);
                }
            }
        }

        if slot.matrix.runtime.is_none() {
            if let Some(action) = slot.deferred_agent_action {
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
                // Clear the pending intent for delegation, then restore it if
                // preflight failed before the main owner adopted a control
                // phase. Once a phase owns its deadline, do not replay signals
                // or reset that deadline after a partial driver failure.
                slot.deferred_agent_action = None;
                if applies_to_runtime && lifecycle_allows_action {
                    let result = match action.kind {
                        DeferredAgentActionKind::Drain => self.drain_slot(agent_id, slot, now),
                        DeferredAgentActionKind::Stop => self.stop_slot(agent_id, slot, now),
                    };
                    if result.is_err()
                        && slot.observed_exit.is_none()
                        && slot.runtime.as_ref().is_some_and(|runtime| {
                            runtime.spawn_generation == action.spawn_generation
                                && !runtime.fenced
                                && match (action.kind, runtime.phase) {
                                    (_, RuntimePhase::Stopping { .. } | RuntimePhase::Killing)
                                    | (
                                        DeferredAgentActionKind::Drain,
                                        RuntimePhase::Draining { .. },
                                    ) => false,
                                    _ => true,
                                }
                        })
                    {
                        slot.deferred_agent_action = Some(action);
                    }
                    return result;
                }
            }
            let retry_due = !slot.matrix.restart_exhausted
                && slot.matrix.retry_at.is_none_or(|retry_at| now >= retry_at);
            if retry_due {
                self.start_matrix_companion(agent_id, slot, now);
            }
        }
        Ok(())
    }

    fn tick_matrix_runtime(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &mut MatrixRuntime<D::Process>,
        now: Instant,
    ) -> Result<MatrixTickOutcome, SupervisorError> {
        runtime.healthy = false;
        if let Some(exit) = slot.matrix.observed_exit {
            return self.finalize_matrix_exit(agent_id, slot, runtime, exit, now);
        }
        let exact_agent = slot.runtime.as_ref().is_some_and(|agent| {
            agent.healthy
                && matches!(agent.phase, RuntimePhase::Running)
                && agent.spawn_generation == runtime.attached_agent_generation
        });
        if !exact_agent {
            runtime.fenced = true;
        }
        let termination_fault =
            if runtime.fenced && !matches!(runtime.phase, MatrixRuntimePhase::Killing) {
                match runtime.process.kill() {
                    Ok(()) => {
                        runtime.phase = MatrixRuntimePhase::Killing;
                        slot.event(
                            runtime.attached_agent_generation,
                            SupervisorEventKind::MatrixKillRequested,
                        );
                        None
                    }
                    Err(error) => Some(driver_error(agent_id, error)),
                }
            } else {
                None
            };
        let observation = runtime
            .process
            .poll(self.config.driver_poll_batch)
            .map_err(|error| driver_error(agent_id, error))?;
        for mut log in observation
            .logs
            .into_iter()
            .take(self.config.driver_poll_batch)
        {
            log.bytes.truncate(self.config.max_log_bytes);
            slot.logs.push(log);
        }
        if matches!(&observation.state, ProcessState::ExitedPendingLogs(_)) {
            // The OS exit is already known. Await bounded log capture without
            // another termination request, including after a failed signal.
            runtime.fenced = true;
            runtime.phase = MatrixRuntimePhase::Killing;
            return Ok(MatrixTickOutcome::Keep);
        }
        if let ProcessState::Exited(exit) = observation.state {
            // Poll may consume the terminal observation. Preserve it before
            // any fallible registry or lease access, without repeating signals.
            slot.matrix.observed_exit = Some(exit);
            return self.finalize_matrix_exit(agent_id, slot, runtime, exit, now);
        }
        let ProcessState::Running { healthy, .. } = observation.state else {
            unreachable!("Matrix exited state returned above")
        };
        // A rejected signal may mean the process already exited. A terminal
        // observation closes ownership; only a still-running process requires
        // retrying the failed termination on a later tick.
        if let Some(error) = termination_fault {
            return Err(error);
        }
        if runtime.fenced {
            return Ok(MatrixTickOutcome::Keep);
        }
        runtime.healthy = healthy;
        match runtime.phase {
            MatrixRuntimePhase::AwaitingHealth { .. } if healthy => {
                runtime.phase = MatrixRuntimePhase::Running;
                slot.matrix.degraded = false;
                slot.matrix.retry_at = None;
                slot.matrix.restart_exhausted = false;
                slot.matrix.last_error = None;
                slot.event(
                    runtime.attached_agent_generation,
                    SupervisorEventKind::MatrixHealthy,
                );
            }
            MatrixRuntimePhase::Running if !healthy => {
                runtime.phase = MatrixRuntimePhase::Unhealthy {
                    deadline: deadline(now, self.config.health_timeout)?,
                };
                slot.matrix.degraded = true;
                slot.matrix.last_error = Some("Matrix health probe lost readiness".to_string());
                slot.event(
                    runtime.attached_agent_generation,
                    SupervisorEventKind::MatrixDegraded(
                        "Matrix health probe lost readiness".to_string(),
                    ),
                );
            }
            MatrixRuntimePhase::Unhealthy { .. } if healthy => {
                runtime.phase = MatrixRuntimePhase::Running;
                slot.matrix.degraded = false;
                slot.matrix.retry_at = None;
                slot.matrix.restart_exhausted = false;
                slot.matrix.last_error = None;
                slot.event(
                    runtime.attached_agent_generation,
                    SupervisorEventKind::MatrixHealthy,
                );
            }
            MatrixRuntimePhase::AwaitingHealth { deadline: limit } if now >= limit => {
                runtime.phase = MatrixRuntimePhase::Stopping {
                    deadline: deadline(now, self.config.stop_grace)?,
                };
                runtime
                    .process
                    .request_stop()
                    .map_err(|error| driver_error(agent_id, error))?;
                slot.matrix.restart_after_exit = true;
                slot.matrix.degraded = true;
                slot.matrix.last_error = Some("Matrix health deadline expired".to_string());
                slot.event(
                    runtime.attached_agent_generation,
                    SupervisorEventKind::MatrixStopRequested,
                );
            }
            MatrixRuntimePhase::Unhealthy { deadline: limit } if now >= limit => {
                runtime.phase = MatrixRuntimePhase::Stopping {
                    deadline: deadline(now, self.config.stop_grace)?,
                };
                runtime
                    .process
                    .request_stop()
                    .map_err(|error| driver_error(agent_id, error))?;
                slot.matrix.restart_after_exit = true;
                slot.matrix.degraded = true;
                slot.matrix.last_error = Some("Matrix unhealthy grace expired".to_string());
                slot.event(
                    runtime.attached_agent_generation,
                    SupervisorEventKind::MatrixStopRequested,
                );
            }
            MatrixRuntimePhase::Stopping { deadline: limit } if now >= limit => {
                runtime
                    .process
                    .kill()
                    .map_err(|error| driver_error(agent_id, error))?;
                runtime.phase = MatrixRuntimePhase::Killing;
                slot.event(
                    runtime.attached_agent_generation,
                    SupervisorEventKind::MatrixKillRequested,
                );
            }
            MatrixRuntimePhase::AwaitingHealth { .. }
            | MatrixRuntimePhase::Running
            | MatrixRuntimePhase::Unhealthy { .. }
            | MatrixRuntimePhase::Stopping { .. }
            | MatrixRuntimePhase::Killing => {}
        }
        Ok(MatrixTickOutcome::Keep)
    }

    fn finalize_matrix_exit(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &MatrixRuntime<D::Process>,
        exit: ProcessExit,
        now: Instant,
    ) -> Result<MatrixTickOutcome, SupervisorError> {
        let record = self.record(agent_id)?;
        let lease = MatrixProcessLease {
            schema_version: MATRIX_PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: agent_id.clone(),
            attached_agent_generation: runtime.attached_agent_generation,
            release_id: runtime.release_id.clone(),
            binding_revision: runtime.binding_revision,
            binding_digest: runtime.binding_digest.clone(),
            process_incarnation: runtime.process_incarnation.clone(),
            plane_epoch: runtime.plane_epoch,
            identity: runtime.identity.clone(),
        };
        let path = record.layout.matrixd_process_lease();
        slot.matrix
            .exit_lease_removal
            .get_or_insert_with(|| MatrixProcessLeaseRemoval::new(path, &lease))
            .finish(path, &lease)?;
        slot.event(
            runtime.attached_agent_generation,
            SupervisorEventKind::MatrixExited(exit),
        );
        let exact_agent = slot.runtime.as_ref().is_some_and(|agent| {
            agent.healthy
                && matches!(agent.phase, RuntimePhase::Running)
                && agent.spawn_generation == runtime.attached_agent_generation
        });
        let should_restart =
            slot.deferred_agent_action.is_none() && (slot.matrix.restart_after_exit || exact_agent);
        slot.matrix.restart_after_exit = false;
        slot.matrix.observed_exit = None;
        slot.matrix.exit_lease_removal = None;
        if should_restart {
            self.degrade_matrix(
                agent_id,
                slot,
                runtime.attached_agent_generation,
                "Matrix companion exited while its agent remained healthy".to_string(),
                now,
            );
        }
        Ok(MatrixTickOutcome::Exited)
    }
}
