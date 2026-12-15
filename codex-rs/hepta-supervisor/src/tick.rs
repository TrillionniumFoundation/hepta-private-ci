use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;

use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::ProcessLog;
use crate::ProcessState;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::control::pending;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::ProcessLeaseRemoval;
use crate::restart_budget::RestartBudgetError;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::RuntimePhase;
use crate::runtime::deadline;
use crate::runtime::driver_error;

enum RuntimeTickOutcome {
    Keep,
    Exited {
        restart_fault: Option<SupervisorError>,
    },
}

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn tick_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        let main = self.tick_main_slot(agent_id, slot, now);
        let companion = self.tick_matrix_companion(agent_id, slot, now);
        if main.is_err()
            && let Err(error) = &companion
        {
            let generation = slot.matrix.runtime.as_ref().map_or_else(
                || {
                    slot.runtime
                        .as_ref()
                        .map_or(0, |runtime| runtime.generation)
                },
                |runtime| runtime.attached_agent_generation,
            );
            slot.event(
                generation,
                SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                    error.to_string(),
                )),
            );
        }
        main.and(companion)
    }

    fn tick_main_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        let mut post_exit_fault = None;
        if let Some(mut runtime) = slot.runtime.take() {
            let outcome = match self.tick_runtime(agent_id, slot, &mut runtime, now) {
                Ok(outcome) => outcome,
                Err(error) => {
                    slot.runtime = Some(runtime);
                    return Err(error);
                }
            };
            match outcome {
                RuntimeTickOutcome::Keep => slot.runtime = Some(runtime),
                RuntimeTickOutcome::Exited { restart_fault } => {
                    if slot.recovery_blocker.is_none() {
                        let _ = self.continue_release_change_after_exit(agent_id, slot, now)?;
                    }
                    post_exit_fault = restart_fault;
                }
            }
        }
        if slot.recovery_blocker.is_some() {
            return Ok(());
        }
        if slot.runtime.is_none() {
            let _ = self.resume_deferred_release(agent_id, slot, now)?;
        }
        if slot.runtime.is_none()
            && slot.release_change.is_none()
            && slot.restart_pending
            && slot
                .restart_not_before
                .is_none_or(|eligible| now >= eligible)
            && self.replacement_slot_is_clear(agent_id, slot)?
        {
            let release = slot.active_release.clone().or_else(|| {
                slot.last_command
                    .clone()
                    .and_then(|command| crate::AgentRelease::unversioned(command).ok())
            });
            let release =
                release.ok_or_else(|| SupervisorError::NoPreviousCommand(agent_id.clone()))?;
            if let Err(error) = self.start_release_slot(agent_id, slot, release, now) {
                let record = self.record(agent_id)?;
                crate::restart_budget::complete_restart(record.layout.run_root())
                    .map_err(|persist| SupervisorError::Invalid(persist.to_string()))?;
                slot.restart_pending = false;
                slot.restart_not_before = None;
                return Err(error);
            }
            slot.restart_pending = false;
        }
        if let Some(error) = post_exit_fault {
            return Err(error);
        }
        Ok(())
    }

    fn queue_automatic_restart_before_exit(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Option<SupervisorError> {
        let record = match self.record(agent_id) {
            Ok(record) => record,
            Err(error) => return Some(error),
        };
        match crate::restart_budget::claim_restart(
            record.layout.run_root(),
            self.config.restart_max_attempts,
            self.config.restart_window,
            self.config.restart_backoff_base,
        ) {
            Ok(claim) => {
                slot.restart_attempt = claim.attempt;
                slot.restart_not_before = match deadline(now, claim.backoff) {
                    Ok(value) => Some(value),
                    Err(error) => return Some(error),
                };
                slot.restart_pending = true;
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::RestartQueued,
                );
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::AutomaticRestartQueued {
                        attempt: claim.attempt,
                    },
                );
                None
            }
            Err(RestartBudgetError::Exhausted) => {
                slot.restart_pending = false;
                slot.restart_not_before = None;
                slot.restart_attempt = self.config.restart_max_attempts;
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::AutomaticRestartBudgetExhausted {
                        attempts: self.config.restart_max_attempts,
                    },
                );
                Some(SupervisorError::RestartBudgetExhausted(agent_id.clone()))
            }
            Err(error) => {
                slot.restart_pending = false;
                slot.restart_not_before = None;
                Some(SupervisorError::Invalid(error.to_string()))
            }
        }
    }

    fn tick_runtime(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &mut AgentRuntime<D::Process>,
        now: Instant,
    ) -> Result<RuntimeTickOutcome, SupervisorError> {
        // A failed registry/driver/cleanup attempt cannot leave stale readiness.
        runtime.healthy = false;
        if let Some(exit) = slot.observed_exit {
            // The retained owner already proved this exact terminal outcome.
            // Retry only durable cleanup, never a signal or another driver poll.
            self.finalize_exit(agent_id, slot, runtime, exit)?;
            return Ok(RuntimeTickOutcome::Exited {
                restart_fault: slot.observed_exit_restart_fault.take(),
            });
        }
        let deferred = slot.deferred_agent_action.filter(|action| {
            !runtime.fenced
                && !matches!(runtime.phase, RuntimePhase::Killing)
                && slot.exit_pending_logs.is_none()
                && action.spawn_generation == runtime.spawn_generation
        });
        let deferred_expired = match deferred {
            Some(action) => {
                let limit = match action.kind {
                    crate::runtime::DeferredAgentActionKind::Drain => {
                        deadline(action.deadline, self.config.stop_grace)?
                    }
                    crate::runtime::DeferredAgentActionKind::Stop => action.deadline,
                };
                now >= limit
            }
            None => false,
        };
        // Companion cleanup cannot renew this already admitted main budget.
        // Attempt companion containment first, then the exact owned main even
        // if the companion driver or a subsequent registry read fails.
        let deferred_control = if deferred_expired {
            slot.pending_control = Some(pending::PendingControl::Kill {
                spawn_generation: runtime.spawn_generation,
            });
            if let Err(error) = self.kill_matrix_now(agent_id, slot) {
                slot.event(
                    runtime.generation,
                    SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                        error.to_string(),
                    )),
                );
            }
            let result = pending::apply(
                agent_id,
                runtime,
                &mut slot.pending_control,
                now,
                self.config.stop_grace,
            );
            Some(match result {
                Ok(event) => {
                    if let Some(event) = event {
                        slot.events.push(event);
                    }
                    slot.deferred_agent_action = None;
                    Ok(None)
                }
                Err(error) => Err(error),
            })
        } else {
            None
        };
        // A retained fenced owner can still terminate and poll even while
        // registry/storage admission is unavailable.
        if !runtime.fenced {
            let registry_generation = match self.record(agent_id) {
                Ok(record) => record.lifecycle.generation,
                Err(error) => {
                    if let Some(Err(control)) = &deferred_control {
                        slot.event(
                            runtime.generation,
                            SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                                control.to_string(),
                            )),
                        );
                    }
                    return Err(error);
                }
            };
            if registry_generation != runtime.generation && slot.exit_pending_logs.is_none() {
                // Losing the generation revokes authority before fallible
                // control. The exact owner remains available for signal retry
                // and exit polling even if either driver rejects containment.
                runtime.fenced = true;
                slot.event(
                    runtime.generation,
                    SupervisorEventKind::GenerationFenced {
                        runtime: runtime.generation,
                        registry: registry_generation,
                    },
                );
                if let Err(error) = self.kill_matrix_now(agent_id, slot) {
                    slot.event(
                        runtime.generation,
                        SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                            error.to_string(),
                        )),
                    );
                }
            }
        }
        let retrying = slot
            .pending_control
            .is_some_and(|pending| pending.applies_to(runtime));
        // Attempt an admitted signal even if polling will fail. Conversely,
        // a failed signal cannot block polling and exact exit cleanup.
        let control_result = if let Some(result) = deferred_control {
            result
        } else if slot.exit_pending_logs.is_some() {
            Ok(None)
        } else if runtime.fenced {
            crate::control::kill_fenced_runtime(agent_id, runtime)
        } else {
            pending::apply(
                agent_id,
                runtime,
                &mut slot.pending_control,
                now,
                self.config.stop_grace,
            )
        };
        if let Ok(Some(event)) = &control_result {
            slot.events.push(event.clone());
        }
        let observation = match runtime
            .process
            .poll(self.config.driver_poll_batch)
            .map_err(|error| driver_error(agent_id, error))
        {
            Ok(observation) => observation,
            Err(error) => {
                if let Err(control) = &control_result {
                    slot.event(
                        runtime.generation,
                        SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                            control.to_string(),
                        )),
                    );
                }
                return Err(error);
            }
        };
        self.push_logs(slot, observation.logs);
        if let Some(expected) = slot.exit_pending_logs {
            match &observation.state {
                ProcessState::ExitedPendingLogs(exit) | ProcessState::Exited(exit)
                    if *exit == expected => {}
                _ => {
                    return Err(SupervisorError::Invalid(
                        "terminal process observation changed while draining logs".to_string(),
                    ));
                }
            }
        }
        if matches!(
            observation.state,
            ProcessState::ExitedPendingLogs(_) | ProcessState::Exited(_)
        ) && let Err(control) = &control_result
        {
            slot.event(
                runtime.generation,
                SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                    control.to_string(),
                )),
            );
        }
        if let ProcessState::ExitedPendingLogs(exit) = observation.state {
            slot.exit_pending_logs = Some(exit);
            return Ok(RuntimeTickOutcome::Keep);
        }
        if let ProcessState::Exited(exit) = observation.state {
            // Persist the automatic-restart claim before the lifecycle/lease
            // exit finalization. If supervisord crashes between these durable
            // boundaries, recovery reuses the same pending attempt rather than
            // losing the restart intent after publishing Failed.
            let restart_fault = if !runtime.fenced
                && matches!(runtime.phase, RuntimePhase::Running)
                && slot.release_change.is_none()
                && slot
                    .deferred_agent_action
                    .is_none_or(|action| action.spawn_generation != runtime.spawn_generation)
                && !slot.restart_pending
                && !retrying
            {
                self.queue_automatic_restart_before_exit(agent_id, slot, now)
            } else {
                None
            };
            slot.observed_exit = Some(exit);
            slot.observed_exit_restart_fault = restart_fault;
            self.finalize_exit(agent_id, slot, runtime, exit)?;
            return Ok(RuntimeTickOutcome::Exited {
                restart_fault: slot.observed_exit_restart_fault.take(),
            });
        }
        control_result?;
        if runtime.fenced
            || retrying
            || slot
                .deferred_agent_action
                .is_some_and(|action| action.spawn_generation == runtime.spawn_generation)
        {
            return Ok(RuntimeTickOutcome::Keep);
        }
        let ProcessState::Running { healthy, drained } = observation.state else {
            unreachable!("exited state returned above")
        };
        runtime.healthy = healthy
            && !matches!(
                runtime.phase,
                RuntimePhase::Stopping { .. } | RuntimePhase::Killing
            );
        match runtime.phase {
            RuntimePhase::AwaitingHealth { .. } if healthy => {
                let next = self.registry.compare_and_transition(
                    agent_id,
                    runtime.generation,
                    AgentLifecycle::Running,
                )?;
                runtime.generation = next.generation;
                runtime.phase = RuntimePhase::Running;
                slot.event(
                    next.generation,
                    SupervisorEventKind::Lifecycle(AgentLifecycle::Running),
                );
                slot.event(next.generation, SupervisorEventKind::Healthy);
                self.release_became_healthy(agent_id, slot, next.generation)?;
                if !slot.restart_pending {
                    let record = self.record(agent_id)?;
                    crate::restart_budget::complete_restart(record.layout.run_root())
                        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
                    slot.restart_not_before = None;
                }
            }
            RuntimePhase::AwaitingHealth { deadline: limit } if now >= limit => {
                let next = self.registry.compare_and_transition(
                    agent_id,
                    runtime.generation,
                    AgentLifecycle::Failed,
                )?;
                runtime.generation = next.generation;
                slot.event(
                    next.generation,
                    SupervisorEventKind::Lifecycle(AgentLifecycle::Failed),
                );
                slot.pending_control = Some(pending::PendingControl::Stop {
                    spawn_generation: runtime.spawn_generation,
                    deadline: deadline(now, self.config.stop_grace)?,
                });
                if let Some(event) = pending::apply(
                    agent_id,
                    runtime,
                    &mut slot.pending_control,
                    now,
                    self.config.stop_grace,
                )? {
                    slot.events.push(event);
                }
            }
            RuntimePhase::Draining { deadline: limit } if drained => {
                slot.pending_control = Some(pending::PendingControl::Stop {
                    spawn_generation: runtime.spawn_generation,
                    deadline: deadline(now.min(limit), self.config.stop_grace)?,
                });
                if let Some(event) = pending::apply(
                    agent_id,
                    runtime,
                    &mut slot.pending_control,
                    now,
                    self.config.stop_grace,
                )? {
                    slot.events.push(event);
                }
            }
            RuntimePhase::Running
                if healthy
                    && slot.release_change.as_ref().is_some_and(|change| {
                        matches!(
                            change.phase,
                            crate::runtime::ReleaseChangePhase::TargetStarting
                                | crate::runtime::ReleaseChangePhase::AutomaticRollbackStarting
                        )
                    }) =>
            {
                // Recovery may adopt a process after it already crossed the
                // Starting -> Running lifecycle boundary but before the
                // release-state/transaction terminal writes completed. A
                // fresh exact health observation closes that crash cut.
                self.release_became_healthy(agent_id, slot, runtime.generation)?;
            }
            RuntimePhase::Running
                if healthy && !slot.restart_pending && slot.restart_not_before.is_some() =>
            {
                let record = self.record(agent_id)?;
                crate::restart_budget::complete_restart(record.layout.run_root())
                    .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
                slot.restart_not_before = None;
            }
            RuntimePhase::AwaitingHealth { .. }
            | RuntimePhase::Running
            | RuntimePhase::Draining { .. }
            | RuntimePhase::Stopping { .. }
            | RuntimePhase::Killing => {}
        }
        Ok(RuntimeTickOutcome::Keep)
    }

    fn finalize_exit(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &AgentRuntime<D::Process>,
        exit: crate::ProcessExit,
    ) -> Result<(), SupervisorError> {
        let record = self.record(agent_id)?;
        let fenced = runtime.fenced || record.lifecycle.generation != runtime.generation;
        let lease = ProcessLease {
            schema_version: PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: agent_id.clone(),
            spawn_generation: runtime.spawn_generation,
            release_id: runtime.release_id.clone(),
            identity: runtime.identity.clone(),
        };
        slot.exit_lease_removal
            .get_or_insert_with(|| ProcessLeaseRemoval::new(record.layout.run_root(), &lease))
            .finish(record.layout.run_root(), &lease)?;
        let mut generation = runtime.generation;
        if !fenced {
            let target = match record.lifecycle.lifecycle {
                AgentLifecycle::Starting
                    if matches!(runtime.phase, RuntimePhase::AwaitingHealth { .. }) =>
                {
                    Some(AgentLifecycle::Failed)
                }
                AgentLifecycle::Starting => Some(AgentLifecycle::Stopped),
                AgentLifecycle::Running => Some(AgentLifecycle::Failed),
                AgentLifecycle::Draining | AgentLifecycle::Failed => Some(AgentLifecycle::Stopped),
                AgentLifecycle::Stopped => None,
            };
            if let Some(target) = target {
                let next =
                    self.registry
                        .compare_and_transition(agent_id, runtime.generation, target)?;
                generation = next.generation;
                slot.event(next.generation, SupervisorEventKind::Lifecycle(target));
            }
        }
        if !runtime.fenced && fenced {
            slot.event(
                runtime.generation,
                SupervisorEventKind::GenerationFenced {
                    runtime: runtime.generation,
                    registry: record.lifecycle.generation,
                },
            );
        }
        slot.event(generation, SupervisorEventKind::Exited(exit));
        slot.observed_exit = None;
        slot.exit_lease_removal = None;
        slot.pending_control = None;
        slot.exit_pending_logs = None;
        Ok(())
    }

    fn push_logs(&self, slot: &mut AgentSlot<D::Process>, logs: Vec<ProcessLog>) {
        for mut log in logs.into_iter().take(self.config.driver_poll_batch) {
            log.bytes.truncate(self.config.max_log_bytes);
            slot.logs.push(log);
        }
    }
}

#[cfg(test)]
#[path = "exit_finalization_tests.rs"]
mod exit_finalization_tests;
