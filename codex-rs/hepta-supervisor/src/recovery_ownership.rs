//! Acquire independent process owners before propagating durable hydration faults.
//! Ownership never makes an unreadable release or restart record admissible.

use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentRecord;

use crate::AdoptSpec;
use crate::Adoption;
use crate::MatrixAdoptSpec;
use crate::ProcessDriver;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::control::pending;
use crate::lease::read_lease;
use crate::lease::read_matrix_lease;
use crate::lease::validate_lease;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::MatrixRuntime;
use crate::runtime::MatrixRuntimePhase;
use crate::runtime::RuntimePhase;
use crate::runtime::bounded_message;
use crate::runtime::driver_error;

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn recover_ownership_and_hydration(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        now: Instant,
    ) -> Result<Vec<SupervisorError>, SupervisorError> {
        if let Err(error) = self.restore_release_state(agent_id, slot, record) {
            // An unreadable catalog does not authorize serving, but must not
            // prevent an independent attempt to retain either exact owner.
            self.contain_recovery_owners(
                agent_id, slot, record, now, /*main_attempted*/ false,
            );
            return Err(error);
        }
        let mut process_faults = Vec::new();
        if let Err(error) = self.recover_slot(agent_id, slot, record, now) {
            process_faults.push(error);
        }

        // Keep the current canonical Matrix window validation before any
        // companion failure may charge and persist another attempt.
        if let Err(error) = self.restore_matrix_restart_budget(agent_id, slot, record, now) {
            self.contain_recovery_owners(agent_id, slot, record, now, /*main_attempted*/ true);
            return Err(error);
        }
        // A main driver, admission or control error is not evidence that its
        // independent Matrix process is absent.
        let matrix_fault = self
            .recover_matrix_companion(agent_id, slot, record, now)
            .err();
        if let Some(error) = &matrix_fault {
            record_containment_fault(slot, record.lifecycle.generation, error);
        }
        if let Some(error) = matrix_fault {
            process_faults.push(error);
        }
        Ok(process_faults)
    }

    fn contain_recovery_owners(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        now: Instant,
        main_attempted: bool,
    ) {
        // Both independent owners are considered even if the first signal
        // fails. Do not repeat a Missing/Rejected/failed main adoption in this
        // same recovery attempt. An acquired owner is always contained.
        slot.deferred_agent_action = None;
        if (!main_attempted || slot.runtime.is_some())
            && let Err(error) = self.retain_main_for_containment(agent_id, slot, record, now)
        {
            record_containment_fault(slot, record.lifecycle.generation, &error);
        }
        if let Err(error) = self.retain_matrix_for_containment(agent_id, slot, record, now) {
            record_containment_fault(slot, record.lifecycle.generation, &error);
        }
    }

    fn retain_main_for_containment(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        if slot.runtime.is_none() {
            let Some(lease) = read_lease(record.layout.run_root())? else {
                return Ok(());
            };
            // Preserve current identity/lifecycle validation before adoption.
            validate_lease(
                &lease,
                agent_id,
                record.lifecycle.generation,
                record.lifecycle.lifecycle,
            )?;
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
                        identity: lease.identity,
                        spawn_generation: lease.spawn_generation,
                        release_id: lease.release_id,
                        generation: record.lifecycle.generation,
                        phase: RuntimePhase::Stopping { deadline: now },
                        healthy: false,
                        fenced: true,
                        #[cfg(unix)]
                        pending_exit: None,
                        #[cfg(unix)]
                        pending_launch_ack: false,
                    });
                }
                // A global durable fault still forbids cleanup/replacement.
                // Rejected identity is never converted into absence.
                Adoption::Missing | Adoption::Rejected => return Ok(()),
            }
        }
        let Some(runtime) = slot.runtime.as_mut() else {
            return Ok(());
        };
        runtime.healthy = false;
        runtime.fenced = true;
        if matches!(runtime.phase, RuntimePhase::Killing) {
            slot.pending_control = None;
            return Ok(());
        }
        let spawn_generation = runtime.spawn_generation;
        // The current incarnation-bound Kill remains retryable on a retained
        // slot if the signal fails. Only its ACK changes the phase to Killing.
        pending::stage(
            agent_id,
            slot,
            pending::PendingControl::Kill { spawn_generation },
        )?;
        pending::apply_to_slot(agent_id, slot, now, self.config.stop_grace)
    }

    fn retain_matrix_for_containment(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        if slot.matrix.runtime.is_none() {
            let Some(lease) = read_matrix_lease(record.layout.matrixd_process_lease())? else {
                return Ok(());
            };
            if lease.agent_id != *agent_id {
                return Err(SupervisorError::CorruptLease(format!(
                    "Matrix lease identity differs from agent {agent_id}"
                )));
            }
            let spec = MatrixAdoptSpec {
                agent_id: agent_id.clone(),
                agent_generation: lease.attached_agent_generation,
                binding_revision: lease.binding_revision,
                binding_digest: lease.binding_digest.clone(),
                release_id: lease.release_id.clone(),
                process_incarnation: lease.process_incarnation.clone(),
                plane_epoch: lease.plane_epoch,
                control_socket: record.layout.matrixd_control_socket().to_path_buf(),
                identity: lease.identity.clone(),
            };
            match self
                .driver
                .adopt_matrixd(&spec)
                .map_err(|error| driver_error(agent_id, error))?
            {
                Adoption::Adopted(process) => {
                    slot.matrix.configured = true;
                    slot.matrix.runtime = Some(MatrixRuntime {
                        process,
                        identity: lease.identity,
                        attached_agent_generation: lease.attached_agent_generation,
                        release_id: lease.release_id,
                        binding_revision: lease.binding_revision,
                        binding_digest: lease.binding_digest,
                        process_incarnation: lease.process_incarnation,
                        plane_epoch: lease.plane_epoch,
                        phase: MatrixRuntimePhase::Stopping { deadline: now },
                        healthy: false,
                        fenced: true,
                    });
                }
                Adoption::Missing | Adoption::Rejected => return Ok(()),
            }
        }
        self.kill_matrix_now(agent_id, slot)
    }

    #[cfg(any(unix, test))]
    pub(crate) fn health_ownership_state(&self) -> Result<(u16, bool), SupervisorError> {
        let snapshot = self.registry.load()?;
        let registered_agents = u16::try_from(snapshot.agents.len()).map_err(|_| {
            SupervisorError::Invalid("registered agent count exceeds u16".to_string())
        })?;
        let mut ownership_ready = true;
        for (agent_id, record) in snapshot.agents {
            ownership_ready &= crate::recovery::process_ownership_ready(
                &record,
                self.snapshot(&agent_id).as_ref(),
            )?;
        }
        Ok((
            registered_agents,
            ownership_ready && !self.any_production_recovery_required(),
        ))
    }
}

fn record_containment_fault<P>(slot: &mut AgentSlot<P>, generation: u64, error: &SupervisorError) {
    slot.event(
        generation,
        SupervisorEventKind::DriverFault(bounded_message(error.to_string())),
    );
}

#[cfg(any(unix, test))]
pub(crate) fn process_ownership_ready(
    record: &AgentRecord,
    snapshot: Option<&crate::AgentSupervisorSnapshot>,
) -> Result<bool, SupervisorError> {
    let Some(snapshot) = snapshot else {
        return Ok(false);
    };
    Ok(!snapshot.runtime_fenced
        && (snapshot.active || read_lease(record.layout.run_root())?.is_none())
        && (snapshot.matrix.active
            || read_matrix_lease(record.layout.matrixd_process_lease())?.is_none()))
}
