//! Bounded reuse of pure compact-event calculations, never of journal validity.
//!
//! Every load still fetches all SQL rows, checks every row's metadata, and
//! replays every event against the current fence, previous digest and state.
//! The two memo keys compare the complete input: exact JSON bytes for decoding,
//! and the complete event value for an expected digest. No accepted state,
//! database identity, transaction, lease check or successful replay is retained.

use std::collections::BTreeMap;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::OnceLock;

use codex_hepta_contracts::Sha256Digest;

use super::CompactPersistenceEvent;
use super::CompactPersistenceEventKind;

const MAX_ENTRIES_PER_MAP: usize = 4_096;
const MAX_INPUT_PAYLOAD_BYTES: usize = 8 * 1024;
const MAX_RETAINED_PAYLOAD_BYTES: usize = 16 * 1024 * 1024;

static PURE_CALCULATIONS: OnceLock<Mutex<Memo>> = OnceLock::new();

struct Decoded {
    text: Arc<str>,
    event: CompactPersistenceEvent,
}

struct Calculated {
    event: CompactPersistenceEvent,
    expected: Sha256Digest,
    retained_bytes: usize,
}

/// The byte budget counts all retained string payloads, including duplicate
/// keys. Each map also has an entry cap to bound node/allocator overhead.
/// These are optimization budgets, not new accepted-input or heap limits.
#[derive(Default)]
struct Memo {
    decoded: BTreeMap<Arc<str>, Arc<Decoded>>,
    position_hints: Vec<Option<Arc<Decoded>>>,
    calculated: BTreeMap<String, Calculated>,
    retained_bytes: usize,
}

pub(super) fn decode(text: &str) -> Result<CompactPersistenceEvent, serde_json::Error> {
    if text.len() <= MAX_INPUT_PAYLOAD_BYTES
        && let Ok(mut memo) = PURE_CALCULATIONS.get_or_init(Mutex::default).try_lock()
    {
        return memo.decode(text);
    }
    // Contention, poison and oversized keys are all ordinary cache misses.
    serde_json::from_str(text)
}

pub(super) fn decode_at(
    text: &str,
    position: usize,
) -> Result<CompactPersistenceEvent, serde_json::Error> {
    if text.len() <= MAX_INPUT_PAYLOAD_BYTES
        && let Ok(mut memo) = PURE_CALCULATIONS.get_or_init(Mutex::default).try_lock()
    {
        return memo.decode_at(text, position);
    }
    serde_json::from_str(text)
}

pub(super) fn expected_digest(
    event: &CompactPersistenceEvent,
    calculate: impl FnOnce() -> Sha256Digest,
) -> Sha256Digest {
    if event_payload_bytes(event).is_some_and(|bytes| bytes <= MAX_INPUT_PAYLOAD_BYTES)
        && let Ok(mut memo) = PURE_CALCULATIONS.get_or_init(Mutex::default).try_lock()
    {
        return memo.expected_digest(event, calculate);
    }
    calculate()
}

impl Memo {
    fn decode(&mut self, text: &str) -> Result<CompactPersistenceEvent, serde_json::Error> {
        if let Some(decoded) = self.decoded.get(text) {
            return Ok(decoded.event.clone());
        }
        // Errors are produced by the original decoder, at the original call
        // site, on every attempt. A parsed event need not be a valid journal
        // event; its complete row and replay checks still follow this result.
        let event: CompactPersistenceEvent = serde_json::from_str(text)?;
        let retained_bytes =
            event_payload_bytes(&event).and_then(|bytes| bytes.checked_add(text.len()));
        if text.len() <= MAX_INPUT_PAYLOAD_BYTES
            && self.decoded.len() < MAX_ENTRIES_PER_MAP
            && let Some(retained_bytes) = retained_bytes
            && let Some(total) = self.retained_bytes.checked_add(retained_bytes)
            && total <= MAX_RETAINED_PAYLOAD_BYTES
        {
            let text: Arc<str> = Arc::from(text);
            self.decoded.insert(
                Arc::clone(&text),
                Arc::new(Decoded {
                    text,
                    event: event.clone(),
                }),
            );
            self.retained_bytes = total;
        }
        Ok(event)
    }

    fn decode_at(
        &mut self,
        text: &str,
        position: usize,
    ) -> Result<CompactPersistenceEvent, serde_json::Error> {
        if let Some(decoded) = self.position_hints.get(position).and_then(Option::as_ref)
            && decoded.text.as_ref() == text
        {
            return Ok(decoded.event.clone());
        }
        let event = self.decode(text)?;
        if position < MAX_ENTRIES_PER_MAP
            && let Some(decoded) = self.decoded.get(text)
        {
            if self.position_hints.len() <= position {
                self.position_hints.resize_with(position + 1, || None);
            }
            // Both the map and this hint own the same complete text/event.
            // No second payload copy or accepted journal state is retained.
            self.position_hints[position] = Some(Arc::clone(decoded));
        }
        Ok(event)
    }

    fn expected_digest(
        &mut self,
        event: &CompactPersistenceEvent,
        calculate: impl FnOnce() -> Sha256Digest,
    ) -> Sha256Digest {
        // The stored digest is only a lookup hint. Equality of the entire
        // event is mandatory, even if a changed event retains that same hint.
        let key = event.event_sha256.as_str();
        if let Some(calculated) = self.calculated.get(key)
            && calculated.event == *event
        {
            return calculated.expected.clone();
        }
        let expected = calculate();
        let old_bytes = self
            .calculated
            .get(key)
            .map_or(0, |calculated| calculated.retained_bytes);
        let retained_bytes = event_payload_bytes(event)
            .filter(|bytes| *bytes <= MAX_INPUT_PAYLOAD_BYTES)
            .and_then(|bytes| bytes.checked_add(key.len()))
            .and_then(|bytes| bytes.checked_add(expected.as_str().len()));
        if (self.calculated.len() < MAX_ENTRIES_PER_MAP || self.calculated.contains_key(key))
            && let Some(retained_bytes) = retained_bytes
            && let Some(total) = self
                .retained_bytes
                .checked_sub(old_bytes)
                .and_then(|bytes| bytes.checked_add(retained_bytes))
            && total <= MAX_RETAINED_PAYLOAD_BYTES
        {
            self.calculated.insert(
                key.to_owned(),
                Calculated {
                    event: event.clone(),
                    expected: expected.clone(),
                    retained_bytes,
                },
            );
            self.retained_bytes = total;
        }
        expected
    }
}

fn event_payload_bytes(event: &CompactPersistenceEvent) -> Option<usize> {
    let common = [
        event.namespace.len(),
        event.operation_id.len(),
        event.fencing_token.len(),
        event.previous_sha256.as_str().len(),
        event.event_sha256.as_str().len(),
    ]
    .into_iter()
    .try_fold(0usize, usize::checked_add)?;
    let kind = match &event.kind {
        CompactPersistenceEventKind::Intent {
            checkpoint_id,
            checkpoint_sha256,
            parent_sha256,
            ..
        } => checkpoint_id
            .len()
            .checked_add(checkpoint_sha256.as_str().len())?
            .checked_add(parent_sha256.as_str().len())?,
        CompactPersistenceEventKind::CheckpointCommitted { checkpoint_sha256 }
        | CompactPersistenceEventKind::Rehydrated {
            checkpoint_sha256, ..
        } => checkpoint_sha256.as_str().len(),
        CompactPersistenceEventKind::Indeterminate { reason_code } => reason_code.len(),
        CompactPersistenceEventKind::Reconciled { .. } => 0,
    };
    common.checked_add(kind)
}

#[cfg(test)]
#[path = "compact_replay_memo_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "compact_decode_hint_tests.rs"]
mod position_hint_tests;
