//! Qualification-only full-run snapshot transactions for the original coordinator.
//! This format remains separate from the production Codex effect decision frontier:
//! it is not an authority service or a production instance allocator.

use super::*;
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Snapshot {
    composition: RuntimeComposition,
    runs: BTreeMap<String, RunRecord>,
    accepting_runs: bool,
    admission_sequence: u64,
    instances: Option<instance::InstanceBook>,
}

#[derive(Debug, serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Document {
    schema: u32,
    sequence: u64,
    snapshot: Snapshot,
    checksum: String,
}

#[derive(Debug)]
pub(super) struct LifecycleJournal {
    path: PathBuf,
    _lock: File,
    sequence: u64,
    committed: Option<Snapshot>,
    pub(super) poisoned: bool,
    #[cfg(test)]
    fail_before_publish: bool,
    #[cfg(test)]
    fail_after_publish: bool,
}

#[derive(Clone, Copy)]
enum RecoveryFault {
    None,
    BeforePublish,
    AfterPublish,
}

impl AgentRunCoordinator {
    /// Qualification-only constructor for the original coordinator's actual
    /// mutation path. It grants no authority and is not wired into startup.
    pub(crate) fn open_journaled(
        composition: RuntimeComposition,
        path: &Path,
        mode: JournalOpenMode,
    ) -> Result<Self, AgentRunError> {
        Self::open_journaled_with_instances(composition, path, mode, instance::InstanceMode::Legacy)
    }

    pub(super) fn open_journaled_with_instances(
        composition: RuntimeComposition,
        path: &Path,
        mode: JournalOpenMode,
        instance_mode: instance::InstanceMode,
    ) -> Result<Self, AgentRunError> {
        Self::open_journaled_with_recovery_fault(
            composition,
            path,
            mode,
            instance_mode,
            RecoveryFault::None,
        )
    }

    fn open_journaled_with_recovery_fault(
        composition: RuntimeComposition,
        path: &Path,
        mode: JournalOpenMode,
        instance_mode: instance::InstanceMode,
        fault: RecoveryFault,
    ) -> Result<Self, AgentRunError> {
        let mut owner = Self::compose_runtime(composition)?;
        let (mut journal, stored) = LifecycleJournal::open(path, mode)?;
        if let Some(snapshot) = stored {
            if snapshot.composition != owner.composition {
                return Err(AgentRunError::PersistenceUnavailable);
            }
            validate_stored(&snapshot)?;
            owner.runs = snapshot.runs;
            owner.accepting_runs = snapshot.accepting_runs;
            owner.admission_sequence = snapshot.admission_sequence;
            owner.instances = snapshot.instances;
            owner.check_instance_mode(instance_mode)?;
            if let Some(book) = &mut owner.instances {
                book.advance_activation()?;
            }
        } else {
            owner.initialize_instances(instance_mode)?;
            journal.commit(owner.snapshot())?;
        }
        match fault {
            RecoveryFault::None => {}
            RecoveryFault::BeforePublish => journal.fail_before_publish = true,
            RecoveryFault::AfterPublish => journal.fail_after_publish = true,
        }
        owner.journal = Some(journal);
        // Preserve pre-dispatch states. Possible dispatch is never replayable;
        // persist that recovery transition before returning the owner.
        owner.mark_unresolved_indeterminate("coordinator_reopened")?;
        Ok(owner)
    }

    fn snapshot(&self) -> Snapshot {
        Snapshot {
            composition: self.composition.clone(),
            runs: self.runs.clone(),
            accepting_runs: self.accepting_runs,
            admission_sequence: self.admission_sequence,
            instances: self.instances.clone(),
        }
    }

    /// Plan with the existing state machine, persist, then install. No second
    /// FSM or mutable authority is introduced by the persistence adapter.
    pub(super) fn transact<T>(
        &mut self,
        operation: impl FnOnce(&mut Self) -> Result<T, AgentRunError>,
    ) -> Result<T, AgentRunError> {
        if self
            .journal
            .as_ref()
            .is_some_and(|journal| journal.poisoned)
        {
            return Err(AgentRunError::PersistenceUnavailable);
        }
        let mut staged = Self {
            composition: self.composition.clone(),
            runs: self.runs.clone(),
            accepting_runs: self.accepting_runs,
            max_active_runs: self.max_active_runs,
            admission_sequence: self.admission_sequence,
            effects: None,
            effect_path: None,
            journal: None,
            instances: self.instances.clone(),
            instance_permit: None,
        };
        let result = operation(&mut staged)?;
        let next = staged.snapshot();
        validate_stored(&next)?;
        if self
            .journal
            .as_ref()
            .and_then(|journal| journal.committed.as_ref())
            != Some(&next)
        {
            let journal = self
                .journal
                .as_mut()
                .ok_or(AgentRunError::PersistenceUnavailable)?;
            if let Err(error) = journal.commit(next) {
                // Any failed commit is closed until reopen, including a lost
                // acknowledgement after rename. Never retry from stale memory.
                journal.poisoned = true;
                self.accepting_runs = false;
                return Err(error);
            }
            self.runs = staged.runs;
            self.accepting_runs = staged.accepting_runs;
            self.admission_sequence = staged.admission_sequence;
            self.instances = staged.instances;
        }
        Ok(result)
    }
}

fn validate_stored(snapshot: &Snapshot) -> Result<(), AgentRunError> {
    if snapshot.runs.len() > MAX_RETAINED_RUNS
        || snapshot
            .runs
            .values()
            .filter(|record| !record.phase.closed())
            .count()
            > snapshot.composition.max_active_runs
    {
        return Err(AgentRunError::PersistenceUnavailable);
    }
    if let Some(book) = &snapshot.instances {
        book.validate(&snapshot.runs, snapshot.admission_sequence)?;
    }
    let mut incarnations = std::collections::BTreeSet::new();
    for (key, record) in &snapshot.runs {
        if record.incarnation > snapshot.admission_sequence
            || !incarnations.insert(record.incarnation)
        {
            return Err(AgentRunError::PersistenceUnavailable);
        }
        validate_record(key, record)?;
    }
    Ok(())
}

pub(super) fn validate_record(key: &str, record: &RunRecord) -> Result<(), AgentRunError> {
    validate_snapshot_fields(&record.snapshot)?;
    // This qualification snapshot format cannot manufacture an effect-owner decision.
    if record.pre_effect_aborted {
        return Err(AgentRunError::PersistenceUnavailable);
    }
    if key != record.snapshot.run_id || record.incarnation == 0 || record.revision == 0 {
        return Err(AgentRunError::PersistenceUnavailable);
    }
    if (record.phase == RunPhase::Admitted
        && (record.context_digest.is_some() || record.revision != 1))
        || (matches!(
            record.phase,
            RunPhase::Admitted | RunPhase::ContextAttached | RunPhase::Dispatched
        ) && record.cancel_reason.is_some())
        || (record.phase == RunPhase::Cancelling && record.cancel_reason.is_none())
        || (record.phase == RunPhase::Cancelled
            && record.context_digest.is_none()
            && record.cancel_reason.is_none())
        || record.cancel_ack_deadline_ms == Some(0)
    {
        return Err(AgentRunError::PersistenceUnavailable);
    }
    match (&record.context_digest, &record.compilation_receipt_digest) {
        (Some(context), Some(compilation)) => {
            validate_digest(context, "context")?;
            validate_digest(compilation, "compilation receipt")?;
        }
        (None, None) if matches!(record.phase, RunPhase::Admitted | RunPhase::Cancelled) => {}
        _ => return Err(AgentRunError::PersistenceUnavailable),
    }
    if let Some(reason) = &record.cancel_reason {
        validate_cancel_reason(reason)?;
    }
    if record.cancel_ack_deadline_ms.is_some() != (record.phase == RunPhase::Cancelling) {
        return Err(AgentRunError::PersistenceUnavailable);
    }

    Ok(())
}

#[path = "lane_b_journal_file.rs"]
mod file;

#[cfg(test)]
#[path = "lane_b_journal_tests.rs"]
mod tests;
