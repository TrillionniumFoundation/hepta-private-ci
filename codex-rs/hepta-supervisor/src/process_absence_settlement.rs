//! Durable settlement of the driver's exact Missing result.
//! Generic spawn/adoption errors and rejected identities never enter this path.

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentRecord;

use crate::ProcessDriver;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::lease::ProcessLease;
use crate::lease::read_lease;
use crate::process_absence_witness::AbsenceWitness;
use crate::process_absence_witness::AcknowledgedAbsence;
use crate::runtime::AgentSlot;

impl<D: ProcessDriver> Supervisor<D> {
    /// The caller has just received Adoption::Missing for this complete lease.
    pub(crate) fn settle_missing_process(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        expected: &AgentRecord,
        lease: ProcessLease,
    ) -> Result<(), SupervisorError> {
        let current = self.record(agent_id)?;
        if current.lifecycle != expected.lifecycle || &lease.agent_id != agent_id {
            return Err(SupervisorError::CorruptLease(
                "missing-process observation no longer owns its exact pre-state".to_owned(),
            ));
        }
        let observation = AbsenceWitness::observed(lease, expected.lifecycle.clone())?;
        let proof =
            crate::process_absence_witness::observe(current.layout.run_root(), &observation)?;
        self.settle_observed_absence(agent_id, slot, proof)
    }

    pub(crate) fn recover_observed_absence(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
    ) -> Result<bool, SupervisorError> {
        let Some(witness) = crate::process_absence_witness::read(record.layout.run_root())? else {
            return Ok(false);
        };
        if &witness.lease.agent_id != agent_id {
            return Err(SupervisorError::CorruptLease(
                "foreign observed-absence owner".to_owned(),
            ));
        }
        let proof =
            crate::process_absence_witness::acknowledge(record.layout.run_root(), &witness)?;
        if witness.completed() {
            // Completed history has no authority over a later generation or lease.
            if record.lifecycle != witness.settled
                || read_lease(record.layout.run_root())?.is_some()
            {
                return Ok(false);
            }
            crate::process_absence_witness::remove_observed_lease(&proof)?;
            crate::process_absence_witness::acknowledge_lifecycle(&proof)?;
            return Ok(true);
        }
        self.settle_observed_absence(agent_id, slot, proof)?;
        Ok(true)
    }

    fn settle_observed_absence(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        proof: AcknowledgedAbsence,
    ) -> Result<(), SupervisorError> {
        let record = self.record(agent_id)?;
        if &proof.record.lease.agent_id != agent_id
            || (record.lifecycle != proof.record.settled
                && (proof.record.completed() || record.lifecycle != proof.record.expected))
        {
            return Err(SupervisorError::CorruptLease(
                "observed absence does not own this exact pre-state or successor".to_owned(),
            ));
        }
        crate::process_absence_witness::remove_observed_lease(&proof)?;
        if record.lifecycle == proof.record.expected
            && proof.record.expected != proof.record.settled
        {
            self.registry.compare_and_transition(
                agent_id,
                proof.record.expected.generation,
                proof.record.settled.lifecycle,
            )?;
        }
        if self.record(agent_id)?.lifecycle != proof.record.settled {
            return Err(SupervisorError::CorruptLease(
                "observed-absence lifecycle successor changed".to_owned(),
            ));
        }
        let completed = crate::process_absence_witness::complete(&proof)?;
        if completed.record.expected != completed.record.settled {
            slot.event(
                completed.record.settled.generation,
                SupervisorEventKind::Lifecycle(completed.record.settled.lifecycle),
            );
        }
        slot.event(
            completed.record.settled.generation,
            SupervisorEventKind::OrphanMissing,
        );
        Ok(())
    }
}
