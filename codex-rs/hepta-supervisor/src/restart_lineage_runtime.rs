//! Reconcile one canonical restart with its exact process lineage.
//!
//! The canonical budget owns attempts and eligibility. Process, launch and exit
//! owners remain authoritative; lineage does not infer a child from a pathname.

use crate::ProcessDriver;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::control::pending;
use crate::control_intent;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::read_lease;
use crate::process_exit_witness;
use crate::restart_budget::RestartBudgetError;
use crate::restart_budget::RestartClaim;
use crate::restart_lineage;
use crate::restart_lineage::RestartLineageError;
use crate::restart_lineage::RestartProcessWitness;
use crate::restart_lineage::RestartRecoveryRole;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::RuntimePhase;
use crate::runtime::bounded_message;
use crate::runtime::deadline;
use codex_hepta_contracts::AgentId;
use std::time::Instant;

pub(crate) fn process_witness<P>(
    runtime: &AgentRuntime<P>,
) -> Result<RestartProcessWitness, SupervisorError> {
    RestartProcessWitness::new(
        runtime.spawn_generation,
        runtime.identity.clone(),
        runtime.release_id.clone(),
    )
    .map_err(lineage_error)
}

pub(crate) fn lineage_error(error: RestartLineageError) -> SupervisorError {
    SupervisorError::Invalid(error.to_string())
}

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn reconcile_restart_lineage(
        &self,
        agent_id: &AgentId,
        claim: &RestartClaim,
        runtime: Option<&AgentRuntime<D::Process>>,
    ) -> Result<RestartRecoveryRole, SupervisorError> {
        let record = self.record(agent_id)?;
        let lease_present = read_lease(record.layout.run_root())?.is_some();
        if runtime.is_none() {
            if lease_present {
                return Err(SupervisorError::UnresolvedLease(agent_id.clone()));
            }
            // Keep the current exact exit/launch gates before the lineage's
            // legacy absent-owner transition. A missing lease alone is no proof.
            process_exit_witness::ensure_startable(record.layout.run_root(), agent_id)
                .map_err(crate::process_exit_recovery::fault)?;
            #[cfg(unix)]
            {
                crate::process_launch_witness::check_startable(record.layout.run_root(), agent_id)?;
                crate::observed_exit_witness::check_startable(record.layout.run_root(), agent_id)?;
            }
            if let Some(predecessor) = restart_lineage::unobserved_predecessor(
                record.layout.run_root(),
                agent_id,
                claim.window_started_unix_ms,
                claim.attempt,
            )
            .map_err(lineage_error)?
            {
                let lease = ProcessLease {
                    schema_version: PROCESS_LEASE_SCHEMA_VERSION,
                    agent_id: agent_id.clone(),
                    spawn_generation: predecessor.spawn_generation,
                    release_id: predecessor.release_id,
                    identity: predecessor.identity,
                };
                let exit = process_exit_witness::read(record.layout.run_root())
                    .map_err(crate::process_exit_recovery::fault)?;
                if !exit.is_some_and(|exit| {
                    exit.matches_lease(&lease)
                        && matches!(
                            exit.phase,
                            process_exit_witness::ProcessExitWitnessPhase::Completed
                        )
                }) {
                    return Err(SupervisorError::Invalid(
                        "absent restart predecessor has no exact completed exit proof".to_string(),
                    ));
                }
            }
        }
        let current = runtime.map(process_witness).transpose()?;
        restart_lineage::reconcile_pending(
            record.layout.run_root(),
            agent_id,
            claim.window_started_unix_ms,
            claim.attempt,
            current.as_ref(),
            lease_present,
        )
        .map_err(lineage_error)
    }

    pub(crate) fn retire_restart_lineage_without_claim(
        &self,
        agent_id: &AgentId,
    ) -> Result<(), SupervisorError> {
        let record = self.record(agent_id)?;
        let pending = crate::restart_budget::recover_restart_budget(
            record.layout.run_root(),
            self.config.restart_max_attempts,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        .and_then(|budget| budget.pending);
        if pending.is_none() {
            restart_lineage::cancel_if_budget_absent(record.layout.run_root(), agent_id)
                .map_err(lineage_error)?;
        }
        Ok(())
    }

    pub(crate) fn recover_restart_budget(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
    ) -> Result<Option<SupervisorError>, SupervisorError> {
        let record = self.record(agent_id)?;
        if control_intent::cancel_restart_if_unresolved(record.layout.run_root(), agent_id)
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        {
            slot.restart_pending = false;
            slot.restart_not_before = None;
            if let Err(error) =
                restart_lineage::cancel(record.layout.run_root(), agent_id).map_err(lineage_error)
            {
                if slot.runtime.is_none() {
                    return Err(error);
                }
                self.contain_restart_lineage_fault(agent_id, slot, now, &error);
                return Ok(Some(error));
            }
            if slot.runtime.is_none()
                && matches!(
                    record.lifecycle.lifecycle,
                    codex_hepta_fleet::AgentLifecycle::Stopped
                        | codex_hepta_fleet::AgentLifecycle::Failed
                )
                && read_lease(record.layout.run_root())?.is_none()
            {
                process_exit_witness::ensure_startable(record.layout.run_root(), agent_id)
                    .map_err(crate::process_exit_recovery::fault)?;
                #[cfg(unix)]
                crate::process_launch_witness::check_startable(record.layout.run_root(), agent_id)?;
                control_intent::reconcile_absent(
                    record.layout.run_root(),
                    agent_id,
                    record.lifecycle.lifecycle,
                )
                .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
            }
            return Ok(None);
        }
        // Preserve the current canonical validation boundary. An unreadable
        // canonical budget is not downgraded into a successful recovery.
        let budget = crate::restart_budget::recover_restart_budget(
            record.layout.run_root(),
            self.config.restart_max_attempts,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        if let Some(budget) = budget.as_ref() {
            slot.restart_attempt = budget.attempts;
        }
        let result = if let Some(claim) = budget.and_then(|budget| budget.pending) {
            self.reconcile_restart_lineage(agent_id, &claim, slot.runtime.as_ref())
                .and_then(|role| {
                    match role {
                        RestartRecoveryRole::PredecessorOwned
                            if slot.runtime.as_ref().is_some_and(|runtime| runtime.fenced) =>
                        {
                            // A rejected predecessor cannot authorize a later
                            // replacement merely because containment succeeds.
                            crate::restart_budget::cancel_restart(record.layout.run_root())
                                .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
                            restart_lineage::cancel(record.layout.run_root(), agent_id)
                                .map_err(lineage_error)?;
                            slot.restart_pending = false;
                            slot.restart_not_before = None;
                        }
                        RestartRecoveryRole::PredecessorOwned
                        | RestartRecoveryRole::ReplacementPending => {
                            slot.restart_pending = true;
                            slot.restart_not_before = Some(deadline(now, claim.backoff)?);
                        }
                        RestartRecoveryRole::ReplacementStarted => {
                            slot.restart_pending = false;
                            slot.restart_not_before = Some(deadline(now, claim.backoff)?);
                        }
                        RestartRecoveryRole::Completed => {
                            crate::restart_budget::complete_restart(record.layout.run_root())
                                .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
                            slot.restart_pending = false;
                            slot.restart_not_before = None;
                        }
                        RestartRecoveryRole::Cancelled => {
                            crate::restart_budget::cancel_restart(record.layout.run_root())
                                .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
                            slot.restart_pending = false;
                            slot.restart_not_before = None;
                        }
                    }
                    Ok(())
                })
        } else {
            slot.restart_pending = false;
            slot.restart_not_before = None;
            restart_lineage::cancel_if_budget_absent(record.layout.run_root(), agent_id)
                .map_err(lineage_error)
        };
        if let Err(error) = result {
            if slot.runtime.is_none() {
                return Err(error);
            }
            slot.restart_pending = false;
            slot.restart_not_before = None;
            self.contain_restart_lineage_fault(agent_id, slot, now, &error);
            return Ok(Some(error));
        }
        Ok(None)
    }

    pub(crate) fn contain_restart_lineage_fault(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        now: Instant,
        error: &SupervisorError,
    ) {
        let Some(runtime) = slot.runtime.as_mut() else {
            return;
        };
        let generation = runtime.generation;
        // Keep the exact acquired owner. An unacknowledged Kill changes no
        // phase and remains retryable even if the next process poll also fails.
        runtime.healthy = false;
        runtime.fenced = true;
        slot.pending_control = if matches!(runtime.phase, RuntimePhase::Killing) {
            None
        } else {
            Some(pending::PendingControl::Kill {
                spawn_generation: runtime.spawn_generation,
            })
        };
        if let Err(signal) = pending::apply_to_slot(agent_id, slot, now, self.config.stop_grace) {
            slot.event(
                generation,
                SupervisorEventKind::DriverFault(bounded_message(signal.to_string())),
            );
        }
        slot.event(
            generation,
            SupervisorEventKind::DriverFault(bounded_message(error.to_string())),
        );
    }

    pub(crate) fn complete_exact_restart_replacement(
        &self,
        agent_id: &AgentId,
        runtime: &AgentRuntime<D::Process>,
    ) -> Result<(), SupervisorError> {
        let record = self.record(agent_id)?;
        if control_intent::cancel_restart_if_unresolved(record.layout.run_root(), agent_id)
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        {
            restart_lineage::cancel(record.layout.run_root(), agent_id).map_err(lineage_error)?;
            return Err(SupervisorError::Invalid(
                "an unresolved Stop/Kill intent cannot complete a healthy restart".to_string(),
            ));
        }
        let pending = crate::restart_budget::recover_restart_budget(
            record.layout.run_root(),
            self.config.restart_max_attempts,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        .and_then(|budget| budget.pending);
        if let Some(claim) = pending {
            let replacement = process_witness(runtime)?;
            let role = self.reconcile_restart_lineage(agent_id, &claim, Some(runtime))?;
            if !matches!(
                role,
                RestartRecoveryRole::ReplacementStarted | RestartRecoveryRole::Completed
            ) {
                return Err(SupervisorError::Invalid(
                    "a restart predecessor cannot complete its replacement".to_string(),
                ));
            }
            restart_lineage::complete(record.layout.run_root(), agent_id, &replacement)
                .map_err(lineage_error)?;
        }
        crate::restart_budget::complete_restart(record.layout.run_root())
            .map_err(|error| SupervisorError::Invalid(error.to_string()))
    }

    pub(crate) fn finish_exact_restart_exit(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &AgentRuntime<D::Process>,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        let record = self.record(agent_id)?;
        if control_intent::cancel_restart_if_unresolved(record.layout.run_root(), agent_id)
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        {
            restart_lineage::cancel(record.layout.run_root(), agent_id).map_err(lineage_error)?;
            slot.restart_pending = false;
            slot.restart_not_before = None;
            return Ok(());
        }
        let pending = crate::restart_budget::recover_restart_budget(
            record.layout.run_root(),
            self.config.restart_max_attempts,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        .and_then(|budget| budget.pending);
        let Some(claim) = pending else {
            restart_lineage::cancel_if_budget_absent(record.layout.run_root(), agent_id)
                .map_err(lineage_error)?;
            return Ok(());
        };
        let process = process_witness(runtime)?;
        let role = restart_lineage::observe_exact_process_exit(
            record.layout.run_root(),
            agent_id,
            claim.window_started_unix_ms,
            claim.attempt,
            &process,
        )
        .map_err(lineage_error)?;
        slot.restart_attempt = claim.attempt;
        match role {
            restart_lineage::RestartExitRole::PredecessorExited if !runtime.fenced => {
                slot.restart_pending = true;
                if slot.restart_not_before.is_none() {
                    slot.restart_not_before = Some(deadline(now, claim.backoff)?);
                }
            }
            restart_lineage::RestartExitRole::ReplacementExited => {
                crate::restart_budget::complete_restart(record.layout.run_root())
                    .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
                slot.restart_pending = false;
                slot.restart_not_before = None;
            }
            restart_lineage::RestartExitRole::PredecessorExited
            | restart_lineage::RestartExitRole::Cancelled => {
                crate::restart_budget::cancel_restart(record.layout.run_root())
                    .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
                restart_lineage::cancel(record.layout.run_root(), agent_id)
                    .map_err(lineage_error)?;
                slot.restart_pending = false;
                slot.restart_not_before = None;
            }
        }
        Ok(())
    }

    pub(crate) fn finish_owned_restart_completion(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        let Some(pending) = slot.owned_restart_completion.as_ref() else {
            return Ok(());
        };
        let runtime = slot.runtime.as_ref().ok_or_else(|| {
            SupervisorError::Invalid("restart completion lost its owned child".to_owned())
        })?;
        let exact_owner = ProcessLease {
            schema_version: PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: agent_id.clone(),
            spawn_generation: runtime.spawn_generation,
            release_id: runtime.release_id.clone(),
            identity: runtime.identity.clone(),
        };
        let record = self.record(agent_id)?;
        let current = crate::restart_journal::read_main_restart_budget(record.layout.run_root())?
            .ok_or_else(|| {
            SupervisorError::Invalid("restart completion lost its canonical claim".to_owned())
        })?;
        if pending.lease != exact_owner
            || pending.attempt != slot.restart_attempt
            || current.attempts != pending.attempt
            || current.window_started_unix_ms != pending.window_started_unix_ms
        {
            return Err(SupervisorError::Invalid(
                "restart completion differs from its exact owner or canonical operation".to_owned(),
            ));
        }
        let lineage = (|| {
            let replacement = process_witness(runtime)?;
            restart_lineage::bind_replacement(
                record.layout.run_root(),
                agent_id,
                pending.window_started_unix_ms,
                pending.attempt,
                replacement.clone(),
            )
            .map_err(lineage_error)?;
            restart_lineage::complete(record.layout.run_root(), agent_id, &replacement)
                .map_err(lineage_error)
        })();
        if let Err(error) = lineage.as_ref() {
            slot.event(
                record.lifecycle.generation,
                SupervisorEventKind::DriverFault(bounded_message(error.to_string())),
            );
        }
        // The current exact returned-owner witness independently consumes this
        // attempt. A new sidecar error cannot keep it eligible for another spawn.
        // Retain the owner and canonical ACK marker if the canonical ACK fails.
        crate::restart_budget::complete_restart(record.layout.run_root())
            .map_err(|persist| SupervisorError::Invalid(persist.to_string()))?;
        slot.owned_restart_completion = None;
        slot.restart_pending = false;
        slot.restart_not_before = None;
        lineage
    }

    pub(crate) fn queue_automatic_restart_before_exit(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        runtime: &AgentRuntime<D::Process>,
        now: Instant,
    ) -> Option<SupervisorError> {
        let record = match self.record(agent_id) {
            Ok(record) => record,
            Err(error) => return Some(error),
        };
        match control_intent::cancel_restart_if_unresolved(record.layout.run_root(), agent_id) {
            Ok(true) => {
                slot.restart_pending = false;
                slot.restart_not_before = None;
                return restart_lineage::cancel(record.layout.run_root(), agent_id)
                    .map_err(lineage_error)
                    .err();
            }
            Ok(false) => {}
            Err(error) => return Some(SupervisorError::Invalid(error.to_string())),
        }
        if let Err(error) = self.retire_restart_lineage_without_claim(agent_id) {
            return Some(error);
        }
        match crate::restart_budget::claim_restart(
            record.layout.run_root(),
            self.config.restart_max_attempts,
            self.config.restart_window,
            self.config.restart_backoff_base,
        ) {
            Ok(claim) => {
                let predecessor = match process_witness(runtime) {
                    Ok(witness) => witness,
                    Err(error) => return Some(error),
                };
                if let Err(error) = restart_lineage::begin(
                    record.layout.run_root(),
                    agent_id,
                    claim.window_started_unix_ms,
                    claim.attempt,
                    Some(predecessor),
                ) {
                    return Some(lineage_error(error));
                }
                slot.restart_attempt = claim.attempt;
                slot.restart_not_before = match deadline(now, claim.backoff) {
                    Ok(value) => Some(value),
                    Err(error) => return Some(error),
                };
                slot.restart_pending = true;
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::RestartQueued,
                );
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::AutomaticRestartQueued {
                        attempt: claim.attempt,
                    },
                );
                None
            }
            Err(RestartBudgetError::Exhausted) => {
                slot.restart_pending = false;
                slot.restart_not_before = None;
                slot.restart_attempt = self.config.restart_max_attempts;
                slot.restart_exhausted = true;
                slot.event(
                    record.lifecycle.generation,
                    SupervisorEventKind::AutomaticRestartBudgetExhausted {
                        attempts: self.config.restart_max_attempts,
                    },
                );
                Some(SupervisorError::RestartBudgetExhausted(agent_id.clone()))
            }
            Err(error) => {
                slot.restart_pending = false;
                slot.restart_not_before = None;
                Some(SupervisorError::Invalid(error.to_string()))
            }
        }
    }
}
