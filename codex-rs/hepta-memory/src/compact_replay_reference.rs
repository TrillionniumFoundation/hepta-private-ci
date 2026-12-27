//! Frozen complete original methods from the actual 4ad source.
//! Only method names/visibility and the internal replay call differ.

use super::super::*;

impl CompactPersistenceJournal {
    pub(super) fn reopen_reference(
        snapshot: CompactPersistenceSnapshot,
    ) -> Result<Self, CompactPersistenceError> {
        if snapshot.schema_version != COMPACT_PERSISTENCE_SCHEMA_VERSION
            || snapshot.namespace != COMPACT_PERSISTENCE_NAMESPACE
        {
            return Err(corrupt("snapshot schema or namespace mismatch"));
        }
        let mut journal = Self::new(snapshot.fence)?;
        for entry in snapshot.entries {
            journal.replay_reference(entry)?;
        }
        if journal.head_sha256 != snapshot.head_sha256 {
            return Err(corrupt("snapshot head digest mismatch"));
        }
        Ok(journal)
    }

    pub(super) fn replay_reference(
        &mut self,
        entry: CompactPersistenceEvent,
    ) -> Result<(), CompactPersistenceError> {
        let expected = self.entries.len() as u64 + 1;
        if entry.sequence != expected {
            return Err(corrupt("journal sequence is not contiguous"));
        }
        if entry.schema_version != COMPACT_PERSISTENCE_SCHEMA_VERSION
            || entry.namespace != COMPACT_PERSISTENCE_NAMESPACE
            || entry.authority_epoch != self.fence.authority_epoch
            || entry.owner_epoch != self.fence.owner_epoch
            || entry.generation != self.fence.generation
            || entry.fencing_token != self.fence.fencing_token
            || entry.previous_sha256 != self.head_sha256
            || entry.event_sha256 != event_digest(&entry)
        {
            return Err(corrupt("event binding or digest mismatch"));
        }
        match &entry.kind {
            CompactPersistenceEventKind::Intent {
                checkpoint_id,
                checkpoint_revision,
                checkpoint_sha256,
                parent_sha256,
            } => {
                if self.bindings.contains_key(&entry.operation_id) {
                    return Err(corrupt("duplicate intent"));
                }
                validate_text(checkpoint_id, "checkpoint id", /*max_bytes*/ 512)
                    .map_err(|e| corrupt(e.to_string()))?;
                self.bindings.insert(
                    entry.operation_id.clone(),
                    Binding {
                        sequence: entry.sequence,
                        checkpoint_id: checkpoint_id.clone(),
                        checkpoint_revision: *checkpoint_revision,
                        checkpoint_sha256: checkpoint_sha256.clone(),
                        parent_sha256: parent_sha256.clone(),
                    },
                );
                self.states
                    .insert(entry.operation_id.clone(), CompactPersistenceState::Pending);
            }
            CompactPersistenceEventKind::CheckpointCommitted { checkpoint_sha256 } => {
                let binding = self.binding(&entry.operation_id)?;
                if binding.checkpoint_sha256 != *checkpoint_sha256
                    || self.states.get(&entry.operation_id)
                        != Some(&CompactPersistenceState::Pending)
                {
                    return Err(corrupt("commit transition is invalid"));
                }
                self.states.insert(
                    entry.operation_id.clone(),
                    CompactPersistenceState::Committed,
                );
            }
            CompactPersistenceEventKind::Indeterminate { reason_code } => {
                let _ = self.binding(&entry.operation_id)?;
                validate_text(reason_code, "reason code", /*max_bytes*/ 256)
                    .map_err(|e| corrupt(e.to_string()))?;
                if !matches!(
                    self.states.get(&entry.operation_id),
                    Some(CompactPersistenceState::Pending)
                        | Some(CompactPersistenceState::Indeterminate)
                ) {
                    return Err(corrupt("indeterminate transition is invalid"));
                }
                self.states.insert(
                    entry.operation_id.clone(),
                    CompactPersistenceState::Indeterminate,
                );
            }
            CompactPersistenceEventKind::Reconciled { outcome } => {
                let _ = self.binding(&entry.operation_id)?;
                if self.states.get(&entry.operation_id)
                    != Some(&CompactPersistenceState::Indeterminate)
                {
                    return Err(corrupt("reconcile transition is invalid"));
                }
                let state = match outcome {
                    CompactReconcileOutcome::Committed => CompactPersistenceState::Committed,
                    CompactReconcileOutcome::Rejected => CompactPersistenceState::Rejected,
                    CompactReconcileOutcome::StillIndeterminate => {
                        CompactPersistenceState::Indeterminate
                    }
                };
                self.states.insert(entry.operation_id.clone(), state);
            }
            CompactPersistenceEventKind::Rehydrated {
                checkpoint_sha256,
                expected_revision,
            } => {
                let binding = self.binding(&entry.operation_id)?;
                if binding.checkpoint_sha256 != *checkpoint_sha256
                    || binding.checkpoint_revision != *expected_revision
                    || self.states.get(&entry.operation_id)
                        != Some(&CompactPersistenceState::Committed)
                {
                    return Err(corrupt("rehydration transition is invalid"));
                }
                if self.rehydrations.contains_key(&entry.operation_id) {
                    return Err(corrupt("duplicate rehydration witness"));
                }
                self.rehydrations.insert(
                    entry.operation_id.clone(),
                    CompactRehydrationRecord {
                        sequence: entry.sequence,
                        checkpoint_sha256: checkpoint_sha256.clone(),
                        expected_revision: *expected_revision,
                    },
                );
            }
        }
        self.head_sha256 = entry.event_sha256.clone();
        self.entries.push(entry);
        Ok(())
    }
}
