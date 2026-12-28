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
use crate::control::ControlProgress;
use crate::control::pending;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::ProcessLeaseRemoval;
use crate::legacy_process_exit_witness as process_exit_witness;
use crate::legacy_process_exit_witness::ExitCleanup;
use crate::legacy_process_exit_witness::ProcessExitObservationKind;
use crate::legacy_process_exit_witness::ProcessExitWitnessPhase;
use crate::process_exit_recovery::fault as exit_witness_fault;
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
        #[cfg(unix)] launch_fleet: &crate::process_launch_settlement::TickLaunchFleet,
    ) -> Result<(), SupervisorError> {
        crate::control_admission::require_exit_recovery_settled(agent_id, slot)?;
        #[cfg(unix)]
        self.resume_launch_refusal(agent_id, slot, launch_fleet)?;
        // Completed-exit faults remain in the slot across later fallible phases.
        #[cfg(unix)]
        if slot.runtime.is_some()
            && let Err(error) = self.acknowledge_runtime_launch(agent_id, slot)
        {
            // Publication failure never discards the exact owner or its failed
            // Kill. Retry only that retained signal while durable ACK is blocked.
            if let Some(runtime) = slot.runtime.as_ref()
                && runtime.fenced
            {
                let generation = runtime.generation;
                if let Err(signal) =
                    pending::apply_to_slot(agent_id, slot, now, self.config.stop_grace)
                {
                    slot.event(
                        generation,
                        SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                            signal.to_string(),
                        )),
                    );
                }
            }
            return Err(error);
        }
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
                    slot.observed_exit_restart_fault = restart_fault;
                    let _ = self.continue_release_change_after_exit(agent_id, slot, now)?;
                }
            }
        }
        if slot.runtime.is_none() {
            self.complete_operator_control(agent_id, slot)?;
        }
        if slot.runtime.is_none()
            && slot.release_change.is_none()
            && slot.restart_pending
            && !slot
                .signed_intent
                .as_ref()
                .is_some_and(super::signed_intent::SignedSupervisorIntent::requires_recovery)
            && slot
                .restart_not_before
                .is_none_or(|eligible| now >= eligible)
        {
            #[cfg(unix)]
            crate::process_exit_witness::check_startable(
                self.record(agent_id)?.layout.run_root(),
                agent_id,
            )?;
            let release = slot.active_release.clone().or_else(|| {
                slot.last_command
                    .clone()
                    .and_then(|command| crate::AgentRelease::unversioned(command).ok())
            });
            let release =
                release.ok_or_else(|| SupervisorError::NoPreviousCommand(agent_id.clone()))?;
            if let Err(error) = self.start_release_slot(agent_id, slot, release, now) {
                let record = self.record(agent_id)?;
                #[cfg(unix)]
                if !crate::process_launch_witness::failed_restart_was_before_creation(
                    record.layout.run_root(),
                    &record.lifecycle,
                    slot.restart_attempt,
                )? {
                    return Err(error);
                }
                crate::restart_budget::complete_restart(record.layout.run_root())
                    .map_err(|persist| SupervisorError::Invalid(persist.to_string()))?;
                slot.restart_pending = false;
                slot.restart_not_before = None;
                return Err(error);
            }
            slot.restart_pending = false;
        }
        self.tick_matrix_companion(agent_id, slot, now)?;
        if let Some(error) = slot.observed_exit_restart_fault.take() {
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

    #[cfg(unix)]
    fn resume_failed_replacement_before_exit(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &AgentRuntime<D::Process>,
        now: Instant,
    ) -> Option<SupervisorError> {
        let result = (|| -> Result<(), SupervisorError> {
            let record = self.record(agent_id)?;
            let lease = crate::lease::ProcessLease {
                schema_version: crate::lease::PROCESS_LEASE_SCHEMA_VERSION,
                agent_id: agent_id.clone(),
                spawn_generation: runtime.spawn_generation,
                release_id: runtime.release_id.clone(),
                identity: runtime.identity.clone(),
            };
            let Some(attempt) = crate::process_launch_witness::replacement_attempt(
                record.layout.run_root(),
                &lease,
            )?
            else {
                return Ok(());
            };
            let Some(budget) = crate::restart_budget::recover_restart_budget(
                record.layout.run_root(),
                self.config.restart_max_attempts,
            )
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
            else {
                return Ok(());
            };
            let Some(claim) = budget.pending else {
                return Ok(());
            };
            if claim.attempt != attempt || slot.restart_attempt != attempt {
                return Err(SupervisorError::CorruptLease(
                    "replacement launch does not own the pending restart claim".to_owned(),
                ));
            }
            // Rehydrate the existing claim without replenishing its window or
            // consuming another attempt. Successful health still completes it.
            let not_before = deadline(now, claim.backoff)?;
            slot.restart_not_before = Some(not_before);
            slot.restart_pending = true;
            slot.event(
                record.lifecycle.generation,
                SupervisorEventKind::RestartQueued,
            );
            slot.event(
                record.lifecycle.generation,
                SupervisorEventKind::AutomaticRestartQueued { attempt },
            );
            Ok(())
        })();
        result.err()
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
        #[cfg(unix)]
        if runtime.pending_exit.is_some() {
            return self.finish_pending_exit(agent_id, slot, runtime);
        }
        #[cfg(not(unix))]
        if let Some(exit) = slot.observed_exit {
            // The retained owner already proved this exact terminal outcome.
            // Retry only durable cleanup, never a signal or another driver poll.
            self.finalize_exit(agent_id, slot, runtime, exit)?;
            return Ok(RuntimeTickOutcome::Exited {
                restart_fault: slot.observed_exit_restart_fault.take(),
            });
        }
        let mut observed_record = self.record(agent_id)?;
        let registry_generation = observed_record.lifecycle.generation;
        let needs_companion_fence = registry_generation != runtime.generation;
        if needs_companion_fence && !runtime.fenced {
            runtime.fenced = true;
            slot.pending_control = if matches!(runtime.phase, RuntimePhase::Killing) {
                None
            } else {
                Some(pending::PendingControl::Kill {
                    spawn_generation: runtime.spawn_generation,
                })
            };
            slot.event(
                runtime.generation,
                SupervisorEventKind::GenerationFenced {
                    runtime: runtime.generation,
                    registry: registry_generation,
                },
            );
        }
        // Independent companion containment must not prevent exact main-exit settlement.
        let companion_fault = if needs_companion_fence {
            self.kill_matrix_now(agent_id, slot).err()
        } else {
            None
        };
        if let Some(error) = &companion_fault {
            slot.event(
                runtime.generation,
                SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                    error.to_string(),
                )),
            );
        }
        // Read the process state before retrying any control signal. A terminal
        // observation keeps its exact exit owner even when durable cleanup fails.
        let observation = runtime.process.poll(self.config.driver_poll_batch);
        let control_result = if runtime.fenced {
            Ok(ControlProgress::Unchanged)
        } else {
            self.retry_operator_control(agent_id, slot, runtime, now, &observation)
        };
        // A successful termination CAS changed the exact exit pre-state.
        if observed_record.lifecycle.generation != runtime.generation {
            observed_record = self.record(agent_id)?;
        }
        let control_blocks_restart = !matches!(&control_result, Ok(ControlProgress::Unchanged));
        let observation = match observation {
            Ok(observation) => observation,
            Err(error) => {
                if runtime.fenced
                    && let Ok(Some(event)) = pending::apply(
                        agent_id,
                        runtime,
                        &mut slot.pending_control,
                        now,
                        self.config.stop_grace,
                    )
                {
                    slot.events.push(event);
                }
                return Err(driver_error(agent_id, error));
            }
        };
        self.push_logs(slot, observation.logs);
        if matches!(&observation.state, ProcessState::ExitedPendingLogs(_)) {
            runtime.healthy = false;
            control_result?;
            if let Some(error) = companion_fault {
                return Err(error);
            }
            return Ok(RuntimeTickOutcome::Keep);
        }
        if let ProcessState::Exited(exit) = observation.state {
            // Persist the automatic-restart claim before the lifecycle/lease
            // exit finalization. If supervisord crashes between these durable
            // boundaries, recovery reuses the same pending attempt rather than
            // losing the restart intent after publishing Failed.
            let restart_fault = if control_blocks_restart {
                control_result.err()
            } else if !runtime.fenced
                && slot.pending_control.is_none()
                && slot.release_change.is_none()
                && !slot.restart_pending
            {
                if matches!(runtime.phase, RuntimePhase::Running) {
                    self.queue_automatic_restart_before_exit(agent_id, slot, now)
                } else {
                    #[cfg(unix)]
                    {
                        self.resume_failed_replacement_before_exit(agent_id, slot, runtime, now)
                    }
                    #[cfg(not(unix))]
                    {
                        None
                    }
                }
            } else {
                None
            };
            let restart_fault = restart_fault.or(companion_fault);
            #[cfg(unix)]
            {
                runtime.pending_exit = Some(crate::process_exit_settlement::PendingExit {
                    expected: observed_record.lifecycle,
                    exit,
                    awaiting_health: matches!(runtime.phase, RuntimePhase::AwaitingHealth { .. }),
                    already_fenced: runtime.fenced,
                    restart_fault,
                });
                return self.finish_pending_exit(agent_id, slot, runtime);
            }
            #[cfg(not(unix))]
            {
                slot.observed_exit = Some(exit);
                slot.observed_exit_restart_fault = restart_fault;
                self.finalize_exit(agent_id, slot, runtime, exit)?;
                return Ok(RuntimeTickOutcome::Exited {
                    restart_fault: slot.observed_exit_restart_fault.take(),
                });
            }
        }
        if runtime.fenced {
            if matches!(runtime.phase, RuntimePhase::Stopping { deadline } if now >= deadline) {
                pending::stage_runtime(
                    runtime,
                    &mut slot.pending_control,
                    pending::PendingControl::Kill {
                        spawn_generation: runtime.spawn_generation,
                    },
                )?;
            }
            if let Some(event) = pending::apply(
                agent_id,
                runtime,
                &mut slot.pending_control,
                now,
                self.config.stop_grace,
            )? {
                slot.events.push(event);
            }
            if let Some(error) = companion_fault {
                return Err(error);
            }
            return Ok(RuntimeTickOutcome::Keep);
        }
        if matches!(control_result?, ControlProgress::Handled) {
            return Ok(RuntimeTickOutcome::Keep);
        }
        let ProcessState::Running { healthy, drained } = observation.state else {
            unreachable!("exited state returned above")
        };
        runtime.healthy = healthy;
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
                let record = self.record(agent_id)?;
                crate::restart_budget::complete_restart(record.layout.run_root())
                    .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
                slot.restart_not_before = None;
            }
            RuntimePhase::AwaitingHealth { deadline: limit } if now >= limit => {
                let next = self.registry.compare_and_transition(
                    agent_id,
                    runtime.generation,
                    AgentLifecycle::Failed,
                )?;
                runtime.generation = next.generation;
                runtime.phase = RuntimePhase::Stopping {
                    deadline: deadline(now, self.config.stop_grace)?,
                };
                runtime
                    .process
                    .request_stop()
                    .map_err(|error| driver_error(agent_id, error))?;
                slot.event(
                    next.generation,
                    SupervisorEventKind::Lifecycle(AgentLifecycle::Failed),
                );
                slot.event(next.generation, SupervisorEventKind::StopRequested);
            }
            RuntimePhase::Draining { deadline: limit } if drained || now >= limit => {
                runtime.phase = RuntimePhase::Stopping {
                    deadline: deadline(now, self.config.stop_grace)?,
                };
                runtime
                    .process
                    .request_stop()
                    .map_err(|error| driver_error(agent_id, error))?;
                slot.event(runtime.generation, SupervisorEventKind::StopRequested);
            }
            RuntimePhase::Stopping { deadline: limit } if now >= limit => {
                runtime
                    .process
                    .kill()
                    .map_err(|error| driver_error(agent_id, error))?;
                runtime.phase = RuntimePhase::Killing;
                slot.event(runtime.generation, SupervisorEventKind::KillRequested);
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
            RuntimePhase::Running if healthy && slot.restart_not_before.is_some() => {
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

    #[cfg(unix)]
    fn finish_pending_exit(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &mut AgentRuntime<D::Process>,
    ) -> Result<RuntimeTickOutcome, SupervisorError> {
        if !slot.observed_exit_control_settled {
            self.settle_owned_exit(agent_id, slot, runtime)?;
            slot.observed_exit_control_settled = true;
        }
        self.complete_operator_control(agent_id, slot)?;
        slot.observed_exit_control_settled = false;
        let pending = runtime.pending_exit.take().ok_or_else(|| {
            SupervisorError::Invalid("settled exit lost its original observation".to_owned())
        })?;
        Ok(RuntimeTickOutcome::Exited {
            restart_fault: pending.restart_fault,
        })
    }

    pub(crate) fn finalize_exit(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &AgentRuntime<D::Process>,
        exit: crate::ProcessExit,
    ) -> Result<(), SupervisorError> {
        #[cfg(not(unix))]
        if slot.observed_exit_control_settled {
            self.complete_operator_control(agent_id, slot)?;
            slot.observed_exit = None;
            slot.exit_lease_removal = None;
            slot.observed_exit_control_settled = false;
            return Ok(());
        }
        let record = self.record(agent_id)?;
        #[cfg(unix)]
        let captured = &runtime
            .pending_exit
            .as_ref()
            .ok_or_else(|| {
                SupervisorError::Invalid(
                    "legacy settlement lost its actual exit observation".to_string(),
                )
            })?
            .expected;
        #[cfg(not(unix))]
        let captured = &record.lifecycle;
        let fenced = runtime.fenced || captured.generation != runtime.generation;
        let lease = ProcessLease {
            schema_version: PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: agent_id.clone(),
            spawn_generation: runtime.spawn_generation,
            release_id: runtime.release_id.clone(),
            identity: runtime.identity.clone(),
        };
        let unpublished_launch = slot
            .exit_lease_removal
            .as_ref()
            .is_some_and(ProcessLeaseRemoval::is_unpublished_launch);
        let removal = slot
            .exit_lease_removal
            .get_or_insert_with(|| ProcessLeaseRemoval::new(record.layout.run_root(), &lease));
        let current_witness =
            process_exit_witness::read(record.layout.run_root()).map_err(exit_witness_fault)?;
        let witness = match current_witness {
            Some(witness)
                if witness.matches_lease(&lease)
                    && matches!(
                        witness.phase,
                        ProcessExitWitnessPhase::ExitObserved | ProcessExitWitnessPhase::Completed
                    ) =>
            {
                if witness.exit() != Some(exit)
                    || witness.observation_kind != Some(ProcessExitObservationKind::PolledExit)
                {
                    return Err(SupervisorError::CorruptLease(
                        "exact durable exit changed during cleanup replay".to_string(),
                    ));
                }
                process_exit_witness::observe(
                    record.layout.run_root(),
                    &lease,
                    ProcessExitObservationKind::PolledExit,
                    exit,
                    witness.cleanup.ok_or_else(|| {
                        SupervisorError::CorruptLease(
                            "validated fixed cleanup observation is missing".to_string(),
                        )
                    })?,
                )
                .map_err(exit_witness_fault)?
            }
            _ => {
                if record.lifecycle != *captured {
                    return Err(SupervisorError::CorruptLease(
                        "legacy exit no longer owns its captured lifecycle pre-state".to_string(),
                    ));
                }
                let publication = match crate::lease::read_lease(record.layout.run_root())? {
                    Some(actual) if actual == lease => {
                        process_exit_witness::LeasePublication::Published
                    }
                    Some(_) => {
                        return Err(SupervisorError::CorruptLease(
                            "active process lease identity changed".to_string(),
                        ));
                    }
                    None if removal.absence_is_owned() => {
                        process_exit_witness::LeasePublication::BoundOnly
                    }
                    None => {
                        return Err(SupervisorError::CorruptLease(
                            "active process lease is missing".to_string(),
                        ));
                    }
                };
                process_exit_witness::ensure_bound_owner(
                    record.layout.run_root(),
                    &lease,
                    publication,
                )
                .map_err(exit_witness_fault)?;
                let lifecycle = if unpublished_launch
                    && captured.generation == runtime.generation
                    && captured.lifecycle == AgentLifecycle::Starting
                {
                    Some(AgentLifecycle::Failed)
                } else if fenced {
                    None
                } else {
                    match captured.lifecycle {
                        AgentLifecycle::Starting
                            if matches!(runtime.phase, RuntimePhase::AwaitingHealth { .. }) =>
                        {
                            Some(AgentLifecycle::Failed)
                        }
                        AgentLifecycle::Starting => Some(AgentLifecycle::Stopped),
                        AgentLifecycle::Running => Some(AgentLifecycle::Failed),
                        AgentLifecycle::Draining | AgentLifecycle::Failed => {
                            Some(AgentLifecycle::Stopped)
                        }
                        AgentLifecycle::Stopped => None,
                    }
                };
                process_exit_witness::observe(
                    record.layout.run_root(),
                    &lease,
                    ProcessExitObservationKind::PolledExit,
                    exit,
                    ExitCleanup {
                        generation: captured.generation,
                        lifecycle,
                    },
                )
                .map_err(exit_witness_fault)?
            }
        };
        removal.remember_durable_exit();
        removal.finish(record.layout.run_root(), &lease)?;
        let generation = self.apply_exit_cleanup(agent_id, slot, &witness)?;
        if !runtime.fenced && fenced {
            slot.event(
                runtime.generation,
                SupervisorEventKind::GenerationFenced {
                    runtime: runtime.generation,
                    registry: captured.generation,
                },
            );
        }
        process_exit_witness::complete(record.layout.run_root(), &lease)
            .map_err(exit_witness_fault)?;
        slot.event(generation, SupervisorEventKind::Exited(exit));
        #[cfg(not(unix))]
        {
            slot.observed_exit_control_settled = true;
            self.complete_operator_control(agent_id, slot)?;
            slot.observed_exit_control_settled = false;
            slot.observed_exit = None;
        }
        slot.exit_lease_removal = None;
        Ok(())
    }

    fn push_logs(&self, slot: &mut AgentSlot<D::Process>, logs: Vec<ProcessLog>) {
        for mut log in logs.into_iter().take(self.config.driver_poll_batch) {
            log.bytes.truncate(self.config.max_log_bytes);
            slot.logs.push(log);
        }
    }
}

#[cfg(all(test, not(unix)))]
#[path = "exit_finalization_tests.rs"]
mod exit_finalization_tests;

#[cfg(all(test, unix))]
#[path = "exit_finalization_unix_tests.rs"]
mod exit_finalization_unix_tests;
