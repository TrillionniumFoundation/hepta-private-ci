use std::any::TypeId;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::source16d_v1 as source;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid fixture identity")
}

fn current_empty() -> crate::KnowledgeGenerationV2 {
    crate::build_complete_generation(
        Generation::new(1).expect("generation"),
        crate::KnowledgeProjectionInputV2 {
            source_snapshot_digest: Digest32::of_bytes(b"source-cut"),
            generation_vector_digest: Digest32::of_bytes(b"generation-vector"),
            graph_profile_digest: Digest32::of_bytes(b"graph-profile"),
            complete_source_cut: true,
            nodes: Vec::new(),
            edges: Vec::new(),
        },
    )
    .expect("complete current generation")
}

fn source_empty() -> source::KnowledgeGenerationV2 {
    source::build_complete_generation(
        Generation::new(1).expect("generation"),
        source::KnowledgeProjectionInputV2 {
            source_snapshot_digest: Digest32::of_bytes(b"source-cut"),
            generation_vector_digest: Digest32::of_bytes(b"generation-vector"),
            graph_profile_digest: Digest32::of_bytes(b"graph-profile"),
            complete_source_cut: true,
            nodes: Vec::new(),
            edges: Vec::new(),
        },
    )
    .expect("complete source generation")
}

#[test]
fn profiles_keep_distinct_nominal_types_and_original_validation_precedence() {
    assert_ne!(
        TypeId::of::<crate::KnowledgeGenerationV2>(),
        TypeId::of::<source::KnowledgeGenerationV2>()
    );
    assert_ne!(
        TypeId::of::<crate::VerifiedKnowledgeGenerationV2>(),
        TypeId::of::<source::VerifiedKnowledgeGenerationV2>()
    );
    let mut current = current_empty();
    let mut historical = source_empty();
    current.nodes = ["node:b", "node:a"]
        .into_iter()
        .map(|node| crate::KnowledgeNodeV2 {
            node_id: id(node),
            node_kind_id: id("kind:entity"),
            payload_digest: Digest32::ZERO,
            supports: Vec::new(),
        })
        .collect();
    historical.nodes = ["node:b", "node:a"]
        .into_iter()
        .map(|node| source::KnowledgeNodeV2 {
            node_id: id(node),
            node_kind_id: id("kind:entity"),
            payload_digest: Digest32::ZERO,
            supports: Vec::new(),
        })
        .collect();
    assert_eq!(
        current.validate(),
        Err(crate::KnowledgeGenerationErrorV2::EmptyDigest(
            "node_payload"
        ))
    );
    assert_eq!(
        historical.validate(),
        Err(source::KnowledgeGenerationErrorV2::NonCanonicalNodeOrder)
    );
    assert_eq!(current.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(historical.authority, AuthorityPosture::DENY_ALL);
}

#[test]
fn source_reference_and_indexed_queries_keep_the_original_plan_shape_bound() {
    let current = current_empty();
    let historical = source_empty();
    assert_eq!(
        crate::MAX_KNOWLEDGE_NODES_V2,
        source::MAX_KNOWLEDGE_NODES_V2
    );
    let seeds: Vec<_> = (0..=source::MAX_KNOWLEDGE_NODES_V2)
        .map(|index| id(&format!("seed:{index}")))
        .collect();
    let current_query = crate::KnowledgeRelationQueryV2 {
        query_id: id("query:over-source-shape-bound"),
        generation_digest: current.generation_digest,
        seed_node_ids: seeds.clone(),
        relation_kinds: Vec::new(),
        valid_at_unix_seconds: None,
        maximum_edges: 1,
    };
    let source_query = source::KnowledgeRelationQueryV2 {
        query_id: id("query:over-source-shape-bound"),
        generation_digest: historical.generation_digest,
        seed_node_ids: seeds,
        relation_kinds: Vec::new(),
        valid_at_unix_seconds: None,
        maximum_edges: 1,
    };
    let reference = crate::query_relations(&current, current_query.clone())
        .expect("current owner reference API retains its original unbounded shape");
    assert!(reference.edges.is_empty());
    assert_eq!(reference.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        crate::query_relations_external(&current, current_query, None),
        Err(crate::KnowledgeQueryAdmissionErrorV2::Query(
            crate::KnowledgeGenerationErrorV2::InvalidQueryLimit
        ))
    );
    assert_eq!(
        source::query_relations(&historical, source_query.clone()),
        Err(source::KnowledgeGenerationErrorV2::InvalidQueryLimit)
    );
    let indexed = source::VerifiedKnowledgeGenerationV2::new(historical)
        .expect("independently verified source index");
    assert_eq!(
        indexed.query_relations(source_query),
        Err(source::KnowledgeGenerationErrorV2::InvalidQueryLimit)
    );
}
