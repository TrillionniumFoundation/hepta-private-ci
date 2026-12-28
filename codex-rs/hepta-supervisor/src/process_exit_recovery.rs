//! Recovery of durable exit facts never manufactures a process or retry claim.
use crate::AdoptSpec;
use crate::Adoption;
use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::ProcessExit;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::lease::ProcessLease;
use crate::lease::ProcessLeaseRemoval;
use crate::lease::read_lease;
use crate::lease::validate_lease;
use crate::legacy_process_exit_witness as process_exit_witness;
use crate::legacy_process_exit_witness::DurableProcessExitWitness;
use crate::legacy_process_exit_witness::ExitCleanup;
use crate::legacy_process_exit_witness::ProcessExitObservationKind;
use crate::legacy_process_exit_witness::ProcessExitWitnessPhase;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::RuntimePhase;
use crate::runtime::driver_error;
use crate::runtime::is_live_lifecycle;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentRecord;
use std::time::Instant;
pub(crate) enum WitnessRecovery {
    Continue,
    Recovered,
}

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn recover_process_exit_witness(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        now: Instant,
    ) -> Result<WitnessRecovery, SupervisorError> {
        let Some(witness) = process_exit_witness::read(record.layout.run_root()).map_err(fault)?
        else {
            return Ok(WitnessRecovery::Continue);
        };
        if witness.agent_id != *agent_id {
            return Err(SupervisorError::CorruptLease(
                "process exit witness belongs to a different agent".to_string(),
            ));
        }
        #[cfg(unix)]
        let witness = self.qualify_legacy_exit_bridge(agent_id, record, witness)?;
        let published = read_lease(record.layout.run_root())?;
        match witness.phase {
            ProcessExitWitnessPhase::LaunchPrepared => Err(SupervisorError::Invalid(
                "prepared launch has no durable exact owner; explicit reconciliation is required"
                    .to_string(),
            )),
            ProcessExitWitnessPhase::ExitObserved => {
                #[cfg(unix)]
                {
                    // The validated portable record identifies the blocked replay,
                    // not permission to skip the exact secondary ACK. Keep a live
                    // quarantine if any subsequent settlement boundary fails.
                    slot.exit_recovery_quarantined = witness.observed_exit_bridge.is_some();
                }
                self.finish_recovered_exit(agent_id, slot, record, &witness)?;
                slot.exit_recovery_quarantined = false;
                Ok(WitnessRecovery::Recovered)
            }
            ProcessExitWitnessPhase::OwnerBound | ProcessExitWitnessPhase::LeasePublished => {
                let lease = witness.lease().map_err(fault)?;
                validate_lease(
                    &lease,
                    agent_id,
                    record.lifecycle.generation,
                    record.lifecycle.lifecycle,
                )?;
                match published {
                    Some(actual) if actual == lease => {
                        // A marker for this same legacy owner, never absence authority.
                        slot.exit_lease_removal =
                            Some(ProcessLeaseRemoval::new(record.layout.run_root(), &lease));
                        Ok(WitnessRecovery::Continue)
                    }
                    Some(_) => Err(SupervisorError::CorruptLease(
                        "published lease conflicts with the durable exact owner".to_string(),
                    )),
                    None if witness.phase == ProcessExitWitnessPhase::OwnerBound => {
                        self.recover_unpublished_owner(agent_id, slot, record, now, &lease)?;
                        Ok(WitnessRecovery::Recovered)
                    }
                    None => Err(SupervisorError::CorruptLease(
                        "published lease vanished without an exact durable exit observation"
                            .to_string(),
                    )),
                }
            }
            ProcessExitWitnessPhase::Completed
                if published
                    .as_ref()
                    .is_some_and(|lease| witness.matches_lease(lease)) =>
            {
                Err(SupervisorError::CorruptLease(
                    "completed process lease reappeared".to_string(),
                ))
            }
            ProcessExitWitnessPhase::Completed | ProcessExitWitnessPhase::AbortedBeforeOwner => {
                Ok(WitnessRecovery::Continue)
            }
        }
    }
    fn recover_unpublished_owner(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        now: Instant,
        lease: &ProcessLease,
    ) -> Result<(), SupervisorError> {
        let spec = AdoptSpec {
            agent_id: agent_id.clone(),
            registry_generation: record.lifecycle.generation,
            spawn_generation: lease.spawn_generation,
            workspace: record.manifest.workspace.as_path().to_path_buf(),
            home_root: record.layout.home_root().to_path_buf(),
            run_root: record.layout.run_root().to_path_buf(),
            control_socket: record.layout.agentd_control_socket().to_path_buf(),
            identity: lease.identity.clone(),
        };
        match self
            .driver
            .adopt(&spec)
            .map_err(|error| driver_error(agent_id, error))?
        {
            Adoption::Adopted(process) => {
                slot.runtime = Some(AgentRuntime {
                    process,
                    identity: lease.identity.clone(),
                    spawn_generation: lease.spawn_generation,
                    release_id: lease.release_id.clone(),
                    generation: record.lifecycle.generation,
                    phase: RuntimePhase::Stopping { deadline: now },
                    healthy: false,
                    fenced: true,
                    #[cfg(unix)]
                    pending_exit: None,
                    #[cfg(unix)]
                    pending_launch_ack: false,
                });
                slot.exit_lease_removal = Some(ProcessLeaseRemoval::for_failed_publication(
                    record.layout.run_root(),
                    lease,
                ));
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::OrphanAdopted,
                );
                // Even a failed signal leaves the exact adopted handle and retry owned.
                slot.pending_control = Some(crate::control::pending::PendingControl::Kill {
                    spawn_generation: lease.spawn_generation,
                });
                let runtime = slot.runtime.as_mut().ok_or_else(|| {
                    SupervisorError::Invalid("retained exact owner is missing".to_string())
                })?;
                runtime
                    .process
                    .kill()
                    .map_err(|error| driver_error(agent_id, error))?;
                runtime.phase = RuntimePhase::Killing;
                slot.pending_control = None;
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::KillRequested,
                );
                Ok(())
            }
            Adoption::Missing => self.recover_exact_missing(agent_id, slot, record, lease),
            Adoption::Rejected => {
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::OrphanRejected,
                );
                Err(SupervisorError::Invalid(
                    "unpublished owner identity was rejected; preserve its durable witness"
                        .to_string(),
                ))
            }
        }
    }
    pub(crate) fn recover_exact_missing(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        lease: &ProcessLease,
    ) -> Result<(), SupervisorError> {
        let publication = match read_lease(record.layout.run_root())? {
            Some(actual) if actual == *lease => process_exit_witness::LeasePublication::Published,
            Some(_) => {
                return Err(SupervisorError::CorruptLease(
                    "published lease conflicts with the missing exact identity".to_string(),
                ));
            }
            None => process_exit_witness::LeasePublication::BoundOnly,
        };
        process_exit_witness::ensure_bound_owner(record.layout.run_root(), lease, publication)
            .map_err(fault)?;
        let witness = process_exit_witness::observe(
            record.layout.run_root(),
            lease,
            ProcessExitObservationKind::ExactIdentityMissing,
            ProcessExit {
                success: false,
                code: None,
            },
            ExitCleanup {
                generation: record.lifecycle.generation,
                lifecycle: is_live_lifecycle(record.lifecycle.lifecycle)
                    .then_some(AgentLifecycle::Failed),
            },
        )
        .map_err(fault)?;
        self.finish_recovered_exit(agent_id, slot, record, &witness)?;
        slot.event(
            self.record(agent_id)?.lifecycle.generation,
            SupervisorEventKind::OrphanMissing,
        );
        Ok(())
    }
    fn finish_recovered_exit(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        witness: &DurableProcessExitWitness,
    ) -> Result<(), SupervisorError> {
        let lease = witness.lease().map_err(fault)?;
        self.validate_exit_cleanup(agent_id, witness)?;
        let kind = witness.observation_kind.ok_or_else(|| {
            SupervisorError::CorruptLease("validated observation kind is missing".to_owned())
        })?;
        let exit = witness.exit().ok_or_else(|| {
            SupervisorError::CorruptLease("validated exact exit is missing".to_owned())
        })?;
        let cleanup = witness.cleanup.ok_or_else(|| {
            SupervisorError::CorruptLease(
                "validated fixed cleanup observation is missing".to_owned(),
            )
        })?;
        #[cfg(unix)]
        let bridge_proof = self.acknowledge_exit_bridge(agent_id, witness)?;
        // Reopen is not a durable acknowledgement of an earlier ambiguous write.
        // A V3 record must retain the full modern observation throughout replay.
        #[cfg(unix)]
        if let Some(bridge) = &witness.observed_exit_bridge {
            process_exit_witness::observe_bridged(
                record.layout.run_root(),
                &lease,
                kind,
                exit,
                cleanup,
                bridge.clone(),
            )
            .map_err(fault)?;
        } else {
            process_exit_witness::observe(record.layout.run_root(), &lease, kind, exit, cleanup)
                .map_err(fault)?;
        }
        #[cfg(not(unix))]
        process_exit_witness::observe(record.layout.run_root(), &lease, kind, exit, cleanup)
            .map_err(fault)?;
        #[cfg(unix)]
        if let Some(proof) = bridge_proof.as_ref() {
            crate::process_exit_witness::remove_observed_lease(proof)?;
        } else {
            ProcessLeaseRemoval::for_observed_exit(record.layout.run_root(), &lease)
                .finish(record.layout.run_root(), &lease)?;
        }
        #[cfg(not(unix))]
        ProcessLeaseRemoval::for_observed_exit(record.layout.run_root(), &lease)
            .finish(record.layout.run_root(), &lease)?;
        let generation = self.apply_exit_cleanup(agent_id, slot, witness)?;
        #[cfg(unix)]
        if let Some(proof) = bridge_proof.as_ref() {
            crate::process_exit_witness::complete(proof)?;
        }
        process_exit_witness::complete(record.layout.run_root(), &lease).map_err(fault)?;
        // A completed old owner cannot select legacy cleanup for a later launch.
        slot.exit_lease_removal = None;
        let generation = if let Some(bridge) = &witness.observed_exit_bridge {
            if !bridge.already_fenced && bridge.expected.generation != bridge.runtime_generation {
                slot.event(
                    bridge.runtime_generation,
                    SupervisorEventKind::GenerationFenced {
                        runtime: bridge.runtime_generation,
                        registry: bridge.expected.generation,
                    },
                );
            }
            if bridge.already_fenced || bridge.expected.generation != bridge.runtime_generation {
                bridge.runtime_generation
            } else {
                generation
            }
        } else {
            generation
        };
        slot.event(generation, SupervisorEventKind::Exited(exit));
        Ok(())
    }
    fn validate_exit_cleanup(
        &self,
        agent_id: &AgentId,
        witness: &DurableProcessExitWitness,
    ) -> Result<(u64, AgentLifecycle), SupervisorError> {
        let cleanup = witness.cleanup.ok_or_else(|| {
            SupervisorError::Invalid("exit witness has no cleanup observation".to_string())
        })?;
        let current = self.record(agent_id)?.lifecycle;
        if let Some(bridge) = &witness.observed_exit_bridge
            && current != bridge.expected
            && current != bridge.settled
        {
            return Err(SupervisorError::CorruptLease(
                "bridged exit does not own this complete lifecycle pre-state or successor"
                    .to_owned(),
            ));
        }
        let generation_matches = current.generation == cleanup.generation
            || (cleanup.lifecycle == Some(current.lifecycle)
                && cleanup.generation.checked_add(1) == Some(current.generation))
            || (cleanup.lifecycle.is_none() && current.generation >= cleanup.generation);
        if witness.agent_id != *agent_id || !generation_matches {
            return Err(SupervisorError::CorruptLease(
                "exit cleanup observation does not authorize this lifecycle generation".to_string(),
            ));
        }
        Ok((current.generation, current.lifecycle))
    }
    pub(crate) fn apply_exit_cleanup(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        witness: &DurableProcessExitWitness,
    ) -> Result<u64, SupervisorError> {
        let (generation, lifecycle) = self.validate_exit_cleanup(agent_id, witness)?;
        let cleanup = witness.cleanup.ok_or_else(|| {
            SupervisorError::CorruptLease("validated cleanup observation is missing".to_string())
        })?;
        if let Some(target) = cleanup.lifecycle
            && generation == cleanup.generation
            && lifecycle != target
        {
            return self.transition_without_runtime(agent_id, slot, cleanup.generation, target);
        }
        Ok(generation)
    }
}
pub(crate) fn fault(error: process_exit_witness::ProcessExitWitnessError) -> SupervisorError {
    SupervisorError::Invalid(error.to_string())
}
