//! Compatibility for exact V3 portable exits through the current Unix ACK protocol.

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentRecord;

use crate::ProcessDriver;
use crate::Supervisor;
use crate::SupervisorError;
use crate::lease::read_lease;
use crate::legacy_process_exit_witness;
use crate::legacy_process_exit_witness::DurableProcessExitWitness;
use crate::legacy_process_exit_witness::ExitCleanup;
use crate::legacy_process_exit_witness::ProcessExitObservationKind;
use crate::legacy_process_exit_witness::ProcessExitWitnessPhase;
use crate::process_exit_recovery::fault;
use crate::process_exit_witness;
use crate::process_exit_witness::AcknowledgedExit;
use crate::process_exit_witness::ExitWitness;

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn qualify_legacy_exit_bridge(
        &self,
        agent_id: &AgentId,
        record: &AgentRecord,
        witness: DurableProcessExitWitness,
    ) -> Result<DurableProcessExitWitness, SupervisorError> {
        if witness.phase.terminal() {
            return Ok(witness);
        }
        // Neither a portable V2 owner nor a V3 exit can override a different
        // modern launch or exact-absence protocol that still owns settlement.
        crate::process_launch_witness::check_startable(record.layout.run_root(), agent_id)?;
        crate::process_absence_witness::check_startable(record.layout.run_root(), agent_id)?;
        if witness.observed_exit_bridge.is_some() {
            // finish_recovered_exit requires the exact independently acknowledged
            // secondary record before any lease removal or lifecycle transition.
            return Ok(witness);
        }
        if matches!(
            witness.phase,
            ProcessExitWitnessPhase::OwnerBound | ProcessExitWitnessPhase::LeasePublished
        ) {
            let lease = witness.lease().map_err(fault)?;
            if let Some(observed) = process_exit_witness::read(record.layout.run_root())?
                && observed.lease == lease
            {
                Self::require_exit_state(&self.record(agent_id)?, &observed)?;
                let published = read_lease(record.layout.run_root())?;
                if published.as_ref().is_some_and(|actual| actual != &lease)
                    || (observed.completed() && published.is_some())
                {
                    return Err(SupervisorError::CorruptLease(
                        "observed exit cannot adopt a changed or republished lease".to_owned(),
                    ));
                }
                process_exit_witness::acknowledge(record.layout.run_root(), &observed)?;
                // The current observed-exit protocol supplies the full facts;
                // the old portable owner alone never supplies exit authority.
                return legacy_process_exit_witness::observe_bridged(
                    record.layout.run_root(),
                    &lease,
                    ProcessExitObservationKind::PolledExit,
                    observed.exit(),
                    ExitCleanup {
                        generation: observed.expected.generation,
                        lifecycle: (observed.expected != observed.settled)
                            .then_some(observed.settled.lifecycle),
                    },
                    observed.bridge(),
                )
                .map_err(fault);
            }
        }
        process_exit_witness::check_startable(record.layout.run_root(), agent_id)?;
        Ok(witness)
    }

    pub(crate) fn acknowledge_exit_bridge(
        &self,
        agent_id: &AgentId,
        witness: &DurableProcessExitWitness,
    ) -> Result<Option<AcknowledgedExit>, SupervisorError> {
        let Some(bridge) = witness.observed_exit_bridge.as_ref() else {
            return Ok(None);
        };
        let record = self.record(agent_id)?;
        let expected = ExitWitness::from_bridge(
            witness.lease().map_err(fault)?,
            witness.exit().ok_or_else(|| {
                SupervisorError::CorruptLease("bridged record has no exit observation".to_owned())
            })?,
            bridge,
        )?;
        let observed = process_exit_witness::read(record.layout.run_root())?.ok_or_else(|| {
            SupervisorError::CorruptLease(
                "bridged exit lost its independently acknowledged secondary record".to_owned(),
            )
        })?;
        if observed.lease != expected.lease
            || observed.exit() != expected.exit()
            || observed.bridge() != expected.bridge()
        {
            return Err(SupervisorError::CorruptLease(
                "bridged exit differs from its exact secondary observation".to_owned(),
            ));
        }
        Self::require_exit_state(&record, &observed)?;
        process_exit_witness::acknowledge(record.layout.run_root(), &observed).map(Some)
    }
}
