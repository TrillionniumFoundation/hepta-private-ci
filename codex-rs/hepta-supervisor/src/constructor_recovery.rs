//! Durable recovery failure denies mutation without discarding exact owners.
//! Only a fresh constructor may clear this local denial after evidence repair.

use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentRecord;

use crate::ProcessDriver;
use crate::Supervisor;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::runtime::AgentSlot;
use crate::runtime::bounded_message;

fn note_fault<P>(
    slot: &mut AgentSlot<P>,
    faults: &mut Vec<SupervisorError>,
    error: SupervisorError,
) {
    slot.recovery_blocker
        .get_or_insert_with(|| bounded_message(error.to_string()));
    faults.push(error);
}

impl<D: ProcessDriver> Supervisor<D> {
    pub(super) fn ensure_constructor_recovery_unblocked(
        &self,
        agent_id: &AgentId,
    ) -> Result<(), SupervisorError> {
        let slot = self
            .slots
            .get(agent_id)
            .ok_or_else(|| SupervisorError::UnknownAgent(agent_id.clone()))?;
        if let Some(reason) = &slot.recovery_blocker {
            return Err(SupervisorError::Invalid(format!(
                "agent {agent_id} requires fresh durable recovery before mutation: {reason}"
            )));
        }
        Ok(())
    }

    pub(super) fn recover_constructor_slot(
        &mut self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        now: Instant,
    ) -> Vec<SupervisorError> {
        let root = record.layout.run_root();
        let mut faults = Vec::new();
        // Decode each independent safety record before any semantic replay.
        // A broken codec must not hide another fault or skip owner acquisition.
        for result in [
            crate::restart_budget::recover_restart_budget(root, self.config.restart_max_attempts)
                .map(|_| ())
                .map_err(|error| SupervisorError::Invalid(error.to_string())),
            crate::restart_journal::read_restart_journal(root).and_then(|journal| {
                if let Some(journal) = journal
                    && journal.agent_id != *agent_id
                {
                    return Err(SupervisorError::CorruptLease(format!(
                        "restart budget journal belongs to {} instead of {agent_id}",
                        journal.agent_id
                    )));
                }
                Ok(())
            }),
            crate::release_transaction::read_release_transaction(root)
                .map_err(|error| SupervisorError::Invalid(error.to_string()))
                .and_then(|transaction| {
                    if transaction.is_some_and(|value| value.agent_id != agent_id.to_string()) {
                        return Err(SupervisorError::Invalid(
                            "release transaction agent binding mismatch".to_string(),
                        ));
                    }
                    Ok(())
                }),
            crate::signed_intent::read_intent(root)
                .map_err(|error| SupervisorError::Invalid(error.to_string()))
                .and_then(|intent| {
                    if intent.is_some_and(|value| value.agent_id != agent_id.to_string()) {
                        return Err(SupervisorError::Invalid(
                            "signed supervisor intent agent binding mismatch".to_string(),
                        ));
                    }
                    Ok(())
                }),
            crate::signed_intent::read_recovery_directive(root)
                .map(|_| ())
                .map_err(|error| SupervisorError::Invalid(error.to_string())),
            self.restore_release_state(agent_id, slot, record),
        ] {
            if let Err(error) = result {
                note_fault(slot, &mut faults, error);
            }
        }
        let clean_lease_cut = crate::lease::read_lease(root).is_ok_and(|lease| lease.is_none())
            && crate::lease::read_matrix_lease(record.layout.matrixd_process_lease())
                .is_ok_and(|lease| lease.is_none());
        // A denied slot can still acquire each exact lease owner for containment;
        // acquisition itself never clears denial or replays a release transition.
        let process_fault = self.recover_slot(agent_id, slot, record, now).err();
        let clean_recovery_cut = clean_lease_cut && process_fault.is_none();
        if let Some(error) = process_fault {
            faults.push(error);
        }
        if slot.recovery_blocker.is_none() {
            let restored = (|| {
                self.recover_restart_budget(agent_id, slot, now)?;
                self.recover_release_transaction(agent_id, slot, now)?;
                self.recover_signed_intent(agent_id, slot, record, clean_recovery_cut)
            })();
            if let Err(error) = restored {
                note_fault(slot, &mut faults, error);
            }
        }
        if slot.recovery_blocker.is_none() {
            return faults;
        }
        slot.pending_control = None;
        slot.deferred_agent_action = None;
        slot.restart_pending = false;
        slot.restart_not_before = None;
        slot.matrix.restart_after_exit = false;
        slot.matrix.retry_at = None;
        // Pre-denied adoption already attempted containment. Later hydration
        // faults contain the companion first, and cannot skip the main on error.
        if slot
            .matrix
            .runtime
            .as_ref()
            .is_some_and(|runtime| !runtime.fenced)
            && let Err(error) = self.kill_matrix_now(agent_id, slot)
        {
            faults.push(error);
        }
        if let Some(runtime) = slot.runtime.as_mut() {
            runtime.healthy = false;
            if !runtime.fenced {
                runtime.fenced = true;
                match crate::control::kill_fenced_runtime(agent_id, runtime) {
                    Ok(Some(event)) => slot.events.push(event),
                    Ok(None) => {}
                    Err(error) => faults.push(error),
                }
            }
        }
        if let Some(reason) = &slot.recovery_blocker {
            slot.matrix.degraded = true;
            slot.matrix.last_error = Some(reason.clone());
            slot.event(
                record.lifecycle.generation,
                SupervisorEventKind::DriverFault(reason.clone()),
            );
        }
        faults
    }
}
