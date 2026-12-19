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
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::ProcessLeaseRemoval;
use crate::process_exit_recovery::fault as exit_witness_fault;
use crate::process_exit_witness::ExitCleanup;
use crate::process_exit_witness::ProcessExitObservationKind;
use crate::process_exit_witness::ProcessExitWitnessPhase;
use crate::process_exit_witness::{self};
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
                    // Keep the fault owned until it is actually reported, including
                    // when a later release or companion operation fails.
                    slot.observed_exit_restart_fault = restart_fault;
                    let _ = self.continue_release_change_after_exit(agent_id, slot, now)?;
                }
            }
        }
        if slot.runtime.is_none()
            && slot.release_change.is_none()
            && slot.restart_pending
            && slot
                .restart_not_before
                .is_none_or(|eligible| now >= eligible)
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
                slot.restart_exhausted = true;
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
        let registry_generation = self.record(agent_id)?.lifecycle.generation;
        if registry_generation != runtime.generation && !runtime.fenced {
            self.kill_matrix_now(agent_id, slot)?;
            runtime
                .process
                .kill()
                .map_err(|error| driver_error(agent_id, error))?;
            runtime.fenced = true;
            runtime.phase = RuntimePhase::Killing;
            slot.event(
                runtime.generation,
                SupervisorEventKind::GenerationFenced {
                    runtime: runtime.generation,
                    registry: registry_generation,
                },
            );
        }
        let observation = runtime
            .process
            .poll(self.config.driver_poll_batch)
            .map_err(|error| driver_error(agent_id, error))?;
        self.push_logs(slot, observation.logs);
        if matches!(&observation.state, ProcessState::ExitedPendingLogs(_)) {
            runtime.healthy = false;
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
                && !slot.restart_pending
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
        if runtime.fenced {
            // A failed signal is still an owned stopping process. Retry only
            // after polling proves it has not exited; observed exits above
            // never receive another signal.
            if matches!(runtime.phase, RuntimePhase::Stopping { deadline } if now >= deadline) {
                runtime
                    .process
                    .kill()
                    .map_err(|error| driver_error(agent_id, error))?;
                runtime.phase = RuntimePhase::Killing;
                slot.event(runtime.generation, SupervisorEventKind::KillRequested);
            }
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
                        SupervisorError::Invalid(
                            "exit witness has no cleanup observation".to_string(),
                        )
                    })?,
                )
                .map_err(exit_witness_fault)?
            }
            _ => {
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
                    && record.lifecycle.generation == runtime.generation
                    && record.lifecycle.lifecycle == AgentLifecycle::Starting
                {
                    Some(AgentLifecycle::Failed)
                } else if fenced {
                    None
                } else {
                    match record.lifecycle.lifecycle {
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
                        generation: record.lifecycle.generation,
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
                    registry: record.lifecycle.generation,
                },
            );
        }
        process_exit_witness::complete(record.layout.run_root(), &lease)
            .map_err(exit_witness_fault)?;
        slot.event(generation, SupervisorEventKind::Exited(exit));
        slot.observed_exit = None;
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

#[cfg(test)]
#[path = "exit_finalization_tests.rs"]
mod exit_finalization_tests;
