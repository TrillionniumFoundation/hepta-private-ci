//! Native ownership of the original replay transition and service order.
//!
//! Full operation keys, payloads, Unicode validation and digest calculation
//! remain in their original Rust services. Only finite state facts cross the
//! ABI; no digest or identity is truncated to fit the borrowed buffer profile.

use codex_utils_hia_native::NativeAbiError;

use super::*;

const REQUEST_BYTES: usize = 72;
const REPLY_BYTES: usize = 88;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Decision {
    code: u64,
    state: u64,
}

fn invoke(
    words: &[u64; 9],
    call: &mut impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Decision, CompactPersistenceError> {
    let mut source = [0_u8; REQUEST_BYTES];
    for (slot, word) in source.chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; REPLY_BYTES];
    let length = call(&source, &mut output, &mut [])
        .map_err(|error| corrupt(format!("native compact replay rejected its frame: {error}")))?;
    if length != REPLY_BYTES as u32 || output[..REQUEST_BYTES] != source {
        return Err(corrupt("native compact replay reply binding is invalid"));
    }
    let code = u64::from_le_bytes(
        output[72..80]
            .try_into()
            .map_err(|_| corrupt("native compact replay decision word is invalid"))?,
    );
    let state = u64::from_le_bytes(
        output[80..88]
            .try_into()
            .map_err(|_| corrupt("native compact replay state word is invalid"))?,
    );
    // Admit only the protocol edges for this event and continuation. These
    // checks cannot synthesize an accepted decision when the native call fails.
    let valid = match (words[1], words[2], words[3], code, state) {
        (1, 0, 0, 1, 0) | (1, 0, 1, 17, 0) => true,
        (2..=5, 0, 0, 16, 0) => true,
        (2 | 5, 0, 1, 2, 0) | (3, 0, 1, 1, 0) => true,
        (4, 0, 1, 20, 0) | (4, 0, 1, 6, 2..=4) => true,
        (1, 1, 0, 3, 1) => true,
        (2, 1, 1, 4, 3) | (2, 1, 1, 18, 0) => true,
        (3, 1, 1, 5, 2) | (3, 1, 1, 19, 0) => true,
        (5, 1, 1, 7 | 21 | 22, 0) => true,
        _ => false,
    };
    if !valid {
        return Err(corrupt("native compact replay continuation is invalid"));
    }
    Ok(Decision { code, state })
}

impl CompactPersistenceJournal {
    pub(super) fn replay(
        &mut self,
        entry: CompactPersistenceEvent,
    ) -> Result<(), CompactPersistenceError> {
        self.replay_with(entry, codex_utils_hia_native::memory_compact_replay)
    }

    fn replay_with(
        &mut self,
        entry: CompactPersistenceEvent,
        mut call: impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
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
        let (kind, outcome) = match &entry.kind {
            CompactPersistenceEventKind::Intent { .. } => (1, 0),
            CompactPersistenceEventKind::CheckpointCommitted { .. } => (2, 0),
            CompactPersistenceEventKind::Indeterminate { .. } => (3, 0),
            CompactPersistenceEventKind::Reconciled { outcome } => (
                4,
                match outcome {
                    CompactReconcileOutcome::Committed => 1,
                    CompactReconcileOutcome::Rejected => 2,
                    CompactReconcileOutcome::StillIndeterminate => 3,
                },
            ),
            CompactPersistenceEventKind::Rehydrated { .. } => (5, 0),
        };
        let state = match self.states.get(&entry.operation_id) {
            None => 0,
            Some(CompactPersistenceState::Pending) => 1,
            Some(CompactPersistenceState::Indeterminate) => 2,
            Some(CompactPersistenceState::Committed) => 3,
            Some(CompactPersistenceState::Rejected) => 4,
        };
        let mut words = [
            1,
            kind,
            0,
            u64::from(self.bindings.contains_key(&entry.operation_id)),
            state,
            u64::from(self.rehydrations.contains_key(&entry.operation_id)),
            outcome,
            entry.sequence,
            0,
        ];
        let mut decision = invoke(&words, &mut call)?;
        if matches!(decision.code, 1 | 2) {
            match (&entry.kind, decision.code) {
                (CompactPersistenceEventKind::Intent { checkpoint_id, .. }, 1) => {
                    validate_text(checkpoint_id, "checkpoint id", /*max_bytes*/ 512)
                        .map_err(|error| corrupt(error.to_string()))?;
                }
                (CompactPersistenceEventKind::Indeterminate { reason_code }, 1) => {
                    validate_text(reason_code, "reason code", /*max_bytes*/ 256)
                        .map_err(|error| corrupt(error.to_string()))?;
                }
                (CompactPersistenceEventKind::CheckpointCommitted { checkpoint_sha256 }, 2) => {
                    let binding = self.binding(&entry.operation_id)?;
                    if binding.checkpoint_sha256 != *checkpoint_sha256 {
                        return Err(corrupt("commit transition is invalid"));
                    }
                }
                (
                    CompactPersistenceEventKind::Rehydrated {
                        checkpoint_sha256,
                        expected_revision,
                    },
                    2,
                ) => {
                    let binding = self.binding(&entry.operation_id)?;
                    if binding.checkpoint_sha256 != *checkpoint_sha256
                        || binding.checkpoint_revision != *expected_revision
                    {
                        return Err(corrupt("rehydration transition is invalid"));
                    }
                }
                _ => return Err(corrupt("native compact replay service is invalid")),
            }
            words[2] = 1;
            decision = invoke(&words, &mut call)?;
        }
        match decision.code {
            16 => {
                return Err(illegal(
                    &entry.operation_id,
                    "intent does not exist".to_string(),
                ));
            }
            17 => return Err(corrupt("duplicate intent")),
            18 => return Err(corrupt("commit transition is invalid")),
            19 => return Err(corrupt("indeterminate transition is invalid")),
            20 => return Err(corrupt("reconcile transition is invalid")),
            21 => return Err(corrupt("rehydration transition is invalid")),
            22 => return Err(corrupt("duplicate rehydration witness")),
            3..=7 => {}
            _ => return Err(corrupt("native compact replay did not finish")),
        }
        // All services and reply validation finish before any journal mutation.
        match (&entry.kind, decision.code) {
            (
                CompactPersistenceEventKind::Intent {
                    checkpoint_id,
                    checkpoint_revision,
                    checkpoint_sha256,
                    parent_sha256,
                },
                3,
            ) => {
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
            (CompactPersistenceEventKind::CheckpointCommitted { .. }, 4)
            | (CompactPersistenceEventKind::Indeterminate { .. }, 5)
            | (CompactPersistenceEventKind::Reconciled { .. }, 6) => {
                let state = match decision.state {
                    2 => CompactPersistenceState::Indeterminate,
                    3 => CompactPersistenceState::Committed,
                    4 => CompactPersistenceState::Rejected,
                    _ => return Err(corrupt("native compact replay final state is invalid")),
                };
                self.states.insert(entry.operation_id.clone(), state);
            }
            (
                CompactPersistenceEventKind::Rehydrated {
                    checkpoint_sha256,
                    expected_revision,
                },
                7,
            ) => {
                self.rehydrations.insert(
                    entry.operation_id.clone(),
                    CompactRehydrationRecord {
                        sequence: entry.sequence,
                        checkpoint_sha256: checkpoint_sha256.clone(),
                        expected_revision: *expected_revision,
                    },
                );
            }
            _ => return Err(corrupt("native compact replay final action is invalid")),
        }
        self.head_sha256 = entry.event_sha256.clone();
        self.entries.push(entry);
        Ok(())
    }
}

#[cfg(test)]
#[path = "compact_replay_reference.rs"]
mod reference;

#[cfg(test)]
#[path = "compact_replay_native_tests.rs"]
mod tests;
