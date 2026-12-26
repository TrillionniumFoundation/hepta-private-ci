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
use crate::lease::read_lease;
use crate::lease::read_matrix_lease;
#[cfg(not(unix))]
use crate::lease::remove_lease;
use crate::lease::validate_lease;
use crate::lease::write_lease;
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

    pub(crate) fn recover_restart_budget(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        self.recover_operator_control(agent_id, slot, now)?;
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
        // A retained or rejected companion identity cannot authorize a new main generation.
        if slot.matrix.runtime.is_some()
            || read_matrix_lease(record.layout.matrixd_process_lease())?.is_some()
        {
            return Err(SupervisorError::UnresolvedLease(agent_id.clone()));
        }
        #[cfg(unix)]
        crate::process_exit_witness::acknowledge_startable(record.layout.run_root(), agent_id)?;
        #[cfg(unix)]
        crate::process_absence_witness::acknowledge_startable(record.layout.run_root(), agent_id)?;
        #[cfg(unix)]
        crate::process_launch_witness::check_startable(record.layout.run_root(), agent_id)?;
        if read_lease(record.layout.run_root())?.is_some() {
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
        crate::control_intent::reconcile_absent(
            record.layout.run_root(),
            agent_id,
            record.lifecycle.lifecycle,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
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
                #[cfg(unix)]
                if error.process_creation_was_not_attempted() {
                    let proof = crate::process_launch_witness::record_before_creation(
                        record.layout.run_root(),
                        &launch,
                    )?;
                    self.settle_launch_refusal(agent_id, slot, proof)?;
                }
                #[cfg(not(unix))]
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
        let publication = (|| -> Result<(), SupervisorError> {
            #[cfg(unix)]
            crate::process_launch_witness::bind_owner(
                record.layout.run_root(),
                &launch,
                &lease,
            )?;
            write_lease(record.layout.run_root(), &lease)
        })();
        if let Err(error) = publication {
            #[cfg(unix)]
            {
                // The returned handle is exact live ownership, even when its
                // durable publication failed. Retain it before any signal or
                // additional filesystem operation; neither failure proves exit.
                slot.last_command = Some(release.command().clone());
                slot.active_release = Some(release);
                slot.runtime = Some(AgentRuntime {
                    process: spawned.process,
                    identity: spawned.identity,
                    spawn_generation: starting.generation,
                    release_id: lease.release_id.clone(),
                    generation: starting.generation,
                    phase: RuntimePhase::Stopping { deadline: now },
                    healthy: false,
                    fenced: true,
                    pending_exit: None,
                    pending_launch_ack: true,
                });
                slot.pending_control = Some(crate::control::pending::PendingControl::Kill {
                    spawn_generation: starting.generation,
                });
                slot.restart_pending = false;
                slot.restart_not_before = None;
                if let Err(signal) = crate::control::pending::apply_to_slot(
                    agent_id,
                    slot,
                    now,
                    self.config.stop_grace,
                ) {
                    slot.event(
                        starting.generation,
                        SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                            signal.to_string(),
                        )),
                    );
                }
                // A durable bound owner can retire only its own canonical
                // claim. Invoking without a bound owner stays unresolved until
                // the retained runtime publishes that identity on a later tick.
                let retirement = (|| -> Result<(), SupervisorError> {
                    let current = crate::process_launch_witness::read(
                        record.layout.run_root(),
                    )?
                    .ok_or_else(|| SupervisorError::UnresolvedLaunch(agent_id.clone()))?;
                    if current.starting != launch.starting
                        || current.restart_attempt != launch.restart_attempt
                    {
                        return Err(SupervisorError::CorruptLease(
                            "failed launch no longer owns its original attempt".to_owned(),
                        ));
                    }
                    if current.bound_owner() == Some(&lease) {
                        crate::process_launch_witness::cancel_owned_restart(
                            record.layout.run_root(),
                            &current,
                            &self.record(agent_id)?.lifecycle,
                        )?;
                    }
                    Ok(())
                })();
                if let Err(retirement) = retirement {
                    slot.event(
                        starting.generation,
                        SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                            retirement.to_string(),
                        )),
                    );
                }
            }
            #[cfg(not(unix))]
            {
                // The portable launch path keeps its existing contract.
                let mut spawned = spawned;
                let _ = spawned.process.kill();
                self.transition_without_runtime(
                    agent_id,
                    slot,
                    starting.generation,
                    AgentLifecycle::Failed,
                )?;
            }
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
            #[cfg(unix)]
            pending_exit: None,
            #[cfg(unix)]
            pending_launch_ack: true,
        });
        #[cfg(unix)]
        self.acknowledge_runtime_launch(agent_id, slot)?;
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
        // A retained handle remains the sole owner until its exact exit.
        if slot.runtime.is_some() {
            return Err(SupervisorError::AlreadyActive(agent_id.clone()));
        }
        #[cfg(unix)]
        if self.recover_launch_attempt(agent_id, slot, record)? {
            return Ok(());
        }
        #[cfg(unix)]
        if self.recover_observed_exit(agent_id, slot, record)? {
            return Ok(());
        }
        #[cfg(unix)]
        if self.recover_observed_absence(agent_id, slot, record)? {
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
        // Parse semantic evidence without discarding a subsequently acquired owner.
        // Invalid lifecycle/identity leases were rejected before reaching this point.
        let control_evidence = control_intent::recover_pending(
            record.layout.run_root(),
            agent_id,
            lease.spawn_generation,
            &lease.identity,
            now,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()));
        // A late lease cannot revive a generation retired by an Unknown disposition.
        let retired_evidence = crate::signed_intent::read_intent(record.layout.run_root())
            .map_err(|error| SupervisorError::Invalid(error.to_string()))
            .map(|intent| {
                intent.is_some_and(|intent| {
                    intent.unknown_effects.iter().any(|unknown| {
                        lease.spawn_generation <= unknown.decision.expected_lifecycle_generation
                    })
                })
            });
        #[cfg(unix)]
        let launch_recovery_evidence = crate::process_launch_witness::recovered_owner_is_fenced(
            record.layout.run_root(),
            &lease,
        );
        #[cfg(not(unix))]
        let launch_recovery_evidence: Result<bool, SupervisorError> = Ok(false);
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
                let mut launch_recovery_fenced = false;
                let mut fenced_recovery = false;
                let admission = (|| -> Result<RuntimePhase, SupervisorError> {
                    let retired = retired_evidence?;
                    launch_recovery_fenced = launch_recovery_evidence?;
                    fenced_recovery = retired || launch_recovery_fenced;
                    if fenced_recovery {
                        recovered_lifecycle_control =
                            Some(crate::control::pending::PendingControl::Kill {
                                spawn_generation: lease.spawn_generation,
                            });
                        return Ok(RuntimePhase::Stopping { deadline: now });
                    }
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
                        slot.pending_control = Some(crate::control::pending::PendingControl::Kill {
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
                runtime.fenced = fenced_recovery || matches!(
                    recovered_lifecycle_control,
                    Some(crate::control::pending::PendingControl::Kill { .. })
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
                } else if let Some(control) = recovered_control {
                    // Keep the durable deadline and exact owner without signaling
                    // before independent companion adoption has completed. The
                    // normal tick owns companion-first dispatch and its ACK.
                    control_fault = crate::control::pending::stage(agent_id, slot, control).err();
                }
                let recovered_generation =
                    if launch_recovery_fenced && is_live_lifecycle(record.lifecycle.lifecycle) {
                        // Retain the exact owner and pending Kill if the lifecycle ACK fails.
                        let failed = self.transition_without_runtime(
                            agent_id,
                            slot,
                            record.lifecycle.generation,
                            AgentLifecycle::Failed,
                        )?;
                        if let Some(runtime) = slot.runtime.as_mut() {
                            runtime.generation = failed;
                        }
                        failed
                    } else {
                        record.lifecycle.generation
                    };
                slot.event(recovered_generation, SupervisorEventKind::OrphanAdopted);
                if !fenced_recovery && record.lifecycle.lifecycle == AgentLifecycle::Running {
                    // Exact adoption closes Running-before-release-state publication.
                    self.persist_release_state(agent_id, slot)?;
                }
            }
            Adoption::Missing => {
                // Semantic corruption never grants lease cleanup or replacement authority.
                retired_evidence?;
                launch_recovery_evidence?;
                control_evidence?;
                #[cfg(unix)]
                self.settle_missing_process(agent_id, slot, record, lease)?;
                #[cfg(not(unix))]
                {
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
            }
            Adoption::Rejected => {
                // Semantic corruption never grants lease cleanup or replacement authority.
                retired_evidence?;
                launch_recovery_evidence?;
                control_evidence?;
                // A rejected identity is not proof of process absence. Keep
                // the lease so ordinary start and Unknown disposal stay fenced.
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
