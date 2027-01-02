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
use crate::control_intent;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::ProcessLeaseRemoval;
use crate::lease::read_lease;
use crate::lease::read_matrix_lease;
use crate::lease::validate_lease;
use crate::lease::write_lease;
use crate::process_exit_recovery::WitnessRecovery;
use crate::process_exit_recovery::fault as exit_witness_fault;
use crate::process_exit_witness;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::RuntimePhase;
use crate::runtime::deadline;
use crate::runtime::driver_error;
use crate::runtime::is_live_lifecycle;

#[path = "recovery_ownership.rs"]
mod ownership;

#[cfg(any(unix, test))]
pub(crate) use ownership::process_ownership_ready;

#[cfg(test)]
#[path = "recovery_ownership_tests.rs"]
mod ownership_tests;

#[cfg(test)]
#[path = "recovery_admission_tests.rs"]
mod admission_tests;

#[cfg(test)]
#[path = "recovery_control_tests.rs"]
mod control_tests;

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

    pub(crate) fn start_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        command: AgentCommand,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        self.start_release_slot(agent_id, slot, AgentRelease::unversioned(command)?, now)
    }

    pub(crate) fn start_release_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        release: AgentRelease,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        let health_deadline = deadline(now, self.config.health_timeout)?;
        if slot.runtime.is_some() {
            return Err(SupervisorError::AlreadyActive(agent_id.clone()));
        }
        let record = self.record(agent_id)?;
        // Neither a rejected companion identity nor a retained terminating
        // companion authorizes a new main generation.
        if slot.matrix.runtime.is_some()
            || read_matrix_lease(record.layout.matrixd_process_lease())?.is_some()
        {
            return Err(SupervisorError::UnresolvedLease(agent_id.clone()));
        }
        #[cfg(unix)]
        crate::observed_exit_witness::acknowledge_startable(record.layout.run_root(), agent_id)?;
        #[cfg(unix)]
        crate::process_launch_witness::check_startable(record.layout.run_root(), agent_id)?;
        if read_lease(record.layout.run_root())?.is_some() {
            return Err(SupervisorError::UnresolvedLease(agent_id.clone()));
        }
        process_exit_witness::ensure_startable(record.layout.run_root(), agent_id)
            .map_err(exit_witness_fault)?;
        if !matches!(
            record.lifecycle.lifecycle,
            AgentLifecycle::Stopped | AgentLifecycle::Failed
        ) {
            return Err(SupervisorError::Invalid(format!(
                "agent {agent_id} cannot start from {:?}",
                record.lifecycle.lifecycle
            )));
        }
        control_intent::reconcile_absent(
            record.layout.run_root(),
            agent_id,
            record.lifecycle.lifecycle,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        if control_intent::has_unresolved(record.layout.run_root())
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        {
            return Err(SupervisorError::Invalid(
                "an unresolved Stop/Kill intent blocks a new process".to_string(),
            ));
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
        process_exit_witness::prepare(
            record.layout.run_root(),
            agent_id,
            starting.generation,
            release.release_id(),
        )
        .map_err(exit_witness_fault)?;
        #[cfg(unix)]
        let launch = crate::process_launch_witness::begin(
            record.layout.run_root(),
            starting.clone(),
            release.release_id().clone(),
            slot.restart_attempt,
        )?;
        let spawned = match self.driver.spawn(&spec) {
            Ok(spawned) => spawned,
            Err(error) => {
                // Generic creation-call failures preserve both prepared fences.
                // An explicit no-child proof remains distinct from no attempt.
                #[cfg(unix)]
                if error.proves_no_spawn() {
                    let proof = if error.process_creation_was_not_attempted() {
                        crate::process_launch_witness::record_before_creation(
                            record.layout.run_root(),
                            &launch,
                        )?
                    } else {
                        crate::process_launch_witness::record_no_child_created(
                            record.layout.run_root(),
                            &launch,
                        )?
                    };
                    self.settle_launch_refusal(agent_id, slot, proof)?;
                }
                #[cfg(not(unix))]
                {
                    if error.proves_no_spawn() {
                        process_exit_witness::abort_before_owner(
                            record.layout.run_root(),
                            agent_id,
                            starting.generation,
                            release.release_id(),
                        )
                        .map_err(exit_witness_fault)?;
                    }
                    self.transition_without_runtime(
                        agent_id,
                        slot,
                        starting.generation,
                        AgentLifecycle::Failed,
                    )?;
                }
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
        slot.last_command = Some(release.command().clone());
        slot.active_release = Some(release);
        let runtime = slot.runtime.insert(AgentRuntime {
            process: spawned.process,
            identity: spawned.identity,
            spawn_generation: starting.generation,
            release_id: lease.release_id.clone(),
            generation: starting.generation,
            phase: RuntimePhase::AwaitingHealth {
                deadline: health_deadline,
            },
            healthy: false,
            fenced: false,
            #[cfg(unix)]
            pending_exit: None,
            #[cfg(unix)]
            pending_launch_ack: false,
        });
        let lease_publication = process_exit_witness::bind_owner(record.layout.run_root(), &lease)
            .map_err(exit_witness_fault)
            .and_then(|()| write_lease(record.layout.run_root(), &lease));
        let lease_acknowledged = lease_publication.is_ok();
        let publication = lease_publication.and_then(|()| {
            process_exit_witness::mark_lease_published(record.layout.run_root(), &lease)
                .map_err(exit_witness_fault)
        });
        if let Err(error) = publication {
            // Acquiring a handle is an ownership boundary. Publication and
            // termination failures must not drop that owner or authorize a
            // replacement before its exact exit is observed.
            runtime.fenced = true;
            runtime.phase = RuntimePhase::Stopping { deadline: now };
            let kill_requested = runtime.process.kill().is_ok();
            if kill_requested {
                runtime.phase = RuntimePhase::Killing;
            }
            slot.exit_lease_removal = Some(if lease_acknowledged {
                ProcessLeaseRemoval::for_unacknowledged_launch(record.layout.run_root(), &lease)
            } else {
                ProcessLeaseRemoval::for_failed_publication(record.layout.run_root(), &lease)
            });
            slot.event(starting.generation, SupervisorEventKind::Spawned);
            if kill_requested {
                slot.event(starting.generation, SupervisorEventKind::KillRequested);
            }
            return Err(error);
        }
        #[cfg(unix)]
        {
            // The portable owner is already retained and its lease acknowledged.
            // A handoff ACK error keeps that same handle for the next tick.
            runtime.pending_launch_ack = true;
        }
        slot.event(starting.generation, SupervisorEventKind::Spawned);
        #[cfg(unix)]
        self.acknowledge_runtime_launch(
            agent_id,
            slot.runtime.as_mut().ok_or_else(|| {
                SupervisorError::Invalid(
                    "spawned runtime disappeared before lease handoff".to_owned(),
                )
            })?,
        )?;
        Ok(())
    }

    pub(crate) fn recover_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        // A retained handle remains the sole owner until its exact exit.
        if slot.runtime.is_some() {
            return Err(SupervisorError::AlreadyActive(agent_id.clone()));
        }
        #[cfg(unix)]
        {
            self.retire_completed_exit_launch(agent_id)?;
            let owner =
                process_exit_witness::read(record.layout.run_root()).map_err(exit_witness_fault)?;
            if owner.as_ref().is_some_and(|owner| {
                matches!(
                    owner.phase,
                    process_exit_witness::ProcessExitWitnessPhase::LaunchPrepared
                        | process_exit_witness::ProcessExitWitnessPhase::AbortedBeforeOwner
                )
            }) && self.recover_launch_attempt(agent_id, slot, record)?
            {
                return Ok(());
            }
        }
        if matches!(
            self.recover_process_exit_witness(agent_id, slot, record, now)?,
            WitnessRecovery::Recovered
        ) {
            return Ok(());
        }
        #[cfg(unix)]
        if self.recover_launch_attempt(agent_id, slot, record)? {
            return Ok(());
        }
        #[cfg(unix)]
        if self.recover_observed_exit(agent_id, slot, record)? {
            return Ok(());
        }
        let Some(lease) = read_lease(record.layout.run_root())? else {
            if is_live_lifecycle(record.lifecycle.lifecycle) {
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
        validate_lease(
            &lease,
            agent_id,
            record.lifecycle.generation,
            record.lifecycle.lifecycle,
        )?;
        // Keep lease validation before adoption. A semantic intent error is
        // propagated only after retaining an actually acquired handle.
        let control_evidence = control_intent::recover_pending(
            record.layout.run_root(),
            agent_id,
            lease.spawn_generation,
            &lease.identity,
            now,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()));
        let mut control_fault = None;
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
                // Own the handle before fallible journal, release, deadline or signal work.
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
                let mut recovered_control = None;
                let mut recovered_lifecycle_control = None;
                let admission = (|| -> Result<RuntimePhase, SupervisorError> {
                    process_exit_witness::ensure_bound_owner(
                        record.layout.run_root(),
                        &lease,
                        process_exit_witness::LeasePublication::Published,
                    )
                    .map_err(exit_witness_fault)?;
                    if lease.release_id.as_str() != "unversioned"
                        && slot
                            .active_release
                            .as_ref()
                            .is_none_or(|active| active.release_id() != &lease.release_id)
                    {
                        let leased = AgentRelease::try_from(
                            self.registry.resolve_release(agent_id, &lease.release_id)?,
                        )?;
                        slot.previous_release = slot.active_release.take();
                        slot.last_command = Some(leased.command().clone());
                        slot.active_release = Some(leased);
                    }
                    recovered_control = control_evidence?;
                    if recovered_control.is_some() {
                        // The durable request supplies its original deadline;
                        // do not compute a fresh health/drain/stop grace here.
                        return Ok(RuntimePhase::Running);
                    }
                    let runtime = slot.runtime.as_mut().ok_or_else(|| {
                        SupervisorError::Invalid(
                            "adopted process owner was not retained".to_string(),
                        )
                    })?;
                    Ok(match record.lifecycle.lifecycle {
                        AgentLifecycle::Starting => RuntimePhase::AwaitingHealth {
                            deadline: deadline(now, self.config.health_timeout)?,
                        },
                        AgentLifecycle::Running => RuntimePhase::Running,
                        AgentLifecycle::Draining => {
                            // Persisted lifecycle is not a Drain acknowledgement
                            // from this exact adopted process.
                            recovered_lifecycle_control =
                                Some(crate::control::pending::PendingControl::Drain {
                                    spawn_generation: lease.spawn_generation,
                                    deadline: deadline(now, self.config.drain_timeout)?,
                                });
                            RuntimePhase::Running
                        }
                        AgentLifecycle::Failed => {
                            runtime
                                .process
                                .request_stop()
                                .map_err(|error| driver_error(agent_id, error))?;
                            RuntimePhase::Stopping {
                                deadline: deadline(now, self.config.stop_grace)?,
                            }
                        }
                        AgentLifecycle::Stopped => {
                            recovered_lifecycle_control =
                                Some(crate::control::pending::PendingControl::Kill {
                                    spawn_generation: lease.spawn_generation,
                                });
                            RuntimePhase::Stopping { deadline: now }
                        }
                    })
                })();
                let phase = match admission {
                    Ok(phase) => phase,
                    Err(error) => {
                        let runtime = slot.runtime.as_mut().ok_or_else(|| {
                            SupervisorError::Invalid(
                                "rejected process owner was not retained".to_string(),
                            )
                        })?;
                        slot.pending_control =
                            Some(crate::control::pending::PendingControl::Kill {
                                spawn_generation: runtime.spawn_generation,
                            });
                        if runtime.process.kill().is_ok() {
                            let generation = runtime.generation;
                            runtime.phase = RuntimePhase::Killing;
                            slot.pending_control = None;
                            slot.event(generation, SupervisorEventKind::KillRequested);
                        }
                        if is_live_lifecycle(record.lifecycle.lifecycle) {
                            let generation = self.transition_without_runtime(
                                agent_id,
                                slot,
                                record.lifecycle.generation,
                                AgentLifecycle::Failed,
                            )?;
                            slot.runtime
                                .as_mut()
                                .ok_or_else(|| {
                                    SupervisorError::Invalid(
                                        "rejected process owner was not retained".to_string(),
                                    )
                                })?
                                .generation = generation;
                        }
                        return Err(error);
                    }
                };
                let runtime = slot.runtime.as_mut().ok_or_else(|| {
                    SupervisorError::Invalid("admitted process owner was not retained".to_string())
                })?;
                runtime.phase = phase;
                runtime.fenced = matches!(
                    recovered_lifecycle_control,
                    Some(crate::control::pending::PendingControl::Kill { .. })
                );
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::OrphanAdopted,
                );
                if let Some(control) = recovered_lifecycle_control {
                    // A failed Drain or Kill keeps its exact pending signal.
                    // Only the existing ACK path may publish the next phase.
                    control_fault = crate::control::pending::stage(agent_id, slot, control)
                        .and_then(|()| {
                            crate::control::pending::apply_to_slot(
                                agent_id,
                                slot,
                                now,
                                self.config.stop_grace,
                            )
                        })
                        .err();
                } else if recovered_control.is_some() {
                    // Use the actual current control path: it preserves the
                    // original deadline, fences lifecycle races and owns retries.
                    control_fault = self.stop_runtime_slot(agent_id, slot, now).err();
                }
                if record.lifecycle.lifecycle == AgentLifecycle::Running {
                    // Exact adoption closes Running-before-release-state publication.
                    self.persist_release_state(agent_id, slot)?;
                }
            }
            Adoption::Missing => {
                // Malformed intent bytes do not grant lease cleanup authority.
                control_evidence?;
                self.recover_exact_missing(agent_id, slot, record, &lease)?;
            }
            Adoption::Rejected => {
                control_evidence?;
                // Rejected identity is not proof that the process is absent.
                // Keep its lease even without a pending control request.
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
        if let Some(error) = control_fault {
            return Err(error);
        }
        Ok(())
    }
}
