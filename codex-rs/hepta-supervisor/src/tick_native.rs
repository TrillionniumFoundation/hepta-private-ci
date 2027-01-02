//! Executes HIA-selected lifecycle effects with the original owner and error order.
use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::ProcessState;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::control::pending;
use crate::lifecycle_transition;
use crate::lifecycle_transition::Action;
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
            self.finalize_exit(agent_id, slot, runtime, exit, now)?;
            slot.pending_control = None;
            return Ok(RuntimeTickOutcome::Exited {
                restart_fault: slot.observed_exit_restart_fault.take(),
            });
        }
        let observed_record = self.record(agent_id)?;
        let registry_generation = observed_record.lifecycle.generation;
        let generation = lifecycle_transition::transition(Request {
            stage: Stage::Generation,
            runtime_generation: runtime.generation,
            registry_generation,
            fenced: runtime.fenced,
            ..Request::default()
        })?;
        if generation.action == Action::FenceGeneration {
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
        let companion_fault = if registry_generation != runtime.generation {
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
        let retrying_control = slot
            .pending_control
            .is_some_and(|pending| pending.applies_to(runtime));
        let observation = match runtime.process.poll(self.config.driver_poll_batch) {
            Ok(observation) => observation,
            Err(error) => {
                if let Ok(Some(event)) = pending::apply(
                    agent_id,
                    runtime,
                    &mut slot.pending_control,
                    now,
                    self.config.stop_grace,
                ) {
                    slot.events.push(event);
                }
                return Err(driver_error(agent_id, error));
            }
        };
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
        #[cfg(unix)]
        if let ProcessState::Exited(exit) = observation.state {
            runtime.pending_exit = Some(crate::process_exit_settlement::PendingExit {
                expected: observed_record.lifecycle.clone(),
                exit,
                awaiting_health: matches!(runtime.phase, RuntimePhase::AwaitingHealth { .. }),
                already_fenced: runtime.fenced,
            });
        }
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
                    slot.observed_exit_restart_fault =
                        companion_fault.or(slot.observed_exit_restart_fault.take());
                }
                return Err(error);
            }
        };
        if matches!(
            plan.action,
            Action::FinalizePolledExit | Action::QueueRestartAndFinalizeExit
        ) {
            let ProcessState::Exited(exit) = observation.state else {
                unreachable!("HIA selected exit finalization without a terminal observation")
            };
            slot.observed_exit_restart_fault =
                companion_fault.or(slot.observed_exit_restart_fault.take());
            return self.finish_terminal_observation(
                agent_id,
                slot,
                runtime,
                exit,
                plan.action,
                now,
            );
        }
        if observation_kind == Observation::PendingLogs {
            if let Some(error) = companion_fault {
                return Err(error);
            }
            return Ok(RuntimeTickOutcome::Keep);
        }
        if runtime.fenced {
            if plan.action == Action::KillOverdue {
                slot.pending_control = Some(pending::PendingControl::Kill {
                    spawn_generation: runtime.spawn_generation,
                });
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
        if let Some(event) = pending::apply(
            agent_id,
            runtime,
            &mut slot.pending_control,
            now,
            self.config.stop_grace,
        )? {
            slot.events.push(event);
        }
        if retrying_control {
            return Ok(RuntimeTickOutcome::Keep);
        }
        if slot.restart_pending
            && slot.deferred_agent_action.is_none()
            && matches!(runtime.phase, RuntimePhase::Running)
        {
            return Ok(RuntimeTickOutcome::ResumeRestart);
        }
        runtime.healthy = plan.healthy;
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
                if !slot.restart_pending {
                    if let Err(error) = self.complete_exact_restart_replacement(agent_id, runtime) {
                        runtime.healthy = false;
                        return Err(error);
                    }
                    slot.restart_not_before = None;
                }
            }
            Action::HealthTimeout => {
                let stop_deadline = deadline(now, self.config.stop_grace)?;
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
                    deadline: stop_deadline,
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
            Action::StopAfterDrain => {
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
            Action::KillOverdue => {
                slot.pending_control = Some(pending::PendingControl::Kill {
                    spawn_generation: runtime.spawn_generation,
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
            Action::ReleaseHealthy => {
                // Recovery may adopt a process after it already crossed the
                // Starting -> Running lifecycle boundary but before the
                // release-state/transaction terminal writes completed. A
                // fresh exact health observation closes that crash cut.
                self.release_became_healthy(agent_id, slot, runtime.generation)?;
            }
            Action::RestartHealthy => {
                if !slot.restart_pending {
                    if let Err(error) = self.complete_exact_restart_replacement(agent_id, runtime) {
                        runtime.healthy = false;
                        return Err(error);
                    }
                    slot.restart_not_before = None;
                }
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
        runtime: &mut AgentRuntime<D::Process>,
        exit: crate::ProcessExit,
        action: Action,
        now: Instant,
    ) -> Result<RuntimeTickOutcome, SupervisorError> {
        // Claim a restart before lease/lifecycle finalization, including when
        // the terminal observation resumed after an HIA admission failure.
        let restart_fault = match action {
            Action::QueueRestartAndFinalizeExit
                if !slot
                    .pending_control
                    .is_some_and(|pending| pending.applies_to(runtime)) =>
            {
                self.queue_automatic_restart_before_exit(agent_id, slot, runtime, now)
            }
            Action::QueueRestartAndFinalizeExit | Action::FinalizePolledExit => None,
            _ => {
                return Err(SupervisorError::Invalid(
                    "HIA terminal observation selected a nonterminal action".to_owned(),
                ));
            }
        };
        slot.observed_exit = Some(exit);
        slot.observed_exit_restart_fault =
            restart_fault.or(slot.observed_exit_restart_fault.take());
        self.finalize_exit(agent_id, slot, runtime, exit, now)?;
        slot.pending_control = None;
        Ok(RuntimeTickOutcome::Exited {
            restart_fault: slot.observed_exit_restart_fault.take(),
        })
    }
}
