//! Typed materialization of the complete canonical-projection HIA result.
//!
//! HIA selects the original first semantic rejection and owns grouping,
//! occurrence resolution, support ordering and all adapter framed digests.
//! The complete source and workspace stay alive through the synchronous ABI.
//! Successful results require the full index and group admission first.

use codex_hepta_kg::KnowledgeEdgeIdentityV2;
use codex_hepta_kg::KnowledgeEdgeV2;
use codex_hepta_kg::KnowledgeNodeV2;
use codex_hepta_kg::KnowledgeRelationKindV2;
use codex_hepta_kg::KnowledgeSupportV2;
use codex_hepta_types::BoundedValueError;
use codex_hepta_types::Digest32;
use codex_hepta_types::IdentityError;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

use super::ProjectionEdge;
use super::ProjectionNode;
use crate::CognitiveStoreError;

#[path = "cognitive_kg_canonical_native_decode.rs"]
mod decode;
#[path = "cognitive_kg_canonical_native_encode.rs"]
mod encode;

fn boundary(message: impl Into<String>) -> CognitiveStoreError {
    CognitiveStoreError::NativeBoundary(message.into())
}

fn accepted_id(value: &str) -> Result<StableId, CognitiveStoreError> {
    StableId::new(value).map_err(|error| {
        boundary(format!(
            "canonical projection accepted an invalid stable identity: {error}"
        ))
    })
}

fn accepted_revision(value: i64) -> Result<Revision, CognitiveStoreError> {
    let value = u64::try_from(value)
        .map_err(|_| boundary("canonical projection accepted a negative revision"))?;
    Revision::new(value).map_err(|error| {
        boundary(format!(
            "canonical projection accepted an invalid revision: {error}"
        ))
    })
}

fn rejected_id(value: &str, label: &str, detail: u64) -> CognitiveStoreError {
    let error = match StableId::new(value) {
        Err(error) => error,
        Ok(_) => return boundary("canonical projection rejected a valid stable identity"),
    };
    let expected = match error {
        IdentityError::Bounded(BoundedValueError::Empty) => 1,
        IdentityError::Bounded(BoundedValueError::TooLarge { .. }) => 2,
        IdentityError::Bounded(BoundedValueError::Nul) => 3,
        IdentityError::InvalidCharacter => 4,
        _ => {
            return boundary("canonical projection identity rejection is not the original grammar");
        }
    };
    if detail != expected {
        return boundary("canonical projection identity rejection detail differs");
    }
    CognitiveStoreError::Corrupt(format!("{label} is not stable: {error}"))
}

fn semantic_rejection(
    header: &[u8],
    status: u64,
    nodes: &[ProjectionNode],
    edges: &[ProjectionEdge],
) -> CognitiveStoreError {
    let decoded = (|| {
        let index = usize::try_from(decode::word(header, 16)?)
            .map_err(|_| boundary("canonical projection rejection index is not representable"))?;
        let detail = decode::word(header, 24)?;
        if !matches!(status, 1 | 2 | 5 | 8) && detail != 0 {
            return Err(boundary(
                "canonical projection rejection has a noncanonical detail",
            ));
        }
        let error = match status {
            1..=5 => {
                let node = nodes.get(index).ok_or_else(|| {
                    boundary("canonical projection node rejection index is out of range")
                })?;
                match status {
                    1 => rejected_id(&node.canonical_entity_id, "canonical entity id", detail),
                    2 => rejected_id(&node.node_id, "KG node occurrence id", detail),
                    3 if node.memory_revision < 0 => CognitiveStoreError::Corrupt(
                        "KG node memory revision is negative".to_string(),
                    ),
                    4 if node.memory_revision == 0 => CognitiveStoreError::Corrupt(format!(
                        "KG node memory revision is invalid: {}",
                        IdentityError::Zero
                    )),
                    5 => {
                        let first = nodes[..index]
                            .iter()
                            .find(|first| first.canonical_entity_id == node.canonical_entity_id)
                            .ok_or_else(|| {
                                boundary(
                                    "canonical projection conflict has no earlier canonical node",
                                )
                            })?;
                        let expected = if first.entity_type != node.entity_type {
                            1
                        } else if first.label != node.label {
                            2
                        } else {
                            0
                        };
                        if expected == 0 || detail != expected {
                            return Err(boundary(
                                "canonical projection conflict does not match complete original fields",
                            ));
                        }
                        CognitiveStoreError::Conflict(
                            "canonical KG node supports disagree on kind or payload".to_string(),
                        )
                    }
                    _ => {
                        return Err(boundary(
                            "canonical projection node rejection contradicts its input",
                        ));
                    }
                }
            }
            6..=10 => {
                let edge = edges.get(index).ok_or_else(|| {
                    boundary("canonical projection edge rejection index is out of range")
                })?;
                match status {
                    6 if !nodes.iter().any(|node| node.node_id == edge.from_node_id) => {
                        CognitiveStoreError::Corrupt(
                            "KG edge source occurrence has no canonical node identity".to_string(),
                        )
                    }
                    7 if !nodes.iter().any(|node| node.node_id == edge.to_node_id) => {
                        CognitiveStoreError::Corrupt(
                            "KG edge target occurrence has no canonical node identity".to_string(),
                        )
                    }
                    8 => rejected_id(&edge.edge_id, "KG edge occurrence id", detail),
                    9 if edge.memory_revision < 0 => CognitiveStoreError::Corrupt(
                        "KG edge memory revision is negative".to_string(),
                    ),
                    10 if edge.memory_revision == 0 => CognitiveStoreError::Corrupt(format!(
                        "KG edge memory revision is invalid: {}",
                        IdentityError::Zero
                    )),
                    _ => {
                        return Err(boundary(
                            "canonical projection edge rejection contradicts its input",
                        ));
                    }
                }
            }
            _ => {
                return Err(boundary(
                    "canonical projection semantic rejection has an unknown status",
                ));
            }
        };
        Ok(error)
    })();
    match decoded {
        Ok(error) | Err(error) => error,
    }
}

pub(super) fn construct(
    nodes: &[ProjectionNode],
    edges: &[ProjectionEdge],
) -> Result<(Vec<KnowledgeNodeV2>, Vec<KnowledgeEdgeV2>), CognitiveStoreError> {
    let mut packet = encode::encode(nodes, edges)?;
    let written = codex_utils_hia_native::memory_projection_canonicalize(
        &packet.source,
        &mut packet.output,
        &mut packet.workspace,
    )
    .map_err(|error| boundary(format!("canonical projection native ABI: {error}")))?;
    let status = decode::header(&packet.output, written, nodes.len(), edges.len())?;
    if status != 0 {
        return Err(semantic_rejection(&packet.output, status, nodes, edges));
    }
    materialize(&packet, nodes, edges)
}

fn materialize(
    packet: &encode::Packet,
    nodes: &[ProjectionNode],
    edges: &[ProjectionEdge],
) -> Result<(Vec<KnowledgeNodeV2>, Vec<KnowledgeEdgeV2>), CognitiveStoreError> {
    let admitted = decode::admit(&packet.output, &packet.workspace, nodes, edges)?;
    let work = &packet.workspace;
    let mut canonical_nodes = Vec::<KnowledgeNodeV2>::with_capacity(admitted.node_groups);
    for index in admitted.node_order {
        let node = &nodes[index];
        let base = decode::node_base(index);
        let group = usize::try_from(decode::word(work, base + 16)?)
            .map_err(|_| boundary("canonical projection admitted node group differs"))?;
        let support = KnowledgeSupportV2 {
            source_id: accepted_id(&node.node_id)?,
            source_revision: accepted_revision(node.memory_revision)?,
            source_fact_digest: Digest32::from_array(decode::digest(work, base + 96)?),
            validity_digest: Digest32::from_array(decode::digest(work, base + 128)?),
            valid_from_unix_seconds: Some(node.valid_from),
            valid_to_unix_seconds: node.valid_to,
            tombstoned: false,
        };
        if group == canonical_nodes.len() {
            let kind = Digest32::from_array(decode::digest(work, base + 32)?);
            canonical_nodes.push(KnowledgeNodeV2 {
                node_id: accepted_id(&node.canonical_entity_id)?,
                node_kind_id: accepted_id(&format!("kg-kind:v1:{kind}"))?,
                payload_digest: Digest32::from_array(decode::digest(work, base + 64)?),
                supports: Vec::new(),
            });
        }
        canonical_nodes
            .get_mut(group)
            .ok_or_else(|| boundary("canonical projection admitted node group is missing"))?
            .supports
            .push(support);
    }
    let mut canonical_edges = Vec::<KnowledgeEdgeV2>::with_capacity(admitted.edge_groups);
    for index in admitted.edge_order {
        let edge = &edges[index];
        let base = decode::edge_base(nodes.len(), index);
        let group = usize::try_from(decode::word(work, base + 24)?)
            .map_err(|_| boundary("canonical projection admitted edge group differs"))?;
        let support = KnowledgeSupportV2 {
            source_id: accepted_id(&edge.edge_id)?,
            source_revision: accepted_revision(edge.memory_revision)?,
            source_fact_digest: Digest32::from_array(decode::digest(work, base + 64)?),
            validity_digest: Digest32::from_array(decode::digest(work, base + 96)?),
            valid_from_unix_seconds: Some(edge.valid_from),
            valid_to_unix_seconds: edge.valid_to,
            tombstoned: false,
        };
        if group == canonical_edges.len() {
            let source = usize::try_from(decode::word(work, base + 8)?)
                .map_err(|_| boundary("canonical projection admitted source differs"))?;
            let target = usize::try_from(decode::word(work, base + 16)?)
                .map_err(|_| boundary("canonical projection admitted target differs"))?;
            let relation = Digest32::from_array(decode::digest(work, base + 32)?);
            canonical_edges.push(KnowledgeEdgeV2 {
                identity: KnowledgeEdgeIdentityV2 {
                    source_node_id: accepted_id(&nodes[source].canonical_entity_id)?,
                    relation: KnowledgeRelationKindV2::Custom(accepted_id(&format!(
                        "kg-rel-kind:v1:{relation}"
                    ))?),
                    target_node_id: accepted_id(&nodes[target].canonical_entity_id)?,
                },
                confidence: ProbabilityQ32::ONE,
                validity_digest: Digest32::from_array(decode::digest(work, base + 128)?),
                supports: Vec::new(),
            });
        }
        canonical_edges
            .get_mut(group)
            .ok_or_else(|| boundary("canonical projection admitted edge group is missing"))?
            .supports
            .push(support);
    }
    Ok((canonical_nodes, canonical_edges))
}

#[cfg(test)]
#[path = "cognitive_kg_canonical_native_tests.rs"]
mod tests;
