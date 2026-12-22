use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid id: {error}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn generation(value: u64) -> Generation {
    Generation::new(value).unwrap_or_else(|error| panic!("valid generation: {error}"))
}

fn revision(value: u64) -> Revision {
    Revision::new(value).unwrap_or_else(|error| panic!("valid revision: {error}"))
}

fn probability(raw: u64) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(raw).unwrap_or_else(|error| panic!("valid probability: {error}"))
}

fn support(label: &str, tombstoned: bool) -> KnowledgeSupportV2 {
    KnowledgeSupportV2 {
        source_id: id(&format!("source:{label}")),
        source_revision: revision(/*value*/ 1),
        source_fact_digest: digest(&format!("fact:{label}")),
        validity_digest: digest(&format!("validity:{label}")),
        valid_from_unix_seconds: None,
        valid_to_unix_seconds: None,
        tombstoned,
    }
}

fn node(label: &str, payload: &str) -> KnowledgeNodeV2 {
    KnowledgeNodeV2 {
        node_id: id(&format!("node:{label}")),
        node_kind_id: id("kind:entity"),
        payload_digest: digest(payload),
        supports: vec![support(label, /*tombstoned*/ false)],
    }
}

fn edge(
    source: &str,
    target: &str,
    relation: KnowledgeRelationKindV2,
    support_label: &str,
) -> KnowledgeEdgeV2 {
    KnowledgeEdgeV2 {
        identity: KnowledgeEdgeIdentityV2 {
            source_node_id: id(&format!("node:{source}")),
            relation,
            target_node_id: id(&format!("node:{target}")),
        },
        confidence: probability(1_u64 << 31),
        validity_digest: digest("edge-validity"),
        supports: vec![support(support_label, /*tombstoned*/ false)],
    }
}

fn input(nodes: Vec<KnowledgeNodeV2>, edges: Vec<KnowledgeEdgeV2>) -> KnowledgeProjectionInputV2 {
    KnowledgeProjectionInputV2 {
        source_snapshot_digest: digest("snapshot:1"),
        generation_vector_digest: digest("vector:1"),
        graph_profile_digest: digest("profile:1"),
        complete_source_cut: true,
        nodes,
        edges,
    }
}

#[test]
fn incremental_and_full_rebuilds_are_semantically_equal() {
    let first = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![node("a", "a-v1"), node("b", "b-v1")],
            vec![edge(
                "a",
                "b",
                KnowledgeRelationKindV2::Supports,
                "edge-ab-v1",
            )],
        ),
    )
    .unwrap_or_else(|error| panic!("valid first generation: {error}"));

    let mut updated_edge = edge("a", "b", KnowledgeRelationKindV2::Supports, "edge-ab-v2");
    updated_edge.confidence = probability(3_u64 << 30);
    let delta = KnowledgeProjectionDeltaV2 {
        expected_predecessor_digest: first.generation_digest,
        source_snapshot_digest: digest("snapshot:2"),
        generation_vector_digest: digest("vector:2"),
        graph_profile_digest: digest("profile:1"),
        remove_node_ids: Vec::new(),
        upsert_nodes: vec![node("b", "b-v2")],
        remove_edge_identities: Vec::new(),
        upsert_edges: vec![updated_edge.clone()],
    };
    let incremental = apply_incremental_delta(&first, generation(/*value*/ 2), delta)
        .unwrap_or_else(|error| panic!("valid incremental generation: {error}"));

    let full = build_complete_generation(
        generation(/*value*/ 2),
        KnowledgeProjectionInputV2 {
            source_snapshot_digest: digest("snapshot:2"),
            generation_vector_digest: digest("vector:2"),
            graph_profile_digest: digest("profile:1"),
            complete_source_cut: true,
            nodes: vec![node("a", "a-v1"), node("b", "b-v2")],
            edges: vec![updated_edge],
        },
    )
    .unwrap_or_else(|error| panic!("valid full generation: {error}"));

    assert_eq!(incremental, full);
}

#[test]
fn tombstoning_last_edge_support_removes_relation() {
    let mut removed = edge("a", "b", KnowledgeRelationKindV2::Contradicts, "edge-ab");
    removed.supports[0].tombstoned = true;
    let generation = build_complete_generation(
        generation(/*value*/ 1),
        input(vec![node("a", "a"), node("b", "b")], vec![removed]),
    )
    .unwrap_or_else(|error| panic!("valid deletion projection: {error}"));
    assert!(generation.edges.is_empty());
}

#[test]
fn incomplete_generation_and_wrong_predecessor_cannot_publish() {
    let mut incomplete = input(vec![node("a", "a")], Vec::new());
    incomplete.complete_source_cut = false;
    assert_eq!(
        build_complete_generation(generation(/*value*/ 1), incomplete),
        Err(KnowledgeGenerationErrorV2::IncompleteSourceCut)
    );

    let candidate = build_complete_generation(
        generation(/*value*/ 2),
        input(vec![node("a", "a")], Vec::new()),
    )
    .unwrap_or_else(|error| panic!("valid candidate: {error}"));
    assert_eq!(
        publish_generation(/*predecessor*/ None, &candidate),
        Err(KnowledgeGenerationErrorV2::InvalidPredecessor)
    );
}

#[test]
fn publication_is_predecessor_bound_and_query_is_generation_bound() {
    let first = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![node("a", "a"), node("b", "b")],
            vec![edge("a", "b", KnowledgeRelationKindV2::Causes, "edge-ab")],
        ),
    )
    .unwrap_or_else(|error| panic!("valid first: {error}"));
    let second = build_complete_generation(
        generation(/*value*/ 2),
        KnowledgeProjectionInputV2 {
            source_snapshot_digest: digest("snapshot:2"),
            generation_vector_digest: digest("vector:2"),
            graph_profile_digest: digest("profile:1"),
            complete_source_cut: true,
            nodes: first.nodes.clone(),
            edges: first.edges.clone(),
        },
    )
    .unwrap_or_else(|error| panic!("valid second: {error}"));
    let receipt = publish_generation(Some(&first), &second)
        .unwrap_or_else(|error| panic!("valid publication: {error}"));
    receipt
        .validate()
        .unwrap_or_else(|error| panic!("valid receipt: {error}"));

    let result = query_relations(
        &second,
        KnowledgeRelationQueryV2 {
            query_id: id("query:1"),
            generation_digest: second.generation_digest,
            seed_node_ids: vec![id("node:a")],
            relation_kinds: vec![KnowledgeRelationKindV2::Causes],
            valid_at_unix_seconds: None,
            maximum_edges: 8,
        },
    )
    .unwrap_or_else(|error| panic!("valid query: {error}"));
    assert_eq!(result.edges.len(), 1);
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);

    assert_eq!(
        query_relations(
            &second,
            KnowledgeRelationQueryV2 {
                query_id: id("query:stale"),
                generation_digest: digest("stale"),
                seed_node_ids: vec![id("node:a")],
                relation_kinds: Vec::new(),
                valid_at_unix_seconds: None,
                maximum_edges: 8,
            }
        ),
        Err(KnowledgeGenerationErrorV2::DigestMismatch(
            "query_generation"
        ))
    );
}

#[test]
fn supports_and_contradicts_remain_distinct_edges() {
    let generation = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![node("a", "a"), node("b", "b")],
            vec![
                edge("a", "b", KnowledgeRelationKindV2::Supports, "support-edge"),
                edge(
                    "a",
                    "b",
                    KnowledgeRelationKindV2::Contradicts,
                    "contradict-edge",
                ),
            ],
        ),
    )
    .unwrap_or_else(|error| panic!("valid contradictory graph: {error}"));
    assert_eq!(generation.edges.len(), 2);
    assert_ne!(generation.edges[0].identity, generation.edges[1].identity);
}

#[test]
fn custom_relation_identities_are_lossless_and_queryable() {
    let studies = KnowledgeRelationKindV2::Custom(id("relation-kind:studies"));
    let teaches = KnowledgeRelationKindV2::Custom(id("relation-kind:teaches"));
    let generation = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![node("a", "a"), node("b", "b")],
            vec![
                edge("a", "b", studies.clone(), "studies-edge"),
                edge("a", "b", teaches, "teaches-edge"),
            ],
        ),
    )
    .unwrap_or_else(|error| panic!("valid custom-relation graph: {error}"));
    assert_eq!(generation.edges.len(), 2);
    assert_ne!(generation.edges[0].identity, generation.edges[1].identity);

    let result = query_relations(
        &generation,
        KnowledgeRelationQueryV2 {
            query_id: id("query:custom"),
            generation_digest: generation.generation_digest,
            seed_node_ids: vec![id("node:a")],
            relation_kinds: vec![studies],
            valid_at_unix_seconds: None,
            maximum_edges: 8,
        },
    )
    .unwrap_or_else(|error| panic!("valid custom query: {error}"));
    assert_eq!(result.edges.len(), 1);
    assert_eq!(
        result.edges[0].identity.relation,
        KnowledgeRelationKindV2::Custom(id("relation-kind:studies"))
    );
}

#[test]
fn composed_owner_can_retain_more_than_sixty_four_supports() {
    let mut canonical = node("shared", "shared");
    canonical.supports = (1..=65)
        .map(|index| support(&format!("shared-{index}"), /*tombstoned*/ false))
        .collect();
    let generation =
        build_complete_generation(generation(/*value*/ 1), input(vec![canonical], Vec::new()))
            .unwrap_or_else(|error| {
                panic!("65 explicit supports remain within owner bounds: {error}")
            });
    assert_eq!(generation.nodes[0].supports.len(), 65);
}

#[test]
fn temporal_visibility_matches_inclusive_start_and_exclusive_end() {
    let mut timed = edge("a", "b", KnowledgeRelationKindV2::Supports, "timed-edge");
    timed.supports[0].valid_from_unix_seconds = Some(100);
    timed.supports[0].valid_to_unix_seconds = Some(200);
    let generation = build_complete_generation(
        generation(/*value*/ 1),
        input(vec![node("a", "a"), node("b", "b")], vec![timed]),
    )
    .unwrap_or_else(|error| panic!("valid timed graph: {error}"));

    let query_at = |at| {
        query_relations(
            &generation,
            KnowledgeRelationQueryV2 {
                query_id: id(&format!("query:at:{at}")),
                generation_digest: generation.generation_digest,
                seed_node_ids: vec![id("node:a")],
                relation_kinds: Vec::new(),
                valid_at_unix_seconds: Some(at),
                maximum_edges: 8,
            },
        )
        .unwrap_or_else(|error| panic!("valid timed query: {error}"))
    };
    assert!(query_at(99).edges.is_empty());
    assert_eq!(query_at(100).edges.len(), 1);
    assert_eq!(query_at(199).edges.len(), 1);
    assert!(query_at(200).edges.is_empty());

    let structural = query_relations(
        &generation,
        KnowledgeRelationQueryV2 {
            query_id: id("query:structural"),
            generation_digest: generation.generation_digest,
            seed_node_ids: vec![id("node:a")],
            relation_kinds: Vec::new(),
            valid_at_unix_seconds: None,
            maximum_edges: 8,
        },
    )
    .unwrap_or_else(|error| panic!("valid structural query: {error}"));
    assert_eq!(structural.edges.len(), 1);
}

#[test]
fn invalid_temporal_support_window_is_rejected() {
    let mut invalid = node("a", "a");
    invalid.supports[0].valid_from_unix_seconds = Some(200);
    invalid.supports[0].valid_to_unix_seconds = Some(200);
    assert_eq!(
        build_complete_generation(generation(/*value*/ 1), input(vec![invalid], Vec::new())),
        Err(KnowledgeGenerationErrorV2::InvalidValidityWindow)
    );
}

#[test]
fn duplicate_incremental_upserts_are_rejected_before_last_write_wins() {
    let first = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![node("a", "a-v1"), node("b", "b-v1")],
            vec![edge("a", "b", KnowledgeRelationKindV2::Supports, "edge-ab")],
        ),
    )
    .unwrap_or_else(|error| panic!("valid predecessor: {error}"));

    let duplicate_node = KnowledgeProjectionDeltaV2 {
        expected_predecessor_digest: first.generation_digest,
        source_snapshot_digest: digest("snapshot:2"),
        generation_vector_digest: digest("vector:2"),
        graph_profile_digest: digest("profile:1"),
        remove_node_ids: Vec::new(),
        upsert_nodes: vec![node("a", "a-v2"), node("a", "a-v3")],
        remove_edge_identities: Vec::new(),
        upsert_edges: Vec::new(),
    };
    assert_eq!(
        apply_incremental_delta(&first, generation(/*value*/ 2), duplicate_node),
        Err(KnowledgeGenerationErrorV2::DuplicateDeltaIdentity)
    );

    let duplicate_edge_value = edge("a", "b", KnowledgeRelationKindV2::Supports, "edge-ab-v2");
    let duplicate_edge = KnowledgeProjectionDeltaV2 {
        expected_predecessor_digest: first.generation_digest,
        source_snapshot_digest: digest("snapshot:2"),
        generation_vector_digest: digest("vector:2"),
        graph_profile_digest: digest("profile:1"),
        remove_node_ids: Vec::new(),
        upsert_nodes: Vec::new(),
        remove_edge_identities: Vec::new(),
        upsert_edges: vec![duplicate_edge_value.clone(), duplicate_edge_value],
    };
    assert_eq!(
        apply_incremental_delta(&first, generation(/*value*/ 2), duplicate_edge),
        Err(KnowledgeGenerationErrorV2::DuplicateDeltaIdentity)
    );
}

#[test]
fn adversarial_mixed_delta_matches_full_rebuild_canonically() {
    let first = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![node("c", "c-v1"), node("a", "a-v1"), node("b", "b-v1")],
            vec![
                edge("b", "c", KnowledgeRelationKindV2::Causes, "edge-bc-v1"),
                edge("a", "b", KnowledgeRelationKindV2::Supports, "edge-ab-v1"),
            ],
        ),
    )
    .unwrap_or_else(|error| panic!("valid predecessor: {error}"));

    let removed_ab = KnowledgeEdgeIdentityV2 {
        source_node_id: id("node:a"),
        relation: KnowledgeRelationKindV2::Supports,
        target_node_id: id("node:b"),
    };
    let mut tombstoned = edge(
        "a",
        "c",
        KnowledgeRelationKindV2::Contradicts,
        "edge-ac-deleted",
    );
    tombstoned.supports[0].tombstoned = true;
    let replacement = edge(
        "c",
        "a",
        KnowledgeRelationKindV2::Custom(id("relation-kind:references")),
        "edge-ca-v2",
    );

    let incremental = apply_incremental_delta(
        &first,
        generation(/*value*/ 2),
        KnowledgeProjectionDeltaV2 {
            expected_predecessor_digest: first.generation_digest,
            source_snapshot_digest: digest("snapshot:adversarial:2"),
            generation_vector_digest: digest("vector:adversarial:2"),
            graph_profile_digest: digest("profile:1"),
            remove_node_ids: vec![id("node:b")],
            upsert_nodes: vec![node("c", "c-v2"), node("a", "a-v1")],
            remove_edge_identities: vec![removed_ab],
            upsert_edges: vec![tombstoned, replacement.clone()],
        },
    )
    .unwrap_or_else(|error| panic!("valid mixed delta: {error}"));

    let full = build_complete_generation(
        generation(/*value*/ 2),
        KnowledgeProjectionInputV2 {
            source_snapshot_digest: digest("snapshot:adversarial:2"),
            generation_vector_digest: digest("vector:adversarial:2"),
            graph_profile_digest: digest("profile:1"),
            complete_source_cut: true,
            nodes: vec![node("a", "a-v1"), node("c", "c-v2")],
            edges: vec![replacement],
        },
    )
    .unwrap_or_else(|error| panic!("valid full rebuild: {error}"));

    assert_eq!(incremental, full);
    assert_eq!(incremental.generation_digest, full.generation_digest);
}

#[test]
fn bounded_query_clones_only_selected_edges_and_counts_every_omission() {
    let graph = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![
                node("a", "a"),
                node("b", "b"),
                node("c", "c"),
                node("d", "d"),
            ],
            vec![
                edge("a", "b", KnowledgeRelationKindV2::Causes, "edge-ab"),
                edge("a", "c", KnowledgeRelationKindV2::Causes, "edge-ac"),
                edge("a", "d", KnowledgeRelationKindV2::Causes, "edge-ad"),
            ],
        ),
    )
    .unwrap_or_else(|error| panic!("valid graph: {error}"));
    let query = KnowledgeRelationQueryV2 {
        query_id: id("query:bounded-copy"),
        generation_digest: graph.generation_digest,
        seed_node_ids: vec![id("node:a")],
        relation_kinds: vec![KnowledgeRelationKindV2::Causes],
        valid_at_unix_seconds: None,
        maximum_edges: 1,
    };

    let (measured, work) = query_relations_with_work(&graph, query.clone())
        .unwrap_or_else(|error| panic!("valid measured query: {error}"));
    let ordinary = query_relations(&graph, query)
        .unwrap_or_else(|error| panic!("valid ordinary query: {error}"));

    assert_eq!(measured, ordinary);
    assert_eq!(measured.edges, graph.edges[..1]);
    assert_eq!(measured.omitted_count, 2);
    assert_eq!(work.validated_nodes, 4);
    assert_eq!(work.validated_edges, 3);
    assert_eq!(work.validated_supports, 7);
    assert_eq!(work.relation_edges_scanned, 3);
    assert_eq!(work.matching_edges, 3);
    assert_eq!(work.selected_edges_cloned, 1);
    assert_eq!(work.selected_supports_cloned, 1);
    assert_eq!(work.omitted_edges, 2);
}

#[test]
fn bounded_temporal_query_counts_only_visible_omissions() {
    let mut ended = edge("a", "c", KnowledgeRelationKindV2::Causes, "ended");
    ended.supports[0].valid_to_unix_seconds = Some(200);
    let graph = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![
                node("a", "a"),
                node("b", "b"),
                node("c", "c"),
                node("d", "d"),
            ],
            vec![
                edge("a", "b", KnowledgeRelationKindV2::Causes, "edge-ab"),
                ended,
                edge("a", "d", KnowledgeRelationKindV2::Causes, "edge-ad"),
            ],
        ),
    )
    .unwrap_or_else(|error| panic!("valid timed graph: {error}"));
    let query = KnowledgeRelationQueryV2 {
        query_id: id("query:bounded-timed"),
        generation_digest: graph.generation_digest,
        seed_node_ids: vec![id("node:a")],
        relation_kinds: vec![KnowledgeRelationKindV2::Causes],
        valid_at_unix_seconds: Some(200),
        maximum_edges: 1,
    };
    let (measured, work) = query_relations_with_work(&graph, query.clone())
        .unwrap_or_else(|error| panic!("valid measured timed query: {error}"));
    let ordinary = query_relations(&graph, query)
        .unwrap_or_else(|error| panic!("valid ordinary timed query: {error}"));

    assert_eq!(ordinary, measured);
    assert_eq!(measured.edges, graph.edges[..1]);
    assert_eq!(measured.omitted_count, 1);
    assert_eq!(work.relation_edges_scanned, 3);
    assert_eq!(work.relation_supports_inspected, 3);
    assert_eq!(work.matching_edges, 2);
    assert_eq!(work.selected_edges_cloned, 1);
    assert_eq!(work.selected_supports_cloned, 1);
    assert_eq!(work.omitted_edges, 1);
}

#[test]
fn query_result_digest_binds_complete_request_even_when_edges_match() {
    let graph = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![node("a", "a"), node("b", "b")],
            vec![edge("a", "b", KnowledgeRelationKindV2::Causes, "edge-ab")],
        ),
    )
    .unwrap_or_else(|error| panic!("valid graph: {error}"));

    let run = |seeds: Vec<StableId>, kinds: Vec<KnowledgeRelationKindV2>, maximum_edges| {
        query_relations(
            &graph,
            KnowledgeRelationQueryV2 {
                query_id: id("query:request-binding"),
                generation_digest: graph.generation_digest,
                seed_node_ids: seeds,
                relation_kinds: kinds,
                valid_at_unix_seconds: None,
                maximum_edges,
            },
        )
        .unwrap_or_else(|error| panic!("valid query: {error}"))
    };

    let baseline = run(vec![id("node:a")], vec![KnowledgeRelationKindV2::Causes], 8);
    let broader_seed = run(
        vec![id("node:a"), id("node:b")],
        vec![KnowledgeRelationKindV2::Causes],
        8,
    );
    let broader_filter = run(vec![id("node:a")], Vec::new(), 8);
    let broader_limit = run(vec![id("node:a")], vec![KnowledgeRelationKindV2::Causes], 9);

    for changed in [&broader_seed, &broader_filter, &broader_limit] {
        assert_eq!(baseline.edges, changed.edges);
        assert_eq!(baseline.omitted_count, changed.omitted_count);
        assert_ne!(baseline.request_digest, changed.request_digest);
        assert_ne!(baseline.result_digest, changed.result_digest);
    }
}

#[test]
fn generation_validation_rejects_conflicting_support_identity_with_valid_digest() {
    for on_edge in [false, true] {
        let mut graph = build_complete_generation(
            generation(/*value*/ 1),
            input(
                vec![node("a", "a"), node("b", "b")],
                vec![edge("a", "b", KnowledgeRelationKindV2::Supports, "ab")],
            ),
        )
        .expect("canonical graph with one support per node and edge");
        let supports = if on_edge {
            &mut graph.edges[0].supports
        } else {
            &mut graph.nodes[0].supports
        };
        let mut conflicting = supports[0].clone();
        conflicting.source_fact_digest = digest("different-fact-with-the-same-source-revision");
        supports.push(conflicting);
        supports.sort();
        graph.generation_digest = compute_generation_digest(&graph);
        assert_eq!(
            graph.validate(),
            Err(KnowledgeGenerationErrorV2::DuplicateSupport),
        );
        assert_eq!(
            build_complete_generation(generation(1), input(graph.nodes, graph.edges)),
            Err(KnowledgeGenerationErrorV2::DuplicateSupport),
        );
    }
}

#[test]
fn generation_validation_rejects_reordered_nodes_and_edges_with_valid_digest() {
    let canonical = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![node("a", "a"), node("b", "b")],
            vec![
                edge("a", "b", KnowledgeRelationKindV2::Supports, "ab"),
                edge("b", "a", KnowledgeRelationKindV2::Contradicts, "ba"),
            ],
        ),
    )
    .expect("canonical graph");
    let mut unordered_nodes = canonical.clone();
    unordered_nodes.nodes.reverse();
    unordered_nodes.generation_digest = compute_generation_digest(&unordered_nodes);
    assert_eq!(
        unordered_nodes.validate(),
        Err(KnowledgeGenerationErrorV2::NonCanonicalNodeOrder),
    );

    let mut unordered_edges = canonical;
    unordered_edges.edges.reverse();
    unordered_edges.generation_digest = compute_generation_digest(&unordered_edges);
    assert_eq!(
        unordered_edges.validate(),
        Err(KnowledgeGenerationErrorV2::NonCanonicalEdgeOrder),
    );
}

#[test]
fn complete_source_cut_can_revoke_an_endpoint_and_its_last_edge_support_together() {
    let mut revoked_node = node("b", "b");
    revoked_node.supports[0].tombstoned = true;
    let mut revoked_edge = edge("a", "b", KnowledgeRelationKindV2::Supports, "ab");
    let active_node = node("a", "a");
    assert_eq!(
        build_complete_generation(
            generation(/*value*/ 1),
            input(
                vec![active_node.clone(), revoked_node.clone()],
                vec![revoked_edge.clone()]
            ),
        ),
        Err(KnowledgeGenerationErrorV2::UnknownEdgeNode),
    );
    revoked_edge.supports[0].tombstoned = true;
    let expected = build_complete_generation(
        generation(/*value*/ 1),
        input(vec![active_node.clone()], Vec::new()),
    )
    .expect("graph after the two removals");
    assert_eq!(
        build_complete_generation(
            generation(/*value*/ 1),
            input(vec![active_node, revoked_node], vec![revoked_edge]),
        ),
        Ok(expected),
    );
}

#[test]
fn indexed_relation_queries_preserve_full_scan_receipts_and_request_errors() {
    let mut time_scoped = node("b", "b");
    time_scoped.supports[0].valid_from_unix_seconds = Some(10);
    time_scoped.supports[0].valid_to_unix_seconds = Some(20);
    let mut support_edge = edge("a", "b", KnowledgeRelationKindV2::Supports, "ab");
    support_edge.supports[0].valid_from_unix_seconds = Some(5);
    support_edge.supports[0].valid_to_unix_seconds = Some(15);
    let mut later_support = support("ab-later", /*tombstoned*/ false);
    later_support.valid_from_unix_seconds = Some(15);
    later_support.valid_to_unix_seconds = Some(25);
    support_edge.supports.push(later_support);
    let graph = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![node("a", "a"), time_scoped, node("c", "c")],
            vec![
                support_edge,
                edge("a", "a", KnowledgeRelationKindV2::Contradicts, "aa"),
                edge("c", "b", KnowledgeRelationKindV2::Causes, "cb"),
            ],
        ),
    )
    .expect("canonical graph for temporal queries on incident and self-loop edges");
    let indexed = VerifiedKnowledgeGenerationV2::new(graph.clone()).expect("verified index");

    for at in [
        None,
        Some(0),
        Some(9),
        Some(10),
        Some(14),
        Some(15),
        Some(19),
        Some(20),
        Some(25),
    ] {
        for seeds in [
            vec![],
            vec![id("node:a")],
            vec![id("node:a"), id("node:b")],
            vec![id("node:missing")],
            vec![id("node:b"), id("node:b")],
        ] {
            for kinds in [
                vec![],
                vec![KnowledgeRelationKindV2::Supports],
                vec![KnowledgeRelationKindV2::Causes],
                vec![KnowledgeRelationKindV2::Causes; 2],
            ] {
                for maximum_edges in [0, 1, 2, 8] {
                    let query = KnowledgeRelationQueryV2 {
                        query_id: id("query:indexed-parity"),
                        generation_digest: graph.generation_digest,
                        seed_node_ids: seeds.clone(),
                        relation_kinds: kinds.clone(),
                        valid_at_unix_seconds: at,
                        maximum_edges,
                    };
                    let expected = query_relations(&graph, query.clone());
                    assert_eq!(indexed.query_relations(query.clone()), expected);
                    let invalid_request = maximum_edges == 0
                        || (seeds.len() == 2 && seeds[0] == seeds[1])
                        || (kinds.len() == 2 && kinds[0] == kinds[1]);
                    if invalid_request {
                        assert!(expected.is_err());
                    } else {
                        let (observed, work) = indexed
                            .query_relations_with_work(query)
                            .expect("indexed receipt for a valid request");
                        assert_eq!(Ok(observed), expected);
                        assert_eq!(
                            (
                                work.validated_nodes,
                                work.validated_edges,
                                work.validated_supports
                            ),
                            (0, 0, 0)
                        );
                    }
                }
            }
        }
    }

    let stale_query = KnowledgeRelationQueryV2 {
        query_id: id("query:stale-indexed"),
        generation_digest: digest("another-scope-or-generation"),
        seed_node_ids: vec![id("node:a")],
        relation_kinds: vec![],
        valid_at_unix_seconds: None,
        maximum_edges: 1,
    };
    assert_eq!(
        indexed.query_relations(stale_query),
        Err(KnowledgeGenerationErrorV2::DigestMismatch(
            "query_generation"
        ))
    );

    let mut tampered = graph;
    tampered.nodes[0].payload_digest = digest("different-payload");
    assert!(matches!(
        VerifiedKnowledgeGenerationV2::new(tampered),
        Err(KnowledgeGenerationErrorV2::DigestMismatch("generation"))
    ));
}

#[test]
fn sparse_indexed_queries_only_inspect_incident_edges_and_their_endpoints() {
    let nodes = (0..128)
        .map(|index| node(&format!("n{index:03}"), "payload"))
        .collect();
    let edges = (0..127)
        .map(|index| {
            edge(
                &format!("n{index:03}"),
                &format!("n{:03}", index + 1),
                KnowledgeRelationKindV2::Supports,
                &format!("e{index:03}"),
            )
        })
        .collect();
    let graph = build_complete_generation(generation(/*value*/ 1), input(nodes, edges))
        .expect("chain with two incident edges at the selected seed");
    let indexed = VerifiedKnowledgeGenerationV2::new(graph.clone()).expect("verified index");
    let query = KnowledgeRelationQueryV2 {
        query_id: id("query:sparse-indexed"),
        generation_digest: graph.generation_digest,
        seed_node_ids: vec![id("node:n064")],
        relation_kinds: vec![],
        valid_at_unix_seconds: Some(10),
        maximum_edges: 1,
    };
    for _ in 0..8 {
        let reference = query_relations(&graph, query.clone()).expect("full-scan receipt");
        let (observed, work) = indexed
            .query_relations_with_work(query.clone())
            .expect("indexed receipt");
        assert_eq!(observed, reference);
        assert_eq!(
            (
                work.validated_nodes,
                work.validated_edges,
                work.validated_supports
            ),
            (0, 0, 0)
        );
        assert_eq!(
            (
                work.relation_edges_scanned,
                work.visibility_nodes_scanned,
                work.omitted_edges
            ),
            (2, 3, 1)
        );
        assert_eq!(work.selected_edges_cloned, 1);
    }
}

#[test]
fn external_support_budget_preserves_exact_results_and_distinguishes_exhaustion() {
    let graph = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![
                node("a", "origin"),
                node("b", "target"),
                node("c", "omitted"),
            ],
            vec![
                edge("a", "b", KnowledgeRelationKindV2::Supports, "edge-a"),
                edge("a", "c", KnowledgeRelationKindV2::Supports, "edge-b"),
            ],
        ),
    )
    .expect("complete graph");
    let verified = VerifiedKnowledgeGenerationV2::new(graph.clone()).expect("verified graph");
    let query = KnowledgeRelationQueryV2 {
        query_id: id("query:bounded-support"),
        generation_digest: graph.generation_digest,
        seed_node_ids: vec![id("node:a")],
        relation_kinds: vec![],
        valid_at_unix_seconds: Some(10),
        maximum_edges: 1,
    };
    let expected = query_relations(&graph, query.clone()).expect("complete reference query");
    assert_eq!(expected.edges.len(), 1);
    assert_eq!(expected.omitted_count, 1);

    // Three visible node supports, one selected support inspected and copied,
    // and one omitted edge support inspected to preserve the exact count.
    let budget = 6;
    let (bounded, work) = verified
        .query_relations_external(query.clone(), Some(budget))
        .expect("exact work budget admitted");
    assert_eq!(bounded, expected);
    assert_eq!(work.visibility_supports_inspected, 3);
    assert_eq!(work.relation_supports_inspected, 2);
    assert_eq!(work.selected_supports_cloned, 1);
    assert_eq!(
        query_relations_external(&graph, query.clone(), Some(budget))
            .expect("borrowed exact work budget admitted")
            .0,
        expected,
    );
    assert_eq!(
        verified.query_relations_external(query.clone(), Some(budget - 1)),
        Err(KnowledgeQueryAdmissionErrorV2::BudgetExceeded {
            maximum_support_work: budget - 1,
            attempted_support_work: budget,
        }),
    );
    assert_eq!(
        verified.query_relations_external(query.clone(), /*maximum_support_work*/ Some(0)),
        Err(KnowledgeQueryAdmissionErrorV2::InvalidBudget {
            requested_support_work: 0,
            maximum_support_work: MAX_QUERY_SUPPORT_WORK_V2,
        }),
    );
    assert_eq!(
        verified.query_relations_with_work_budget(query, budget - 1),
        Err(KnowledgeGenerationErrorV2::InvalidQueryLimit),
    );
}

#[test]
fn generation_query_and_publication_keep_v2_digest_bytes() {
    let relation = KnowledgeRelationKindV2::Custom(id("relation:custom"));
    let mut a = node("a", "a-v1");
    a.supports[0].valid_from_unix_seconds = Some(-2);
    a.supports[0].valid_to_unix_seconds = Some(3);
    let graph = build_complete_generation(
        generation(/*value*/ 1),
        input(
            vec![node("b", "b-v1"), a],
            vec![edge("a", "b", relation.clone(), "edge-ab-v1")],
        ),
    )
    .expect("valid generation");
    let publication = publish_generation(/*predecessor*/ None, &graph).expect("valid publication");
    let result = query_relations(
        &graph,
        KnowledgeRelationQueryV2 {
            query_id: id("query:persisted-receipt"),
            generation_digest: graph.generation_digest,
            seed_node_ids: vec![id("node:a")],
            relation_kinds: vec![relation],
            valid_at_unix_seconds: Some(1),
            maximum_edges: 4,
        },
    )
    .expect("valid query");
    assert_eq!(result.edges.len(), 1);
    assert_eq!(
        [
            graph.generation_digest,
            publication.publication_digest,
            result.request_digest,
            result.result_digest,
        ]
        .map(|digest| digest.to_string()),
        [
            "ac5a5151e445dd01fa084cca226b535face4c58f54360e7bd6e15666dafef011",
            "92e8b3fc5bf7376940f34760ca6ecd6fc1041f45fb13877c5044ffc2c0de722c",
            "49f1cdb5948ec8afd976cfe5c8d6b30eed99a3512e020675e2c18f562e3c7b31",
            "9ca353c0c6b5e2e1851c8bc4357118c6937356bc2842c0bedcd5c127a3c525a1",
        ],
    );
}
