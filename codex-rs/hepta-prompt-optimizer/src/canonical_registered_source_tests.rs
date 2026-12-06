use super::*;

#[test]
fn registered_owner_conflict_cannot_be_omitted_or_clock_masked_from_selection() {
    let temp = tempfile::tempdir().expect("tempdir");
    let registry = registered_relation_fixture(
        &temp.path().join("registry"),
        PromptFactorRelationKind::Conflicts,
    );
    let inputs = authentic_registered_inputs(&registry).expect("authentic inputs");
    let priced = inputs.price().expect("authenticated pricing");
    let verifier = &inputs.verifier;
    let baseline = owner_graph(&registry);
    let selected = select_registered_portfolio_v3(
        &priced,
        &baseline,
        Vec::new(),
        verifier,
        portfolio_request(),
        100,
    )
    .expect("authentic owner projection selects a legal portfolio");
    assert_eq!(
        selected.canonical().receipt.factor_ids,
        vec![id("factor:a")]
    );
    assert_eq!(
        exercise_registered_portfolio_v3(
            registry.registry().expect("registry"),
            &selected,
            &baseline,
            verifier,
            exercise_request(),
        )
        .expect("legal owner-bound portfolio is exercisable")
        .canonical()
        .decision,
        PromptExerciseActionV1::Exercise
    );
    for tamper in [
        "omit",
        "supplemental-omit",
        "relation",
        "edge-clock",
        "node-clock",
        "edge-support",
        "edge-confidence",
        "edge-validity",
        "edge-tombstone",
        "node-support",
    ] {
        let mut graph = baseline.clone();
        // Independent supplement labels cannot bypass registered baseline checks.
        if tamper != "omit" {
            graph.source_snapshot_digest = digest("supplemental source");
            graph.graph_profile_digest = digest("supplemental profile");
        }
        match tamper {
            "omit" => graph.edges.clear(),
            "supplemental-omit" => graph.edges.clear(),
            "relation" => graph.edges[0].identity.relation = KnowledgeRelationKindV2::Causes,
            "edge-clock" => graph.edges[0].supports[0].valid_from_unix_seconds = Some(1),
            "node-clock" => graph.nodes[1].supports[0].valid_from_unix_seconds = Some(1),
            "edge-support" => {
                graph.edges[0].supports[0].source_fact_digest = digest("altered fact")
            }
            "edge-confidence" => graph.edges[0].confidence = ProbabilityQ32::ZERO,
            "edge-validity" => graph.edges[0].validity_digest = digest("altered validity"),
            "edge-tombstone" => graph.edges[0].supports[0].tombstoned = true,
            "node-support" => {
                graph.nodes[1].supports[0].tombstoned = true;
                graph.nodes[1]
                    .supports
                    .push(support("replacement-endpoint"));
            }
            _ => unreachable!(),
        }
        let graph = rebuild_graph(graph);
        let result = select_registered_portfolio_v3(
            &priced,
            &graph,
            Vec::new(),
            verifier,
            portfolio_request(),
            100,
        );
        assert!(
            matches!(
                &result,
                Err(VerifiedPromptErrorV2::Canonical(
                    CanonicalPromptError::KnowledgeGraph(_)
                ))
            ),
            "registered owner constraint tampering must be rejected: {tamper}: {result:?}"
        );
    }
}
#[test]
fn registered_numeric_relations_require_exact_edges_and_authenticated_pair_evidence() {
    for kind in [
        PromptFactorRelationKind::Complements,
        PromptFactorRelationKind::Substitutes,
    ] {
        let temp = tempfile::tempdir().expect("tempdir");
        let registry = registered_relation_fixture(&temp.path().join("registry"), kind);
        let inputs = authentic_registered_inputs(&registry).expect("authentic inputs");
        let priced = inputs.price().expect("authenticated pricing");
        let verifier = &inputs.verifier;
        let baseline = owner_graph(&registry);
        assert_eq!(
            select_registered_portfolio_v3(
                &priced,
                &baseline,
                Vec::new(),
                verifier,
                portfolio_request(),
                100
            ),
            Err(VerifiedPromptErrorV2::Canonical(
                CanonicalPromptError::MissingPairEvidence(
                    "factor:a".to_owned(),
                    "factor:b".to_owned()
                )
            )),
        );
        let mut omitted = baseline.clone();
        omitted.edges.clear();
        omitted.source_snapshot_digest = digest("independent supplement source");
        omitted.graph_profile_digest = digest("independent supplement profile");
        assert!(matches!(
            select_registered_portfolio_v3(
                &priced,
                &rebuild_graph(omitted),
                Vec::new(),
                verifier,
                portfolio_request(),
                100
            ),
            Err(VerifiedPromptErrorV2::Canonical(
                CanonicalPromptError::KnowledgeGraph(_)
            )),
        ));
        // The supplied graph and its signed pair digest are preserved, including
        // independently supplied prerequisites alongside the exact owner edge.
        let mut supplement = baseline.clone();
        supplement.source_snapshot_digest = digest("independent supplement source");
        supplement.graph_profile_digest = digest("independent supplement profile");
        supplement.edges.push(KnowledgeEdgeV2 {
            identity: KnowledgeEdgeIdentityV2 {
                source_node_id: id("factor:a"),
                relation: KnowledgeRelationKindV2::PromptRequires,
                target_node_id: id("factor:b"),
            },
            confidence: ProbabilityQ32::ONE,
            validity_digest: digest("supplemental prerequisite"),
            supports: vec![support("supplemental-prerequisite")],
        });
        let supplement = rebuild_graph(supplement);
        let mut forged_pair = signed_pair(&supplement, verifier, &priced);
        forged_pair.evidence.evidence.signature[0] ^= 1;
        assert!(matches!(
            select_registered_portfolio_v3(
                &priced,
                &supplement,
                vec![forged_pair],
                verifier,
                portfolio_request(),
                /*now_unix_ms*/ 100
            ),
            Err(VerifiedPromptErrorV2::LearningEvidence(_)),
        ));
        let selected = select_registered_portfolio_v3(
            &priced,
            &supplement,
            vec![signed_pair(&supplement, verifier, &priced)],
            verifier,
            portfolio_request(),
            100,
        )
        .expect("authenticated numeric owner relation plus caller supplement");
        assert_eq!(
            selected.canonical().graph_generation_digest,
            supplement.generation_digest
        );
        assert_eq!(
            selected.canonical().receipt.factor_ids,
            vec![id("factor:a"), id("factor:b")]
        );
        assert_eq!(
            exercise_registered_portfolio_v3(
                registry.registry().expect("registry"),
                &selected,
                &supplement,
                verifier,
                exercise_request()
            )
            .expect("numeric substitutes are not hard conflicts")
            .canonical()
            .decision,
            PromptExerciseActionV1::Exercise,
        );
    }
}

#[test]
fn owner_projection_source_or_profile_labels_require_the_complete_owner_generation() {
    let temp = tempfile::tempdir().expect("tempdir");
    let registry = registered_relation_fixture(
        &temp.path().join("registry"),
        PromptFactorRelationKind::Conflicts,
    );
    let inputs = authentic_registered_inputs(&registry).expect("authentic inputs");
    let priced = inputs.price().expect("authenticated pricing");
    let verifier = &inputs.verifier;
    let baseline = owner_graph(&registry);
    for claim in ["factor-source", "owner-profile", "registry-digest"] {
        let mut graph = baseline.clone();
        graph.source_snapshot_digest = digest("independent supplement source");
        graph.graph_profile_digest = digest("independent supplement profile");
        graph.nodes.push(KnowledgeNodeV2 {
            node_id: id("factor:extra"),
            node_kind_id: id("kind:supplement"),
            payload_digest: digest("extra payload"),
            supports: vec![support("extra")],
        });
        match claim {
            "factor-source" => graph.source_snapshot_digest = baseline.source_snapshot_digest,
            "owner-profile" => graph.graph_profile_digest = baseline.graph_profile_digest,
            "registry-digest" => {
                graph.source_snapshot_digest = priced
                    .canonical()
                    .candidates
                    .registry_snapshot
                    .registry_digest
            }
            _ => unreachable!(),
        }
        assert_eq!(
            select_registered_portfolio_v3(
                &priced,
                &rebuild_graph(graph),
                Vec::new(),
                verifier,
                portfolio_request(),
                100
            ),
            Err(VerifiedPromptErrorV2::Canonical(
                CanonicalPromptError::KnowledgeGraph(
                    "claimed registry projection diverged from sealed owner source".to_owned(),
                )
            )),
            "claim: {claim}",
        );
    }
}
