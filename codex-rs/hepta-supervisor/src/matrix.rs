use std::io::ErrorKind;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_matrix_protocol::MatrixBindingV1;
use codex_hepta_matrix_protocol::matrix_binding_digest;

use crate::Adoption;
use crate::ManagedProcess;
use crate::MatrixAdoptSpec;
use crate::MatrixSpawnSpec;
use crate::ProcessDriver;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::lease::MATRIX_PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::MatrixProcessLease;
use crate::lease::read_matrix_lease;
use crate::lease::remove_matrix_lease;
use crate::lease::write_matrix_lease;
use crate::restart_journal::unix_millis_now;
use crate::restart_policy::RestartSchedule;
use crate::restart_policy::clear_restart_budget;
use crate::restart_policy::schedule_restart;
use crate::runtime::AgentSlot;
use crate::runtime::DeferredAgentAction;
use crate::runtime::DeferredAgentActionKind;
use crate::runtime::MatrixRuntime;
use crate::runtime::MatrixRuntimePhase;
use crate::runtime::bounded_message;
use crate::runtime::deadline;
use crate::runtime::driver_error;

#[path = "matrix_control.rs"]
mod control;
#[path = "matrix_recovery_admission.rs"]
mod recovery_admission;
#[path = "matrix_tick.rs"]
mod tick;

#[cfg(test)]
#[path = "matrix_tick_tests.rs"]
mod tests;

const MAX_MATRIX_BINDING_BYTES: u64 = 65_536;
static MATRIX_INCARNATION_SEQUENCE: AtomicU64 = AtomicU64::new(1);

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn start_matrix_companion(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) {
        if slot.recovery_blocker.is_some() {
            return;
        }
        let Some(release) = slot.active_release.clone() else {
            slot.matrix.configured = false;
            reset_matrix_restart_budget(slot);
            return;
        };
        let Some(command) = release.matrixd_command().cloned() else {
            slot.matrix.configured = false;
            slot.matrix.degraded = false;
            slot.matrix.last_error = None;
            reset_matrix_restart_budget(slot);
            let _ = self.persist_restart_budget(agent_id, slot);
            return;
        };
        slot.matrix.configured = true;
        if slot.matrix.runtime.is_some() || slot.matrix.restart_exhausted {
            return;
        }
        let Some(agent_runtime) = slot.runtime.as_ref() else {
            return;
        };
        if !agent_runtime.healthy
            || !matches!(agent_runtime.phase, crate::runtime::RuntimePhase::Running)
        {
            return;
        }
        // Matrixd connects to agentd with the generation used to spawn that
        // process. The registry's Running lifecycle generation is the next
        // value and must not be passed as the agentd protocol fence.
        let attached_agent_generation = agent_runtime.spawn_generation;
        let record = match self.record_for_admission(agent_id) {
            Ok(record) => record,
            Err(error) => {
                self.degrade_matrix(
                    agent_id,
                    slot,
                    attached_agent_generation,
                    error.to_string(),
                    now,
                );
                return;
            }
        };
        let binding = match load_binding(&record, agent_id) {
            Ok(Some(binding)) => binding,
            Ok(None) => {
                self.degrade_matrix(
                    agent_id,
                    slot,
                    attached_agent_generation,
                    "Matrix release is configured but public binding is absent".to_string(),
                    now,
                );
                return;
            }
            Err(error) => {
                self.degrade_matrix(
                    agent_id,
                    slot,
                    attached_agent_generation,
                    error.to_string(),
                    now,
                );
                return;
            }
        };
        let binding_digest = match matrix_binding_digest(&binding) {
            Ok(digest) => digest,
            Err(error) => {
                self.degrade_matrix(
                    agent_id,
                    slot,
                    attached_agent_generation,
                    error.to_string(),
                    now,
                );
                return;
            }
        };
        let (process_incarnation, plane_epoch) =
            match next_matrix_incarnation(agent_id, attached_agent_generation, &binding_digest) {
                Ok(identity) => identity,
                Err(error) => {
                    self.degrade_matrix(
                        agent_id,
                        slot,
                        attached_agent_generation,
                        error.to_string(),
                        now,
                    );
                    return;
                }
            };
        match read_matrix_lease(record.layout.matrixd_process_lease()) {
            Ok(None) => {}
            Ok(Some(_)) => {
                self.degrade_matrix(
                    agent_id,
                    slot,
                    attached_agent_generation,
                    "unresolved Matrix process lease".to_string(),
                    now,
                );
                return;
            }
            Err(error) => {
                self.degrade_matrix(
                    agent_id,
                    slot,
                    attached_agent_generation,
                    error.to_string(),
                    now,
                );
                return;
            }
        }
        let spec = MatrixSpawnSpec {
            agent_id: agent_id.clone(),
            agent_generation: attached_agent_generation,
            binding_revision: binding.revision,
            binding_digest: binding_digest.clone(),
            release_id: release.release_id().clone(),
            process_incarnation: process_incarnation.clone(),
            plane_epoch,
            fleet_root: self.registry.layout().fleet_root().as_path().to_path_buf(),
            workspace: record.manifest.workspace.as_path().to_path_buf(),
            matrix_root: record.layout.matrix_root().to_path_buf(),
            control_socket: record.layout.matrixd_control_socket().to_path_buf(),
            agentd_control_socket: record.layout.agentd_control_socket().to_path_buf(),
            logs_root: record.layout.logs_root().to_path_buf(),
            command,
        };
        let mut spawned = match self.driver.spawn_matrixd(&spec) {
            Ok(spawned) => spawned,
            Err(error) => {
                self.degrade_matrix(
                    agent_id,
                    slot,
                    attached_agent_generation,
                    driver_error(agent_id, error).to_string(),
                    now,
                );
                return;
            }
        };
        let lease = MatrixProcessLease {
            schema_version: MATRIX_PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: agent_id.clone(),
            attached_agent_generation,
            release_id: release.release_id().clone(),
            binding_revision: binding.revision,
            binding_digest: binding_digest.clone(),
            process_incarnation: process_incarnation.clone(),
            plane_epoch,
            identity: spawned.identity.clone(),
        };
        if let Err(error) = write_matrix_lease(record.layout.matrixd_process_lease(), &lease) {
            let _ = spawned.process.kill();
            self.degrade_matrix(
                agent_id,
                slot,
                attached_agent_generation,
                error.to_string(),
                now,
            );
            return;
        }
        let health_deadline = match deadline(now, self.config.health_timeout) {
            Ok(deadline) => deadline,
            Err(error) => {
                let _ = spawned.process.kill();
                let _ = remove_matrix_lease(record.layout.matrixd_process_lease(), &lease);
                self.degrade_matrix(
                    agent_id,
                    slot,
                    attached_agent_generation,
                    error.to_string(),
                    now,
                );
                return;
            }
        };
        slot.matrix.runtime = Some(MatrixRuntime {
            process: spawned.process,
            identity: spawned.identity,
            attached_agent_generation,
            release_id: lease.release_id,
            binding_revision: binding.revision,
            binding_digest,
            process_incarnation,
            plane_epoch,
            phase: MatrixRuntimePhase::AwaitingHealth {
                deadline: health_deadline,
            },
            pending_stop_deadline: None,
            healthy: false,
            fenced: false,
        });
        slot.matrix.retry_at = None;
        slot.matrix.restart_exhausted = false;
        slot.event(
            attached_agent_generation,
            SupervisorEventKind::MatrixSpawned,
        );
    }

    pub(crate) fn recover_matrix_companion(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        if slot.matrix.runtime.is_some()
            || slot.matrix.observed_exit.is_some()
            || slot.matrix.exit_pending_logs.is_some()
        {
            return Err(SupervisorError::Invalid(
                "Matrix recovery cannot replace a retained process owner".to_string(),
            ));
        }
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
                    identity: lease.identity.clone(),
                    attached_agent_generation: lease.attached_agent_generation,
                    release_id: lease.release_id.clone(),
                    binding_revision: lease.binding_revision,
                    binding_digest: lease.binding_digest.clone(),
                    process_incarnation: lease.process_incarnation.clone(),
                    plane_epoch: lease.plane_epoch,
                    phase: MatrixRuntimePhase::AwaitingHealth { deadline: now },
                    pending_stop_deadline: None,
                    healthy: false,
                    fenced: true,
                });
                if slot.recovery_blocker.is_some() {
                    return self.kill_matrix_now(agent_id, slot);
                }
                let health_deadline = match recovery_admission::assess(
                    agent_id,
                    slot,
                    record,
                    &lease,
                    &self.config,
                    now,
                ) {
                    Ok(deadline) => deadline,
                    Err(error) => {
                        slot.matrix.degraded = true;
                        slot.matrix.last_error = Some(bounded_message(error.to_string()));
                        if let Err(signal) = self.kill_matrix_now(agent_id, slot) {
                            slot.event(
                                record.lifecycle.generation,
                                SupervisorEventKind::DriverFault(bounded_message(
                                    signal.to_string(),
                                )),
                            );
                        }
                        slot.event(
                            record.lifecycle.generation,
                            SupervisorEventKind::MatrixOrphanRejected,
                        );
                        return Err(error);
                    }
                };
                if let Some(runtime) = slot.matrix.runtime.as_mut() {
                    runtime.phase = MatrixRuntimePhase::AwaitingHealth {
                        deadline: health_deadline,
                    };
                    runtime.fenced = false;
                }
                slot.matrix.degraded = false;
                slot.matrix.restart_exhausted = false;
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::MatrixOrphanAdopted,
                );
            }
            Adoption::Missing => {
                if slot.recovery_blocker.is_some() {
                    return Ok(());
                }
                remove_matrix_lease(record.layout.matrixd_process_lease(), &lease)?;
                self.degrade_matrix(
                    agent_id,
                    slot,
                    record.lifecycle.generation,
                    "Matrix companion orphan is missing".to_string(),
                    now,
                );
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::MatrixOrphanMissing,
                );
            }
            Adoption::Rejected => {
                // An unsuccessful identity proof is not proof of absence.
                // Preserve the unresolved lease and never signal this result.
                slot.matrix.degraded = true;
                slot.matrix.last_error =
                    Some("Matrix companion orphan failed exact adoption".to_string());
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::MatrixOrphanRejected,
                );
            }
        }
        Ok(())
    }

    pub(crate) fn defer_agent_action_for_matrix(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        action: DeferredAgentActionKind,
        now: Instant,
        action_deadline: Instant,
    ) -> Result<bool, SupervisorError> {
        let spawn_generation = slot
            .runtime
            .as_ref()
            .map(|runtime| runtime.spawn_generation)
            .ok_or_else(|| SupervisorError::Invalid(format!("agent {agent_id} is not active")))?;
        let Some(runtime) = slot.matrix.runtime.as_mut() else {
            return Ok(false);
        };
        let (kind, action_deadline) = match (slot.deferred_agent_action, action) {
            (Some(existing), next) if existing.spawn_generation == spawn_generation => {
                match (existing.kind, next) {
                    (DeferredAgentActionKind::Stop, DeferredAgentActionKind::Stop) => (
                        DeferredAgentActionKind::Stop,
                        existing.deadline.min(action_deadline),
                    ),
                    (DeferredAgentActionKind::Drain, DeferredAgentActionKind::Drain) => (
                        DeferredAgentActionKind::Drain,
                        existing.deadline.min(action_deadline),
                    ),
                    (DeferredAgentActionKind::Drain, DeferredAgentActionKind::Stop) => (
                        DeferredAgentActionKind::Stop,
                        action_deadline.min(deadline(existing.deadline, self.config.stop_grace)?),
                    ),
                    (DeferredAgentActionKind::Stop, DeferredAgentActionKind::Drain) => (
                        DeferredAgentActionKind::Stop,
                        existing
                            .deadline
                            .min(deadline(action_deadline, self.config.stop_grace)?),
                    ),
                }
            }
            (_, next) => (next, action_deadline),
        };
        slot.deferred_agent_action = Some(DeferredAgentAction {
            kind,
            spawn_generation,
            deadline: action_deadline,
        });
        if let Some(main) = slot.runtime.as_mut() {
            main.healthy = false;
        }
        if slot.matrix.observed_exit.is_some() || slot.matrix.exit_pending_logs.is_some() {
            return Ok(true);
        }
        if let Some(event) = control::request_stop(agent_id, runtime, now, self.config.stop_grace)?
        {
            slot.events.push(event);
        }
        Ok(true)
    }

    pub(crate) fn kill_matrix_now(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        if slot.matrix.observed_exit.is_some() || slot.matrix.exit_pending_logs.is_some() {
            return Ok(());
        }
        let Some(runtime) = slot.matrix.runtime.as_mut() else {
            return Ok(());
        };
        if let Some(event) = control::kill(agent_id, runtime)? {
            slot.events.push(event);
        }
        Ok(())
    }

    fn degrade_matrix(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        generation: u64,
        message: String,
        now: Instant,
    ) {
        let message = bounded_message(message);
        slot.matrix.degraded = true;
        slot.matrix.last_error = Some(message.clone());
        slot.event(generation, SupervisorEventKind::MatrixDegraded(message));
        let wall_now = match unix_millis_now() {
            Ok(wall_now) => wall_now,
            Err(error) => {
                let message = bounded_message(format!(
                    "Matrix restart budget could not read wall clock: {error}"
                ));
                slot.matrix.retry_at = None;
                slot.matrix.restart_exhausted = true;
                slot.matrix.last_error = Some(message.clone());
                slot.event(generation, SupervisorEventKind::MatrixDegraded(message));
                return;
            }
        };
        match schedule_restart(
            &mut slot.matrix.restart_attempt,
            &mut slot.matrix.restart_window_started_at,
            now,
        ) {
            RestartSchedule::Retry { attempt, retry_at } => {
                if attempt == 1 || slot.matrix.restart_window_started_unix_millis.is_none() {
                    slot.matrix.restart_window_started_unix_millis = Some(wall_now);
                }
                slot.matrix.retry_at = Some(retry_at);
                slot.matrix.restart_exhausted = false;
            }
            RestartSchedule::Exhausted { attempts } => {
                slot.matrix.retry_at = None;
                slot.matrix.restart_exhausted = true;
                slot.event(
                    generation,
                    SupervisorEventKind::MatrixRestartBudgetExhausted { attempts },
                );
            }
        }
        if let Err(error) = self.persist_restart_budget(agent_id, slot) {
            let message = bounded_message(format!(
                "Matrix restart budget could not be persisted: {error}"
            ));
            slot.matrix.retry_at = None;
            slot.matrix.restart_exhausted = true;
            slot.matrix.last_error = Some(message.clone());
            slot.event(generation, SupervisorEventKind::MatrixDegraded(message));
        }
    }
}

fn reset_matrix_restart_budget<P>(slot: &mut AgentSlot<P>) {
    clear_restart_budget(
        &mut slot.matrix.restart_attempt,
        &mut slot.matrix.restart_window_started_at,
    );
    slot.matrix.restart_window_started_unix_millis = None;
    slot.matrix.retry_at = None;
    slot.matrix.restart_after_exit = false;
    slot.matrix.restart_exhausted = false;
}

fn load_binding(
    record: &AgentRecord,
    agent_id: &AgentId,
) -> Result<Option<MatrixBindingV1>, SupervisorError> {
    let path = record.layout.matrix_public_binding();
    let metadata = match std::fs::symlink_metadata(path) {
        Ok(metadata) => metadata,
        Err(error) if error.kind() == ErrorKind::NotFound => return Ok(None),
        Err(error) => return Err(error.into()),
    };
    if !metadata.file_type().is_file()
        || metadata.file_type().is_symlink()
        || metadata.len() > MAX_MATRIX_BINDING_BYTES
    {
        return Err(SupervisorError::Invalid(format!(
            "Matrix public binding is not a bounded regular file: {}",
            path.display()
        )));
    }
    let binding: MatrixBindingV1 = serde_json::from_slice(&std::fs::read(path)?)
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
    binding
        .validate()
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
    if binding.agent_id != *agent_id {
        return Err(SupervisorError::Invalid(format!(
            "Matrix public binding belongs to {} instead of {agent_id}",
            binding.agent_id
        )));
    }
    Ok(Some(binding))
}

fn next_matrix_incarnation(
    agent_id: &AgentId,
    agent_generation: u64,
    binding_digest: &Sha256Digest,
) -> Result<(String, u64), SupervisorError> {
    let elapsed = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
    let sequence = MATRIX_INCARNATION_SEQUENCE.fetch_add(1, Ordering::Relaxed);
    let plane_epoch = u64::try_from(elapsed.as_micros())
        .unwrap_or(u64::MAX)
        .wrapping_add(sequence)
        .max(1);
    let material = serde_json::to_vec(&(
        "hepta.matrix.process-incarnation.v1",
        agent_id.as_str(),
        agent_generation,
        binding_digest.as_str(),
        elapsed.as_nanos().to_string(),
        sequence,
        std::process::id(),
    ))
    .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
    Ok((
        format!("matrixd-{}", Sha256Digest::for_bytes(&material).as_str()),
        plane_epoch,
    ))
}
