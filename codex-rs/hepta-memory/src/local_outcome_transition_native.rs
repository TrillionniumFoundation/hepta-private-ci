//! One-event outcome decision inside the unchanged journal replay order.
//!
//! String ownership, seen-kind insertion, state maps, row checks and every
//! authoritative SQL transaction remain with the existing Memory owner.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_utils_hia_native::NativeAbiError;

use super::LocalLeaseOutboxError;
use super::LocalOutcomeState;
use super::corrupt;
use crate::CognitiveStoreError;

const INPUT_BYTES: usize = 40;
const OUTPUT_BYTES: usize = 72;

// Reply admissibility, indexed by absent/Queued/Indeterminate/Committed/
// Rejected/RolledBack and the seven wire event kinds. Each nonzero entry is
// a bit for the sole permitted successor. This only rejects inconsistent
// native replies: it never supplies a result or invokes a Rust fallback.
const SUCCESSOR_MASKS: [[u8; 7]; 6] = [
    [1, 0, 0, 0, 0, 0, 0],
    [0, 2, 4, 8, 0, 16, 0],
    [0, 2, 4, 8, 2, 16, 0],
    [0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 16, 0],
];

enum Decision {
    Next(LocalOutcomeState),
    Corrupt(u64),
}

pub(super) fn advance(
    states: &mut BTreeMap<String, LocalOutcomeState>,
    seen_kinds: &mut BTreeSet<(String, String)>,
    occurrence_key: &str,
    kind: &str,
) -> Result<(), LocalLeaseOutboxError> {
    advance_with(states, seen_kinds, occurrence_key, kind, invoke_native)
}

fn invoke_native(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    let written = codex_utils_hia_native::memory_outcome_transition(source, output, workspace)?;
    #[cfg(test)]
    if REJECT_NATIVE_REPLIES
        .try_with(|calls| calls.set(calls.get() + 1))
        .is_ok()
    {
        // The real linked component ran. Only this test future receives an
        // invalid length; no environment, thread or other task is affected.
        return Ok(0);
    }
    Ok(written)
}

#[cfg(test)]
tokio::task_local! {
    static REJECT_NATIVE_REPLIES: std::cell::Cell<usize>;
}

#[cfg(test)]
pub(super) async fn with_rejected_native_replies<T>(
    future: impl std::future::Future<Output = T>,
) -> (T, usize) {
    REJECT_NATIVE_REPLIES
        .scope(std::cell::Cell::new(0), async {
            let result = future.await;
            let calls = REJECT_NATIVE_REPLIES.with(std::cell::Cell::get);
            (result, calls)
        })
        .await
}

fn advance_with(
    states: &mut BTreeMap<String, LocalOutcomeState>,
    seen_kinds: &mut BTreeSet<(String, String)>,
    occurrence_key: &str,
    kind: &str,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<(), LocalLeaseOutboxError> {
    // The original function inserts before every possible transition failure.
    // Duplicate input returns before reading a current state.
    let duplicate = !seen_kinds.insert((occurrence_key.to_string(), kind.to_string()));
    let current = if duplicate {
        None
    } else {
        states.get(occurrence_key).copied()
    };
    // The typed Notes fence proof admits only the existing native rejection
    // from a real Indeterminate state. Other states keep the invalid-kind
    // encoding, and duplicate tracking retains the original journal kind.
    let wire_kind =
        if kind == "notes_fence_excluded" && current == Some(LocalOutcomeState::Indeterminate) {
            kind_code("reconcile_rejected")
        } else {
            kind_code(kind)
        };
    let words = [
        1,
        u64::from(current.is_some()),
        current.map_or(0, state_code),
        wire_kind,
        u64::from(duplicate),
    ];
    match execute_with(words, invoke)? {
        Decision::Next(next) => {
            states.insert(occurrence_key.to_string(), next);
            Ok(())
        }
        Decision::Corrupt(code) => Err(match code {
            1 => corrupt(format!(
                "occurrence {occurrence_key} contains duplicate {kind} transition"
            )),
            2 => corrupt(format!(
                "occurrence {occurrence_key} has {kind} transition before admission"
            )),
            3 => corrupt(format!(
                "occurrence {occurrence_key} contains a late or duplicate admission"
            )),
            4 => match current {
                Some(state) => corrupt(format!(
                    "occurrence {occurrence_key} has invalid {kind} transition from {}",
                    state.as_str()
                )),
                None => boundary("Memory outcome error has no current state"),
            },
            _ => boundary("Memory outcome reply has an unknown corruption code"),
        }),
    }
}

fn state_code(state: LocalOutcomeState) -> u64 {
    match state {
        LocalOutcomeState::Queued => 0,
        LocalOutcomeState::Indeterminate => 1,
        LocalOutcomeState::Committed => 2,
        LocalOutcomeState::Rejected => 3,
        LocalOutcomeState::RolledBack => 4,
    }
}

fn kind_code(kind: &str) -> u64 {
    match kind {
        "admitted" => 0,
        "indeterminate" => 1,
        "reconcile_committed" => 2,
        "reconcile_rejected" => 3,
        "reconcile_still_indeterminate" => 4,
        "rolled_back" => 5,
        _ => 6,
    }
}

fn execute_with(
    words: [u64; 5],
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Decision, LocalLeaseOutboxError> {
    let mut source = [0_u8; INPUT_BYTES];
    for (word, destination) in words.iter().zip(source.chunks_exact_mut(8)) {
        destination.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; OUTPUT_BYTES];
    let written = invoke(&source, &mut output, &mut [])
        .map_err(|error| boundary(format!("Memory outcome native invocation failed: {error}")))?;
    if written != OUTPUT_BYTES as u32
        || output[32..] != source
        || output[..8] != 1_u64.to_le_bytes()
    {
        return Err(boundary(
            "Memory outcome native reply length, version or request binding differs",
        ));
    }
    let mut header = [0_u64; 4];
    for (word, bytes) in header.iter_mut().zip(output[..32].chunks_exact(8)) {
        let mut value = [0_u8; 8];
        value.copy_from_slice(bytes);
        *word = u64::from_le_bytes(value);
    }
    decode(words, header)
}

fn decode(words: [u64; 5], header: [u64; 4]) -> Result<Decision, LocalLeaseOutboxError> {
    let [version, present, state, kind, duplicate] = words;
    if version != 1 || present > 1 || state > 4 || kind > 6 || duplicate > 1 {
        return Err(boundary("Memory outcome request encoding is invalid"));
    }
    let row = if present == 0 { 0 } else { state as usize + 1 };
    let allowed = SUCCESSOR_MASKS[row][kind as usize];
    let [_, disposition, next, code] = header;
    match disposition {
        0 if code == 0 && duplicate == 0 => {
            let (next, bit) = match next {
                0 => (LocalOutcomeState::Queued, 1),
                1 => (LocalOutcomeState::Indeterminate, 2),
                2 => (LocalOutcomeState::Committed, 4),
                3 => (LocalOutcomeState::Rejected, 8),
                4 => (LocalOutcomeState::RolledBack, 16),
                _ => return Err(boundary("Memory outcome reply has an invalid next state")),
            };
            if allowed != bit {
                return Err(boundary(
                    "Memory outcome reply has an inconsistent successor",
                ));
            }
            Ok(Decision::Next(next))
        }
        1 if next == 0 => {
            let bound = match code {
                1 => duplicate == 1,
                2 => duplicate == 0 && present == 0 && kind != 0,
                3 => duplicate == 0 && present == 1 && kind == 0,
                4 => duplicate == 0 && present == 1 && kind != 0 && allowed == 0,
                _ => false,
            };
            if !bound {
                return Err(boundary(
                    "Memory outcome reply has an unbound corruption decision",
                ));
            }
            Ok(Decision::Corrupt(code))
        }
        _ => Err(boundary("Memory outcome native reply envelope is invalid")),
    }
}

fn boundary(message: impl Into<String>) -> LocalLeaseOutboxError {
    LocalLeaseOutboxError::Store(CognitiveStoreError::NativeBoundary(message.into()))
}

#[cfg(test)]
#[path = "local_outcome_transition_native_tests.rs"]
mod tests;
