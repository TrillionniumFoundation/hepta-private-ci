//! Settlement of an actual process exit; launch failures remain a separate protocol.

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentLifecycleState;
use codex_hepta_fleet::AgentRecord;

use crate::ProcessDriver;
use crate::ProcessExit;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::read_lease;
use crate::process_exit_witness::AcknowledgedExit;
use crate::process_exit_witness::ExitWitness;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;

/// Captured once at the actual Exited observation, before fallible settlement.
/// A failed acknowledgement never authorizes another poll, signal or restart claim.
pub(crate) struct PendingExit {
    pub expected: AgentLifecycleState,
    pub exit: ProcessExit,
    pub awaiting_health: bool,
    pub already_fenced: bool,
    pub restart_fault: Option<SupervisorError>,
}

pub(crate) fn require_no_pending_exit<P>(
    agent_id: &AgentId,
    slot: &AgentSlot<P>,
) -> Result<(), SupervisorError> {
    crate::control_admission::require_exit_recovery_settled(agent_id, slot)?;
    if slot
        .runtime
        .as_ref()
        .is_some_and(|runtime| runtime.pending_exit.is_some())
    {
        return Err(SupervisorError::Invalid(format!(
            "agent {agent_id} has an observed exit awaiting durable settlement"
        )));
    }
    Ok(())
}

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn settle_owned_exit(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &AgentRuntime<D::Process>,
    ) -> Result<(), SupervisorError> {
        let pending = runtime.pending_exit.as_ref().ok_or_else(|| {
            SupervisorError::Invalid("observed-exit settlement has no actual exit".to_owned())
        })?;
        // Only an owner admitted from the original journal carries this marker.
        // Its exact legacy facts remain in that journal; new Unix exits retain
        // the current independently acknowledged observed-exit protocol.
        if slot.exit_lease_removal.is_some() {
            return self.finalize_exit(agent_id, slot, runtime, pending.exit);
        }
        let fenced = pending.already_fenced || pending.expected.generation != runtime.generation;
        let target = if fenced {
            None
        } else {
            match pending.expected.lifecycle {
                AgentLifecycle::Starting if pending.awaiting_health => Some(AgentLifecycle::Failed),
                AgentLifecycle::Starting => Some(AgentLifecycle::Stopped),
                AgentLifecycle::Running => Some(AgentLifecycle::Failed),
                AgentLifecycle::Draining | AgentLifecycle::Failed => Some(AgentLifecycle::Stopped),
                AgentLifecycle::Stopped => None,
            }
        };
        let observation = ExitWitness::observed(
            ProcessLease {
                schema_version: PROCESS_LEASE_SCHEMA_VERSION,
                agent_id: agent_id.clone(),
                spawn_generation: runtime.spawn_generation,
                release_id: runtime.release_id.clone(),
                identity: runtime.identity.clone(),
            },
            runtime.generation,
            pending.expected.clone(),
            target,
            pending.already_fenced,
            pending.exit,
        )?;
        let record = self.record(agent_id)?;
        // Even a new record must bind the captured pre-state, not a later generation.
        Self::require_exit_state(&record, &observation)?;
        let proof = crate::process_exit_witness::observe(record.layout.run_root(), &observation)?;
        self.settle_observed_exit(agent_id, slot, proof)
    }

    pub(crate) fn recover_observed_exit(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
    ) -> Result<bool, SupervisorError> {
        let Some(witness) = crate::process_exit_witness::read(record.layout.run_root())? else {
            return Ok(false);
        };
        if &witness.lease.agent_id != agent_id {
            return Err(SupervisorError::CorruptLease(
                "foreign observed-exit owner".to_owned(),
            ));
        }
        let proof = crate::process_exit_witness::acknowledge(record.layout.run_root(), &witness)?;
        if witness.completed() {
            // A completed older exit is history, not authority over a newer lease or generation.
            if record.lifecycle != witness.settled
                || read_lease(record.layout.run_root())?.is_some()
            {
                return Ok(false);
            }
            crate::process_exit_witness::remove_observed_lease(&proof)?;
            crate::process_exit_witness::acknowledge_lifecycle(&proof)?;
            return Ok(true);
        }
        self.settle_observed_exit(agent_id, slot, proof)?;
        Ok(true)
    }

    pub(crate) fn require_exit_state(
        record: &AgentRecord,
        witness: &ExitWitness,
    ) -> Result<(), SupervisorError> {
        if record.lifecycle != witness.settled
            && (witness.completed() || record.lifecycle != witness.expected)
        {
            return Err(SupervisorError::CorruptLease(
                "observed exit does not own this exact lifecycle pre-state or successor".to_owned(),
            ));
        }
        Ok(())
    }

    fn settle_observed_exit(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        proof: AcknowledgedExit,
    ) -> Result<(), SupervisorError> {
        let record = self.record(agent_id)?;
        Self::require_exit_state(&record, &proof.record)?;
        crate::process_exit_witness::remove_observed_lease(&proof)?;
        if record.lifecycle == proof.record.expected
            && proof.record.expected != proof.record.settled
        {
            // A publication error remains an error. A later attempt may acknowledge only
            // the exact already-published successor, never retry using the current generation.
            self.registry.compare_and_transition(
                agent_id,
                proof.record.expected.generation,
                proof.record.settled.lifecycle,
            )?;
        }
        let current = self.record(agent_id)?;
        if current.lifecycle != proof.record.settled {
            return Err(SupervisorError::CorruptLease(
                "observed-exit successor changed".to_owned(),
            ));
        }
        let completed = crate::process_exit_witness::complete(&proof)?;
        let witness = &completed.record;
        if witness.expected != witness.settled {
            slot.event(
                witness.settled.generation,
                SupervisorEventKind::Lifecycle(witness.settled.lifecycle),
            );
        }
        if !witness.already_fenced && witness.fenced() {
            slot.event(
                witness.runtime_generation,
                SupervisorEventKind::GenerationFenced {
                    runtime: witness.runtime_generation,
                    registry: witness.expected.generation,
                },
            );
        }
        let generation = if witness.fenced() {
            witness.runtime_generation
        } else {
            witness.settled.generation
        };
        slot.event(generation, SupervisorEventKind::Exited(witness.exit()));
        Ok(())
    }
}
