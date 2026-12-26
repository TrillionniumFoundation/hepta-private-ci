//! Exact owned-process Stop/Kill cancellation, separate from restart continuations.

use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;

use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::control_intent;
use crate::runtime::AgentSlot;
use crate::runtime::DeferredAgentActionKind;
use crate::runtime::RuntimePhase;
use crate::runtime::bounded_message;
use crate::runtime::deadline;
use crate::runtime::driver_error;

use super::active_runtime;
use super::pending;
use super::pending::PendingControl;

impl<D: ProcessDriver> Supervisor<D> {
    pub(super) fn operator_stop_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        if slot.runtime.is_none() && self.cancel_idle_restart(agent_id, slot)? {
            return Ok(());
        }
        // Preserve the current generation fence before persisting a new intent.
        self.fence_runtime(agent_id, slot)?;
        let record = self.record(agent_id)?;
        let runtime = active_runtime(agent_id, slot)?;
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
        self.stop_runtime_slot(agent_id, slot, now)
    }

    /// Internal restart/companion continuation. It must not cancel its own claim.
    pub(crate) fn stop_runtime_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        crate::control_admission::ensure_main_exit_unobserved(agent_id, slot)?;
        let record = self.record(agent_id)?;
        #[cfg(unix)]
        crate::process_launch_witness::check_startable(record.layout.run_root(), agent_id)?;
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
        if durable.is_some() {
            self.cancel_pending_restart(agent_id, slot)?;
        }
        let control = match durable {
            Some(control) => control,
            None => PendingControl::Stop {
                spawn_generation,
                deadline: deadline(now, self.config.stop_grace)?,
            },
        };
        let urgent = control_is_urgent(control, now);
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
        self.prepare_termination(agent_id, slot)?;
        // An expired main deadline cannot wait for companion containment.
        let main = pending::stage(agent_id, slot, control)
            .and_then(|()| pending::apply_to_slot(agent_id, slot, now, self.config.stop_grace));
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
                record.lifecycle.generation,
                SupervisorEventKind::DriverFault(bounded_message(error.to_string())),
            );
        }
        main.and(acknowledgement).and(companion)
    }

    pub(super) fn cancel_idle_restart(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<bool, SupervisorError> {
        let record = self.record(agent_id)?;
        if slot.runtime.is_some()
            || slot.matrix.runtime.is_some()
            || slot.release_change.is_some()
            || slot
                .signed_intent
                .as_ref()
                .is_some_and(crate::signed_intent::SignedSupervisorIntent::requires_recovery)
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
        control_intent::reconcile_absent(
            record.layout.run_root(),
            agent_id,
            record.lifecycle.lifecycle,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        self.cancel_pending_restart(agent_id, slot)?;
        Ok(true)
    }

    pub(super) fn cancel_pending_restart(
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

    pub(super) fn operator_kill_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        if slot.runtime.is_none() && matches!(self.cancel_idle_restart(agent_id, slot), Ok(true)) {
            return Ok(());
        }
        let intent = self.record(agent_id).and_then(|record| {
            let runtime = active_runtime(agent_id, slot)?;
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
        // Do not let a companion-driver failure suppress the main emergency signal.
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
        // Attempt companion containment first, but retain its error so it
        // cannot suppress the exact owned main process's emergency signal.
        let companion = self.kill_matrix_now(agent_id, slot);
        let main = if intent.is_err()
            || cancellation.is_err()
            || preparation.is_err()
            || slot.runtime.as_ref().is_some_and(|runtime| runtime.fenced)
        {
            slot.pending_control = None;
            if let Some(runtime) = slot.runtime.as_mut() {
                runtime.healthy = false;
                runtime.fenced = true;
            }
            kill_retained_main(agent_id, slot)
        } else {
            let spawn_generation = active_runtime(agent_id, slot)?.spawn_generation;
            pending::stage(agent_id, slot, PendingControl::Kill { spawn_generation }).and_then(
                |()| pending::apply_to_slot(agent_id, slot, Instant::now(), self.config.stop_grace),
            )
        };
        let acknowledgement = if intent.is_ok() && main.is_ok() {
            self.record(agent_id).and_then(|record| {
                control_intent::mark_kill_requested(record.layout.run_root())
                    .map_err(|error| SupervisorError::Invalid(error.to_string()))
            })
        } else {
            Ok(())
        };
        for fault in [
            intent.as_ref().err(),
            cancellation.as_ref().err(),
            preparation.as_ref().err(),
            main.as_ref().err(),
            acknowledgement.as_ref().err(),
            companion.as_ref().err(),
        ]
        .into_iter()
        .flatten()
        {
            slot.event(
                /*generation*/ 0,
                SupervisorEventKind::DriverFault(bounded_message(fault.to_string())),
            );
        }
        intent
            .and(cancellation)
            .and(preparation)
            .and(main)
            .and(acknowledgement)
            .and(companion)
    }
}

pub(super) fn control_is_urgent(control: PendingControl, now: Instant) -> bool {
    match control {
        PendingControl::Kill { .. } => true,
        PendingControl::Stop { deadline, .. } => now >= deadline,
        PendingControl::Drain { .. } => false,
    }
}

pub(super) fn acknowledge_durable_request(
    run_root: &std::path::Path,
    durable: Option<PendingControl>,
) -> Result<(), SupervisorError> {
    let result = match durable {
        Some(PendingControl::Kill { .. }) => control_intent::mark_kill_requested(run_root),
        Some(PendingControl::Stop { .. }) => control_intent::mark_stop_requested(run_root),
        Some(PendingControl::Drain { .. }) | None => return Ok(()),
    };
    result.map_err(|error| SupervisorError::Invalid(error.to_string()))
}

fn kill_retained_main<P: ManagedProcess>(
    agent_id: &AgentId,
    slot: &mut AgentSlot<P>,
) -> Result<(), SupervisorError> {
    let runtime = active_runtime(agent_id, slot)?;
    runtime.healthy = false;
    if !matches!(runtime.phase, RuntimePhase::Killing) {
        // Retain the current tick's fenced retry route after a failed signal.
        runtime.phase = RuntimePhase::Stopping {
            deadline: Instant::now(),
        };
        runtime
            .process
            .kill()
            .map_err(|error| driver_error(agent_id, error))?;
        runtime.phase = RuntimePhase::Killing;
        let generation = runtime.generation;
        slot.event(generation, SupervisorEventKind::KillRequested);
    }
    Ok(())
}
