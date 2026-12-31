//! Executes HIA-selected lifecycle effects with the original owner and error order.
use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::ProcessState;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::ProcessLeaseRemoval;
use crate::lifecycle_transition;
use crate::lifecycle_transition::Action;
use crate::lifecycle_transition::Lifecycle;
use crate::lifecycle_transition::Observation;
use crate::lifecycle_transition::Phase;
use crate::lifecycle_transition::ReleasePhase;
use crate::lifecycle_transition::Request;
use crate::lifecycle_transition::Stage;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::RuntimePhase;
use crate::runtime::deadline;
use crate::runtime::driver_error;
use crate::tick::RuntimeTickOutcome;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use std::time::Instant;

impl<D: ProcessDriver> Supervisor<D> {
    pub(super) fn tick_runtime(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &mut AgentRuntime<D::Process>,
        now: Instant,
    ) -> Result<RuntimeTickOutcome, SupervisorError> {
        // A failed registry/driver/cleanup attempt cannot leave stale readiness.
        runtime.healthy = false;
        if let Some(request) = slot.pending_exit_admission {
            let exit = slot.observed_exit.ok_or_else(|| {
                SupervisorError::Invalid(
                    "pending HIA exit admission has no retained terminal observation".to_owned(),
                )
            })?;
            let plan = lifecycle_transition::transition(request)?;
            slot.pending_exit_admission = None;
            return self.finish_terminal_observation(
                agent_id,
                slot,
                runtime,
                exit,
                plan.action,
                now,
            );
        }
        let entry = lifecycle_transition::transition(Request {
            stage: Stage::Entry,
            observed_exit: slot.observed_exit.is_some(),
            ..Request::default()
        })?;
        if entry.action == Action::FinalizeObservedExit {
            let exit = slot.observed_exit.ok_or_else(|| {
                SupervisorError::Invalid(
                    "HIA selected owned exit cleanup without an exit".to_owned(),
                )
            })?;
            // The retained owner already proved this exact terminal outcome.
            // Retry only durable cleanup, never a signal or another driver poll.
            self.finalize_exit(agent_id, slot, runtime, exit)?;
            return Ok(RuntimeTickOutcome::Exited {
                restart_fault: slot.observed_exit_restart_fault.take(),
            });
        }
        let registry_generation = self.record(agent_id)?.lifecycle.generation;
        let generation = lifecycle_transition::transition(Request {
            stage: Stage::Generation,
            runtime_generation: runtime.generation,
            registry_generation,
            fenced: runtime.fenced,
            ..Request::default()
        })?;
        if generation.action == Action::FenceGeneration {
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
        let (observation_kind, healthy, drained) = match &observation.state {
            ProcessState::Running { healthy, drained } => {
                (Observation::Running, *healthy, *drained)
            }
            ProcessState::ExitedPendingLogs(_) => (Observation::PendingLogs, false, false),
            ProcessState::Exited(_) => (Observation::Exited, false, false),
        };
        let phase_deadline_reached = match runtime.phase {
            RuntimePhase::AwaitingHealth { deadline }
            | RuntimePhase::Draining { deadline }
            | RuntimePhase::Stopping { deadline } => now >= deadline,
            RuntimePhase::Running | RuntimePhase::Killing => false,
        };
        let request = Request {
            stage: Stage::Observation,
            phase: Phase::from(&runtime.phase),
            observation: observation_kind,
            fenced: runtime.fenced,
            healthy,
            drained,
            phase_deadline_reached,
            release_phase: ReleasePhase::from(slot.release_change.as_ref()),
            restart_pending: slot.restart_pending,
            restart_not_before_present: slot.restart_not_before.is_some(),
            ..Request::default()
        };
        let plan = match lifecycle_transition::transition(request) {
            Ok(plan) => plan,
            Err(error) => {
                if let ProcessState::Exited(exit) = observation.state {
                    // poll may consume a terminal observation. Preserve it before
                    // returning the fault, and let the existing command gate fence
                    // signals while the exact HIA request awaits readmission.
                    slot.observed_exit = Some(exit);
                    slot.pending_exit_admission = Some(request);
                }
                return Err(error);
            }
        };
        runtime.healthy = plan.healthy;
        if matches!(
            plan.action,
            Action::FinalizePolledExit | Action::QueueRestartAndFinalizeExit
        ) {
            let ProcessState::Exited(exit) = observation.state else {
                unreachable!("HIA selected exit finalization without a terminal observation")
            };
            return self.finish_terminal_observation(
                agent_id,
                slot,
                runtime,
                exit,
                plan.action,
                now,
            );
        }
        match plan.action {
            Action::BecameHealthy => {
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
            Action::HealthTimeout => {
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
            Action::StopAfterDrain => {
                runtime.phase = RuntimePhase::Stopping {
                    deadline: deadline(now, self.config.stop_grace)?,
                };
                runtime
                    .process
                    .request_stop()
                    .map_err(|error| driver_error(agent_id, error))?;
                slot.event(runtime.generation, SupervisorEventKind::StopRequested);
            }
            Action::KillOverdue => {
                runtime
                    .process
                    .kill()
                    .map_err(|error| driver_error(agent_id, error))?;
                runtime.phase = RuntimePhase::Killing;
                slot.event(runtime.generation, SupervisorEventKind::KillRequested);
            }
            Action::ReleaseHealthy => {
                // Recovery may adopt a process after it already crossed the
                // Starting -> Running lifecycle boundary but before the
                // release-state/transaction terminal writes completed. A
                // fresh exact health observation closes that crash cut.
                self.release_became_healthy(agent_id, slot, runtime.generation)?;
            }
            Action::RestartHealthy => {
                let record = self.record(agent_id)?;
                crate::restart_budget::complete_restart(record.layout.run_root())
                    .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
                slot.restart_not_before = None;
            }
            Action::Continue => {}
            Action::FinalizeObservedExit
            | Action::FenceGeneration
            | Action::FinalizePolledExit
            | Action::QueueRestartAndFinalizeExit
            | Action::StartPendingRestart => {
                unreachable!("HIA selected an action outside the current observation continuation")
            }
        }
        Ok(RuntimeTickOutcome::Keep)
    }

    fn finish_terminal_observation(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &AgentRuntime<D::Process>,
        exit: crate::ProcessExit,
        action: Action,
        now: Instant,
    ) -> Result<RuntimeTickOutcome, SupervisorError> {
        // Claim a restart before lease/lifecycle finalization, including when
        // the terminal observation resumed after an HIA admission failure.
        let restart_fault = match action {
            Action::QueueRestartAndFinalizeExit => {
                self.queue_automatic_restart_before_exit(agent_id, slot, now)
            }
            Action::FinalizePolledExit => None,
            _ => {
                return Err(SupervisorError::Invalid(
                    "HIA terminal observation selected a nonterminal action".to_owned(),
                ));
            }
        };
        slot.observed_exit = Some(exit);
        slot.observed_exit_restart_fault = restart_fault;
        self.finalize_exit(agent_id, slot, runtime, exit)?;
        Ok(RuntimeTickOutcome::Exited {
            restart_fault: slot.observed_exit_restart_fault.take(),
        })
    }

    fn finalize_exit(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &AgentRuntime<D::Process>,
        exit: crate::ProcessExit,
    ) -> Result<(), SupervisorError> {
        let record = self.record(agent_id)?;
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
        let plan = lifecycle_transition::transition(Request {
            stage: Stage::Finalize,
            phase: Phase::from(&runtime.phase),
            runtime_generation: runtime.generation,
            registry_generation: record.lifecycle.generation,
            fenced: runtime.fenced,
            registry_lifecycle: Lifecycle::from(record.lifecycle.lifecycle),
            ..Request::default()
        })?;
        if let Some(target) = plan.exit_lifecycle {
            let next =
                self.registry
                    .compare_and_transition(agent_id, runtime.generation, target)?;
            generation = next.generation;
            slot.event(next.generation, SupervisorEventKind::Lifecycle(target));
        }
        if plan.emit_generation_fenced {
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
        Ok(())
    }
}
