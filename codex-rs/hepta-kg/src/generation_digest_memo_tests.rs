use super::super::*;
use super::MAX_RETAINED_INPUT_BYTES;
use super::Memo;
use super::retained_input_bytes;
use std::cell::Cell;

use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture identity")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn fixture_input() -> KnowledgeProjectionInputV2 {
    let support = KnowledgeSupportV2 {
        source_id: id("source:complete-lineage"),
        source_revision: Revision::new(/*value*/ 1).expect("revision"),
        source_fact_digest: digest("fact"),
        validity_digest: digest("support-validity"),
        valid_from_unix_seconds: Some(i64::MIN),
        valid_to_unix_seconds: Some(i64::MAX),
        tombstoned: false,
    };
    let left = KnowledgeNodeV2 {
        node_id: id("node:a"),
        node_kind_id: id("kind:entity"),
        payload_digest: digest("a payload"),
        supports: vec![support.clone()],
    };
    let right = KnowledgeNodeV2 {
        node_id: id("node:b"),
        node_kind_id: id("kind:entity"),
        payload_digest: digest("b payload"),
        supports: vec![support.clone()],
    };
    let edge = KnowledgeEdgeV2 {
        identity: KnowledgeEdgeIdentityV2 {
            source_node_id: left.node_id.clone(),
            relation: KnowledgeRelationKindV2::Custom(id("relation:full")),
            target_node_id: right.node_id.clone(),
        },
        confidence: ProbabilityQ32::from_raw(/*raw*/ 1_u64 << 31).expect("probability"),
        validity_digest: digest("edge-validity"),
        supports: vec![support],
    };
    KnowledgeProjectionInputV2 {
        source_snapshot_digest: digest("source-snapshot"),
        generation_vector_digest: digest("generation-vector"),
        graph_profile_digest: digest("graph-profile"),
        complete_source_cut: true,
        nodes: vec![right, left],
        edges: vec![edge],
    }
}

fn fixture_generation(value: u64) -> KnowledgeGenerationV2 {
    let input = fixture_input();
    original_canonicalize_generation(
        Generation::new(value).expect("generation"),
        input.source_snapshot_digest,
        input.generation_vector_digest,
        input.graph_profile_digest,
        input.nodes,
        input.edges,
    )
    .expect("original complete fixture")
}

#[test]
fn complete_current_values_are_required_for_reusing_expected_digest() {
    let base = fixture_generation(/*value*/ 1);
    let mutations: &[fn(&mut KnowledgeGenerationV2)] = &[
        |value| value.generation = Generation::new(/*value*/ u64::MAX).expect("generation"),
        |value| value.source_snapshot_digest = digest("other snapshot"),
        |value| value.generation_vector_digest = digest("other vector"),
        |value| value.graph_profile_digest = digest("other profile"),
        |value| value.nodes.swap(/*a*/ 0, /*b*/ 1),
        |value| value.nodes[0].node_id = id("node:changed"),
        |value| value.nodes[0].node_kind_id = id("kind:changed"),
        |value| value.nodes[0].payload_digest = digest("other node payload"),
        |value| value.nodes[0].supports[0].source_id = id("source:changed"),
        |value| {
            value.nodes[0].supports[0].source_revision =
                Revision::new(/*value*/ u64::MAX).expect("revision")
        },
        |value| value.nodes[0].supports[0].source_fact_digest = digest("other fact"),
        |value| value.nodes[0].supports[0].validity_digest = digest("other support validity"),
        |value| value.nodes[0].supports[0].valid_from_unix_seconds = None,
        |value| value.nodes[0].supports[0].valid_to_unix_seconds = None,
        |value| value.nodes[0].supports[0].tombstoned = true,
        |value| value.edges[0].identity.source_node_id = id("node:changed-source"),
        |value| value.edges[0].identity.target_node_id = id("node:changed-target"),
        |value| {
            value.edges[0].identity.relation = KnowledgeRelationKindV2::Custom(id("relation:other"))
        },
        |value| {
            value.edges[0].confidence = ProbabilityQ32::from_raw(/*raw*/ 1).expect("probability")
        },
        |value| value.edges[0].validity_digest = digest("other edge validity"),
        |value| value.edges[0].supports[0].source_id = id("source:changed-edge"),
        |value| {
            value.edges[0].supports[0].source_revision =
                Revision::new(/*value*/ 2).expect("revision")
        },
        |value| value.edges[0].supports[0].source_fact_digest = digest("other edge fact"),
        |value| value.edges[0].supports[0].validity_digest = digest("other edge support validity"),
        |value| value.edges[0].supports[0].valid_from_unix_seconds = Some(-1),
        |value| value.edges[0].supports[0].valid_to_unix_seconds = Some(1),
        |value| value.edges[0].supports[0].tombstoned = true,
        |value| {
            value.edges[0]
                .supports
                .push(value.nodes[0].supports[0].clone())
        },
    ];
    for mutate in mutations {
        let mut memo = Memo::default();
        let calls = Cell::new(/*value*/ 0_usize);
        let mut calculate = |value: &KnowledgeGenerationV2| {
            memo.expected(value, || {
                calls.set(calls.get() + 1);
                original_generation_digest(value)
            })
        };
        let expected = original_generation_digest(&base);
        assert_eq!(calculate(&base), expected);
        assert_eq!(calculate(&base), expected);
        let mut changed = base.clone();
        mutate(&mut changed);
        assert_eq!(calculate(&changed), original_generation_digest(&changed));
        assert_eq!(calculate(&base), expected);
        assert_eq!(calls.get(), 2);
    }
}

#[test]
fn warm_expected_digest_never_accepts_corrupt_current_graph_or_claim() {
    let first = fixture_generation(/*value*/ 1);
    let second = fixture_generation(/*value*/ 2);
    for value in [&first, &second] {
        assert_eq!(
            compute_generation_digest(value),
            original_generation_digest(value)
        );
        assert_eq!(value.validate(), original_validate(value));
    }
    let mutations: &[fn(&mut KnowledgeGenerationV2)] = &[
        |value| value.generation_digest = Digest32::ZERO,
        |value| {
            value.generation_digest = Digest32::ZERO;
            value.nodes[0].payload_digest = Digest32::ZERO;
        },
        |value| value.nodes[0].supports[0].validity_digest = Digest32::ZERO,
        |value| value.nodes[0].supports[0].tombstoned = true,
        |value| value.nodes[0].supports[0].valid_to_unix_seconds = Some(i64::MIN),
        |value| value.nodes.swap(/*a*/ 0, /*b*/ 1),
        |value| value.edges[0].identity.target_node_id = id("node:missing"),
        |value| value.edges[0].supports.clear(),
        |value| {
            let support = value.edges[0].supports[0].clone();
            value.edges[0].supports.push(support);
        },
    ];
    for mutate in mutations {
        let mut corrupted = second.clone();
        mutate(&mut corrupted);
        // Even an expected calculation warmed from this exact bad graph is
        // only a calculation: the original validator must reject it first.
        let _expected = compute_generation_digest(&corrupted);
        let original_error = original_validate(&corrupted);
        assert!(original_error.is_err());
        assert_eq!(corrupted.validate(), original_error);
        assert_eq!(
            publish_generation(Some(&first), &corrupted),
            original_publish_generation(Some(&first), &corrupted),
        );
        assert_eq!(
            publish_generation(Some(&corrupted), &second),
            original_publish_generation(Some(&corrupted), &second),
        );
        assert_eq!(second.validate(), Ok(()));
        assert_eq!(
            publish_generation(Some(&first), &second),
            original_publish_generation(Some(&first), &second),
        );
    }
}

#[test]
fn full_build_and_publication_match_original_after_two_slot_eviction() {
    let mut memo = Memo::default();
    let calls = Cell::new(/*value*/ 0_usize);
    let mut calculate = |value: &KnowledgeGenerationV2| {
        memo.expected(value, || {
            calls.set(calls.get() + 1);
            original_generation_digest(value)
        })
    };
    let values = [
        fixture_generation(/*value*/ 1),
        fixture_generation(/*value*/ 2),
        fixture_generation(/*value*/ 3),
    ];
    for index in [0, 1, 0, 1, 2, 1, 2, 0] {
        let value = &values[index];
        assert_eq!(calculate(value), original_generation_digest(value));
    }
    assert_eq!(calls.get(), 4);

    for value in 1..=3 {
        let input = fixture_input();
        let expected = fixture_generation(value);
        assert_eq!(
            build_complete_generation(Generation::new(value).expect("generation"), input),
            Ok(expected.clone()),
        );
        let predecessor = value
            .checked_sub(1)
            .filter(|prior| *prior != 0)
            .map(fixture_generation);
        assert_eq!(
            publish_generation(predecessor.as_ref(), &expected),
            original_publish_generation(predecessor.as_ref(), &expected),
        );
    }

    let mut long_identity = values[0].clone();
    long_identity.nodes[0].node_id = id(&format!("{}a", "q".repeat(/*n*/ 127)));
    let mut changed_suffix = long_identity.clone();
    changed_suffix.nodes[0].node_id = id(&format!("{}b", "q".repeat(/*n*/ 127)));
    assert_eq!(
        calculate(&long_identity),
        original_generation_digest(&long_identity)
    );
    assert_eq!(
        calculate(&changed_suffix),
        original_generation_digest(&changed_suffix)
    );
    assert_eq!(calls.get(), 6);

    // A no-cache bound never rejects a caller. Use a private direct calculation
    // fixture here; the original public validator rejects its duplicate supports.
    let mut over_limit = values[0].clone();
    let support = over_limit.nodes[0].supports[0].clone();
    over_limit.nodes[0].supports =
        vec![support; MAX_RETAINED_INPUT_BYTES / std::mem::size_of::<KnowledgeSupportV2>() + 1];
    assert_eq!(retained_input_bytes(&over_limit), None);
    let expected = original_generation_digest(&over_limit);
    assert_eq!(calculate(&over_limit), expected);
    assert_eq!(calculate(&over_limit), expected);
    assert_eq!(calls.get(), 8);
}

// The following reference bodies are copied from fixed fb4b generation.rs.
// Only names and calls to those copied helpers are changed. The validator and
// publication references still use the unchanged underlying field validation.

fn original_validate(generation: &KnowledgeGenerationV2) -> Result<(), KnowledgeGenerationErrorV2> {
    validate_generation_fields(
        generation.source_snapshot_digest,
        generation.generation_vector_digest,
        generation.graph_profile_digest,
        &generation.nodes,
        &generation.edges,
    )?;
    if generation.authority.grants_any() {
        return Err(KnowledgeGenerationErrorV2::AuthorityGranted);
    }
    if generation.generation_digest != original_generation_digest(generation) {
        return Err(KnowledgeGenerationErrorV2::DigestMismatch("generation"));
    }
    Ok(())
}

fn original_canonicalize_generation(
    generation: Generation,
    source_snapshot_digest: Digest32,
    generation_vector_digest: Digest32,
    graph_profile_digest: Digest32,
    nodes: Vec<KnowledgeNodeV2>,
    edges: Vec<KnowledgeEdgeV2>,
) -> Result<KnowledgeGenerationV2, KnowledgeGenerationErrorV2> {
    ensure_digest("source_snapshot", source_snapshot_digest)?;
    ensure_digest("generation_vector", generation_vector_digest)?;
    ensure_digest("graph_profile", graph_profile_digest)?;
    if nodes.len() > MAX_KNOWLEDGE_NODES_V2 {
        return Err(KnowledgeGenerationErrorV2::NodeLimitExceeded);
    }
    if edges.len() > MAX_KNOWLEDGE_EDGES_V2 {
        return Err(KnowledgeGenerationErrorV2::EdgeLimitExceeded);
    }

    let mut canonical_nodes = BTreeMap::<StableId, KnowledgeNodeV2>::new();
    for mut node in nodes {
        ensure_digest("node_payload", node.payload_digest)?;
        canonicalize_supports(&mut node.supports)?;
        node.supports.retain(|support| !support.tombstoned);
        if node.supports.is_empty() {
            continue;
        }
        let node_id = node.node_id.clone();
        if canonical_nodes.insert(node_id.clone(), node).is_some() {
            return Err(KnowledgeGenerationErrorV2::DuplicateNode(
                node_id.to_string(),
            ));
        }
    }

    let node_ids = canonical_nodes.keys().cloned().collect::<BTreeSet<_>>();
    let mut canonical_edges = BTreeMap::<KnowledgeEdgeIdentityV2, KnowledgeEdgeV2>::new();
    for mut edge in edges {
        ensure_digest("edge_validity", edge.validity_digest)?;
        canonicalize_supports(&mut edge.supports)?;
        edge.supports.retain(|support| !support.tombstoned);
        if edge.supports.is_empty() {
            continue;
        }
        if !node_ids.contains(&edge.identity.source_node_id)
            || !node_ids.contains(&edge.identity.target_node_id)
        {
            return Err(KnowledgeGenerationErrorV2::UnknownEdgeNode);
        }
        let identity = edge.identity.clone();
        if canonical_edges.insert(identity.clone(), edge).is_some() {
            return Err(KnowledgeGenerationErrorV2::DuplicateEdge(identity));
        }
    }

    let mut result = KnowledgeGenerationV2 {
        generation,
        source_snapshot_digest,
        generation_vector_digest,
        graph_profile_digest,
        nodes: canonical_nodes.into_values().collect(),
        edges: canonical_edges.into_values().collect(),
        generation_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    result.generation_digest = original_generation_digest(&result);
    original_validate(&result)?;
    Ok(result)
}

fn original_publish_generation(
    predecessor: Option<&KnowledgeGenerationV2>,
    candidate: &KnowledgeGenerationV2,
) -> Result<KnowledgePublicationReceiptV2, KnowledgeGenerationErrorV2> {
    original_validate(candidate)?;
    let (predecessor_generation, predecessor_digest, disposition) = match predecessor {
        None => {
            if candidate.generation.get() != 1 {
                return Err(KnowledgeGenerationErrorV2::InvalidPredecessor);
            }
            (None, None, KnowledgePublicationDispositionV2::Published)
        }
        Some(predecessor) => {
            original_validate(predecessor)?;
            if predecessor.generation.next().ok() != Some(candidate.generation) {
                return Err(KnowledgeGenerationErrorV2::InvalidPredecessor);
            }
            let semantic_unchanged = predecessor.generation_vector_digest
                == candidate.generation_vector_digest
                && predecessor.graph_profile_digest == candidate.graph_profile_digest
                && predecessor.nodes == candidate.nodes
                && predecessor.edges == candidate.edges;
            (
                Some(predecessor.generation),
                Some(predecessor.generation_digest),
                if semantic_unchanged {
                    KnowledgePublicationDispositionV2::Unchanged
                } else {
                    KnowledgePublicationDispositionV2::Published
                },
            )
        }
    };
    let mut receipt = KnowledgePublicationReceiptV2 {
        generation: candidate.generation,
        predecessor_generation,
        predecessor_digest,
        generation_digest: candidate.generation_digest,
        disposition,
        publication_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    receipt.publication_digest = original_publication_digest(&receipt);
    receipt.validate()?;
    Ok(receipt)
}

fn original_generation_digest(generation: &KnowledgeGenerationV2) -> Digest32 {
    // Keep the V2 byte framing without allocating a second copy of all lineage.
    let mut digest = Digest32Builder::default();
    digest.update(GENERATION_DOMAIN);
    original_push_u64(&mut digest, generation.generation.get());
    original_push_digest(&mut digest, generation.source_snapshot_digest);
    original_push_digest(&mut digest, generation.generation_vector_digest);
    original_push_digest(&mut digest, generation.graph_profile_digest);
    original_push_len(&mut digest, generation.nodes.len());
    for node in &generation.nodes {
        original_push_id(&mut digest, &node.node_id);
        original_push_id(&mut digest, &node.node_kind_id);
        original_push_digest(&mut digest, node.payload_digest);
        original_push_supports(&mut digest, &node.supports);
    }
    original_push_len(&mut digest, generation.edges.len());
    for edge in &generation.edges {
        original_push_edge_identity(&mut digest, &edge.identity);
        original_push_u64(&mut digest, edge.confidence.raw());
        original_push_digest(&mut digest, edge.validity_digest);
        original_push_supports(&mut digest, &edge.supports);
    }
    digest.finish()
}

fn original_publication_digest(receipt: &KnowledgePublicationReceiptV2) -> Digest32 {
    let mut digest = Digest32Builder::default();
    digest.update(PUBLICATION_DOMAIN);
    original_push_u64(&mut digest, receipt.generation.get());
    match (receipt.predecessor_generation, receipt.predecessor_digest) {
        (Some(generation), Some(predecessor_digest)) => {
            digest.update(&[1]);
            original_push_u64(&mut digest, generation.get());
            original_push_digest(&mut digest, predecessor_digest);
        }
        _ => digest.update(&[0]),
    }
    original_push_digest(&mut digest, receipt.generation_digest);
    digest.update(&[match receipt.disposition {
        KnowledgePublicationDispositionV2::Published => 0,
        KnowledgePublicationDispositionV2::Unchanged => 1,
    }]);
    digest.finish()
}

fn original_push_edge_identity(digest: &mut Digest32Builder, identity: &KnowledgeEdgeIdentityV2) {
    original_push_id(digest, &identity.source_node_id);
    original_push_relation_kind(digest, &identity.relation);
    original_push_id(digest, &identity.target_node_id);
}

fn original_push_supports(digest: &mut Digest32Builder, supports: &[KnowledgeSupportV2]) {
    original_push_len(digest, supports.len());
    for support in supports {
        original_push_id(digest, &support.source_id);
        original_push_u64(digest, support.source_revision.get());
        original_push_digest(digest, support.source_fact_digest);
        original_push_digest(digest, support.validity_digest);
        match support.valid_from_unix_seconds {
            Some(valid_from) => {
                digest.update(&[1]);
                original_push_i64(digest, valid_from);
            }
            None => digest.update(&[0]),
        }
        match support.valid_to_unix_seconds {
            Some(valid_to) => {
                digest.update(&[1]);
                original_push_i64(digest, valid_to);
            }
            None => digest.update(&[0]),
        }
    }
}

fn original_push_id(digest: &mut Digest32Builder, value: &StableId) {
    let raw = value.as_str().as_bytes();
    original_push_len(digest, raw.len());
    digest.update(raw);
}

fn original_push_digest(digest: &mut Digest32Builder, value: Digest32) {
    digest.update(value.as_array());
}

fn original_push_len(digest: &mut Digest32Builder, value: usize) {
    original_push_u64(digest, u64::try_from(value).unwrap_or(u64::MAX));
}

fn original_push_u64(digest: &mut Digest32Builder, value: u64) {
    digest.update(&value.to_be_bytes());
}

fn original_push_i64(digest: &mut Digest32Builder, value: i64) {
    digest.update(&value.to_be_bytes());
}

fn original_push_relation_kind(digest: &mut Digest32Builder, value: &KnowledgeRelationKindV2) {
    match value {
        KnowledgeRelationKindV2::Supports => digest.update(&[0]),
        KnowledgeRelationKindV2::Contradicts => digest.update(&[1]),
        KnowledgeRelationKindV2::TemporalBefore => digest.update(&[2]),
        KnowledgeRelationKindV2::TemporalAfter => digest.update(&[3]),
        KnowledgeRelationKindV2::Causes => digest.update(&[4]),
        KnowledgeRelationKindV2::Enables => digest.update(&[5]),
        KnowledgeRelationKindV2::ProcedureStep => digest.update(&[6]),
        KnowledgeRelationKindV2::PromptComplements => digest.update(&[7]),
        KnowledgeRelationKindV2::PromptSubstitutes => digest.update(&[8]),
        KnowledgeRelationKindV2::PromptConflicts => digest.update(&[9]),
        KnowledgeRelationKindV2::Custom(relation_id) => {
            digest.update(&[10]);
            original_push_id(digest, relation_id);
        }
        KnowledgeRelationKindV2::PromptRequires => digest.update(&[11]),
        KnowledgeRelationKindV2::PromptDominates => digest.update(&[12]),
        KnowledgeRelationKindV2::PromptRedundant => digest.update(&[13]),
        KnowledgeRelationKindV2::PromptSupersedes => digest.update(&[14]),
    }
}
