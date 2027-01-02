use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;

#[cfg(not(feature = "hia-native"))]
use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::ProcessLog;
#[cfg(not(feature = "hia-native"))]
use crate::ProcessState;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
#[cfg(not(feature = "hia-native"))]
use crate::control::pending;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::ProcessLeaseRemoval;
use crate::process_exit_recovery::fault as exit_witness_fault;
use crate::process_exit_witness::ExitCleanup;
use crate::process_exit_witness::ProcessExitObservationKind;
use crate::process_exit_witness::ProcessExitWitnessPhase;
use crate::process_exit_witness::{self};
use crate::restart_lineage;
use crate::restart_lineage_runtime::lineage_error;
use crate::restart_lineage_runtime::process_witness;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::RuntimePhase;
#[cfg(not(feature = "hia-native"))]
use crate::runtime::deadline;
#[cfg(not(feature = "hia-native"))]
use crate::runtime::driver_error;

pub(super) enum RuntimeTickOutcome {
    Keep,
    ResumeRestart,
    Exited {
        restart_fault: Option<SupervisorError>,
    },
}

impl<D: ProcessDriver> Supervisor<D> {
    #[cfg(test)]
    pub(crate) fn tick_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        #[cfg(unix)]
        let launch_fleet = crate::process_launch_settlement::TickLaunchFleet::new();
        self.tick_slot_with_launch_fleet(
            agent_id,
            slot,
            now,
            #[cfg(unix)]
            &launch_fleet,
        )
    }

    pub(crate) fn tick_slot_with_launch_fleet(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
        #[cfg(unix)] launch_fleet: &crate::process_launch_settlement::TickLaunchFleet,
    ) -> Result<(), SupervisorError> {
        #[cfg(unix)]
        self.resume_launch_refusal(agent_id, slot, launch_fleet)?;
        self.finish_owned_restart_completion(agent_id, slot)?;
        if let Some(mut runtime) = slot.runtime.take() {
            runtime.healthy = false;
            #[cfg(unix)]
            if let Err(error) = self.acknowledge_runtime_launch(agent_id, &mut runtime) {
                slot.runtime = Some(runtime);
                return Err(error);
            }
            let outcome = match self.tick_runtime(agent_id, slot, &mut runtime, now) {
                Ok(outcome) => outcome,
                Err(error) => {
                    slot.runtime = Some(runtime);
                    return Err(error);
                }
            };
            match outcome {
                RuntimeTickOutcome::Keep => slot.runtime = Some(runtime),
                RuntimeTickOutcome::ResumeRestart => {
                    // The exact owner was polled before this resumed signal.
                    // Its live predecessor cannot satisfy its replacement.
                    slot.runtime = Some(runtime);
                    self.drain_slot(agent_id, slot, now)?;
                }
                RuntimeTickOutcome::Exited { restart_fault } => {
                    // Keep the fault owned until it is actually reported, including
                    // when a later release or companion operation fails.
                    slot.observed_exit_restart_fault = restart_fault;
                    let _ = self.continue_release_change_after_exit(agent_id, slot, now)?;
                }
            }
        }
        #[cfg(not(feature = "hia-native"))]
        let restart_ready = slot.runtime.is_none()
            && slot.release_change.is_none()
            && slot.restart_pending
            && slot
                .restart_not_before
                .is_none_or(|eligible| now >= eligible);
        #[cfg(feature = "hia-native")]
        let restart_ready =
            crate::lifecycle_transition::transition(crate::lifecycle_transition::Request {
                stage: crate::lifecycle_transition::Stage::PendingRestart,
                runtime_present: slot.runtime.is_some(),
                release_phase: crate::lifecycle_transition::ReleasePhase::from(
                    slot.release_change.as_ref(),
                ),
                restart_pending: slot.restart_pending,
                restart_not_before_present: slot.restart_not_before.is_some(),
                restart_deadline_reached: slot
                    .restart_not_before
                    .is_some_and(|eligible| now >= eligible),
                ..crate::lifecycle_transition::Request::default()
            })?
            .action
                == crate::lifecycle_transition::Action::StartPendingRestart;
        if restart_ready {
            let release = slot.active_release.clone().or_else(|| {
                slot.last_command
                    .clone()
                    .and_then(|command| crate::AgentRelease::unversioned(command).ok())
            });
            let release =
                release.ok_or_else(|| SupervisorError::NoPreviousCommand(agent_id.clone()))?;
            // Capture this durable claim before the invocation. An acquired
            // child must stay tied to this attempt even if later ACK I/O fails.
            let record = self.record(agent_id)?;
            let budget = crate::restart_budget::recover_restart_budget(
                record.layout.run_root(),
                self.config.restart_max_attempts,
            )
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
            .ok_or_else(|| {
                SupervisorError::Invalid("pending restart has no canonical claim".to_owned())
            })?;
            let claim = budget.pending.ok_or_else(|| {
                SupervisorError::Invalid(
                    "pending restart differs from its canonical claim".to_owned(),
                )
            })?;
            if claim.attempt != slot.restart_attempt {
                return Err(SupervisorError::Invalid(
                    "pending restart differs from its canonical claim".to_owned(),
                ));
            }
            if !matches!(
                self.reconcile_restart_lineage(agent_id, &claim, /*runtime*/ None)?,
                restart_lineage::RestartRecoveryRole::ReplacementPending
            ) {
                return Err(SupervisorError::Invalid(
                    "pending restart is not awaiting an unowned replacement".to_string(),
                ));
            }
            if let Err(error) = self.start_release_slot(agent_id, slot, release, now) {
                if let Some(runtime) = slot.runtime.as_ref() {
                    // The slot was empty immediately before this synchronous
                    // invocation, so this is its returned strong owner.
                    slot.owned_restart_completion = Some(crate::runtime::OwnedRestartCompletion {
                        lease: ProcessLease {
                            schema_version: PROCESS_LEASE_SCHEMA_VERSION,
                            agent_id: agent_id.clone(),
                            spawn_generation: runtime.spawn_generation,
                            release_id: runtime.release_id.clone(),
                            identity: runtime.identity.clone(),
                        },
                        attempt: claim.attempt,
                        window_started_unix_ms: claim.window_started_unix_ms,
                    });
                    self.finish_owned_restart_completion(agent_id, slot)?;
                    return Err(error);
                }
                let record = self.record(agent_id)?;
                #[cfg(unix)]
                if !crate::process_launch_witness::failed_restart_has_no_child_proof(
                    record.layout.run_root(),
                    &record.lifecycle,
                    slot.restart_attempt,
                )? {
                    return Err(error);
                }
                restart_lineage::cancel(record.layout.run_root(), agent_id)
                    .map_err(lineage_error)?;
                crate::restart_budget::complete_restart(record.layout.run_root())
                    .map_err(|persist| SupervisorError::Invalid(persist.to_string()))?;
                slot.restart_pending = false;
                slot.restart_not_before = None;
                return Err(error);
            }
            let runtime = slot.runtime.as_ref().ok_or_else(|| {
                SupervisorError::Invalid("restart launch did not retain its child".to_string())
            })?;
            let replacement = process_witness(runtime)?;
            if let Err(error) = restart_lineage::bind_replacement(
                record.layout.run_root(),
                agent_id,
                claim.window_started_unix_ms,
                claim.attempt,
                replacement,
            )
            .map_err(lineage_error)
            {
                slot.owned_restart_completion = Some(crate::runtime::OwnedRestartCompletion {
                    lease: ProcessLease {
                        schema_version: PROCESS_LEASE_SCHEMA_VERSION,
                        agent_id: agent_id.clone(),
                        spawn_generation: runtime.spawn_generation,
                        release_id: runtime.release_id.clone(),
                        identity: runtime.identity.clone(),
                    },
                    attempt: claim.attempt,
                    window_started_unix_ms: claim.window_started_unix_ms,
                });
                self.contain_restart_lineage_fault(agent_id, slot, now, &error);
                // The returned owner consumed this attempt even if the new
                // sidecar cannot acknowledge it. Keep current canonical ACKs.
                if let Err(completion) = self.finish_owned_restart_completion(agent_id, slot) {
                    slot.event(
                        record.lifecycle.generation,
                        SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                            completion.to_string(),
                        )),
                    );
                }
                return Err(error);
            }
            slot.restart_pending = false;
        }
        self.tick_matrix_companion(agent_id, slot, now)?;
        if let Some(error) = slot.observed_exit_restart_fault.take() {
            return Err(error);
        }
        Ok(())
    }

    #[cfg(not(feature = "hia-native"))]
    fn tick_runtime(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &mut AgentRuntime<D::Process>,
        now: Instant,
    ) -> Result<RuntimeTickOutcome, SupervisorError> {
        // A failed registry/driver/cleanup attempt cannot leave stale readiness.
        runtime.healthy = false;
        if let Some(exit) = slot.observed_exit {
            // The retained owner already proved this exact terminal outcome.
            // Retry only durable cleanup, never a signal or another driver poll.
            self.finalize_exit(agent_id, slot, runtime, exit, now)?;
            slot.pending_control = None;
            return Ok(RuntimeTickOutcome::Exited {
                restart_fault: slot.observed_exit_restart_fault.take(),
            });
        }
        let observed_record = self.record(agent_id)?;
        let registry_generation = observed_record.lifecycle.generation;
        let needs_companion_fence = registry_generation != runtime.generation;
        if needs_companion_fence && !runtime.fenced {
            // Generation revocation is immediate; a failed signal cannot
            // restore serving or discard the exact owned Kill request.
            runtime.fenced = true;
            slot.pending_control = if matches!(runtime.phase, RuntimePhase::Killing) {
                None
            } else {
                Some(pending::PendingControl::Kill {
                    spawn_generation: runtime.spawn_generation,
                })
            };
            slot.event(
                runtime.generation,
                SupervisorEventKind::GenerationFenced {
                    runtime: runtime.generation,
                    registry: registry_generation,
                },
            );
        }
        // Keep independent companion containment, but never let its failure
        // suppress polling/finalization of an already exited exact main owner.
        let companion_fault = if needs_companion_fence {
            self.kill_matrix_now(agent_id, slot).err()
        } else {
            None
        };
        if let Some(error) = &companion_fault {
            slot.event(
                runtime.generation,
                SupervisorEventKind::DriverFault(crate::runtime::bounded_message(
                    error.to_string(),
                )),
            );
        }
        let retrying_control = slot
            .pending_control
            .is_some_and(|pending| pending.applies_to(runtime));
        // Keep the current exact-exit ordering: a successful terminal poll
        // reaches durable cleanup without sending another control signal.
        let observation = match runtime.process.poll(self.config.driver_poll_batch) {
            Ok(observation) => observation,
            Err(error) => {
                // A failed probe is not evidence of exit and cannot suppress
                // an already-owned pending signal, including emergency Kill.
                if let Ok(Some(event)) = pending::apply(
                    agent_id,
                    runtime,
                    &mut slot.pending_control,
                    now,
                    self.config.stop_grace,
                ) {
                    slot.events.push(event);
                }
                return Err(driver_error(agent_id, error));
            }
        };
        self.push_logs(slot, observation.logs);
        if matches!(&observation.state, ProcessState::ExitedPendingLogs(_)) {
            runtime.healthy = false;
            if let Some(error) = companion_fault {
                return Err(error);
            }
            return Ok(RuntimeTickOutcome::Keep);
        }
        if let ProcessState::Exited(exit) = observation.state {
            // Persist the automatic-restart claim before the lifecycle/lease
            // exit finalization. If supervisord crashes between these durable
            // boundaries, recovery reuses the same pending attempt rather than
            // losing the restart intent after publishing Failed.
            let restart_fault = if !runtime.fenced
                && matches!(runtime.phase, RuntimePhase::Running)
                && slot.release_change.is_none()
                && !slot.restart_pending
                && !retrying_control
            {
                self.queue_automatic_restart_before_exit(agent_id, slot, runtime, now)
            } else {
                None
            };
            #[cfg(unix)]
            {
                runtime.pending_exit = Some(crate::process_exit_settlement::PendingExit {
                    expected: observed_record.lifecycle,
                    exit,
                    awaiting_health: matches!(runtime.phase, RuntimePhase::AwaitingHealth { .. }),
                    already_fenced: runtime.fenced,
                });
            }
            slot.observed_exit = Some(exit);
            slot.observed_exit_restart_fault = restart_fault.or(companion_fault);
            self.finalize_exit(agent_id, slot, runtime, exit, now)?;
            slot.pending_control = None;
            return Ok(RuntimeTickOutcome::Exited {
                restart_fault: slot.observed_exit_restart_fault.take(),
            });
        }
        if runtime.fenced {
            // Keep an already-owned emergency Kill across failures. Weaker
            // requests cannot apply to a fenced owner. Exact exits above still
            // finish cleanup before another signal is attempted.
            if matches!(runtime.phase, RuntimePhase::Stopping { deadline } if now >= deadline) {
                slot.pending_control = Some(pending::PendingControl::Kill {
                    spawn_generation: runtime.spawn_generation,
                });
            }
            if let Some(event) = pending::apply(
                agent_id,
                runtime,
                &mut slot.pending_control,
                now,
                self.config.stop_grace,
            )? {
                slot.events.push(event);
            }
            if let Some(error) = companion_fault {
                return Err(error);
            }
            return Ok(RuntimeTickOutcome::Keep);
        }
        if let Some(event) = pending::apply(
            agent_id,
            runtime,
            &mut slot.pending_control,
            now,
            self.config.stop_grace,
        )? {
            slot.events.push(event);
        }
        if retrying_control {
            // Retry/acknowledge termination before interpreting fresh health.
            return Ok(RuntimeTickOutcome::Keep);
        }
        let ProcessState::Running { healthy, drained } = observation.state else {
            unreachable!("exited state returned above")
        };
        if slot.restart_pending
            && slot.deferred_agent_action.is_none()
            && matches!(runtime.phase, RuntimePhase::Running)
        {
            return Ok(RuntimeTickOutcome::ResumeRestart);
        }
        runtime.healthy = healthy;
        match runtime.phase {
            RuntimePhase::AwaitingHealth { .. } if healthy => {
                let next = self.registry.compare_and_transition(
                    agent_id,
                    runtime.generation,
                    AgentLifecycle::Running,
                )?;
                runtime.generation = next.generation;
                runtime.phase = RuntimePhase::Running;
                slot.event(
                    next.generation,
                    SupervisorEventKind::Lifecycle(AgentLifecycle::Running),
                );
                slot.event(next.generation, SupervisorEventKind::Healthy);
                self.release_became_healthy(agent_id, slot, next.generation)?;
                // A queued replacement may still be waiting for its companion
                // to stop. Health from this original owner cannot complete the
                // replacement's durable claim or erase its eligibility bound.
                if !slot.restart_pending {
                    if let Err(error) = self.complete_exact_restart_replacement(agent_id, runtime) {
                        runtime.healthy = false;
                        return Err(error);
                    }
                    slot.restart_not_before = None;
                }
            }
            RuntimePhase::AwaitingHealth { deadline: limit } if now >= limit => {
                let stop_deadline = deadline(now, self.config.stop_grace)?;
                let next = self.registry.compare_and_transition(
                    agent_id,
                    runtime.generation,
                    AgentLifecycle::Failed,
                )?;
                runtime.generation = next.generation;
                slot.event(
                    next.generation,
                    SupervisorEventKind::Lifecycle(AgentLifecycle::Failed),
                );
                slot.pending_control = Some(pending::PendingControl::Stop {
                    spawn_generation: runtime.spawn_generation,
                    deadline: stop_deadline,
                });
                if let Some(event) = pending::apply(
                    agent_id,
                    runtime,
                    &mut slot.pending_control,
                    now,
                    self.config.stop_grace,
                )? {
                    slot.events.push(event);
                }
            }
            RuntimePhase::Draining { deadline: limit } if drained || now >= limit => {
                slot.pending_control = Some(pending::PendingControl::Stop {
                    spawn_generation: runtime.spawn_generation,
                    deadline: deadline(now, self.config.stop_grace)?,
                });
                if let Some(event) = pending::apply(
                    agent_id,
                    runtime,
                    &mut slot.pending_control,
                    now,
                    self.config.stop_grace,
                )? {
                    slot.events.push(event);
                }
            }
            RuntimePhase::Stopping { deadline: limit } if now >= limit => {
                runtime
                    .process
                    .kill()
                    .map_err(|error| driver_error(agent_id, error))?;
                runtime.phase = RuntimePhase::Killing;
                slot.event(runtime.generation, SupervisorEventKind::KillRequested);
            }
            RuntimePhase::Running
                if healthy
                    && slot.release_change.as_ref().is_some_and(|change| {
                        matches!(
                            change.phase,
                            crate::runtime::ReleaseChangePhase::TargetStarting
                                | crate::runtime::ReleaseChangePhase::AutomaticRollbackStarting
                        )
                    }) =>
            {
                // Recovery may adopt a process after it already crossed the
                // Starting -> Running lifecycle boundary but before the
                // release-state/transaction terminal writes completed. A
                // fresh exact health observation closes that crash cut.
                self.release_became_healthy(agent_id, slot, runtime.generation)?;
            }
            RuntimePhase::Running
                if healthy && !slot.restart_pending && slot.restart_not_before.is_some() =>
            {
                if let Err(error) = self.complete_exact_restart_replacement(agent_id, runtime) {
                    runtime.healthy = false;
                    return Err(error);
                }
                slot.restart_not_before = None;
            }
            RuntimePhase::AwaitingHealth { .. }
            | RuntimePhase::Running
            | RuntimePhase::Draining { .. }
            | RuntimePhase::Stopping { .. }
            | RuntimePhase::Killing => {}
        }
        Ok(RuntimeTickOutcome::Keep)
    }

    pub(super) fn finalize_exit(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &mut AgentRuntime<D::Process>,
        exit: crate::ProcessExit,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        let record = self.record(agent_id)?;
        let fenced = runtime.fenced || record.lifecycle.generation != runtime.generation;
        let lease = ProcessLease {
            schema_version: PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: agent_id.clone(),
            spawn_generation: runtime.spawn_generation,
            release_id: runtime.release_id.clone(),
            identity: runtime.identity.clone(),
        };
        let unpublished_launch = slot
            .exit_lease_removal
            .as_ref()
            .is_some_and(ProcessLeaseRemoval::is_unpublished_launch);
        let removal = slot
            .exit_lease_removal
            .get_or_insert_with(|| ProcessLeaseRemoval::new(record.layout.run_root(), &lease));
        let current_witness =
            process_exit_witness::read(record.layout.run_root()).map_err(exit_witness_fault)?;
        let witness = match current_witness {
            Some(witness)
                if witness.matches_lease(&lease)
                    && matches!(
                        witness.phase,
                        ProcessExitWitnessPhase::ExitObserved | ProcessExitWitnessPhase::Completed
                    ) =>
            {
                if witness.exit() != Some(exit)
                    || witness.observation_kind != Some(ProcessExitObservationKind::PolledExit)
                {
                    return Err(SupervisorError::CorruptLease(
                        "exact durable exit changed during cleanup replay".to_string(),
                    ));
                }
                process_exit_witness::observe(
                    record.layout.run_root(),
                    &lease,
                    ProcessExitObservationKind::PolledExit,
                    exit,
                    witness.cleanup.ok_or_else(|| {
                        SupervisorError::Invalid(
                            "exit witness has no cleanup observation".to_string(),
                        )
                    })?,
                )
                .map_err(exit_witness_fault)?
            }
            _ => {
                let publication = match crate::lease::read_lease(record.layout.run_root())? {
                    Some(actual) if actual == lease => {
                        process_exit_witness::LeasePublication::Published
                    }
                    Some(_) => {
                        return Err(SupervisorError::CorruptLease(
                            "active process lease identity changed".to_string(),
                        ));
                    }
                    None if removal.absence_is_owned() => {
                        process_exit_witness::LeasePublication::BoundOnly
                    }
                    None => {
                        return Err(SupervisorError::CorruptLease(
                            "active process lease is missing".to_string(),
                        ));
                    }
                };
                #[cfg(unix)]
                let published = matches!(
                    publication,
                    process_exit_witness::LeasePublication::Published
                );
                process_exit_witness::ensure_bound_owner(
                    record.layout.run_root(),
                    &lease,
                    publication,
                )
                .map_err(exit_witness_fault)?;
                let unbridged_cleanup = || -> Result<ExitCleanup, SupervisorError> {
                    let ordinary = exit_lifecycle_target(
                        runtime,
                        &record.lifecycle,
                        matches!(runtime.phase, RuntimePhase::AwaitingHealth { .. }),
                        runtime.fenced,
                    )?;
                    // The retained failed-publication witness is a launch
                    // settlement, separate from an ordinary fenced exit. It
                    // cannot authorize any other owner or lifecycle generation.
                    let lifecycle = if unpublished_launch
                        && record.lifecycle.generation == runtime.generation
                        && record.lifecycle.lifecycle == AgentLifecycle::Starting
                    {
                        Some(AgentLifecycle::Failed)
                    } else {
                        ordinary
                    };
                    Ok(ExitCleanup {
                        generation: record.lifecycle.generation,
                        lifecycle,
                    })
                };
                #[cfg(unix)]
                {
                    if !unpublished_launch && published {
                        let observation = self.prepare_owned_exit(agent_id, runtime)?;
                        let cleanup = ExitCleanup {
                            generation: observation.expected.generation,
                            lifecycle: (observation.expected != observation.settled)
                                .then_some(observation.settled.lifecycle),
                        };
                        process_exit_witness::observe_bridged(
                            record.layout.run_root(),
                            &lease,
                            ProcessExitObservationKind::PolledExit,
                            exit,
                            cleanup,
                            observation.bridge(),
                        )
                        .map_err(exit_witness_fault)?
                    } else {
                        process_exit_witness::observe(
                            record.layout.run_root(),
                            &lease,
                            ProcessExitObservationKind::PolledExit,
                            exit,
                            unbridged_cleanup()?,
                        )
                        .map_err(exit_witness_fault)?
                    }
                }
                #[cfg(not(unix))]
                {
                    process_exit_witness::observe(
                        record.layout.run_root(),
                        &lease,
                        ProcessExitObservationKind::PolledExit,
                        exit,
                        unbridged_cleanup()?,
                    )
                    .map_err(exit_witness_fault)?
                }
            }
        };
        #[cfg(unix)]
        let proof = self.acknowledge_exit_bridge(agent_id, &witness)?;
        #[cfg(unix)]
        if let Some(proof) = proof.as_ref() {
            crate::observed_exit_witness::remove_observed_lease(proof)?;
        }
        removal.remember_durable_exit();
        removal.finish(record.layout.run_root(), &lease)?;
        let generation = self.apply_exit_cleanup(agent_id, slot, &witness)?;
        #[cfg(unix)]
        if let Some(proof) = proof.as_ref() {
            self.complete_exit_bridge(agent_id, proof)?;
        }
        process_exit_witness::complete(record.layout.run_root(), &lease)
            .map_err(exit_witness_fault)?;
        #[cfg(unix)]
        self.retire_completed_exit_launch(agent_id)?;
        self.finish_exact_restart_exit(agent_id, slot, runtime, now)?;
        // Use the original complete pre-state after a publication retry, not
        // the successor just committed by this same cleanup operation.
        let observed_generation = witness
            .observed_exit_bridge
            .as_ref()
            .map_or(record.lifecycle.generation, |bridge| {
                bridge.expected.generation
            });
        let observed_fenced = witness
            .observed_exit_bridge
            .as_ref()
            .map_or(fenced, |bridge| {
                bridge.already_fenced || bridge.expected.generation != bridge.runtime_generation
            });
        if !runtime.fenced && observed_fenced {
            slot.event(
                runtime.generation,
                SupervisorEventKind::GenerationFenced {
                    runtime: runtime.generation,
                    registry: observed_generation,
                },
            );
        }
        let exit_generation = if witness.observed_exit_bridge.is_some() && observed_fenced {
            runtime.generation
        } else {
            generation
        };
        slot.event(exit_generation, SupervisorEventKind::Exited(exit));
        slot.observed_exit = None;
        slot.exit_lease_removal = None;
        #[cfg(unix)]
        {
            runtime.pending_exit = None;
        }
        Ok(())
    }

    pub(super) fn push_logs(&self, slot: &mut AgentSlot<D::Process>, logs: Vec<ProcessLog>) {
        for mut log in logs.into_iter().take(self.config.driver_poll_batch) {
            log.bytes.truncate(self.config.max_log_bytes);
            slot.logs.push(log);
        }
    }
}

#[cfg(test)]
#[path = "exit_finalization_tests.rs"]
mod exit_finalization_tests;

#[cfg(test)]
#[path = "fenced_termination_tests.rs"]
mod fenced_termination_tests;

/// Project the captured exact pre-state at the existing finalization boundary.
/// Both production paths use this target before publishing a new exit witness.
pub(crate) fn exit_lifecycle_target<P>(
    runtime: &AgentRuntime<P>,
    expected: &codex_hepta_fleet::AgentLifecycleState,
    awaiting_health: bool,
    already_fenced: bool,
) -> Result<Option<AgentLifecycle>, SupervisorError> {
    if awaiting_health != matches!(runtime.phase, RuntimePhase::AwaitingHealth { .. }) {
        return Err(SupervisorError::CorruptLease(
            "observed exit phase differs from its retained runtime".to_owned(),
        ));
    }
    #[cfg(feature = "hia-native")]
    {
        use crate::lifecycle_transition::Lifecycle;
        use crate::lifecycle_transition::Phase;
        use crate::lifecycle_transition::Request;
        use crate::lifecycle_transition::Stage;

        let plan = crate::lifecycle_transition::transition(Request {
            stage: Stage::Finalize,
            phase: Phase::from(&runtime.phase),
            runtime_generation: runtime.generation,
            registry_generation: expected.generation,
            fenced: already_fenced,
            registry_lifecycle: Lifecycle::from(expected.lifecycle),
            ..Request::default()
        })?;
        Ok(plan.exit_lifecycle)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        if already_fenced || expected.generation != runtime.generation {
            return Ok(None);
        }
        Ok(match expected.lifecycle {
            AgentLifecycle::Starting if awaiting_health => Some(AgentLifecycle::Failed),
            AgentLifecycle::Starting => Some(AgentLifecycle::Stopped),
            AgentLifecycle::Running => Some(AgentLifecycle::Failed),
            AgentLifecycle::Draining | AgentLifecycle::Failed => Some(AgentLifecycle::Stopped),
            AgentLifecycle::Stopped => None,
        })
    }
}
