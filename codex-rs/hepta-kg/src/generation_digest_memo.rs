//! Bounded reuse of the original complete-generation digest calculation.
//!
//! Keys contain every current input value, including all support lineage. They
//! deliberately contain neither the caller's claimed digest nor authority or a
//! validation result. Callers still perform every original validation before
//! comparing the independently expected digest. A miss, contention, poison or
//! over-limit input uses the original calculation without a new product limit.

use std::mem::size_of;
use std::sync::Mutex;
use std::sync::OnceLock;

use super::KnowledgeEdgeV2;
use super::KnowledgeGenerationV2;
use super::KnowledgeNodeV2;
use super::KnowledgeRelationKindV2;
use super::KnowledgeSupportV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

// Two entries retain the current candidate and its immediate predecessor.
// This bounds retained logical payload plus inline structures, not allocator
// bookkeeping. It does not alter any graph, support or identifier limit.
const MAX_RETAINED_INPUT_BYTES: usize = 16 * 1024 * 1024;

struct ExpectedInput {
    generation: Generation,
    source_snapshot_digest: Digest32,
    generation_vector_digest: Digest32,
    graph_profile_digest: Digest32,
    nodes: Vec<KnowledgeNodeV2>,
    edges: Vec<KnowledgeEdgeV2>,
    expected: Digest32,
}

#[derive(Default)]
struct Memo {
    entries: [Option<ExpectedInput>; 2],
    next: usize,
}

static EXPECTED: OnceLock<Mutex<Memo>> = OnceLock::new();

pub(super) fn expected(generation: &KnowledgeGenerationV2) -> Digest32 {
    let calculate = || super::calculate_generation_digest(generation);
    if let Ok(mut memo) = EXPECTED.get_or_init(Mutex::default).try_lock() {
        memo.expected(generation, calculate)
    } else {
        calculate()
    }
}

impl Memo {
    fn expected(
        &mut self,
        generation: &KnowledgeGenerationV2,
        calculate: impl FnOnce() -> Digest32,
    ) -> Digest32 {
        for entry in self.entries.iter().flatten() {
            if entry.generation == generation.generation
                && entry.source_snapshot_digest == generation.source_snapshot_digest
                && entry.generation_vector_digest == generation.generation_vector_digest
                && entry.graph_profile_digest == generation.graph_profile_digest
                && entry.nodes == generation.nodes
                && entry.edges == generation.edges
            {
                return entry.expected;
            }
        }

        let expected = calculate();
        if retained_input_bytes(generation).is_some_and(|bytes| bytes <= MAX_RETAINED_INPUT_BYTES) {
            // Drop the old slot before cloning, so at most two retained inputs
            // coexist. No accepted graph or database state is kept here.
            self.entries[self.next] = None;
            self.entries[self.next] = Some(ExpectedInput {
                generation: generation.generation,
                source_snapshot_digest: generation.source_snapshot_digest,
                generation_vector_digest: generation.generation_vector_digest,
                graph_profile_digest: generation.graph_profile_digest,
                nodes: generation.nodes.clone(),
                edges: generation.edges.clone(),
                expected,
            });
            self.next = (self.next + 1) % self.entries.len();
        }
        expected
    }
}

fn retained_input_bytes(generation: &KnowledgeGenerationV2) -> Option<usize> {
    let mut bytes = size_of::<ExpectedInput>()
        .checked_add(
            generation
                .nodes
                .len()
                .checked_mul(size_of::<KnowledgeNodeV2>())?,
        )?
        .checked_add(
            generation
                .edges
                .len()
                .checked_mul(size_of::<KnowledgeEdgeV2>())?,
        )?;
    for node in &generation.nodes {
        bytes = bytes
            .checked_add(node.node_id.as_str().len())?
            .checked_add(node.node_kind_id.as_str().len())?
            .checked_add(
                node.supports
                    .len()
                    .checked_mul(size_of::<KnowledgeSupportV2>())?,
            )?;
        for support in &node.supports {
            bytes = bytes.checked_add(support.source_id.as_str().len())?;
        }
        if bytes > MAX_RETAINED_INPUT_BYTES {
            return None;
        }
    }
    for edge in &generation.edges {
        bytes = bytes
            .checked_add(edge.identity.source_node_id.as_str().len())?
            .checked_add(edge.identity.target_node_id.as_str().len())?
            .checked_add(
                edge.supports
                    .len()
                    .checked_mul(size_of::<KnowledgeSupportV2>())?,
            )?;
        if let KnowledgeRelationKindV2::Custom(id) = &edge.identity.relation {
            bytes = bytes.checked_add(id.as_str().len())?;
        }
        for support in &edge.supports {
            bytes = bytes.checked_add(support.source_id.as_str().len())?;
        }
        if bytes > MAX_RETAINED_INPUT_BYTES {
            return None;
        }
    }
    Some(bytes)
}

#[cfg(test)]
#[path = "generation_digest_memo_tests.rs"]
mod tests;
