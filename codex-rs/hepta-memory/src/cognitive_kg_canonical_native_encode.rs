//! Complete typed source layout. No projection string is hashed or shortened
//! by this transport, and canonical-count ceilings are not occurrence limits.

use super::ProjectionEdge;
use super::ProjectionNode;
use super::boundary;
use crate::CognitiveStoreError;

pub(super) const HEADER: usize = 64;
pub(super) const ROW: usize = 160;
pub(super) const WORK_HEADER: usize = 640;
const MAX_SOURCE: u64 = (1_u64 << 61) - 4096;

pub(super) struct Packet {
    pub(super) source: Vec<u8>,
    pub(super) output: [u8; HEADER],
    pub(super) workspace: Vec<u8>,
}

pub(super) fn total(nodes: usize, edges: usize) -> Result<usize, CognitiveStoreError> {
    nodes
        .checked_add(edges)
        .ok_or_else(|| boundary("canonical projection row count overflow"))
}

pub(super) fn workspace_bytes(nodes: usize, edges: usize) -> Result<usize, CognitiveStoreError> {
    total(nodes, edges)?
        .checked_mul(184)
        .and_then(|size| size.checked_add(WORK_HEADER))
        .ok_or_else(|| boundary("canonical projection workspace extent overflow"))
}

fn zeroed(size: usize) -> Result<Vec<u8>, CognitiveStoreError> {
    let mut value = Vec::new();
    value
        .try_reserve_exact(size)
        .map_err(|error| boundary(format!("canonical projection allocation: {error}")))?;
    value.resize(size, 0);
    Ok(value)
}

fn word(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn count(value: usize) -> Result<u64, CognitiveStoreError> {
    u64::try_from(value).map_err(|_| boundary("canonical projection extent is not u64"))
}

fn signed(bytes: &mut [u8], offset: usize, value: i64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn strings<const N: usize>(node: &[&str; N]) -> Result<usize, CognitiveStoreError> {
    node.iter().try_fold(0_usize, |sum, text| {
        sum.checked_add(text.len())
            .ok_or_else(|| boundary("canonical projection text extent overflow"))
    })
}

fn node_strings(node: &ProjectionNode) -> [&str; 6] {
    [
        &node.node_id,
        &node.canonical_entity_id,
        &node.entity_type,
        &node.label,
        &node.memory_id,
        &node.source_id,
    ]
}

fn edge_strings(edge: &ProjectionEdge) -> [&str; 7] {
    [
        &edge.edge_id,
        &edge.canonical_relation_id,
        &edge.from_node_id,
        &edge.to_node_id,
        &edge.relation,
        &edge.memory_id,
        &edge.source_id,
    ]
}

fn append_strings<const N: usize>(
    bytes: &mut Vec<u8>,
    row: usize,
    values: [&str; N],
) -> Result<(), CognitiveStoreError> {
    for (field, value) in values.into_iter().enumerate() {
        let start = count(bytes.len())?;
        let length = count(value.len())?;
        word(bytes, row + 16 * field, start);
        word(bytes, row + 16 * field + 8, length);
        bytes.extend_from_slice(value.as_bytes());
    }
    Ok(())
}

fn numbers(
    bytes: &mut [u8],
    row: usize,
    valid_from: i64,
    valid_to: Option<i64>,
    memory_revision: i64,
    source_revision: i64,
) {
    signed(bytes, row, valid_from);
    word(bytes, row + 8, u64::from(valid_to.is_some()));
    signed(bytes, row + 16, valid_to.unwrap_or(0));
    signed(bytes, row + 24, memory_revision);
    signed(bytes, row + 32, source_revision);
}

pub(super) fn encode(
    nodes: &[ProjectionNode],
    edges: &[ProjectionEdge],
) -> Result<Packet, CognitiveStoreError> {
    let edge_table = nodes
        .len()
        .checked_mul(144)
        .and_then(|bytes| bytes.checked_add(HEADER))
        .ok_or_else(|| boundary("canonical projection node table overflow"))?;
    let payload = edges
        .len()
        .checked_mul(160)
        .and_then(|bytes| bytes.checked_add(edge_table))
        .ok_or_else(|| boundary("canonical projection edge table overflow"))?;
    let mut extent = payload;
    for node in nodes {
        extent = extent
            .checked_add(strings(&node_strings(node))?)
            .ok_or_else(|| boundary("canonical projection source extent overflow"))?;
    }
    for edge in edges {
        extent = extent
            .checked_add(strings(&edge_strings(edge))?)
            .ok_or_else(|| boundary("canonical projection source extent overflow"))?;
    }
    if count(extent)? > MAX_SOURCE {
        return Err(boundary(
            "canonical projection framed SHA bit length is not representable",
        ));
    }
    let mut source = Vec::new();
    source
        .try_reserve_exact(extent)
        .map_err(|error| boundary(format!("canonical projection source allocation: {error}")))?;
    source.resize(payload, 0);
    for (index, value) in [
        1,
        count(nodes.len())?,
        count(edges.len())?,
        count(HEADER)?,
        count(edge_table)?,
        count(payload)?,
        count(extent)?,
        0,
    ]
    .into_iter()
    .enumerate()
    {
        word(&mut source, 8 * index, value);
    }
    for (index, node) in nodes.iter().enumerate() {
        let row = HEADER + 144 * index;
        append_strings(&mut source, row, node_strings(node))?;
        numbers(
            &mut source,
            row + 96,
            node.valid_from,
            node.valid_to,
            node.memory_revision,
            node.source_revision,
        );
    }
    for (index, edge) in edges.iter().enumerate() {
        let row = edge_table + 160 * index;
        append_strings(&mut source, row, edge_strings(edge))?;
        numbers(
            &mut source,
            row + 112,
            edge.valid_from,
            edge.valid_to,
            edge.memory_revision,
            edge.source_revision,
        );
    }
    if source.len() != extent {
        return Err(boundary(
            "canonical projection complete source extent changed",
        ));
    }
    Ok(Packet {
        source,
        output: [0; HEADER],
        workspace: zeroed(workspace_bytes(nodes.len(), edges.len())?)?,
    })
}
