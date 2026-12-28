//! Test-only complete original SQLite projection calculation from bf050.
//! The original KG builder/validators remain shared downstream dependencies.
//! Every function body below is the frozen original; none calls the new memo.
use crate::CognitiveStoreError;
use crate::cognitive_kg_store::ProjectionEdge;
use crate::cognitive_kg_store::ProjectionNode;
use crate::framing::frame_part;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_kg::KnowledgeEdgeIdentityV2;
use codex_hepta_kg::KnowledgeEdgeV2;
use codex_hepta_kg::KnowledgeGenerationV2;
use codex_hepta_kg::KnowledgeNodeV2;
use codex_hepta_kg::KnowledgeProjectionInputV2;
use codex_hepta_kg::KnowledgeRelationKindV2;
use codex_hepta_kg::KnowledgeSupportV2;
use codex_hepta_kg::build_complete_generation;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use sha2::Digest;
use sha2::Sha256;
use std::collections::BTreeMap;
const KG_GRAPH_PROFILE_V2: &[u8] = b"hepta:cognitive:kg-sqlite-adapter:v1";

pub(crate) fn canonical_generation_from_projection(
    generation: u64,
    source_snapshot_sha256: &Sha256Digest,
    generation_vector_digest: Digest32,
    nodes: &[ProjectionNode],
    edges: &[ProjectionEdge],
) -> Result<KnowledgeGenerationV2, CognitiveStoreError> {
    let source_snapshot_digest = digest32_from_sha256(source_snapshot_sha256)?;
    let graph_profile_digest = Digest32::of_bytes(KG_GRAPH_PROFILE_V2);

    let mut occurrence_to_canonical = BTreeMap::<String, StableId>::new();
    let mut canonical_nodes =
        BTreeMap::<StableId, (&ProjectionNode, Vec<KnowledgeSupportV2>)>::new();
    for node in nodes {
        let canonical_id = stable_id(&node.canonical_entity_id, "canonical entity id")?;
        occurrence_to_canonical.insert(node.node_id.clone(), canonical_id.clone());
        let support = node_support(node)?;
        match canonical_nodes.entry(canonical_id) {
            std::collections::btree_map::Entry::Vacant(entry) => {
                entry.insert((node, vec![support]));
            }
            std::collections::btree_map::Entry::Occupied(mut entry) => {
                let (first_node, supports) = entry.get_mut();
                if first_node.entity_type != node.entity_type || first_node.label != node.label {
                    return Err(CognitiveStoreError::Conflict(
                        "canonical KG node supports disagree on kind or payload".to_string(),
                    ));
                }
                supports.push(support);
            }
        }
    }

    let canonical_nodes = canonical_nodes
        .into_iter()
        .map(|(node_id, (node, supports))| {
            Ok(KnowledgeNodeV2 {
                node_id,
                node_kind_id: stable_digest_id(
                    "kg-kind:v1:",
                    b"hepta:cognitive:kg-node-kind:v1",
                    &[node.entity_type.as_bytes()],
                )?,
                payload_digest: framed_digest32(
                    b"hepta:cognitive:kg-node-payload:v1",
                    &[
                        node.canonical_entity_id.as_bytes(),
                        node.entity_type.as_bytes(),
                        node.label.as_bytes(),
                    ],
                ),
                supports,
            })
        })
        .collect::<Result<Vec<_>, CognitiveStoreError>>()?;

    let mut canonical_edges = BTreeMap::<KnowledgeEdgeIdentityV2, Vec<KnowledgeSupportV2>>::new();
    for edge in edges {
        let source_node_id = occurrence_to_canonical
            .get(&edge.from_node_id)
            .cloned()
            .ok_or_else(|| {
                CognitiveStoreError::Corrupt(
                    "KG edge source occurrence has no canonical node identity".to_string(),
                )
            })?;
        let target_node_id = occurrence_to_canonical
            .get(&edge.to_node_id)
            .cloned()
            .ok_or_else(|| {
                CognitiveStoreError::Corrupt(
                    "KG edge target occurrence has no canonical node identity".to_string(),
                )
            })?;
        let identity = KnowledgeEdgeIdentityV2 {
            source_node_id,
            relation: canonical_relation_kind(&edge.relation)?,
            target_node_id,
        };
        canonical_edges
            .entry(identity)
            .or_default()
            .push(edge_support(edge)?);
    }
    let canonical_edges = canonical_edges
        .into_iter()
        .map(|(identity, mut supports)| {
            supports.sort();
            let support_validity = supports
                .iter()
                .map(|support| support.validity_digest.as_array().as_slice())
                .collect::<Vec<_>>();
            KnowledgeEdgeV2 {
                identity,
                confidence: ProbabilityQ32::ONE,
                validity_digest: framed_digest32(
                    b"hepta:cognitive:kg-edge-validity-set:v1",
                    &support_validity,
                ),
                supports,
            }
        })
        .collect::<Vec<_>>();

    let generation = Generation::new(generation).map_err(|error| {
        CognitiveStoreError::Corrupt(format!("invalid KG generation identity: {error}"))
    })?;
    build_complete_generation(
        generation,
        KnowledgeProjectionInputV2 {
            source_snapshot_digest,
            generation_vector_digest,
            graph_profile_digest,
            complete_source_cut: true,
            nodes: canonical_nodes,
            edges: canonical_edges,
        },
    )
    .map_err(|error| {
        CognitiveStoreError::Corrupt(format!(
            "canonical hepta-kg V2 generation rejected SQLite projection: {error}"
        ))
    })
}

fn node_support(node: &ProjectionNode) -> Result<KnowledgeSupportV2, CognitiveStoreError> {
    Ok(KnowledgeSupportV2 {
        source_id: stable_id(&node.node_id, "KG node occurrence id")?,
        source_revision: revision_from_i64(node.memory_revision, "KG node memory revision")?,
        source_fact_digest: framed_digest32(
            b"hepta:cognitive:kg-node-support:v1",
            &[
                node.node_id.as_bytes(),
                node.canonical_entity_id.as_bytes(),
                node.entity_type.as_bytes(),
                node.label.as_bytes(),
                node.memory_id.as_bytes(),
                &node.memory_revision.to_be_bytes(),
                node.source_id.as_bytes(),
                &node.source_revision.to_be_bytes(),
            ],
        ),
        validity_digest: validity_digest(node.valid_from, node.valid_to),
        valid_from_unix_seconds: Some(node.valid_from),
        valid_to_unix_seconds: node.valid_to,
        tombstoned: false,
    })
}

fn edge_support(edge: &ProjectionEdge) -> Result<KnowledgeSupportV2, CognitiveStoreError> {
    Ok(KnowledgeSupportV2 {
        source_id: stable_id(&edge.edge_id, "KG edge occurrence id")?,
        source_revision: revision_from_i64(edge.memory_revision, "KG edge memory revision")?,
        source_fact_digest: framed_digest32(
            b"hepta:cognitive:kg-edge-support:v1",
            &[
                edge.edge_id.as_bytes(),
                edge.from_node_id.as_bytes(),
                edge.to_node_id.as_bytes(),
                edge.relation.as_bytes(),
                edge.memory_id.as_bytes(),
                &edge.memory_revision.to_be_bytes(),
                edge.source_id.as_bytes(),
                &edge.source_revision.to_be_bytes(),
            ],
        ),
        validity_digest: validity_digest(edge.valid_from, edge.valid_to),
        valid_from_unix_seconds: Some(edge.valid_from),
        valid_to_unix_seconds: edge.valid_to,
        tombstoned: false,
    })
}

fn validity_digest(valid_from: i64, valid_to: Option<i64>) -> Digest32 {
    framed_digest32(
        b"hepta:cognitive:kg-validity:v1",
        &[
            &valid_from.to_be_bytes(),
            &valid_to.unwrap_or(i64::MIN).to_be_bytes(),
        ],
    )
}

fn revision_from_i64(value: i64, label: &str) -> Result<Revision, CognitiveStoreError> {
    let value = u64::try_from(value)
        .map_err(|_| CognitiveStoreError::Corrupt(format!("{label} is negative")))?;
    Revision::new(value)
        .map_err(|error| CognitiveStoreError::Corrupt(format!("{label} is invalid: {error}")))
}

fn stable_id(value: &str, label: &str) -> Result<StableId, CognitiveStoreError> {
    StableId::new(value.to_string())
        .map_err(|error| CognitiveStoreError::Corrupt(format!("{label} is not stable: {error}")))
}

fn stable_digest_id(
    prefix: &str,
    domain: &[u8],
    parts: &[&[u8]],
) -> Result<StableId, CognitiveStoreError> {
    stable_id(
        &format!("{prefix}{}", framed_sha256_hex(domain, parts)),
        "derived KG stable id",
    )
}

fn digest32_from_sha256(value: &Sha256Digest) -> Result<Digest32, CognitiveStoreError> {
    value
        .as_str()
        .parse()
        .map_err(|error| CognitiveStoreError::Corrupt(format!("invalid KG digest: {error}")))
}

fn framed_sha256_hex(domain: &[u8], parts: &[&[u8]]) -> String {
    framed_digest32(domain, parts).to_string()
}

fn framed_digest32(domain: &[u8], parts: &[&[u8]]) -> Digest32 {
    let mut hasher = Sha256::new();
    frame_part(&mut hasher, domain);
    for part in parts {
        frame_part(&mut hasher, part);
    }
    let output = hasher.finalize();
    let mut bytes = [0_u8; 32];
    bytes.copy_from_slice(&output);
    Digest32::from_array(bytes)
}

pub(crate) fn canonical_relation_kind(
    relation: &str,
) -> Result<KnowledgeRelationKindV2, CognitiveStoreError> {
    Ok(KnowledgeRelationKindV2::Custom(stable_digest_id(
        "kg-rel-kind:v1:",
        b"hepta:cognitive:kg-relation-kind:v1",
        &[relation.as_bytes()],
    )?))
}
