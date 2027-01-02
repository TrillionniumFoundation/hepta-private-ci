//! Bounded identity retention for complete turns in the current prompt owner.
//!
//! This is not the retired V3 delivery owner or an external evidence archive.
//! Full receipts stay in the existing recent-record maps. Once a complete turn
//! leaves that window, only its domain-separated identities remain, and callers
//! receive HistoryCompacted instead of an invented receipt or absence.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::AgentdPromptRuntimeError;
use super::PromptRuntimeKey;
use super::PromptRuntimeState;
use super::PromptRuntimeTerminalOutcomeV1;
use super::dispatch_key;
use super::terminal_clears_stage;
use super::terminal_matches_dispatch;

// Never evict these identities to create capacity. The original state-file byte
// bound remains an independent, potentially earlier limit.
const MAX_COMPACTED_ATTEMPTS: usize = 16_384;

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub(super) struct CompactedHistory {
    attempts: BTreeMap<[u8; 32], [u8; 32]>,
    turns: BTreeSet<[u8; 32]>,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct StoredCompactedAttempt {
    attempt_digest: [u8; 32],
    turn_digest: [u8; 32],
}

impl CompactedHistory {
    pub(super) fn from_stored(
        records: Vec<StoredCompactedAttempt>,
    ) -> Result<Self, AgentdPromptRuntimeError> {
        if records.len() > MAX_COMPACTED_ATTEMPTS {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        let mut attempts = BTreeMap::new();
        let mut turns = BTreeSet::new();
        for record in records {
            if record.attempt_digest == [0; 32]
                || record.turn_digest == [0; 32]
                || attempts
                    .insert(record.attempt_digest, record.turn_digest)
                    .is_some()
            {
                return Err(AgentdPromptRuntimeError::CorruptState);
            }
            turns.insert(record.turn_digest);
        }
        Ok(Self { attempts, turns })
    }

    pub(super) fn stored(&self) -> Vec<StoredCompactedAttempt> {
        self.attempts
            .iter()
            .map(|(attempt_digest, turn_digest)| StoredCompactedAttempt {
                attempt_digest: *attempt_digest,
                turn_digest: *turn_digest,
            })
            .collect()
    }

    pub(super) fn is_empty(&self) -> bool {
        self.attempts.is_empty()
    }

    pub(super) fn contains_attempt(&self, attempt_id: &str) -> bool {
        self.attempts.contains_key(&attempt_digest(attempt_id))
    }

    pub(super) fn contains_turn(&self, key: &PromptRuntimeKey) -> bool {
        self.turns.contains(&turn_digest(key))
    }
}

/// Retire the oldest complete turn, only when admission needs a record slot.
///
/// Every attempt must have a matching non-indeterminate terminal, at least one
/// terminal must end the turn, and no raw stage may remain. The caller mutates
/// its private next-state clone and persists it with the new dispatch through
/// the existing commit_state protocol.
pub(super) fn compact_oldest_complete_turn(
    state: &mut PromptRuntimeState,
) -> Result<(), AgentdPromptRuntimeError> {
    let key = state
        .dispatch_order
        .iter()
        .filter_map(|attempt| state.dispatch_records.get(attempt))
        .map(dispatch_key)
        .find(|key| {
            !state.staged.contains_key(key)
                // Canonical recovery and learning intents retain their original
                // linked dispatches; physical output evidence stays complete.
                && !state.canonical_runs.contains_key(key)
                && !state.terminal_records.values().any(|terminal| {
                    terminal.thread_id == key.thread_id
                        && terminal.turn_id == key.turn_id
                        && terminal.completed_output.is_some()
                })
                && state.terminal_records.values().any(|terminal| {
                    terminal.thread_id == key.thread_id
                        && terminal.turn_id == key.turn_id
                        && terminal_clears_stage(terminal)
                })
        })
        .ok_or(AgentdPromptRuntimeError::CapacityExceeded)?;
    let attempts = state
        .dispatch_order
        .iter()
        .filter(|attempt| {
            state
                .dispatch_records
                .get(*attempt)
                .is_some_and(|dispatch| dispatch_key(dispatch) == key)
        })
        .cloned()
        .collect::<Vec<_>>();
    if attempts.is_empty()
        || state
            .compacted
            .attempts
            .len()
            .checked_add(attempts.len())
            .is_none_or(|count| count > MAX_COMPACTED_ATTEMPTS)
    {
        return Err(AgentdPromptRuntimeError::CapacityExceeded);
    }

    let turn = turn_digest(&key);
    if turn == [0; 32] {
        return Err(AgentdPromptRuntimeError::CorruptState);
    }
    let mut identities = BTreeSet::new();
    for attempt in &attempts {
        let dispatch = state
            .dispatch_records
            .get(attempt)
            .ok_or(AgentdPromptRuntimeError::CorruptState)?;
        let terminal = state
            .terminal_records
            .get(attempt)
            .ok_or(AgentdPromptRuntimeError::CorruptState)?;
        dispatch
            .validate()
            .map_err(|_| AgentdPromptRuntimeError::CorruptState)?;
        terminal
            .validate()
            .map_err(|_| AgentdPromptRuntimeError::CorruptState)?;
        if !terminal_matches_dispatch(terminal, dispatch)
            || terminal.outcome == PromptRuntimeTerminalOutcomeV1::Indeterminate
        {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        let identity = attempt_digest(attempt);
        if identity == [0; 32]
            || state.compacted.attempts.contains_key(&identity)
            || !identities.insert(identity)
        {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
    }

    // All identities and final receipts were checked before removing any pair.
    state.compaction_schema = true;
    state.compacted.turns.insert(turn);
    for identity in identities {
        state.compacted.attempts.insert(identity, turn);
    }
    for attempt in &attempts {
        state.dispatch_records.remove(attempt);
        state.terminal_records.remove(attempt);
    }
    state
        .dispatch_order
        .retain(|attempt| state.dispatch_records.contains_key(attempt));
    state
        .terminal_order
        .retain(|attempt| state.terminal_records.contains_key(attempt));
    Ok(())
}

fn attempt_digest(attempt_id: &str) -> [u8; 32] {
    let identity = Digest32::of_bytes(attempt_id.as_bytes());
    let mut bytes = b"hepta.prompt-runtime.compacted-attempt.v1\0".to_vec();
    bytes.extend_from_slice(identity.as_array());
    Digest32::of_bytes(&bytes).into_array()
}

fn turn_digest(key: &PromptRuntimeKey) -> [u8; 32] {
    let thread = Digest32::of_bytes(key.thread_id.as_bytes());
    let turn = Digest32::of_bytes(key.turn_id.as_bytes());
    let mut bytes = b"hepta.prompt-runtime.compacted-turn.v1\0".to_vec();
    bytes.extend_from_slice(thread.as_array());
    bytes.extend_from_slice(turn.as_array());
    Digest32::of_bytes(&bytes).into_array()
}
