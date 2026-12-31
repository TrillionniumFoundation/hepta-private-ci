//! Frame and admit the native Engram graph expansion before publishing distances.

use super::EngramErrorV1;
use super::IndexedSnapshot;
use super::MAX_ENGRAM_NODES;
use super::MAX_ENGRAM_SYNAPSES;
use super::relation_code;

const HEADER_BYTES: usize = 64;
const NODE_BYTES: usize = 8;
const EDGE_BYTES: usize = 16;
const BUFFER_CAPACITY: usize = 1_048_576;
const _: () = assert!(
    HEADER_BYTES + NODE_BYTES * MAX_ENGRAM_NODES + EDGE_BYTES * MAX_ENGRAM_SYNAPSES
        <= BUFFER_CAPACITY
);

#[cfg(feature = "hia-native")]
pub(super) fn expand(
    graph: &IndexedSnapshot<'_>,
    distance: &mut [u8],
    hops: u8,
) -> Result<(), EngramErrorV1> {
    expand_with(
        graph,
        distance,
        hops,
        codex_utils_hia_native::memory_engram_expansion,
    )
}

pub(super) fn expand_with<E>(
    graph: &IndexedSnapshot<'_>,
    distance: &mut [u8],
    hops: u8,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, E>,
) -> Result<(), EngramErrorV1> {
    let count = graph.snapshot.nodes.len();
    let edge_count = graph.snapshot.synapses.len();
    if count > MAX_ENGRAM_NODES
        || edge_count > MAX_ENGRAM_SYNAPSES
        || distance.len() != count
        || graph.endpoints.len() != edge_count
        || graph
            .endpoints
            .iter()
            .any(|&(source, target)| usize::from(source) >= count || usize::from(target) >= count)
    {
        return Err(EngramErrorV1::Arithmetic);
    }
    let count_word = u64::try_from(count).map_err(|_| EngramErrorV1::Arithmetic)?;
    let edges_word = u64::try_from(edge_count).map_err(|_| EngramErrorV1::Arithmetic)?;
    let mut source =
        Vec::with_capacity(HEADER_BYTES + NODE_BYTES * count + EDGE_BYTES * edge_count);
    for word in [1, count_word, edges_word, u64::from(hops), 0, 0, 0, 0] {
        source.extend_from_slice(&word.to_le_bytes());
    }
    for &value in distance.iter() {
        source.extend_from_slice(&u64::from(value).to_le_bytes());
    }
    let mut has_nonzero_edge = false;
    for (&(source_id, target_id), edge) in graph.endpoints.iter().zip(&graph.snapshot.synapses) {
        has_nonzero_edge |= edge.weight.raw() != 0;
        let packed = u64::from(source_id)
            | (u64::from(target_id) << 16)
            | (u64::from(relation_code(edge.relation)) << 32);
        source.extend_from_slice(&packed.to_le_bytes());
        // Only zero is inert. Preserve every signed weight bit, including i64::MIN.
        source.extend_from_slice(&edge.weight.raw().to_le_bytes());
    }
    let mut output = vec![0_u8; HEADER_BYTES + NODE_BYTES * count];
    let written = invoke(&source, &mut output, &mut []).map_err(|_| EngramErrorV1::Arithmetic)?;
    if usize::try_from(written).map_err(|_| EngramErrorV1::Arithmetic)? != output.len()
        || output[..HEADER_BYTES] != source[..HEADER_BYTES]
    {
        return Err(EngramErrorV1::Arithmetic);
    }

    // These are reply consistency checks, not a second graph traversal.
    // Admit all bytes before changing any caller-owned distance.
    let can_expand = hops != 0 && has_nonzero_edge && distance.contains(&0);
    let mut next = Vec::with_capacity(count);
    for (&before, chunk) in distance
        .iter()
        .zip(output[HEADER_BYTES..].chunks_exact(NODE_BYTES))
    {
        let value = u64::from_le_bytes(chunk.try_into().map_err(|_| EngramErrorV1::Arithmetic)?);
        let value = u8::try_from(value).map_err(|_| EngramErrorV1::Arithmetic)?;
        if ((before != u8::MAX || !can_expand) && value != before)
            || (before == u8::MAX && value != u8::MAX && (value == 0 || value > hops))
        {
            return Err(EngramErrorV1::Arithmetic);
        }
        next.push(value);
    }
    distance.copy_from_slice(&next);
    Ok(())
}
