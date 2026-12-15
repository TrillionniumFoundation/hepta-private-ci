use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_fleet::FleetRegistryError;

use crate::AdoptSpec;
use crate::Adoption;
use crate::AgentCommand;
use crate::AgentRelease;
use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::SpawnSpec;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::read_lease;
use crate::lease::read_matrix_lease;
use crate::lease::remove_lease;
use crate::lease::write_lease;
use crate::release_transaction::ReleaseTransactionPhase;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::DeferredReleaseContinuation;
use crate::runtime::RuntimePhase;
use crate::runtime::deadline;
use crate::runtime::driver_error;
use crate::runtime::is_live_lifecycle;

#[path = "recovery_admission.rs"]
mod admission;

#[cfg(test)]
#[path = "recovery_ownership_tests.rs"]
mod ownership_tests;

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn restore_release_state(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
    ) -> Result<(), SupervisorError> {
        slot.release_state_generation = record.release_state.generation;
        slot.active_release = match record.release_state.current.as_ref() {
            Some(release_id) => self.resolve_persisted_release(agent_id, release_id)?,
            None => None,
        };
        slot.previous_release = match record.release_state.previous.as_ref() {
            Some(release_id) => self.resolve_persisted_release(agent_id, release_id)?,
            None => None,
        };
        slot.last_command = slot
            .active_release
            .as_ref()
            .map(|release| release.command().clone());
        Ok(())
    }

    fn resolve_persisted_release(
        &self,
        agent_id: &AgentId,
        release_id: &codex_hepta_fleet::ReleaseId,
    ) -> Result<Option<AgentRelease>, SupervisorError> {
        match self.registry.resolve_release(agent_id, release_id) {
            Ok(release) => AgentRelease::try_from(release).map(Some),
            Err(
                FleetRegistryError::ReleaseRevoked { .. }
                | FleetRegistryError::ReleaseNotAllowed { .. },
            ) => Ok(None),
            Err(error) => Err(error.into()),
        }
    }

    pub(crate) fn recover_restart_budget(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        let record = self.record(agent_id)?;
        let Some(budget) = crate::restart_budget::recover_restart_budget(
            record.layout.run_root(),
            self.config.restart_max_attempts,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        else {
            return Ok(());
        };
        slot.restart_attempt = budget.attempts;
        if let Some(claim) = budget.pending {
            slot.restart_not_before = Some(deadline(now, claim.backoff)?);
            // An adopted replacement is already satisfying this durable
            // restart. Only a missing runtime needs the replacement queued.
            slot.restart_pending = slot.runtime.is_none();
        }
        Ok(())
    }

    pub(crate) fn start_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        command: AgentCommand,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        self.start_release_slot(agent_id, slot, AgentRelease::unversioned(command)?, now)
    }

    pub(crate) fn replacement_slot_is_clear(
        &self,
        agent_id: &AgentId,
        slot: &AgentSlot<D::Process>,
    ) -> Result<bool, SupervisorError> {
        if slot.runtime.is_some() || slot.matrix.runtime.is_some() {
            return Ok(false);
        }
        let record = self.record(agent_id)?;
        Ok(read_lease(record.layout.run_root())?.is_none()
            && read_matrix_lease(record.layout.matrixd_process_lease())?.is_none())
    }

    pub(crate) fn start_release_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        release: AgentRelease,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        if slot.release_change.as_ref().is_some_and(|change| {
            matches!(
                change.deferred_continuation.as_ref(),
                Some(DeferredReleaseContinuation::RecoveredRollbackFailed { .. })
            )
        }) || slot
            .release_transaction
            .as_ref()
            .is_some_and(|transaction| {
                transaction.phase == ReleaseTransactionPhase::RecoveryRequired
            })
        {
            return Err(SupervisorError::ReleaseChangePending(agent_id.clone()));
        }
        crate::control_admission::ensure_main_exit_unobserved(agent_id, slot)?;
        let health_deadline = deadline(now, self.config.health_timeout)?;
        if slot.runtime.is_some() || slot.matrix.runtime.is_some() {
            return Err(SupervisorError::AlreadyActive(agent_id.clone()));
        }
        let record = self.record_for_admission(agent_id)?;
        if read_lease(record.layout.run_root())?.is_some()
            || read_matrix_lease(record.layout.matrixd_process_lease())?.is_some()
        {
            return Err(SupervisorError::UnresolvedLease(agent_id.clone()));
        }
        if !matches!(
            record.lifecycle.lifecycle,
            AgentLifecycle::Stopped | AgentLifecycle::Failed
        ) {
            return Err(SupervisorError::Invalid(format!(
                "agent {agent_id} cannot start from {:?}",
                record.lifecycle.lifecycle
            )));
        }
        let starting = self.registry.compare_and_transition(
            agent_id,
            record.lifecycle.generation,
            AgentLifecycle::Starting,
        )?;
        slot.event(
            starting.generation,
            SupervisorEventKind::Lifecycle(AgentLifecycle::Starting),
        );
        let spec = SpawnSpec {
            agent_id: agent_id.clone(),
            generation: starting.generation,
            fleet_root: self.registry.layout().fleet_root().as_path().to_path_buf(),
            workspace: record.manifest.workspace.as_path().to_path_buf(),
            home_root: record.layout.home_root().to_path_buf(),
            run_root: record.layout.run_root().to_path_buf(),
            control_socket: record.layout.agentd_control_socket().to_path_buf(),
            logs_root: record.layout.logs_root().to_path_buf(),
            command: release.command().clone(),
        };
        let mut spawned = match self.driver.spawn(&spec) {
            Ok(spawned) => spawned,
            Err(error) => {
                self.transition_without_runtime(
                    agent_id,
                    slot,
                    starting.generation,
                    AgentLifecycle::Failed,
                )?;
                return Err(driver_error(agent_id, error));
            }
        };
        let lease = ProcessLease {
            schema_version: PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: agent_id.clone(),
            spawn_generation: starting.generation,
            release_id: release.release_id().clone(),
            identity: spawned.identity.clone(),
        };
        if let Err(error) = write_lease(record.layout.run_root(), &lease) {
            let _ = spawned.process.kill();
            self.transition_without_runtime(
                agent_id,
                slot,
                starting.generation,
                AgentLifecycle::Failed,
            )?;
            return Err(error);
        }
        slot.last_command = Some(release.command().clone());
        slot.active_release = Some(release);
        slot.runtime = Some(AgentRuntime {
            process: spawned.process,
            identity: spawned.identity,
            spawn_generation: starting.generation,
            release_id: lease.release_id,
            generation: starting.generation,
            phase: RuntimePhase::AwaitingHealth {
                deadline: health_deadline,
            },
            healthy: false,
            fenced: false,
        });
        slot.event(starting.generation, SupervisorEventKind::Spawned);
        Ok(())
    }

    pub(crate) fn recover_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        let main = self.recover_main_slot(agent_id, slot, record, now);
        // The main lease resolves the active release before the companion
        // spends any restored attempts. A failed durability acknowledgement
        // denies replay while both exact process owners remain recoverable.
        let matrix_budget = if slot.recovery_blocker.is_none() {
            self.restore_matrix_restart_budget(agent_id, slot, record, now)
        } else {
            Ok(())
        };
        if let Err(error) = &matrix_budget {
            slot.recovery_blocker
                .get_or_insert_with(|| crate::runtime::bounded_message(error.to_string()));
        }
        let companion = self.recover_matrix_companion(agent_id, slot, record, now);
        // Acquire both independently. Contain the companion before the main
        // terminal control, but attempt both even if either side faults.
        let control = match slot.runtime.as_mut() {
            Some(runtime) if runtime.fenced => {
                crate::control::kill_fenced_runtime(agent_id, runtime).map(|event| {
                    if let Some(event) = event {
                        slot.events.push(event);
                    }
                })
            }
            Some(_) => {
                crate::control::pending::apply_to_slot(agent_id, slot, now, self.config.stop_grace)
            }
            None => Ok(()),
        };
        if main.is_err()
            && let Err(error) = &matrix_budget
        {
            slot.event(
                record.lifecycle.generation,
                SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                    error.to_string(),
                )),
            );
        }
        if (main.is_err() || matrix_budget.is_err())
            && let Err(error) = &companion
        {
            slot.event(
                record.lifecycle.generation,
                SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                    error.to_string(),
                )),
            );
        }
        if (main.is_err() || matrix_budget.is_err() || companion.is_err())
            && let Err(error) = &control
        {
            slot.event(
                record.lifecycle.generation,
                SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                    error.to_string(),
                )),
            );
        }
        main.and(matrix_budget).and(companion).and(control)
    }

    fn recover_main_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        if slot.runtime.is_some() {
            return Err(SupervisorError::AlreadyActive(agent_id.clone()));
        }
        if slot.observed_exit.is_some() || slot.exit_pending_logs.is_some() {
            return Err(SupervisorError::Invalid(
                "main exit ownership must finish before another recovery".to_string(),
            ));
        }
        let Some(lease) = read_lease(record.layout.run_root())? else {
            if slot.recovery_blocker.is_none() && is_live_lifecycle(record.lifecycle.lifecycle) {
                let generation = self.transition_without_runtime(
                    agent_id,
                    slot,
                    record.lifecycle.generation,
                    AgentLifecycle::Failed,
                )?;
                slot.event(generation, SupervisorEventKind::OrphanMissing);
            }
            return Ok(());
        };
        // Do not ask a driver to acquire a lease from another Agent or codec.
        // Lifecycle distance is assessed separately from exact OS ownership.
        if lease.schema_version != PROCESS_LEASE_SCHEMA_VERSION || lease.agent_id != *agent_id {
            return Err(SupervisorError::CorruptLease(
                "main lease does not belong to this Agent and schema".to_string(),
            ));
        }
        let admitted = admission::assess(agent_id, record, &lease, &self.config, now);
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
                // Retain before any fallible deadline, catalog, metadata or
                // driver call. No successful control phase is inferred here.
                slot.runtime = Some(AgentRuntime {
                    process,
                    identity: lease.identity.clone(),
                    spawn_generation: lease.spawn_generation,
                    release_id: lease.release_id.clone(),
                    generation: record.lifecycle.generation,
                    phase: RuntimePhase::AwaitingHealth { deadline: now },
                    healthy: false,
                    fenced: true,
                });
                if slot.recovery_blocker.is_some() {
                    return Ok(());
                }
                let admitted = match admitted {
                    Ok(admitted) => admitted,
                    Err(error) => {
                        admission::fence_owned(slot);
                        return Err(error);
                    }
                };
                if lease.release_id.as_str() != "unversioned"
                    && slot
                        .active_release
                        .as_ref()
                        .is_none_or(|active| active.release_id() != &lease.release_id)
                {
                    let resolved = self
                        .registry
                        .resolve_release(agent_id, &lease.release_id)
                        .map_err(SupervisorError::from)
                        .and_then(AgentRelease::try_from)
                        .and_then(|release| {
                            if release.release_id() != &lease.release_id {
                                return Err(SupervisorError::CorruptLease(
                                    "resolved release differs from the owned main lease"
                                        .to_string(),
                                ));
                            }
                            Ok(release)
                        });
                    let leased = match resolved {
                        Ok(leased) => leased,
                        Err(error) => {
                            admission::fence_owned(slot);
                            if is_live_lifecycle(record.lifecycle.lifecycle) {
                                match self.transition_without_runtime(
                                    agent_id,
                                    slot,
                                    record.lifecycle.generation,
                                    AgentLifecycle::Failed,
                                ) {
                                    Ok(generation) => {
                                        if let Some(runtime) = slot.runtime.as_mut() {
                                            runtime.generation = generation;
                                        }
                                    }
                                    Err(fault) => slot.event(
                                        record.lifecycle.generation,
                                        SupervisorEventKind::DriverFault(
                                            crate::runtime::bounded_message(fault.to_string()),
                                        ),
                                    ),
                                }
                            }
                            return Err(error);
                        }
                    };
                    slot.previous_release = slot.active_release.take();
                    slot.last_command = Some(leased.command().clone());
                    slot.active_release = Some(leased);
                }
                if let Some(runtime) = slot.runtime.as_mut() {
                    runtime.phase = admitted.phase;
                    runtime.fenced = false;
                }
                slot.pending_control = admitted.control;
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::OrphanAdopted,
                );
                // Preserve the existing release-state crash-window repair, but
                // retain and quarantine the owner if publication is rejected.
                if record.lifecycle.lifecycle == AgentLifecycle::Running
                    && let Err(error) = self.persist_release_state(agent_id, slot)
                {
                    admission::fence_owned(slot);
                    return Err(error);
                }
            }
            Adoption::Missing => {
                if slot.recovery_blocker.is_some() {
                    return Ok(());
                }
                admitted?;
                remove_lease(record.layout.run_root(), &lease)?;
                let generation = if is_live_lifecycle(record.lifecycle.lifecycle) {
                    self.transition_without_runtime(
                        agent_id,
                        slot,
                        record.lifecycle.generation,
                        AgentLifecycle::Failed,
                    )?
                } else {
                    record.lifecycle.generation
                };
                slot.event(generation, SupervisorEventKind::OrphanMissing);
            }
            Adoption::Rejected => {
                if slot.recovery_blocker.is_some() {
                    return Ok(());
                }
                admitted?;
                // Rejection proves neither ownership nor absence. Keep the
                // unresolved exact lease and do not issue a process signal.
                let generation = if is_live_lifecycle(record.lifecycle.lifecycle) {
                    self.transition_without_runtime(
                        agent_id,
                        slot,
                        record.lifecycle.generation,
                        AgentLifecycle::Failed,
                    )?
                } else {
                    record.lifecycle.generation
                };
                slot.event(generation, SupervisorEventKind::OrphanRejected);
            }
        }
        Ok(())
    }
}
