use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;

use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEvent;
use crate::SupervisorEventKind;
use crate::restart_budget::RestartBudgetError;
use crate::restart_budget::claim_restart;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::DeferredAgentActionKind;
use crate::runtime::RuntimePhase;
use crate::runtime::bounded_message;
use crate::runtime::deadline;
use crate::runtime::driver_error;

#[path = "control_pending.rs"]
pub(crate) mod pending;

#[cfg(test)]
#[path = "control_retry_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "control_durable_restart_tests.rs"]
mod durable_restart_tests;

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn drain_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        crate::control_admission::ensure_main_exit_unobserved(agent_id, slot)?;
        let drain_deadline = deadline(now, self.config.drain_timeout)?;
        self.drain_slot_until(agent_id, slot, now, drain_deadline)
    }

    pub(crate) fn drain_slot_until(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
        drain_deadline: Instant,
    ) -> Result<(), SupervisorError> {
        crate::control_admission::ensure_main_exit_unobserved(agent_id, slot)?;
        // Validate both phases before changing lifecycle or signaling.
        let _ = deadline(drain_deadline, self.config.stop_grace)?;
        if self.defer_agent_action_for_matrix(
            agent_id,
            slot,
            DeferredAgentActionKind::Drain,
            now,
            drain_deadline,
        )? {
            return Ok(());
        }
        self.fence_runtime(agent_id, slot)?;
        let lifecycle = self.record(agent_id)?.lifecycle;
        if lifecycle.lifecycle == AgentLifecycle::Running {
            let next = self.registry.compare_and_transition(
                agent_id,
                lifecycle.generation,
                AgentLifecycle::Draining,
            )?;
            active_runtime(agent_id, slot)?.generation = next.generation;
            slot.event(
                next.generation,
                SupervisorEventKind::Lifecycle(AgentLifecycle::Draining),
            );
        } else if lifecycle.lifecycle != AgentLifecycle::Draining {
            return Err(SupervisorError::Invalid(format!(
                "agent {agent_id} cannot drain from {:?}",
                lifecycle.lifecycle
            )));
        }
        let spawn_generation = active_runtime(agent_id, slot)?.spawn_generation;
        pending::stage(
            agent_id,
            slot,
            pending::PendingControl::Drain {
                spawn_generation,
                deadline: drain_deadline,
            },
            self.config.stop_grace,
        )?;
        slot.deferred_agent_action = None;
        pending::apply_to_slot(agent_id, slot, now, self.config.stop_grace)
    }

    pub(crate) fn stop_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        crate::control_admission::ensure_main_exit_unobserved(agent_id, slot)?;
        // An operator override must cancel the persisted restart before signals.
        self.cancel_pending_restart(agent_id, slot)?;
        self.stop_runtime_slot(agent_id, slot, now)
    }

    /// Shared process control does not cancel restart's already admitted claim.
    pub(crate) fn stop_runtime_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        crate::control_admission::ensure_main_exit_unobserved(agent_id, slot)?;
        let stop_deadline = deadline(now, self.config.stop_grace)?;
        self.stop_runtime_slot_until(agent_id, slot, now, stop_deadline)
    }

    pub(crate) fn stop_runtime_slot_until(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
        stop_deadline: Instant,
    ) -> Result<(), SupervisorError> {
        crate::control_admission::ensure_main_exit_unobserved(agent_id, slot)?;
        if self.defer_agent_action_for_matrix(
            agent_id,
            slot,
            DeferredAgentActionKind::Stop,
            now,
            stop_deadline,
        )? {
            return Ok(());
        }
        self.prepare_termination(agent_id, slot)?;
        let spawn_generation = active_runtime(agent_id, slot)?.spawn_generation;
        pending::stage(
            agent_id,
            slot,
            pending::PendingControl::Stop {
                spawn_generation,
                deadline: stop_deadline,
            },
            self.config.stop_grace,
        )?;
        slot.deferred_agent_action = None;
        pending::apply_to_slot(agent_id, slot, now, self.config.stop_grace)
    }

    fn cancel_pending_restart(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        slot.restart_pending = false;
        slot.restart_not_before = None;
        let record = self.record(agent_id)?;
        crate::restart_budget::cancel_restart(record.layout.run_root())
            .map_err(|error| SupervisorError::Invalid(error.to_string()))
    }

    pub(crate) fn kill_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        let admission = crate::control_admission::ensure_main_exit_unobserved(agent_id, slot);
        if let Err(error) = admission {
            // Exact exit cleanup still owns the main. The independent companion
            // may be contained, but no new main intent or signal is admitted.
            if let Err(fault) = self.kill_matrix_now(agent_id, slot) {
                let generation = slot
                    .runtime
                    .as_ref()
                    .map_or(0, |runtime| runtime.generation);
                slot.event(
                    generation,
                    SupervisorEventKind::DriverFault(bounded_message(fault.to_string())),
                );
            }
            return Err(error);
        }
        // A storage or CAS failure must be reported without suppressing
        // emergency termination of either already-owned process.
        let cancellation = self.cancel_pending_restart(agent_id, slot);
        slot.deferred_agent_action = None;
        // Preserve paired Matrix-before-main ordering, but collect this result:
        // a companion error cannot suppress the already-owned main's attempt.
        let companion = self.kill_matrix_now(agent_id, slot);
        let preparation = (|| {
            let lifecycle = self.record(agent_id)?.lifecycle;
            let generation = active_runtime(agent_id, slot)?.generation;
            if generation != lifecycle.generation {
                return Err(SupervisorError::GenerationFence {
                    agent_id: agent_id.clone(),
                    runtime: generation,
                    registry: lifecycle.generation,
                });
            }
            if lifecycle.lifecycle == AgentLifecycle::Running {
                let next = self.registry.compare_and_transition(
                    agent_id,
                    generation,
                    AgentLifecycle::Draining,
                )?;
                active_runtime(agent_id, slot)?.generation = next.generation;
                slot.event(
                    next.generation,
                    SupervisorEventKind::Lifecycle(AgentLifecycle::Draining),
                );
            }
            Ok(())
        })();
        let main = if cancellation.is_err()
            || preparation.is_err()
            || slot.runtime.as_ref().is_some_and(|runtime| runtime.fenced)
        {
            slot.pending_control = None;
            let result = active_runtime(agent_id, slot).and_then(|runtime| {
                runtime.fenced = true;
                kill_fenced_runtime(agent_id, runtime)
            });
            if let Ok(Some(event)) = &result {
                slot.events.push(event.clone());
            }
            result.map(|_| ())
        } else {
            active_runtime(agent_id, slot)
                .map(|runtime| runtime.spawn_generation)
                .and_then(|spawn_generation| {
                    pending::stage(
                        agent_id,
                        slot,
                        pending::PendingControl::Kill { spawn_generation },
                        self.config.stop_grace,
                    )
                })
                .and_then(|()| {
                    pending::apply_to_slot(agent_id, slot, Instant::now(), self.config.stop_grace)
                })
        };
        let generation = slot
            .runtime
            .as_ref()
            .map_or(0, |runtime| runtime.generation);
        for fault in [
            cancellation.as_ref().err(),
            preparation.as_ref().err(),
            main.as_ref().err(),
            companion.as_ref().err(),
        ]
        .into_iter()
        .flatten()
        {
            slot.event(
                generation,
                SupervisorEventKind::DriverFault(bounded_message(fault.to_string())),
            );
        }
        cancellation.and(preparation).and(main).and(companion)
    }

    pub(crate) fn restart_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        crate::control_admission::ensure_main_exit_unobserved(agent_id, slot)?;
        if slot.release_change.is_some() {
            return Err(SupervisorError::ReleaseChangePending(agent_id.clone()));
        }
        let record = self.record(agent_id)?;
        if slot.active_release.is_none() && slot.last_command.is_none() {
            return Err(SupervisorError::NoPreviousCommand(agent_id.clone()));
        }
        let claim = claim_restart(
            record.layout.run_root(),
            self.config.restart_max_attempts,
            self.config.restart_window,
            self.config.restart_backoff_base,
        )
        .map_err(|error| match error {
            RestartBudgetError::Exhausted => {
                SupervisorError::RestartBudgetExhausted(agent_id.clone())
            }
            other => SupervisorError::Invalid(other.to_string()),
        })?;
        slot.restart_attempt = claim.attempt;
        slot.restart_not_before = Some(deadline(now, claim.backoff)?);
        if slot.runtime.is_none() {
            slot.restart_pending = true;
            let generation = record.lifecycle.generation;
            slot.event(generation, SupervisorEventKind::RestartQueued);
            return Ok(());
        }
        let lifecycle = record.lifecycle.lifecycle;
        let result = if matches!(
            lifecycle,
            AgentLifecycle::Running | AgentLifecycle::Draining
        ) {
            self.drain_slot(agent_id, slot, now)
        } else {
            self.stop_runtime_slot(agent_id, slot, now)
        };
        // A failed delivery retains the exact staged control and durable claim.
        // Earlier preflight failures do not invent an in-memory continuation.
        let retryable_driver_failure = matches!(&result, Err(SupervisorError::Driver { .. }))
            && slot.runtime.as_ref().is_some_and(|runtime| {
                slot.pending_control
                    .is_some_and(|pending| pending.applies_to(runtime))
                    || (!runtime.fenced
                        && slot.deferred_agent_action.is_some_and(|action| {
                            action.spawn_generation == runtime.spawn_generation
                        }))
            });
        if result.is_ok() || retryable_driver_failure {
            slot.restart_pending = true;
            let generation = active_runtime(agent_id, slot)?.generation;
            slot.event(generation, SupervisorEventKind::RestartQueued);
        }
        result
    }

    fn prepare_termination(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        self.fence_runtime(agent_id, slot)?;
        let lifecycle = self.record(agent_id)?.lifecycle;
        if lifecycle.lifecycle == AgentLifecycle::Running {
            let next = self.registry.compare_and_transition(
                agent_id,
                lifecycle.generation,
                AgentLifecycle::Draining,
            )?;
            active_runtime(agent_id, slot)?.generation = next.generation;
            slot.event(
                next.generation,
                SupervisorEventKind::Lifecycle(AgentLifecycle::Draining),
            );
        }
        Ok(())
    }

    fn fence_runtime(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        let runtime_generation = slot
            .runtime
            .as_ref()
            .map(|runtime| runtime.generation)
            .ok_or_else(|| SupervisorError::Invalid(format!("agent {agent_id} is not active")))?;
        let registry = self.record(agent_id)?.lifecycle.generation;
        if registry == runtime_generation {
            return Ok(());
        }
        {
            let runtime = active_runtime(agent_id, slot)?;
            runtime.fenced = true;
            runtime.healthy = false;
        }
        slot.event(
            runtime_generation,
            SupervisorEventKind::GenerationFenced {
                runtime: runtime_generation,
                registry,
            },
        );
        // Evaluate both owned attempts before choosing the returned fault.
        let companion = self.kill_matrix_now(agent_id, slot);
        let main = active_runtime(agent_id, slot)
            .and_then(|runtime| kill_fenced_runtime(agent_id, runtime));
        if let Ok(Some(event)) = &main {
            slot.events.push(event.clone());
        }
        for fault in [companion.as_ref().err(), main.as_ref().err()]
            .into_iter()
            .flatten()
        {
            slot.event(
                runtime_generation,
                SupervisorEventKind::DriverFault(bounded_message(fault.to_string())),
            );
        }
        companion
            .and(main.map(|_| ()))
            .and(Err(SupervisorError::GenerationFence {
                agent_id: agent_id.clone(),
                runtime: runtime_generation,
                registry,
            }))
    }
}

fn active_runtime<'a, P>(
    agent_id: &AgentId,
    slot: &'a mut AgentSlot<P>,
) -> Result<&'a mut AgentRuntime<P>, SupervisorError> {
    slot.runtime
        .as_mut()
        .ok_or_else(|| SupervisorError::Invalid(format!("agent {agent_id} is not active")))
}

pub(crate) fn kill_fenced_runtime<P: ManagedProcess>(
    agent_id: &AgentId,
    runtime: &mut AgentRuntime<P>,
) -> Result<Option<SupervisorEvent>, SupervisorError> {
    runtime.healthy = false;
    if matches!(runtime.phase, RuntimePhase::Killing) {
        return Ok(None);
    }
    runtime
        .process
        .kill()
        .map_err(|error| driver_error(agent_id, error))?;
    runtime.phase = RuntimePhase::Killing;
    Ok(Some(SupervisorEvent {
        generation: runtime.generation,
        kind: SupervisorEventKind::KillRequested,
    }))
}
