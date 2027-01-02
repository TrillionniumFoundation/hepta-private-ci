use std::time::Duration;
use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;

use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::control_intent;
use crate::restart_budget::RestartBudgetError;
use crate::restart_budget::claim_restart;
use crate::restart_lineage;
use crate::restart_lineage_runtime::lineage_error;
use crate::restart_lineage_runtime::process_witness;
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
        #[cfg(unix)]
        crate::process_exit_settlement::require_no_pending_exit(agent_id, slot)?;
        crate::control_admission::ensure_main_exit_unobserved(agent_id, slot)?;
        #[cfg(unix)]
        crate::process_launch_witness::check_startable(
            self.record(agent_id)?.layout.run_root(),
            agent_id,
        )?;
        if self.defer_agent_action_for_matrix(
            agent_id,
            slot,
            DeferredAgentActionKind::Drain,
            now,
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
                deadline: deadline(now, self.config.drain_timeout)?,
            },
        )?;
        pending::apply_to_slot(agent_id, slot, now, self.config.stop_grace)
    }

    pub(crate) fn stop_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        self.stop_slot_inner(agent_id, slot, now, /*cancel_restart*/ true)
    }

    /// Restart and a deferred companion continuation already own their intent.
    /// Continuing their stop must not cancel the canonical restart claim.
    pub(crate) fn stop_runtime_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        self.stop_slot_inner(agent_id, slot, now, /*cancel_restart*/ false)
    }

    fn stop_slot_inner(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
        cancel_restart: bool,
    ) -> Result<(), SupervisorError> {
        #[cfg(unix)]
        crate::process_exit_settlement::require_no_pending_exit(agent_id, slot)?;
        crate::control_admission::ensure_main_exit_unobserved(agent_id, slot)?;
        #[cfg(unix)]
        crate::process_launch_witness::check_startable(
            self.record(agent_id)?.layout.run_root(),
            agent_id,
        )?;
        if cancel_restart && slot.runtime.is_none() && self.cancel_idle_restart(agent_id, slot)? {
            return Ok(());
        }
        let record = self.record(agent_id)?;
        if cancel_restart {
            let runtime = active_runtime(agent_id, slot)?;
            // Persist the operator override before cancellation, lifecycle CAS
            // or a signal. Recovery can finish the prepare-to-cancel crash cut.
            control_intent::prepare_stop(
                record.layout.run_root(),
                agent_id,
                runtime.spawn_generation,
                &runtime.identity,
                record.lifecycle.generation,
                self.config.stop_grace,
            )
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
            self.cancel_pending_restart(agent_id, slot)?;
        }
        let runtime = active_runtime(agent_id, slot)?;
        let spawn_generation = runtime.spawn_generation;
        let durable = control_intent::recover_pending(
            record.layout.run_root(),
            agent_id,
            spawn_generation,
            &runtime.identity,
            now,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        let control = match durable {
            Some(control) => control,
            None => pending::PendingControl::Stop {
                spawn_generation,
                deadline: deadline(now, self.config.stop_grace)?,
            },
        };
        let urgent = match control {
            pending::PendingControl::Kill { .. } => true,
            pending::PendingControl::Stop { deadline, .. } => now >= deadline,
            pending::PendingControl::Drain { .. } => false,
        };
        if !urgent
            && self.defer_agent_action_for_matrix(
                agent_id,
                slot,
                DeferredAgentActionKind::Stop,
                now,
            )?
        {
            return Ok(());
        }
        slot.deferred_agent_action = None;
        let result = if urgent {
            // The original deadline cannot be replenished by Matrix deferral.
            // Retain the v3 emergency-Kill owner even if preparation also fails.
            let preparation = self.prepare_termination(agent_id, slot);
            if preparation.is_err()
                && let Some(runtime) = slot.runtime.as_mut()
            {
                runtime.healthy = false;
                runtime.fenced = true;
            }
            let main = kill_retained_main(agent_id, slot, self.config.stop_grace);
            let companion = self.kill_matrix_now(agent_id, slot);
            for fault in [
                preparation.as_ref().err(),
                main.as_ref().err(),
                companion.as_ref().err(),
            ]
            .into_iter()
            .flatten()
            {
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::DriverFault(bounded_message(fault.to_string())),
                );
            }
            preparation.and(main).and(companion)
        } else {
            self.prepare_termination(agent_id, slot)?;
            pending::stage(agent_id, slot, control)
                .and_then(|()| pending::apply_to_slot(agent_id, slot, now, self.config.stop_grace))
        };
        if cancel_restart
            && result.is_ok()
            && slot.runtime.as_ref().is_some_and(|runtime| {
                matches!(
                    runtime.phase,
                    RuntimePhase::Stopping { .. } | RuntimePhase::Killing
                )
            })
        {
            control_intent::mark_stop_requested(record.layout.run_root())
                .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        }
        result
    }

    /// Cancel queued work without inventing a process or inferring an exit.
    fn cancel_idle_restart(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<bool, SupervisorError> {
        let record = self.record(agent_id)?;
        if slot.runtime.is_some()
            || slot.matrix.runtime.is_some()
            || slot.release_change.is_some()
            || slot
                .release_transaction
                .as_ref()
                .is_some_and(|transaction| !transaction.phase.terminal())
            || !matches!(
                record.lifecycle.lifecycle,
                AgentLifecycle::Stopped | AgentLifecycle::Failed
            )
            || crate::lease::read_lease(record.layout.run_root())?.is_some()
            || crate::lease::read_matrix_lease(record.layout.matrixd_process_lease())?.is_some()
        {
            return Ok(false);
        }
        // An absent in-memory handle cannot override a retained durable owner.
        crate::process_exit_witness::ensure_startable(record.layout.run_root(), agent_id)
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        control_intent::reconcile_absent(
            record.layout.run_root(),
            agent_id,
            record.lifecycle.lifecycle,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        self.cancel_pending_restart(agent_id, slot)?;
        Ok(true)
    }

    fn cancel_pending_restart(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        slot.restart_pending = false;
        slot.restart_not_before = None;
        let record = self.record(agent_id)?;
        // This clears only pending work. It does not erase attempts or claim
        // that the retained process has exited or its launch ACK completed.
        let canonical = crate::restart_budget::cancel_restart(record.layout.run_root())
            .map_err(|error| SupervisorError::Invalid(error.to_string()));
        let lineage =
            restart_lineage::cancel(record.layout.run_root(), agent_id).map_err(lineage_error);
        canonical.and(lineage)
    }

    pub(crate) fn kill_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        #[cfg(unix)]
        crate::process_exit_settlement::require_no_pending_exit(agent_id, slot)?;
        crate::control_admission::ensure_main_exit_unobserved(agent_id, slot)?;
        #[cfg(unix)]
        crate::process_launch_witness::check_startable(
            self.record(agent_id)?.layout.run_root(),
            agent_id,
        )?;
        if slot.runtime.is_none()
            && let Ok(true) = self.cancel_idle_restart(agent_id, slot)
        {
            return Ok(());
        }
        let intent = self.record(agent_id).and_then(|record| {
            let runtime = slot.runtime.as_ref().ok_or_else(|| {
                SupervisorError::Invalid(format!("agent {agent_id} is not active"))
            })?;
            control_intent::prepare_kill(
                record.layout.run_root(),
                agent_id,
                runtime.spawn_generation,
                &runtime.identity,
                record.lifecycle.generation,
            )
            .map_err(|error| SupervisorError::Invalid(error.to_string()))
        });
        let cancellation = self.cancel_pending_restart(agent_id, slot);
        slot.deferred_agent_action = None;
        // Collect every outcome: a failed durable cancellation or companion
        // signal must not abandon the already-owned main process.
        let companion = self.kill_matrix_now(agent_id, slot);
        let preparation = self.prepare_termination(agent_id, slot);
        let main = if intent.is_err()
            || cancellation.is_err()
            || companion.is_err()
            || preparation.is_err()
            || slot.runtime.as_ref().is_some_and(|runtime| runtime.fenced)
        {
            slot.pending_control = None;
            if let Some(runtime) = slot.runtime.as_mut() {
                runtime.healthy = false;
                runtime.fenced = true;
            }
            kill_retained_main(agent_id, slot, self.config.stop_grace)
        } else {
            let spawn_generation = active_runtime(agent_id, slot)?.spawn_generation;
            pending::stage(
                agent_id,
                slot,
                pending::PendingControl::Kill { spawn_generation },
            )
            .and_then(|()| {
                pending::apply_to_slot(agent_id, slot, Instant::now(), self.config.stop_grace)
            })
        };
        for fault in [
            intent.as_ref().err(),
            cancellation.as_ref().err(),
            companion.as_ref().err(),
            preparation.as_ref().err(),
            main.as_ref().err(),
        ]
        .into_iter()
        .flatten()
        {
            slot.event(
                0,
                SupervisorEventKind::DriverFault(bounded_message(fault.to_string())),
            );
        }
        let result = intent
            .and(cancellation)
            .and(companion)
            .and(preparation)
            .and(main);
        if result.is_ok() {
            control_intent::mark_kill_requested(self.record(agent_id)?.layout.run_root())
                .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        }
        result
    }

    pub(crate) fn restart_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        #[cfg(unix)]
        crate::process_exit_settlement::require_no_pending_exit(agent_id, slot)?;
        crate::control_admission::ensure_main_exit_unobserved(agent_id, slot)?;
        #[cfg(unix)]
        crate::process_launch_witness::check_startable(
            self.record(agent_id)?.layout.run_root(),
            agent_id,
        )?;
        if slot.release_change.is_some() {
            return Err(SupervisorError::ReleaseChangePending(agent_id.clone()));
        }
        let record = self.record(agent_id)?;
        if control_intent::has_unresolved(record.layout.run_root())
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        {
            return Err(SupervisorError::Invalid(
                "an unresolved Stop/Kill intent must be reconciled before restart".to_string(),
            ));
        }
        if slot.active_release.is_none() && slot.last_command.is_none() {
            return Err(SupervisorError::NoPreviousCommand(agent_id.clone()));
        }
        self.retire_restart_lineage_without_claim(agent_id)?;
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
        if let Some(runtime) = slot.runtime.as_ref() {
            restart_lineage::begin(
                record.layout.run_root(),
                agent_id,
                claim.window_started_unix_ms,
                claim.attempt,
                Some(process_witness(runtime)?),
            )
            .map_err(lineage_error)?;
        } else {
            // The original absent-predecessor transition needs the current
            // lease, portable exit and Unix launch/exit proofs first.
            self.reconcile_restart_lineage(agent_id, &claim, /*runtime*/ None)?;
        }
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
        // A failed driver call retains its exact pending signal and durable
        // restart. Preflight failures do not create an in-memory restart.
        let retryable_driver_failure = matches!(&result, Err(SupervisorError::Driver { .. }))
            && slot.runtime.as_ref().is_some_and(|runtime| {
                slot.pending_control
                    .is_some_and(|pending| pending.applies_to(runtime))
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
        self.kill_matrix_now(agent_id, slot)?;
        let runtime = slot
            .runtime
            .as_mut()
            .ok_or_else(|| SupervisorError::Invalid(format!("agent {agent_id} is not active")))?;
        runtime
            .process
            .kill()
            .map_err(|error| driver_error(agent_id, error))?;
        runtime.fenced = true;
        runtime.phase = RuntimePhase::Killing;
        slot.event(
            runtime_generation,
            SupervisorEventKind::GenerationFenced {
                runtime: runtime_generation,
                registry,
            },
        );
        Err(SupervisorError::GenerationFence {
            agent_id: agent_id.clone(),
            runtime: runtime_generation,
            registry,
        })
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

fn kill_retained_main<P: ManagedProcess>(
    agent_id: &AgentId,
    slot: &mut AgentSlot<P>,
    stop_grace: Duration,
) -> Result<(), SupervisorError> {
    let runtime = active_runtime(agent_id, slot)?;
    runtime.healthy = false;
    if matches!(runtime.phase, RuntimePhase::Killing) {
        slot.pending_control = None;
        return Ok(());
    }
    let spawn_generation = runtime.spawn_generation;
    // Retain an exact-owner Kill before attempting it. A failed signal leaves
    // the acknowledged phase unchanged and remains retryable while fenced.
    pending::stage(
        agent_id,
        slot,
        pending::PendingControl::Kill { spawn_generation },
    )?;
    pending::apply_to_slot(agent_id, slot, Instant::now(), stop_grace)
}
