//! Admit the entire private workspace and all three index permutations before
//! any successful generation is materialized.

use super::ProjectionEdge;
use super::ProjectionNode;
use super::boundary;
use super::encode;
use crate::CognitiveStoreError;

pub(super) fn word(bytes: &[u8], offset: usize) -> Result<u64, CognitiveStoreError> {
    let end = offset
        .checked_add(8)
        .ok_or_else(|| boundary("canonical projection word overflow"))?;
    let value: [u8; 8] = bytes
        .get(offset..end)
        .ok_or_else(|| boundary("canonical projection word is truncated"))?
        .try_into()
        .map_err(|_| boundary("canonical projection word has an invalid extent"))?;
    Ok(u64::from_le_bytes(value))
}

fn index(bytes: &[u8], offset: usize, bound: usize) -> Result<usize, CognitiveStoreError> {
    let value = usize::try_from(word(bytes, offset)?)
        .map_err(|_| boundary("canonical projection index is not representable"))?;
    if value >= bound {
        return Err(boundary("canonical projection index is out of range"));
    }
    Ok(value)
}

pub(super) fn digest(bytes: &[u8], offset: usize) -> Result<[u8; 32], CognitiveStoreError> {
    let end = offset
        .checked_add(32)
        .ok_or_else(|| boundary("canonical projection digest overflow"))?;
    bytes
        .get(offset..end)
        .ok_or_else(|| boundary("canonical projection digest is truncated"))?
        .try_into()
        .map_err(|_| boundary("canonical projection digest extent differs"))
}

pub(super) struct Admitted {
    pub(super) node_order: Vec<usize>,
    pub(super) edge_order: Vec<usize>,
    pub(super) node_groups: usize,
    pub(super) edge_groups: usize,
}

fn permutation(
    work: &[u8],
    offset: usize,
    count: usize,
) -> Result<Vec<usize>, CognitiveStoreError> {
    let mut seen = vec![false; count];
    let mut result = Vec::with_capacity(count);
    for position in 0..count {
        let value = index(work, offset + 8 * position, count)?;
        if std::mem::replace(&mut seen[value], true) {
            return Err(boundary(
                "canonical projection index permutation repeats a row",
            ));
        }
        result.push(value);
    }
    if seen.iter().any(|value| !value) {
        return Err(boundary(
            "canonical projection index permutation omits a row",
        ));
    }
    Ok(result)
}

pub(super) fn node_base(index: usize) -> usize {
    encode::WORK_HEADER + encode::ROW * index
}

pub(super) fn edge_base(nodes: usize, index: usize) -> usize {
    encode::WORK_HEADER + encode::ROW * (nodes + index)
}

fn header_count(header: &[u8], offset: usize, expected: usize) -> Result<(), CognitiveStoreError> {
    if word(header, offset)?
        != u64::try_from(expected)
            .map_err(|_| boundary("canonical projection expected count is not u64"))?
    {
        return Err(boundary(
            "canonical projection reply changed original row counts",
        ));
    }
    Ok(())
}

pub(super) fn header(
    bytes: &[u8],
    written: u32,
    nodes: usize,
    edges: usize,
) -> Result<u64, CognitiveStoreError> {
    if written != 64 || bytes.len() != 64 || word(bytes, 0)? != 1 {
        return Err(boundary(
            "canonical projection reply version or extent is invalid",
        ));
    }
    header_count(bytes, 32, nodes)?;
    header_count(bytes, 40, edges)?;
    let status = word(bytes, 8)?;
    if status > 10 {
        return Err(boundary(
            "canonical projection returned an unknown semantic status",
        ));
    }
    if status == 0 && (word(bytes, 16)? != 0 || word(bytes, 24)? != 0) {
        return Err(boundary(
            "canonical projection success carries a rejection index",
        ));
    }
    if status != 0 && (word(bytes, 48)? != 0 || word(bytes, 56)? != 0) {
        return Err(boundary(
            "canonical projection rejection carries a partial generation",
        ));
    }
    Ok(status)
}

pub(super) fn admit(
    header: &[u8],
    work: &[u8],
    nodes: &[ProjectionNode],
    edges: &[ProjectionEdge],
) -> Result<Admitted, CognitiveStoreError> {
    let count = encode::total(nodes.len(), edges.len())?;
    if work.len() != encode::workspace_bytes(nodes.len(), edges.len())? {
        return Err(boundary("canonical projection workspace extent changed"));
    }
    let arrays = encode::WORK_HEADER + encode::ROW * count;
    let node_order = permutation(work, arrays, nodes.len())?;
    let edge_order = permutation(work, arrays + 8 * nodes.len(), edges.len())?;
    let occurrence_order = permutation(work, arrays + 16 * count, nodes.len())?;
    let mut is_last_occurrence = vec![false; nodes.len()];
    for (position, current) in occurrence_order.iter().copied().enumerate() {
        if position > 0 {
            let previous = occurrence_order[position - 1];
            let comparison = nodes[previous].node_id.cmp(&nodes[current].node_id);
            if comparison.is_gt() || (comparison.is_eq() && previous >= current) {
                return Err(boundary(
                    "canonical projection occurrence permutation is not canonical",
                ));
            }
            if comparison.is_lt() {
                is_last_occurrence[previous] = true;
            }
        }
        if position + 1 == occurrence_order.len() {
            is_last_occurrence[current] = true;
        }
    }

    let mut node_groups = 0_usize;
    let mut previous_node: Option<usize> = None;
    let mut representative = 0_usize;
    for current in node_order.iter().copied() {
        let base = node_base(current);
        if word(work, base)? != current as u64 || word(work, base + 24)? != 0 {
            return Err(boundary(
                "canonical projection node record identity changed",
            ));
        }
        let first = index(work, base + 8, nodes.len())?;
        let group = usize::try_from(word(work, base + 16)?)
            .map_err(|_| boundary("canonical projection node group is not representable"))?;
        let is_new = previous_node.is_none_or(|previous| {
            nodes[previous].canonical_entity_id != nodes[current].canonical_entity_id
        });
        if is_new {
            if first != current || group != node_groups {
                return Err(boundary(
                    "canonical projection node group boundary is invalid",
                ));
            }
            if previous_node.is_some_and(|previous| {
                nodes[previous].canonical_entity_id >= nodes[current].canonical_entity_id
            }) {
                return Err(boundary("canonical projection node groups are not ordered"));
            }
            representative = current;
            node_groups += 1;
        } else {
            let previous =
                previous_node.ok_or_else(|| boundary("canonical projection missing prior node"))?;
            if first != representative
                || group
                    != node_groups
                        .checked_sub(1)
                        .ok_or_else(|| boundary("canonical projection node group is empty"))?
                || previous >= current
            {
                return Err(boundary(
                    "canonical projection node group did not retain original order",
                ));
            }
            let first_base = node_base(representative);
            if digest(work, base + 32)? != digest(work, first_base + 32)?
                || digest(work, base + 64)? != digest(work, first_base + 64)?
            {
                return Err(boundary(
                    "canonical projection node group changed shared digests",
                ));
            }
        }
        if nodes[first].canonical_entity_id != nodes[current].canonical_entity_id {
            return Err(boundary("canonical projection node representative differs"));
        }
        if nodes[first].entity_type != nodes[current].entity_type
            || nodes[first].label != nodes[current].label
        {
            return Err(boundary(
                "canonical projection accepted conflicting complete node fields",
            ));
        }
        previous_node = Some(current);
    }

    let mut edge_groups = 0_usize;
    let mut previous_edge: Option<usize> = None;
    let mut previous_key: Option<(&str, [u8; 32], &str)> = None;
    let mut group_validity = [0_u8; 32];
    for current in edge_order.iter().copied() {
        let base = edge_base(nodes.len(), current);
        if word(work, base)? != current as u64 {
            return Err(boundary(
                "canonical projection edge record identity changed",
            ));
        }
        let source = index(work, base + 8, nodes.len())?;
        let target = index(work, base + 16, nodes.len())?;
        if !is_last_occurrence[source]
            || !is_last_occurrence[target]
            || nodes[source].node_id != edges[current].from_node_id
            || nodes[target].node_id != edges[current].to_node_id
        {
            return Err(boundary(
                "canonical projection edge did not select the last exact occurrence",
            ));
        }
        let key = (
            nodes[source].canonical_entity_id.as_str(),
            digest(work, base + 32)?,
            nodes[target].canonical_entity_id.as_str(),
        );
        let group = usize::try_from(word(work, base + 24)?)
            .map_err(|_| boundary("canonical projection edge group is not representable"))?;
        let validity = digest(work, base + 128)?;
        if previous_key.is_none_or(|previous| previous != key) {
            if group != edge_groups || previous_key.is_some_and(|previous| previous >= key) {
                return Err(boundary(
                    "canonical projection edge group boundary or order differs",
                ));
            }
            edge_groups += 1;
            group_validity = validity;
        } else {
            if group
                != edge_groups
                    .checked_sub(1)
                    .ok_or_else(|| boundary("canonical projection edge group is empty"))?
                || validity != group_validity
            {
                return Err(boundary(
                    "canonical projection edge group changed its full validity-set digest",
                ));
            }
            let previous =
                previous_edge.ok_or_else(|| boundary("canonical projection missing prior edge"))?;
            if support_key(work, nodes.len(), &edges[previous], previous)?
                > support_key(work, nodes.len(), &edges[current], current)?
            {
                return Err(boundary(
                    "canonical projection edge supports are not in derived order",
                ));
            }
        }
        previous_edge = Some(current);
        previous_key = Some(key);
    }
    header_count(header, 48, node_groups)?;
    header_count(header, 56, edge_groups)?;
    Ok(Admitted {
        node_order,
        edge_order,
        node_groups,
        edge_groups,
    })
}

type SupportKey<'a> = (&'a str, u64, [u8; 32], [u8; 32], i64, Option<i64>);

fn support_key<'a>(
    work: &[u8],
    nodes: usize,
    edge: &'a ProjectionEdge,
    index: usize,
) -> Result<SupportKey<'a>, CognitiveStoreError> {
    let base = edge_base(nodes, index);
    let revision = u64::try_from(edge.memory_revision)
        .map_err(|_| boundary("canonical projection accepted a negative edge revision"))?;
    if revision == 0 {
        return Err(boundary(
            "canonical projection accepted a zero edge revision",
        ));
    }
    Ok((
        edge.edge_id.as_str(),
        revision,
        digest(work, base + 64)?,
        digest(work, base + 96)?,
        edge.valid_from,
        edge.valid_to,
    ))
}
