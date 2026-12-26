//! Main-child launch recovery. Generic failures never prove process absence.

use std::cell::OnceCell;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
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
            || !proof.record.before_creation()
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
        let completed = crate::process_launch_witness::complete_before_creation(&proof)?;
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
            if let Some(lease) = read_lease(record.layout.run_root())? {
                if !witness.owns_handoff(&lease) {
                    return Err(SupervisorError::CorruptLease(
                        "completed launch does not own the current full process lease".to_owned(),
                    ));
                }
                if witness.has_recovery_fence() {
                    crate::process_launch_witness::cancel_owned_restart(
                        record.layout.run_root(),
                        &witness,
                        &record.lifecycle,
                    )?;
                }
            }
            // After actual exit removed this lease, the old completed launch
            // is history. A new pending window can reuse its attempt number in
            // the same Failed lifecycle and must remain owned by that new claim.
            // Existing lifecycle-distance and exact adoption checks still run
            // below; a completed launch is not authority over a new lease.
            return Ok(false);
        }
        if witness.before_creation() {
            let proof =
                crate::process_launch_witness::acknowledge(record.layout.run_root(), &witness)?;
            self.settle_launch_refusal(agent_id, slot, proof)?;
            return Ok(true);
        }
        if witness.bound_owner().is_some() {
            crate::process_launch_witness::recover_bound_owner(
                record.layout.run_root(),
                &witness,
                &record.lifecycle,
            )?;
            return Ok(false);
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
            if !witness.before_creation() {
                return Err(SupervisorError::UnresolvedLaunch(agent_id.clone()));
            }
            let proof =
                crate::process_launch_witness::acknowledge(record.layout.run_root(), &witness)?;
            self.settle_launch_refusal(agent_id, slot, proof)?;
        }
        let current = self.record(agent_id)?;
        if slot.restart_pending
            && crate::process_launch_witness::failed_restart_was_before_creation(
                current.layout.run_root(),
                &current.lifecycle,
                slot.restart_attempt,
            )?
        {
            // Resume the same refused claim; never invoke its driver a second time.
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
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        let runtime = slot.runtime.as_ref().ok_or_else(|| {
            SupervisorError::Invalid(
                "spawned runtime disappeared before lease handoff".to_owned(),
            )
        })?;
        if !runtime.pending_launch_ack {
            return Ok(());
        }
        let fenced = runtime.fenced;
        let lease = ProcessLease {
            schema_version: PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: agent_id.clone(),
            spawn_generation: runtime.spawn_generation,
            release_id: runtime.release_id.clone(),
            identity: runtime.identity.clone(),
        };
        let record = self.record(agent_id)?;
        let witness = crate::process_launch_witness::read(record.layout.run_root())?
            .ok_or_else(|| SupervisorError::UnresolvedLaunch(agent_id.clone()))?;
        if fenced {
            // A failed publication may resume only its original Starting state
            // or its exact Failed successor, never a later external lifecycle.
            if witness.restart_attempt != slot.restart_attempt
                || (record.lifecycle != witness.starting && record.lifecycle != witness.failed)
            {
                return Err(SupervisorError::CorruptLease(
                    "retained launch owner does not own the current lifecycle".to_owned(),
                ));
            }
            if !witness.completed() {
                if witness.bound_owner().is_none() {
                    crate::process_launch_witness::bind_owner(
                        record.layout.run_root(),
                        &witness,
                        &lease,
                    )?;
                }
                let bound = crate::process_launch_witness::read(record.layout.run_root())?
                    .ok_or_else(|| SupervisorError::UnresolvedLaunch(agent_id.clone()))?;
                if bound.bound_owner() != Some(&lease) {
                    return Err(SupervisorError::CorruptLease(
                        "retained launch does not own the bound process identity".to_owned(),
                    ));
                }
                crate::process_launch_witness::recover_bound_owner(
                    record.layout.run_root(),
                    &bound,
                    &record.lifecycle,
                )?;
            }
            if !crate::process_launch_witness::recovered_owner_is_fenced(
                record.layout.run_root(),
                &lease,
            )? {
                return Err(SupervisorError::CorruptLease(
                    "failed publication has no acknowledged owner recovery fence".to_owned(),
                ));
            }
        }
        // Matching visible bytes never replace the original lease/file/parent ACKs.
        crate::process_launch_witness::handoff(record.layout.run_root(), &lease)?;
        let generation = if fenced {
            let generation = if record.lifecycle.lifecycle == AgentLifecycle::Starting {
                self.transition_without_runtime(
                    agent_id,
                    slot,
                    record.lifecycle.generation,
                    AgentLifecycle::Failed,
                )?
            } else {
                record.lifecycle.generation
            };
            slot.restart_pending = false;
            slot.restart_not_before = None;
            Some(generation)
        } else {
            None
        };
        let runtime = slot.runtime.as_mut().ok_or_else(|| {
            SupervisorError::Invalid(
                "retained runtime disappeared during lease acknowledgement".to_owned(),
            )
        })?;
        if let Some(generation) = generation {
            runtime.generation = generation;
        }
        runtime.pending_launch_ack = false;
        Ok(())
    }
}
