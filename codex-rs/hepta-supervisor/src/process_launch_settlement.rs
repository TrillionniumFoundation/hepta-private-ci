//! Main-child launch recovery. Generic failures never prove process absence.

use std::cell::OnceCell;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_fleet::FleetSnapshot;

use crate::ProcessDriver;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::read_lease;
use crate::process_launch_witness::AcknowledgedLaunch;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;

pub(crate) type TickLaunchFleet = OnceCell<FleetSnapshot>;

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn settle_launch_refusal(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        proof: AcknowledgedLaunch,
    ) -> Result<(), SupervisorError> {
        let record = self.record(agent_id)?;
        if &proof.record.agent_id != agent_id
            || !proof.record.refused_without_child()
            || (record.lifecycle != proof.record.failed
                && (proof.record.completed() || record.lifecycle != proof.record.starting))
        {
            return Err(SupervisorError::CorruptLease(
                "launch refusal does not own this exact pre-state or successor".to_owned(),
            ));
        }
        if read_lease(record.layout.run_root())?.is_some() {
            return Err(SupervisorError::UnresolvedLease(agent_id.clone()));
        }
        if let Some(owner) = crate::process_exit_witness::read(record.layout.run_root())
            .map_err(crate::process_exit_recovery::fault)?
        {
            let exact = owner.agent_id == *agent_id
                && owner.spawn_generation == proof.record.starting.generation
                && owner.release_id == proof.record.release_id
                && owner.process_identity.is_none()
                && matches!(
                    owner.phase,
                    crate::process_exit_witness::ProcessExitWitnessPhase::LaunchPrepared
                        | crate::process_exit_witness::ProcessExitWitnessPhase::AbortedBeforeOwner
                );
            if exact {
                // Only an acknowledged explicit refusal can abort the portable
                // prepared owner; neither a generic error nor lease absence can.
                crate::process_exit_witness::abort_before_owner(
                    record.layout.run_root(),
                    agent_id,
                    owner.spawn_generation,
                    &owner.release_id,
                )
                .map_err(crate::process_exit_recovery::fault)?;
            } else if owner.agent_id != *agent_id
                || !owner.phase.terminal()
                || owner.spawn_generation >= proof.record.starting.generation
            {
                return Err(SupervisorError::CorruptLease(
                    "launch refusal differs from the portable owner".to_owned(),
                ));
            }
        }
        if record.lifecycle == proof.record.starting {
            self.registry.compare_and_transition(
                agent_id,
                proof.record.starting.generation,
                proof.record.failed.lifecycle,
            )?;
        }
        if self.record(agent_id)?.lifecycle != proof.record.failed {
            return Err(SupervisorError::CorruptLease(
                "launch refusal successor changed".to_owned(),
            ));
        }
        let completed = if proof.record.before_creation() {
            crate::process_launch_witness::complete_before_creation(&proof)?
        } else {
            crate::process_launch_witness::complete_no_child_created(&proof)?
        };
        slot.event(
            completed.record.failed.generation,
            SupervisorEventKind::Lifecycle(completed.record.failed.lifecycle),
        );
        Ok(())
    }

    pub(crate) fn recover_launch_attempt(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
    ) -> Result<bool, SupervisorError> {
        let Some(witness) = crate::process_launch_witness::read(record.layout.run_root())? else {
            return Ok(false);
        };
        if &witness.agent_id != agent_id {
            return Err(SupervisorError::CorruptLease(
                "foreign main launch owner".to_owned(),
            ));
        }
        if witness.completed() {
            crate::process_launch_witness::acknowledge(record.layout.run_root(), &witness)?;
            if let Some(lease) = read_lease(record.layout.run_root())?
                && !witness.owns_handoff(&lease)
            {
                return Err(SupervisorError::CorruptLease(
                    "completed launch does not own the current full process lease".to_owned(),
                ));
            }
            // Existing lifecycle-distance and exact adoption checks still run
            // below; a completed launch is not authority over a new lease.
            return Ok(false);
        }
        if witness.refused_without_child() {
            let proof =
                crate::process_launch_witness::acknowledge(record.layout.run_root(), &witness)?;
            self.settle_launch_refusal(agent_id, slot, proof)?;
            return Ok(true);
        }
        // A lease is an ownership handoff, never an inference of absence.
        // Without one, even a later external lifecycle generation cannot
        // authorize OrphanMissing, another spawn, rollback or budget completion.
        let lease = read_lease(record.layout.run_root())?
            .ok_or_else(|| SupervisorError::UnresolvedLaunch(agent_id.clone()))?;
        crate::process_launch_witness::handoff(record.layout.run_root(), &lease)?;
        Ok(false)
    }

    pub(crate) fn resume_launch_refusal(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        launch_fleet: &TickLaunchFleet,
    ) -> Result<(), SupervisorError> {
        if slot.runtime.is_some() {
            return Ok(());
        }
        // Use one validated fleet view for the common no-witness case. Reading
        // the deterministic run root still uses the guarded witness reader.
        // Cache only a successful fleet read. Errors remain per-agent faults,
        // and a record absent from the snapshot falls back to a fresh read.
        if launch_fleet.get().is_none() {
            let snapshot = self.registry.load()?;
            let _ = launch_fleet.set(snapshot);
        }
        if let Some(record) = launch_fleet.get().and_then(|fleet| fleet.agent(agent_id))
            && crate::process_launch_witness::read(record.layout.run_root())?.is_none()
        {
            return Ok(());
        }
        // Never act on the cached observation. Revalidate current fleet state
        // and read the witness again before acknowledging or settling it.
        let record = self.record(agent_id)?;
        let Some(witness) = crate::process_launch_witness::read(record.layout.run_root())? else {
            return Ok(());
        };
        if &witness.agent_id != agent_id {
            return Err(SupervisorError::CorruptLease(
                "foreign main launch owner".to_owned(),
            ));
        }
        if !witness.completed() {
            if !witness.refused_without_child() {
                return Err(SupervisorError::UnresolvedLaunch(agent_id.clone()));
            }
            let proof =
                crate::process_launch_witness::acknowledge(record.layout.run_root(), &witness)?;
            self.settle_launch_refusal(agent_id, slot, proof)?;
        }
        let current = self.record(agent_id)?;
        if slot.restart_pending
            && crate::process_launch_witness::failed_restart_has_no_child_proof(
                current.layout.run_root(),
                &current.lifecycle,
                slot.restart_attempt,
            )?
        {
            // Resume the same refused claim; never invoke its driver a second time.
            crate::restart_lineage::cancel(current.layout.run_root(), agent_id)
                .map_err(crate::restart_lineage_runtime::lineage_error)?;
            crate::restart_budget::complete_restart(current.layout.run_root())
                .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
            slot.restart_pending = false;
            slot.restart_not_before = None;
        }
        Ok(())
    }

    pub(crate) fn acknowledge_runtime_launch(
        &self,
        agent_id: &AgentId,
        runtime: &mut AgentRuntime<D::Process>,
    ) -> Result<(), SupervisorError> {
        if !runtime.pending_launch_ack {
            return Ok(());
        }
        let record = self.record(agent_id)?;
        if crate::process_launch_witness::read(record.layout.run_root())?.is_none() {
            return Err(SupervisorError::UnresolvedLaunch(agent_id.clone()));
        }
        let lease = ProcessLease {
            schema_version: PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: agent_id.clone(),
            spawn_generation: runtime.spawn_generation,
            release_id: runtime.release_id.clone(),
            identity: runtime.identity.clone(),
        };
        crate::process_launch_witness::handoff(record.layout.run_root(), &lease)?;
        runtime.pending_launch_ack = false;
        Ok(())
    }
}
