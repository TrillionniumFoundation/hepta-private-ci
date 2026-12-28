//! Reuse only a derived occurrence string within one projection calculation.
//!
//! Every key contains all arguments of the original pure function. No row,
//! stored identity, validation result, graph, transaction or authority is kept.
//! The caller still reads and decodes every SQLite row in its original order.
//! A missing key or exhausted optimization bound uses the original function.

use std::collections::BTreeMap;

use crate::cognitive_intelligence_writer::occurrence_node_id;

type EntityIds = BTreeMap<String, String>;
type RevisionIds = BTreeMap<i64, EntityIds>;

const MAX_KEY_PAYLOAD_BYTES: usize = 1024;
const MAX_RETAINED_PAYLOAD_BYTES: usize = 4 * 1024 * 1024;

/// An owned, bounded calculation context for one current or historical load.
/// Nested exact keys permit borrowed lookup without an allocated tuple on a hit.
/// Payload accounting charges shared memory/revision prefixes for every entry;
/// the entry bound separately bounds map nodes and allocator bookkeeping.
pub(super) struct ExpectedOccurrenceNodeIds {
    memories: BTreeMap<String, RevisionIds>,
    entries: usize,
    retained_payload_bytes: usize,
    max_entries: usize,
    max_retained_payload_bytes: usize,
}

impl Default for ExpectedOccurrenceNodeIds {
    fn default() -> Self {
        Self {
            memories: BTreeMap::new(),
            entries: 0,
            retained_payload_bytes: 0,
            max_entries: super::MAX_SCOPE_NODES,
            max_retained_payload_bytes: MAX_RETAINED_PAYLOAD_BYTES,
        }
    }
}

impl ExpectedOccurrenceNodeIds {
    pub(super) fn node_id(&mut self, memory: &str, revision: i64, entity_key: &str) -> String {
        if let Some(expected) = self
            .memories
            .get(memory)
            .and_then(|revisions| revisions.get(&revision))
            .and_then(|entities| entities.get(entity_key))
        {
            return expected.clone();
        }

        let expected = occurrence_node_id(memory, revision, entity_key);
        let key_bytes = memory
            .len()
            .checked_add(std::mem::size_of::<i64>())
            .and_then(|bytes| bytes.checked_add(entity_key.len()));
        let next_bytes = key_bytes
            .filter(|bytes| *bytes <= MAX_KEY_PAYLOAD_BYTES)
            .and_then(|bytes| bytes.checked_add(expected.len()))
            .and_then(|bytes| bytes.checked_add(self.retained_payload_bytes));
        if self.entries < self.max_entries
            && let Some(next_bytes) = next_bytes
            && next_bytes <= self.max_retained_payload_bytes
        {
            self.memories
                .entry(memory.to_string())
                .or_default()
                .entry(revision)
                .or_default()
                .insert(entity_key.to_string(), expected.clone());
            self.entries += 1;
            self.retained_payload_bytes = next_bytes;
        }
        expected
    }
}

#[cfg(test)]
#[path = "cognitive_projection_occurrence_ids_tests.rs"]
mod tests;
