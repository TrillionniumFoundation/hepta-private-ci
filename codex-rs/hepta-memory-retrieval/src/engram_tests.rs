use super::*;

use codex_hepta_cognitive_types::MemoryKind;
use codex_hepta_cognitive_types::MemoryRecord;
use codex_hepta_cognitive_types::RecordState;
use codex_hepta_cognitive_types::lane_c::CognitiveSnapshotKeyV1;
use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_types::Generation;

use crate::RetrievalChannelV1;
use crate::RetrievalChannelWeightV1;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid id: {error}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn revision(value: u64) -> Revision {
    Revision::new(value).unwrap_or_else(|error| panic!("valid revision: {error}"))
}

fn generation(value: u64) -> Generation {
    Generation::new(value).unwrap_or_else(|error| panic!("valid generation: {error}"))
}

fn snapshot_key() -> CognitiveSnapshotKeyV1 {
    CognitiveSnapshotKeyV1::new(LaneCGenerationVectorV1 {
        scope_id: id("scope:engram"),
        purpose_id: id("purpose:recall"),
        memory_ledger_frontier: 10,
        knowledge_fact_frontier: 8,
        tombstone_frontier: 4,
        source_ledger_frontier: 11,
        knowledge_graph_generation: generation(/*value*/ 2),
        compact_checkpoint_generation: generation(/*value*/ 1),
        prompt_registry_revision: revision(/*value*/ 3),
        retrieval_profile_digest: digest("retrieval-profile"),
        encoder_preprocessor_digest: digest("encoder-profile"),
        authority_epoch: 5,
        model_digest: digest("model"),
        tokenizer_digest: digest("tokenizer"),
        template_digest: digest("template"),
        tool_schema_digest: digest("tool-schema"),
    })
    .expect("snapshot key")
}

fn cue() -> MemoryCueV1 {
    MemoryCueV1 {
        cue_id: id("cue:engram"),
        objective_digest: digest("objective"),
        approved_context_digest: digest("approved-context"),
        request_digest: digest("request"),
        snapshot_key: snapshot_key(),
        cue_profile_digest: digest("cue-profile"),
    }
}

fn record(number: u64) -> MemoryRecord {
    MemoryRecord {
        record_id: id(&format!("memory:{number}")),
        revision: revision(/*value*/ 1),
        kind: MemoryKind::Fact,
        content_digest: digest(&format!("content:{number}")),
        predecessor_digest: None,
        citations: Vec::new(),
        state: RecordState::Live,
    }
}

fn candidate(number: u64, score_raw: i64) -> RetrievalChannelCandidateV1 {
    RetrievalChannelCandidateV1 {
        record: record(number),
        channel: RetrievalChannelV1::Lexical,
        channel_rank: u32::try_from(number).unwrap_or(u32::MAX),
        normalized_score: FixedQ32::from_raw(score_raw),
        ood: ProbabilityQ32::ZERO,
        support_digest: digest(&format!("support:{number}")),
        contradiction_evidence: None,
        generation_vector_digest: cue().snapshot_key.vector_digest,
    }
}

fn retrieval_policy(maximum_results: u32) -> RetrievalPolicyV1 {
    RetrievalPolicyV1 {
        policy_id: id("policy:retrieval"),
        channel_weights: vec![RetrievalChannelWeightV1 {
            channel: RetrievalChannelV1::Lexical,
            weight: FixedQ32::ONE,
            maximum_candidates: 512,
        }],
        maximum_results,
        minimum_total_score: FixedQ32::ZERO,
        maximum_ood: ProbabilityQ32::ONE,
        minimum_distinct_channels: 1,
        abstain_on_contradiction: true,
    }
}

fn support(number: u64) -> EngramSupportV1 {
    EngramSupportV1 {
        record_id: id(&format!("memory:{number}")),
        record_revision: revision(/*value*/ 1),
    }
}

fn node(
    name: &str,
    population: EngramPopulationV1,
    support: Vec<EngramSupportV1>,
    threshold: FixedQ32,
) -> EngramNodeV1 {
    EngramNodeV1 {
        node_id: id(name),
        population,
        support,
        threshold,
        confidence: ProbabilityQ32::ONE,
        generation_vector_digest: cue().snapshot_key.vector_digest,
    }
}

fn synapse(source: &str, target: &str, relation: SynapseRelationV1, weight: FixedQ32) -> SynapseV1 {
    SynapseV1 {
        source_node_id: id(source),
        target_node_id: id(target),
        relation,
        weight,
        support_digest: digest(&format!("edge:{source}:{target}:{relation:?}")),
        generation_vector_digest: cue().snapshot_key.vector_digest,
    }
}

fn ranking_fixture_with_outside_support(
    nodes_per_population: usize,
    supports_per_node: usize,
) -> (CandidateUnionV1, RetrievalPolicyV1, EngramRecallReceiptV1) {
    let cue = cue();
    let policy = retrieval_policy(/*maximum_results*/ 2);
    let union = build_candidate_union(
        &cue,
        &policy,
        vec![
            candidate(/*number*/ 1, 1_i64 << 31),
            candidate(/*number*/ 2, 1_i64 << 30),
        ],
    )
    .expect("union");
    let mut nodes = Vec::new();
    for (population_index, population) in EngramPopulationV1::ALL.into_iter().enumerate() {
        for index in 0..nodes_per_population {
            let mut supports = vec![support(if population_index == 6 && index == 0 {
                2
            } else {
                1
            })];
            supports.push(EngramSupportV1 {
                record_id: id("memory:2"),
                record_revision: revision(/*value*/ 2),
            });
            for outside in 2..supports_per_node {
                supports.push(EngramSupportV1 {
                    record_id: id(&format!("outside:{population_index}:{index}:{outside:04}")),
                    record_revision: revision(/*value*/ 1),
                });
            }
            supports.sort();
            nodes.push(node(
                &format!("ranking-node:{population_index}:{index:04}"),
                population,
                supports,
                FixedQ32::ZERO,
            ));
        }
    }
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("ranking-outside-support"),
        nodes,
        Vec::new(),
    )
    .expect("snapshot");
    let mut dynamics = EngramDynamicsPolicyV1::product_default().expect("dynamics");
    dynamics.leak = FixedQ32::ZERO;
    dynamics.lateral_inhibition = FixedQ32::ZERO;
    let receipt = settle_engram(&cue, &union, &snapshot, &dynamics).expect("settle");
    (union, policy, receipt)
}

#[test]
fn ranking_ignores_outside_support_and_other_revisions_without_losing_coverage() {
    let (union, mut policy, receipt) = ranking_fixture_with_outside_support(1, 8);
    let (eligible, selections) =
        select_engram_candidates(&union, &policy, &receipt).expect("valid original ranking");
    assert_eq!(eligible, vec![support(1), support(2)]);
    assert_eq!(
        selections,
        union
            .entries
            .iter()
            .map(|entry| RecallSelectionV1 {
                record_id: entry.record.record_id.clone(),
                record_revision: entry.record.revision,
                record_digest: entry.record.record_digest(),
                weighted_score: entry.weighted_score,
                maximum_ood: entry.maximum_ood,
                channels: entry.channels.clone(),
                support_digests: entry.support_digests.clone(),
                contradiction_evidence: entry.contradiction_evidence.clone(),
            })
            .collect::<Vec<_>>()
    );
    policy.minimum_total_score = FixedQ32::from_raw(1_i64 << 31);
    let (eligible, filtered) = select_engram_candidates(&union, &policy, &receipt)
        .expect("valid filtered original ranking");
    assert_eq!(eligible, vec![support(1), support(2)]);
    assert_eq!(filtered, vec![selections[0].clone()]);
    assert_eq!(
        receipt.support_strength(&id("memory:2"), revision(/*value*/ 1)),
        Some(FixedQ32::from_raw(1_i64 << 30))
    );
}

#[test]
#[ignore = "explicit release ranking probe with out-of-cut support"]
fn target_host_hnmf_ranking_reports_outside_support_latency() {
    let (union, policy, receipt) =
        ranking_fixture_with_outside_support(MAX_ACTIVE_PER_POPULATION, 512);
    let expected =
        select_engram_candidates(&union, &policy, &receipt).expect("valid original ranking probe");
    assert_eq!(expected.0, vec![support(1), support(2)]);
    let mut micros = Vec::new();
    for _ in 0..20 {
        let started = std::time::Instant::now();
        let result = select_engram_candidates(
            std::hint::black_box(&union),
            std::hint::black_box(&policy),
            std::hint::black_box(&receipt),
        )
        .expect("valid original ranking probe iteration");
        micros.push(started.elapsed().as_micros());
        assert_eq!(result, expected);
    }
    micros.sort_unstable();
    eprintln!(
        "{{\"schema\":\"hepta.memory-retrieval.target-host.v1\",\"phase\":\"hnmf-ranking-outside-support\",\"candidate_events\":2,\"active_nodes\":{},\"support_events\":{},\"iterations\":20,\"p50_us\":{},\"p95_us\":{},\"p99_us\":{}}}",
        receipt.active_nodes.len(),
        receipt
            .active_nodes
            .iter()
            .map(|node| node.support.len())
            .sum::<usize>(),
        micros[9],
        micros[18],
        micros[19],
    );
    let mut validation_micros = Vec::new();
    for _ in 0..20 {
        let started = std::time::Instant::now();
        let result = std::hint::black_box(&receipt).validate();
        validation_micros.push(started.elapsed().as_micros());
        assert_eq!(result, Ok(()));
    }
    validation_micros.sort_unstable();
    eprintln!(
        "{{\"schema\":\"hepta.memory-retrieval.target-host.v1\",\"phase\":\"hnmf-receipt-validation-outside-support\",\"candidate_events\":2,\"active_nodes\":{},\"support_events\":{},\"iterations\":20,\"p50_us\":{},\"p95_us\":{},\"p99_us\":{}}}",
        receipt.active_nodes.len(),
        receipt
            .active_nodes
            .iter()
            .map(|node| node.support.len())
            .sum::<usize>(),
        validation_micros[9],
        validation_micros[18],
        validation_micros[19],
    );
}

#[test]
fn recurrent_association_changes_final_selection_order() {
    let cue = cue();
    let retrieval_policy = retrieval_policy(/*maximum_results*/ 2);
    let high = candidate(/*number*/ 1, 3_i64 << 30);
    let low = candidate(/*number*/ 2, 1_i64 << 28);
    let plain = crate::recall(&cue, &retrieval_policy, vec![high.clone(), low.clone()])
        .expect("plain recall");
    assert_eq!(plain.selections[0].record_id, id("memory:1"));

    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("engram-generation"),
        vec![
            node(
                "node:1",
                EngramPopulationV1::SemanticConcept,
                vec![support(/*number*/ 1)],
                FixedQ32::from_raw(11_i64 << 28),
            ),
            node(
                "node:2",
                EngramPopulationV1::EpisodicBinding,
                vec![support(/*number*/ 2)],
                FixedQ32::ZERO,
            ),
        ],
        vec![synapse(
            "node:1",
            "node:2",
            SynapseRelationV1::Associative,
            FixedQ32::ONE,
        )],
    )
    .expect("engram snapshot");
    let mut dynamics = EngramDynamicsPolicyV1::product_default().expect("policy");
    dynamics.leak = FixedQ32::ZERO;
    dynamics.lateral_inhibition = FixedQ32::ZERO;

    let packet = recall_with_engram(
        &cue,
        &retrieval_policy,
        vec![high, low],
        &snapshot,
        &dynamics,
    )
    .expect("engram recall");
    assert_eq!(packet.disposition, RecallDispositionV1::Recalled);
    assert_eq!(packet.selections.len(), 2);
    assert_eq!(packet.selections[0].record_id, id("memory:2"));
    let engram = packet.engram.as_ref().expect("engram receipt");
    assert_eq!(engram.settling_steps, dynamics.maximum_settling_steps);
    assert!(!engram.activation_paths.is_empty());
    assert!(engram.resources.traversed_synapses > 0);
}

#[test]
fn ret04_ablation_baselines_are_independent_and_resource_bounded() {
    let cue = cue();
    let retrieval_policy = retrieval_policy(/*maximum_results*/ 2);
    let candidates = vec![
        candidate(/*number*/ 1, FixedQ32::ONE.raw()),
        candidate(/*number*/ 2, FixedQ32::ONE.raw()),
    ];
    let nodes = vec![
        node(
            "node:1",
            EngramPopulationV1::SemanticConcept,
            vec![support(/*number*/ 1)],
            FixedQ32::ZERO,
        ),
        node(
            "node:2",
            EngramPopulationV1::SemanticConcept,
            vec![support(/*number*/ 2)],
            FixedQ32::ZERO,
        ),
    ];

    let no_intervention =
        crate::recall(&cue, &retrieval_policy, candidates.clone()).expect("plain recall");
    assert_eq!(no_intervention.engram, None);

    let no_recurrence_snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("engram-no-recurrence"),
        nodes.clone(),
        Vec::new(),
    )
    .expect("no recurrence snapshot");
    let mut no_recurrence = EngramDynamicsPolicyV1::product_default().expect("policy");
    no_recurrence.policy_id = id("policy:hnmf-no-recurrence");
    no_recurrence.maximum_settling_steps = 1;
    no_recurrence.maximum_graph_hops = 0;
    no_recurrence.leak = FixedQ32::ZERO;
    no_recurrence.lateral_inhibition = FixedQ32::ZERO;
    let no_recurrence_packet = recall_with_engram(
        &cue,
        &retrieval_policy,
        candidates.clone(),
        &no_recurrence_snapshot,
        &no_recurrence,
    )
    .expect("no recurrence recall");
    let no_recurrence_receipt = no_recurrence_packet.engram.as_ref().expect("engram");
    assert_eq!(no_recurrence_receipt.resources.traversed_synapses, 0);
    assert_eq!(no_recurrence_receipt.resources.settling_steps, 1);

    let inhibition_snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("engram-inhibition-ablation"),
        nodes,
        Vec::new(),
    )
    .expect("inhibition snapshot");
    let mut with_inhibition = EngramDynamicsPolicyV1::product_default().expect("policy");
    with_inhibition.policy_id = id("policy:hnmf-with-inhibition");
    with_inhibition.maximum_settling_steps = 1;
    with_inhibition.maximum_graph_hops = 0;
    with_inhibition.leak = FixedQ32::ZERO;
    let mut without_inhibition = with_inhibition.clone();
    without_inhibition.policy_id = id("policy:hnmf-no-inhibition");
    without_inhibition.lateral_inhibition = FixedQ32::ZERO;

    let inhibited = recall_with_engram(
        &cue,
        &retrieval_policy,
        candidates.clone(),
        &inhibition_snapshot,
        &with_inhibition,
    )
    .expect("inhibited recall");
    let uninhibited = recall_with_engram(
        &cue,
        &retrieval_policy,
        candidates,
        &inhibition_snapshot,
        &without_inhibition,
    )
    .expect("uninhibited recall");
    let inhibited_receipt = inhibited.engram.as_ref().expect("inhibited engram");
    let uninhibited_receipt = uninhibited.engram.as_ref().expect("uninhibited engram");
    assert_ne!(
        inhibited_receipt.dynamics_policy_digest,
        uninhibited_receipt.dynamics_policy_digest
    );
    assert_ne!(
        inhibited_receipt.receipt_digest,
        uninhibited_receipt.receipt_digest
    );
    assert!(
        inhibited_receipt.active_nodes[1].activation
            < uninhibited_receipt.active_nodes[1].activation
    );
}

#[test]
fn population_competition_never_exceeds_declared_active_bound() {
    let cue = cue();
    let candidates = (1..=80)
        .map(|number| candidate(number, FixedQ32::ONE.raw()))
        .collect::<Vec<_>>();
    let nodes = (1..=80)
        .map(|number| {
            node(
                &format!("node:{number:03}"),
                EngramPopulationV1::SemanticConcept,
                vec![support(number)],
                FixedQ32::ZERO,
            )
        })
        .collect::<Vec<_>>();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("engram-generation"),
        nodes,
        Vec::new(),
    )
    .expect("snapshot");
    let mut dynamics = EngramDynamicsPolicyV1::product_default().expect("policy");
    dynamics.maximum_active_per_population = 8;
    dynamics.maximum_active_nodes = 8;
    dynamics.lateral_inhibition = FixedQ32::ZERO;

    let union = build_candidate_union(&cue, &retrieval_policy(/*maximum_results*/ 16), candidates)
        .expect("union");
    let receipt = settle_engram(&cue, &union, &snapshot, &dynamics).expect("settle");
    assert_eq!(receipt.active_nodes.len(), 8);
    assert_eq!(receipt.resources.active_nodes, 8);
    assert!(receipt.resources.expanded_nodes >= 8);
}

#[test]
fn active_contradiction_forces_abstention() {
    let cue = cue();
    let candidates = vec![
        candidate(/*number*/ 1, FixedQ32::ONE.raw()),
        candidate(/*number*/ 2, FixedQ32::ONE.raw()),
    ];
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("engram-generation"),
        vec![
            node(
                "node:left",
                EngramPopulationV1::SemanticConcept,
                vec![support(/*number*/ 1)],
                FixedQ32::ZERO,
            ),
            node(
                "node:right",
                EngramPopulationV1::SemanticConcept,
                vec![support(/*number*/ 2)],
                FixedQ32::ZERO,
            ),
        ],
        vec![synapse(
            "node:left",
            "node:right",
            SynapseRelationV1::Contradicts,
            FixedQ32::ONE,
        )],
    )
    .expect("snapshot");
    let mut dynamics = EngramDynamicsPolicyV1::product_default().expect("policy");
    dynamics.lateral_inhibition = FixedQ32::ZERO;
    let packet = recall_with_engram(
        &cue,
        &retrieval_policy(/*maximum_results*/ 2),
        candidates,
        &snapshot,
        &dynamics,
    )
    .expect("recall");
    assert_eq!(
        packet.disposition,
        RecallDispositionV1::Abstained(RecallAbstentionReasonV1::ContradictoryEvidence)
    );
    assert!(packet.selections.is_empty());
    assert!(
        !packet
            .engram
            .as_ref()
            .expect("engram")
            .contradictions
            .is_empty()
    );
}

#[test]
fn engram_snapshot_and_receipt_tampering_fail_closed() {
    let cue = cue();
    let mut snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("engram-generation"),
        vec![node(
            "node:1",
            EngramPopulationV1::SemanticConcept,
            vec![support(/*number*/ 1)],
            FixedQ32::ZERO,
        )],
        Vec::new(),
    )
    .expect("snapshot");
    snapshot.nodes[0].threshold = FixedQ32::ONE;
    assert_eq!(
        snapshot.validate(),
        Err(EngramErrorV1::DigestMismatch("engram_snapshot"))
    );

    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("engram-generation"),
        vec![node(
            "node:1",
            EngramPopulationV1::SemanticConcept,
            vec![support(/*number*/ 1)],
            FixedQ32::ZERO,
        )],
        Vec::new(),
    )
    .expect("snapshot");
    let union = build_candidate_union(
        &cue,
        &retrieval_policy(/*maximum_results*/ 1),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
    )
    .expect("union");
    let policy = EngramDynamicsPolicyV1::product_default().expect("policy");
    let mut receipt = settle_engram(&cue, &union, &snapshot, &policy).expect("receipt");
    receipt.coverage = ProbabilityQ32::ZERO;
    assert_eq!(
        receipt.validate(),
        Err(EngramErrorV1::NonCanonical("engram_coverage"))
    );
}

#[test]
fn recomputed_structural_receipt_forgery_fails_closed() {
    let cue = cue();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("engram-generation"),
        vec![node(
            "node:1",
            EngramPopulationV1::SemanticConcept,
            vec![support(/*number*/ 1)],
            FixedQ32::ZERO,
        )],
        Vec::new(),
    )
    .expect("snapshot");
    let union = build_candidate_union(
        &cue,
        &retrieval_policy(/*maximum_results*/ 1),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
    )
    .expect("union");
    let policy = EngramDynamicsPolicyV1::product_default().expect("policy");

    let mut missing_support = settle_engram(&cue, &union, &snapshot, &policy).expect("receipt");
    missing_support.active_nodes[0].support.clear();
    missing_support.receipt_digest = missing_support.compute_receipt_digest();
    assert!(matches!(
        missing_support.validate(),
        Err(EngramErrorV1::EmptySupport(_))
    ));

    let mut mismatched_resources =
        settle_engram(&cue, &union, &snapshot, &policy).expect("receipt");
    mismatched_resources.resources.active_nodes = mismatched_resources
        .resources
        .active_nodes
        .saturating_add(1);
    mismatched_resources.resources.receipt_digest = mismatched_resources.resources.compute_digest();
    mismatched_resources.receipt_digest = mismatched_resources.compute_receipt_digest();
    assert_eq!(
        mismatched_resources.validate(),
        Err(EngramErrorV1::ActiveNodeLimitExceeded)
    );

    let mut wrong_coverage = settle_engram(&cue, &union, &snapshot, &policy).expect("receipt");
    wrong_coverage.coverage = ProbabilityQ32::ZERO;
    wrong_coverage.receipt_digest = wrong_coverage.compute_receipt_digest();
    assert_eq!(
        wrong_coverage.validate(),
        Err(EngramErrorV1::NonCanonical("engram_coverage"))
    );
}

#[test]
fn zero_activation_never_creates_active_support() {
    let cue = cue();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("zero-activation"),
        vec![node(
            "node:zero",
            EngramPopulationV1::SemanticConcept,
            vec![support(/*number*/ 1)],
            FixedQ32::ONE,
        )],
        Vec::new(),
    )
    .expect("snapshot");
    let union = build_candidate_union(
        &cue,
        &retrieval_policy(/*maximum_results*/ 1),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
    )
    .expect("union");
    let policy = EngramDynamicsPolicyV1::product_default().expect("policy");
    let receipt = settle_engram(&cue, &union, &snapshot, &policy).expect("settle");
    assert!(receipt.active_nodes.is_empty());
    assert!(receipt.selected_support.is_empty());
    assert_eq!(receipt.confidence, ProbabilityQ32::ZERO);
}

#[test]
fn zero_weight_contradiction_edge_is_semantically_inert() {
    let cue = cue();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("zero-weight-contradiction"),
        vec![
            node(
                "node:left",
                EngramPopulationV1::SemanticConcept,
                vec![support(/*number*/ 1)],
                FixedQ32::ZERO,
            ),
            node(
                "node:right",
                EngramPopulationV1::SemanticConcept,
                vec![support(/*number*/ 2)],
                FixedQ32::ZERO,
            ),
        ],
        vec![synapse(
            "node:left",
            "node:right",
            SynapseRelationV1::Contradicts,
            FixedQ32::ZERO,
        )],
    )
    .expect("snapshot");
    let mut dynamics = EngramDynamicsPolicyV1::product_default().expect("policy");
    dynamics.leak = FixedQ32::ZERO;
    dynamics.lateral_inhibition = FixedQ32::ZERO;
    let packet = recall_with_engram(
        &cue,
        &retrieval_policy(/*maximum_results*/ 2),
        vec![
            candidate(/*number*/ 1, FixedQ32::ONE.raw()),
            candidate(/*number*/ 2, FixedQ32::ONE.raw()),
        ],
        &snapshot,
        &dynamics,
    )
    .expect("recall");
    assert_eq!(packet.disposition, RecallDispositionV1::Recalled);
    let receipt = packet.engram.expect("engram");
    assert!(receipt.contradictions.is_empty());
    assert_eq!(receipt.resources.traversed_synapses, 0);
}

#[test]
fn confidence_is_activation_weighted() {
    let cue = cue();
    let mut high = node(
        "node:high",
        EngramPopulationV1::SemanticConcept,
        vec![support(/*number*/ 1)],
        FixedQ32::ZERO,
    );
    high.confidence = ProbabilityQ32::ONE;
    let mut low = node(
        "node:low",
        EngramPopulationV1::EpisodicBinding,
        vec![support(/*number*/ 2)],
        FixedQ32::ZERO,
    );
    low.confidence = ProbabilityQ32::ZERO;
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("weighted-confidence"),
        vec![high, low],
        Vec::new(),
    )
    .expect("snapshot");
    let mut dynamics = EngramDynamicsPolicyV1::product_default().expect("policy");
    dynamics.leak = FixedQ32::ZERO;
    dynamics.lateral_inhibition = FixedQ32::ZERO;
    let union = build_candidate_union(
        &cue,
        &retrieval_policy(/*maximum_results*/ 2),
        vec![
            candidate(/*number*/ 1, FixedQ32::ONE.raw()),
            candidate(/*number*/ 2, 1_i64 << 30),
        ],
    )
    .expect("union");
    let receipt = settle_engram(&cue, &union, &snapshot, &dynamics).expect("settle");
    let numerator = receipt.active_nodes.iter().fold(0_u128, |sum, node| {
        sum + u128::try_from(node.activation.raw()).unwrap() * u128::from(node.confidence.raw())
    });
    let denominator = receipt.active_nodes.iter().fold(0_u128, |sum, node| {
        sum + u128::try_from(node.activation.raw()).unwrap()
    });
    let expected = ProbabilityQ32::from_raw(u64::try_from(numerator / denominator).unwrap())
        .expect("probability");
    assert_eq!(receipt.confidence, expected);
    assert_ne!(receipt.confidence.raw(), ProbabilityQ32::ONE.raw() / 2);
}

#[test]
fn hnmf_settles_only_policy_admitted_candidates() {
    let cue = cue();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("admitted-only"),
        vec![
            node(
                "node:high",
                EngramPopulationV1::SemanticConcept,
                vec![support(/*number*/ 1)],
                FixedQ32::ZERO,
            ),
            node(
                "node:low",
                EngramPopulationV1::SemanticConcept,
                vec![support(/*number*/ 2)],
                FixedQ32::ZERO,
            ),
        ],
        Vec::new(),
    )
    .expect("snapshot");
    let mut retrieval = retrieval_policy(/*maximum_results*/ 1);
    retrieval.minimum_total_score = FixedQ32::from_raw(1_i64 << 31);
    let packet = recall_with_engram(
        &cue,
        &retrieval,
        vec![
            candidate(/*number*/ 1, FixedQ32::ONE.raw()),
            candidate(/*number*/ 2, /*score_raw*/ 1),
        ],
        &snapshot,
        &EngramDynamicsPolicyV1::product_default().expect("dynamics"),
    )
    .expect("recall");
    assert_eq!(packet.disposition, RecallDispositionV1::Recalled);
    assert_eq!(packet.selections[0].record_id, id("memory:1"));
    assert_eq!(packet.omitted_count, 1);
    assert_eq!(
        packet.engram.expect("engram").resources.candidate_records,
        1
    );
}

#[test]
fn engram_product_hard_limits_are_enforced() {
    let mut policy = EngramDynamicsPolicyV1::product_default().expect("default");
    policy.maximum_settling_steps = 5;
    assert_eq!(
        policy.validate(),
        Err(EngramErrorV1::SettlingStepLimitExceeded)
    );
    let mut policy = EngramDynamicsPolicyV1::product_default().expect("default");
    policy.maximum_active_per_population = 65;
    assert_eq!(
        policy.validate(),
        Err(EngramErrorV1::ActivePopulationLimitExceeded)
    );
}

#[test]
#[ignore = "target-host qualification probe; run explicitly with --ignored --nocapture"]
fn target_host_hnmf_reports_latency_percentiles_at_candidate_ceiling() {
    fn percentile(values: &[u128], numerator: usize, denominator: usize) -> u128 {
        assert!(!values.is_empty());
        let rank = values
            .len()
            .saturating_mul(numerator)
            .saturating_add(denominator.saturating_sub(1))
            / denominator;
        values[rank.saturating_sub(1).min(values.len() - 1)]
    }

    let cue = cue();
    let candidates = (1..=512_u64)
        .map(|number| candidate(number, FixedQ32::ONE.raw()))
        .collect::<Vec<_>>();
    let nodes = (1..=512_u64)
        .map(|number| {
            node(
                &format!("qualification-node:{number:04}"),
                EngramPopulationV1::SemanticConcept,
                vec![support(number)],
                FixedQ32::ZERO,
            )
        })
        .collect::<Vec<_>>();
    let synapses = (1..512_u64)
        .map(|number| {
            synapse(
                &format!("qualification-node:{number:04}"),
                &format!("qualification-node:{:04}", number + 1),
                SynapseRelationV1::Associative,
                FixedQ32::from_raw(1_i64 << 28),
            )
        })
        .collect::<Vec<_>>();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("qualification-engram-generation"),
        nodes,
        synapses,
    )
    .expect("qualification snapshot");
    let policy = retrieval_policy(/*maximum_results*/ 16);
    let dynamics = EngramDynamicsPolicyV1::product_default().expect("dynamics");

    let mut micros = Vec::with_capacity(100);
    let mut last_resources = None;
    for _ in 0..100 {
        let started = std::time::Instant::now();
        let packet = recall_with_engram(&cue, &policy, candidates.clone(), &snapshot, &dynamics)
            .expect("HNMF recall");
        micros.push(started.elapsed().as_micros());
        assert!(packet.selections.len() <= 16);
        last_resources = packet.engram.map(|receipt| receipt.resources);
    }
    micros.sort_unstable();
    let resources = last_resources.expect("resource receipt");
    eprintln!(
        "{{\"schema\":\"hepta.memory-retrieval.target-host.v1\",\"phase\":\"hnmf\",\"candidate_events\":512,\"iterations\":100,\"p50_us\":{},\"p95_us\":{},\"p99_us\":{},\"expanded_nodes\":{},\"traversed_synapses\":{},\"active_nodes\":{},\"settling_steps\":{}}}",
        percentile(&micros, /*numerator*/ 50, /*denominator*/ 100),
        percentile(&micros, /*numerator*/ 95, /*denominator*/ 100),
        percentile(&micros, /*numerator*/ 99, /*denominator*/ 100),
        resources.expanded_nodes,
        resources.traversed_synapses,
        resources.active_nodes,
        resources.settling_steps,
    );
}

#[test]
#[ignore = "target-host full-ceiling probe; run explicitly with --ignored --nocapture"]
fn target_host_hnmf_validates_full_structural_ceiling() {
    fn percentile(values: &[u128], numerator: usize, denominator: usize) -> u128 {
        assert!(!values.is_empty());
        let rank = values
            .len()
            .saturating_mul(numerator)
            .saturating_add(denominator.saturating_sub(1))
            / denominator;
        values[rank.saturating_sub(1).min(values.len() - 1)]
    }

    let (cue, candidates, snapshot, build_us) = structural_ceiling_fixture();
    let validate_started = std::time::Instant::now();
    snapshot.validate().expect("structural ceiling validates");
    let validate_us = validate_started.elapsed().as_micros();

    let policy = retrieval_policy(/*maximum_results*/ 16);
    let dynamics = EngramDynamicsPolicyV1::product_default().expect("dynamics");
    assert_eq!(dynamics.maximum_settling_steps, MAX_ENGRAM_SETTLING_STEPS);

    let mut micros = Vec::with_capacity(50);
    let mut last_resources = None;
    for _ in 0..50 {
        let started = std::time::Instant::now();
        let packet = recall_with_engram(&cue, &policy, candidates.clone(), &snapshot, &dynamics)
            .expect("full-ceiling HNMF recall");
        micros.push(started.elapsed().as_micros());
        assert!(packet.selections.len() <= 16);
        last_resources = packet.engram.map(|receipt| receipt.resources);
    }
    micros.sort_unstable();
    let resources = last_resources.expect("resource receipt");
    assert_eq!(resources.candidate_records, 512);
    assert_eq!(resources.expanded_nodes, 4096);
    assert_eq!(resources.traversed_synapses, 131_072);
    assert_eq!(resources.settling_steps, 4);

    eprintln!(
        "{{\"schema\":\"hepta.memory-retrieval.target-host.v1\",\"phase\":\"hnmf-full-ceiling\",\"candidate_events\":512,\"nodes\":4096,\"synapses\":32768,\"iterations\":50,\"settling_steps\":4,\"p50_us\":{},\"p95_us\":{},\"p99_us\":{},\"build_us\":{},\"validate_us\":{},\"active_nodes\":{},\"traversed_synapses\":{}}}",
        percentile(&micros, /*numerator*/ 50, /*denominator*/ 100),
        percentile(&micros, /*numerator*/ 95, /*denominator*/ 100),
        percentile(&micros, /*numerator*/ 99, /*denominator*/ 100),
        build_us,
        validate_us,
        resources.active_nodes,
        resources.traversed_synapses,
    );
}

#[test]
fn node_support_has_a_hard_bound_in_snapshot_and_public_receipt() {
    let mut supports = (1..=513).map(support).collect::<Vec<_>>();
    supports.sort();
    let oversized = node(
        "node:oversized",
        EngramPopulationV1::SemanticConcept,
        supports.clone(),
        FixedQ32::ZERO,
    );
    assert_eq!(
        EngramSnapshotV1::new(
            cue().snapshot_key.vector_digest,
            digest("engram-generation"),
            vec![oversized],
            Vec::new()
        ),
        Err(EngramErrorV1::PolicyBoundExceeded)
    );
    let snapshot = EngramSnapshotV1::new(
        cue().snapshot_key.vector_digest,
        digest("engram-generation"),
        vec![node(
            "node:1",
            EngramPopulationV1::SemanticConcept,
            vec![support(/*number*/ 1)],
            FixedQ32::ZERO,
        )],
        Vec::new(),
    )
    .expect("snapshot");
    let mut invalid_snapshot = snapshot.clone();
    invalid_snapshot.nodes[0].support = supports.clone();
    invalid_snapshot.snapshot_digest = invalid_snapshot.compute_snapshot_digest();
    assert_eq!(
        invalid_snapshot.validate(),
        Err(EngramErrorV1::PolicyBoundExceeded)
    );
    let union = build_candidate_union(
        &cue(),
        &retrieval_policy(/*maximum_results*/ 1),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
    )
    .expect("union");
    let mut receipt = settle_engram(
        &cue(),
        &union,
        &snapshot,
        &EngramDynamicsPolicyV1::product_default().expect("policy"),
    )
    .expect("settled");
    receipt.active_nodes[0].support = supports;
    receipt.receipt_digest = receipt.compute_receipt_digest();
    assert_eq!(receipt.validate(), Err(EngramErrorV1::PolicyBoundExceeded));
}

#[test]
fn settling_rejects_another_cue_in_the_same_generation() {
    let cue = cue();
    let union = build_candidate_union(
        &cue,
        &retrieval_policy(/*maximum_results*/ 1),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
    )
    .expect("union");
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("generation"),
        vec![node(
            "node:1",
            EngramPopulationV1::SemanticConcept,
            vec![support(/*number*/ 1)],
            FixedQ32::ZERO,
        )],
        Vec::new(),
    )
    .expect("snapshot");
    let mut other_cue = cue;
    other_cue.request_digest = digest("other-request");
    assert_eq!(
        settle_engram(
            &other_cue,
            &union,
            &snapshot,
            &EngramDynamicsPolicyV1::product_default().expect("policy")
        ),
        Err(EngramErrorV1::NonCanonical("engram_cue"))
    );
}

#[test]
fn zero_activation_is_never_recalled_even_with_zero_minimum() {
    let cue = cue();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("generation"),
        vec![node(
            "node:1",
            EngramPopulationV1::SemanticConcept,
            vec![support(/*number*/ 1)],
            FixedQ32::ONE,
        )],
        Vec::new(),
    )
    .expect("snapshot");
    let mut dynamics = EngramDynamicsPolicyV1::product_default().expect("policy");
    dynamics.minimum_activation = FixedQ32::ZERO;
    let packet = recall_with_engram(
        &cue,
        &retrieval_policy(/*maximum_results*/ 1),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
        &snapshot,
        &dynamics,
    )
    .expect("recall");
    assert_eq!(
        packet.disposition,
        RecallDispositionV1::Abstained(RecallAbstentionReasonV1::NoCandidate)
    );
    assert!(packet.engram.expect("engram").active_nodes.is_empty());
}

#[test]
fn recomputed_engram_cannot_claim_zero_activity_or_wrong_path_semantics() {
    let cue = cue();
    let union = build_candidate_union(
        &cue,
        &retrieval_policy(/*maximum_results*/ 2),
        vec![
            candidate(/*number*/ 1, FixedQ32::ONE.raw()),
            candidate(/*number*/ 2, FixedQ32::ONE.raw()),
        ],
    )
    .expect("union");
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("generation"),
        vec![
            node(
                "node:1",
                EngramPopulationV1::SemanticConcept,
                vec![support(/*number*/ 1)],
                FixedQ32::ZERO,
            ),
            node(
                "node:2",
                EngramPopulationV1::EpisodicBinding,
                vec![support(/*number*/ 2)],
                FixedQ32::ZERO,
            ),
        ],
        vec![synapse(
            "node:1",
            "node:2",
            SynapseRelationV1::Contradicts,
            FixedQ32::from_raw(1_i64 << 28),
        )],
    )
    .expect("snapshot");
    let original = settle_engram(
        &cue,
        &union,
        &snapshot,
        &EngramDynamicsPolicyV1::product_default().expect("policy"),
    )
    .expect("settled");
    let mut zero = original.clone();
    zero.active_nodes.last_mut().expect("node").activation = FixedQ32::ZERO;
    zero.receipt_digest = zero.compute_receipt_digest();
    assert_eq!(
        zero.validate(),
        Err(EngramErrorV1::ScoreOutOfRange("active_node_activation"))
    );
    let mut path = original.clone();
    path.activation_paths[0].contribution =
        abs_fixed(path.activation_paths[0].contribution).expect("magnitude");
    path.receipt_digest = path.compute_receipt_digest();
    assert_eq!(
        path.validate(),
        Err(EngramErrorV1::NonCanonical("activation_path_sign"))
    );
    let mut reverse = original.clone();
    let contradiction = &mut reverse.contradictions[0];
    std::mem::swap(
        &mut contradiction.left_node_id,
        &mut contradiction.right_node_id,
    );
    reverse.receipt_digest = reverse.compute_receipt_digest();
    assert_eq!(
        reverse.validate(),
        Err(EngramErrorV1::NonCanonical("contradictions"))
    );
    let mut traversals = original;
    traversals.resources.traversed_synapses = 0;
    traversals.resources.receipt_digest = traversals.resources.compute_digest();
    traversals.receipt_digest = traversals.compute_receipt_digest();
    assert_eq!(
        traversals.validate(),
        Err(EngramErrorV1::NonCanonical("engram_resources"))
    );
}

fn structural_ceiling_fixture() -> (
    MemoryCueV1,
    Vec<RetrievalChannelCandidateV1>,
    EngramSnapshotV1,
    u128,
) {
    let cue = cue();
    let candidates = (1..=512_u64)
        .map(|number| candidate(number, FixedQ32::ONE.raw()))
        .collect::<Vec<_>>();
    let nodes = (1..=4096_u64)
        .map(|number| {
            node(
                &format!("ceiling-node:{number:04}"),
                EngramPopulationV1::SemanticConcept,
                vec![support(((number - 1) % 512) + 1)],
                FixedQ32::ZERO,
            )
        })
        .collect::<Vec<_>>();
    let mut synapses = Vec::with_capacity(/*capacity*/ 32_768);
    for source in 1..=4096_u64 {
        for offset in 1..=8_u64 {
            let target = ((source - 1 + offset) % 4096) + 1;
            synapses.push(synapse(
                &format!("ceiling-node:{source:04}"),
                &format!("ceiling-node:{target:04}"),
                SynapseRelationV1::Associative,
                FixedQ32::from_raw(/*raw*/ 1_i64 << 20),
            ));
        }
    }
    assert_eq!(nodes.len(), MAX_ENGRAM_NODES);
    assert_eq!(synapses.len(), MAX_ENGRAM_SYNAPSES);

    let build_started = std::time::Instant::now();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("qualification-full-structural-ceiling"),
        nodes,
        synapses,
    )
    .expect("full structural-ceiling snapshot");
    let build_us = build_started.elapsed().as_micros();

    (cue, candidates, snapshot, build_us)
}

fn indexed_fixture() -> EngramSnapshotV1 {
    let relations = [
        SynapseRelationV1::Associative,
        SynapseRelationV1::Temporal,
        SynapseRelationV1::Causal,
        SynapseRelationV1::Procedural,
        SynapseRelationV1::Predictive,
        SynapseRelationV1::Supports,
        SynapseRelationV1::Inhibitory,
        SynapseRelationV1::Contradicts,
    ];
    let mut nodes = Vec::new();
    let mut edges = Vec::new();
    let unit = FixedQ32::ONE.raw();
    for i in 0..77_usize {
        let name = format!("cell:{i:03}");
        let mut supports = vec![support(u64::try_from(i + 1).expect("record"))];
        if i % 11 == 0 {
            supports.push(support(/*number*/ 700));
            supports.sort();
        }
        let mut n = node(
            &name,
            EngramPopulationV1::ALL[i % 7],
            supports,
            FixedQ32::from_raw([0, 1, unit / 8, unit][i % 4]),
        );
        if i % 9 == 0 {
            n.confidence = ProbabilityQ32::ZERO;
        }
        nodes.push(n);
        for (j, relation) in relations.into_iter().enumerate() {
            let target = (i + 1 + j * 9) % 77;
            let w = [0, 1, -1, unit / 8, -unit / 2, unit][(i + j) % 6];
            edges.push(synapse(
                &name,
                &format!("cell:{target:03}"),
                relation,
                FixedQ32::from_raw(w),
            ));
        }
        // Multiple relations on one endpoint pair, with both directions.
        let target = (i + 1) % 77;
        let other = format!("cell:{target:03}");
        edges.push(synapse(
            &name,
            &other,
            SynapseRelationV1::Contradicts,
            FixedQ32::from_raw(/*raw*/ 1),
        ));
        edges.push(synapse(
            &other,
            &name,
            SynapseRelationV1::Contradicts,
            FixedQ32::from_raw(/*raw*/ 1),
        ));
    }
    nodes.reverse();
    edges.reverse();
    EngramSnapshotV1::new(
        cue().snapshot_key.vector_digest,
        digest("indexed:test"),
        nodes,
        edges,
    )
    .expect("mixed snapshot")
}

#[test]
fn indexed_settling_matches_reference_across_hops_populations_and_limits() {
    let snapshot = indexed_fixture();
    assert_eq!(
        snapshot.compute_snapshot_digest(),
        snapshot.compute_reference_digest()
    );
    let cue = cue();
    let unit = FixedQ32::ONE.raw();
    let retrieval = retrieval_policy(/*maximum_results*/ 9);
    for count in [0, 1, 13, 77] {
        let candidates = (1..=count)
            .map(|n| {
                let i = usize::try_from(n % 5).expect("small index");
                candidate(n, [0, unit, unit / 4, 1, unit][i])
            })
            .collect::<Vec<_>>();
        let union = build_candidate_union(&cue, &retrieval, candidates.clone()).expect("union");
        for hops in 0..=MAX_ENGRAM_GRAPH_HOPS {
            for steps in 1..=MAX_ENGRAM_SETTLING_STEPS {
                let mut policy = EngramDynamicsPolicyV1::product_default().expect("policy");
                policy.maximum_graph_hops = hops;
                policy.maximum_settling_steps = steps;
                policy.maximum_active_per_population = if steps % 2 == 0 { 3 } else { 64 };
                policy.maximum_active_nodes = if hops == 0 { 7 } else { 64 };
                policy.maximum_activation_paths = if hops == 2 { 3 } else { 64 };
                policy.lateral_inhibition = if steps == 3 {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                };
                policy.minimum_activation = if steps == 2 {
                    FixedQ32::from_raw(unit / 3)
                } else {
                    FixedQ32::ZERO
                };
                let expected =
                    reference::settle_engram(&cue, &union, &snapshot, &policy).expect("reference");
                let actual = settle_engram(&cue, &union, &snapshot, &policy).expect("indexed");
                assert_eq!(
                    actual, expected,
                    "count {count}, hops {hops}, steps {steps}"
                );
                let before = reference::recall_with_engram(
                    &cue,
                    &retrieval,
                    candidates.clone(),
                    &snapshot,
                    &policy,
                );
                let after =
                    recall_with_engram(&cue, &retrieval, candidates.clone(), &snapshot, &policy);
                assert_eq!(after, before, "count {count}, hops {hops}, steps {steps}");
            }
        }
    }
}

#[test]
fn indexed_validation_rejects_changes_and_preserves_error_priority() {
    let cue = cue();
    let union = build_candidate_union(
        &cue,
        &retrieval_policy(/*maximum_results*/ 1),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
    )
    .expect("union");
    let policy = EngramDynamicsPolicyV1::product_default().expect("policy");
    let snapshot = indexed_fixture();
    let reject = |value: &EngramSnapshotV1, error: EngramErrorV1| {
        assert_eq!(value.validate_reference(), Err(error.clone()));
        assert_eq!(value.validate(), Err(error.clone()));
        assert_eq!(settle_engram(&cue, &union, value, &policy), Err(error));
    };
    let mut modified = snapshot.clone();
    modified.validate().expect("initial state");
    modified.synapses[0].support_digest = digest("changed");
    reject(&modified, EngramErrorV1::DigestMismatch("engram_snapshot"));
    modified.snapshot_digest = modified.compute_snapshot_digest();
    modified.validate().expect("new state");
    modified.synapses[0].generation_vector_digest = digest("wrong-generation");
    assert_eq!(modified.compute_snapshot_digest(), modified.snapshot_digest);
    reject(&modified, EngramErrorV1::GenerationMismatch);
    let mut modified = snapshot.clone();
    modified.synapses[2] = modified.synapses[0].clone();
    reject(&modified, EngramErrorV1::DuplicateSynapse);
    modified.synapses[2].support_digest = Digest32::ZERO;
    reject(&modified, EngramErrorV1::EmptyDigest("synapse_support"));
    let mut modified = snapshot.clone();
    modified.synapses.swap(/*a*/ 1, /*b*/ 2);
    reject(&modified, EngramErrorV1::NonCanonical("synapses"));
    modified.synapses[2].target_node_id = id("absent");
    reject(&modified, EngramErrorV1::MissingSynapseEndpoint);
    let mut modified = snapshot.clone();
    modified.nodes.swap(/*a*/ 0, /*b*/ 1);
    modified.nodes[0].support.clear();
    reject(&modified, EngramErrorV1::NonCanonical("nodes"));
    let mut modified = snapshot.clone();
    modified.synapses[0].source_node_id = id("missing-source");
    reject(&modified, EngramErrorV1::MissingSynapseEndpoint);
    modified.synapses[0].target_node_id = id("missing-source");
    reject(
        &modified,
        EngramErrorV1::SelfSynapse("missing-source".to_owned()),
    );
    let mut modified = snapshot.clone();
    modified.synapses[0].weight = FixedQ32::from_raw(i64::MIN);
    reject(&modified, EngramErrorV1::ScoreOutOfRange("synapse_weight"));
    let mut policy = policy;
    policy.maximum_nodes = 1;
    assert_eq!(
        settle_engram(&cue, &union, &snapshot, &policy),
        Err(EngramErrorV1::PolicyBoundExceeded)
    );
}

#[test]
#[ignore = "target-host alternating reference and indexed full-ceiling recall"]
fn target_host_hnmf_indexed_alternating_full_ceiling() {
    let (cue, candidates, snapshot, _) = structural_ceiling_fixture();
    let retrieval = retrieval_policy(/*maximum_results*/ 16);
    let policy = EngramDynamicsPolicyV1::product_default().expect("policy");
    let before = || {
        let t = std::time::Instant::now();
        let packet =
            reference::recall_with_engram(&cue, &retrieval, candidates.clone(), &snapshot, &policy)
                .expect("reference recall");
        (packet, t.elapsed().as_micros())
    };
    let after = || {
        let t = std::time::Instant::now();
        let packet = recall_with_engram(&cue, &retrieval, candidates.clone(), &snapshot, &policy)
            .expect("indexed recall");
        (packet, t.elapsed().as_micros())
    };
    let first = before().0;
    assert_eq!(first, after().0);
    let receipt = first.engram.as_ref().expect("engram");
    assert_eq!(receipt.resources.expanded_nodes, 4096);
    assert_eq!(receipt.resources.traversed_synapses, 131_072);
    assert_eq!(receipt.resources.candidate_records, 512);
    assert_eq!(receipt.resources.settling_steps, 4);
    let mut reference_us = Vec::new();
    let mut indexed_us = Vec::new();
    for pair in 0..50 {
        let (old, new) = if pair % 2 == 0 {
            (before(), after())
        } else {
            let new = after();
            (before(), new)
        };
        assert_eq!(old.0, first);
        assert_eq!(new.0, first);
        reference_us.push(old.1);
        indexed_us.push(new.1);
    }
    let packet_digest = first.packet_digest;
    let receipt_digest = receipt.receipt_digest;
    let resource_digest = receipt.resources.receipt_digest;
    eprintln!(
        "{{\"schema\":\"hepta.memory-retrieval.target-host.v1\",\"phase\":\"hnmf-indexed-alternating\",\"pairs\":50,\"nodes\":4096,\"synapses\":32768,\"traversed_synapses\":131072,\"packet_digest\":\"{packet_digest}\",\"receipt_digest\":\"{receipt_digest}\",\"resource_digest\":\"{resource_digest}\",\"reference_us\":{reference_us:?},\"indexed_us\":{indexed_us:?}}}"
    );
}
// Retain the original algorithms as a test-only differential oracle. It
// takes raw snapshots, computes its own digest and resolves IDs independently.
mod reference {
    use super::*;

    impl EngramSnapshotV1 {
        pub(super) fn validate_reference(&self) -> Result<(), EngramErrorV1> {
            if self.generation_vector_digest.is_zero() {
                return Err(EngramErrorV1::EmptyDigest("engram_generation_vector"));
            }
            if self.engram_generation_digest.is_zero() {
                return Err(EngramErrorV1::EmptyDigest("engram_generation"));
            }
            if self.nodes.len() > MAX_ENGRAM_NODES {
                return Err(EngramErrorV1::NodeLimitExceeded);
            }
            if self.synapses.len() > MAX_ENGRAM_SYNAPSES {
                return Err(EngramErrorV1::SynapseLimitExceeded);
            }
            if self.authority.grants_any() {
                return Err(EngramErrorV1::AuthorityGranted);
            }
            if !strictly_sorted_by(&self.nodes, |node| node.node_id.clone()) {
                return Err(EngramErrorV1::NonCanonical("nodes"));
            }
            let mut node_ids = BTreeSet::new();
            for node in &self.nodes {
                node.validate(self.generation_vector_digest)?;
                if !node_ids.insert(node.node_id.clone()) {
                    return Err(EngramErrorV1::DuplicateNode(node.node_id.to_string()));
                }
            }
            let mut edges = BTreeSet::new();
            let mut previous = None;
            for synapse in &self.synapses {
                synapse.validate(self.generation_vector_digest)?;
                if !node_ids.contains(&synapse.source_node_id)
                    || !node_ids.contains(&synapse.target_node_id)
                {
                    return Err(EngramErrorV1::MissingSynapseEndpoint);
                }
                let key = synapse_key(synapse);
                if !edges.insert(key.clone()) {
                    return Err(EngramErrorV1::DuplicateSynapse);
                }
                if previous.as_ref().is_some_and(|value| value >= &key) {
                    return Err(EngramErrorV1::NonCanonical("synapses"));
                }
                previous = Some(key);
            }
            if self.snapshot_digest != self.compute_reference_digest() {
                return Err(EngramErrorV1::DigestMismatch("engram_snapshot"));
            }
            Ok(())
        }

        #[must_use]
        pub fn compute_reference_digest(&self) -> Digest32 {
            let mut bytes = Vec::new();
            bytes.extend_from_slice(ENGRAM_SNAPSHOT_DOMAIN);
            push_digest(&mut bytes, self.generation_vector_digest);
            push_digest(&mut bytes, self.engram_generation_digest);
            push_len(&mut bytes, self.nodes.len());
            for node in &self.nodes {
                push_id(&mut bytes, &node.node_id);
                bytes.push(population_code(node.population));
                push_i64(&mut bytes, node.threshold.raw());
                push_u64(&mut bytes, node.confidence.raw());
                push_len(&mut bytes, node.support.len());
                for support in &node.support {
                    push_id(&mut bytes, &support.record_id);
                    push_u64(&mut bytes, support.record_revision.get());
                }
            }
            push_len(&mut bytes, self.synapses.len());
            for synapse in &self.synapses {
                push_id(&mut bytes, &synapse.source_node_id);
                push_id(&mut bytes, &synapse.target_node_id);
                bytes.push(relation_code(synapse.relation));
                push_i64(&mut bytes, synapse.weight.raw());
                push_digest(&mut bytes, synapse.support_digest);
            }
            Digest32::of_bytes(&bytes)
        }
    }
    pub(super) fn settle_engram(
        cue: &MemoryCueV1,
        union: &CandidateUnionV1,
        snapshot: &EngramSnapshotV1,
        policy: &EngramDynamicsPolicyV1,
    ) -> Result<EngramRecallReceiptV1, EngramErrorV1> {
        cue.validate().map_err(EngramErrorV1::Recall)?;
        union.validate().map_err(EngramErrorV1::Recall)?;
        snapshot.validate_reference()?;
        policy.validate()?;
        if cue.digest() != union.cue_digest {
            return Err(EngramErrorV1::NonCanonical("engram_cue"));
        }
        if cue.snapshot_key.vector_digest != union.generation_vector_digest
            || cue.snapshot_key.vector_digest != snapshot.generation_vector_digest
        {
            return Err(EngramErrorV1::GenerationMismatch);
        }
        if snapshot.nodes.len() > usize::try_from(policy.maximum_nodes).unwrap_or(usize::MAX)
            || snapshot.synapses.len()
                > usize::try_from(policy.maximum_synapses).unwrap_or(usize::MAX)
        {
            return Err(EngramErrorV1::PolicyBoundExceeded);
        }

        let candidate_scores = union
            .entries
            .iter()
            .map(|entry| {
                (
                    EngramSupportV1 {
                        record_id: entry.record.record_id.clone(),
                        record_revision: entry.record.revision,
                    },
                    entry.weighted_score,
                )
            })
            .collect::<BTreeMap<_, _>>();

        let node_map = snapshot
            .nodes
            .iter()
            .map(|node| (node.node_id.clone(), node))
            .collect::<BTreeMap<_, _>>();
        let seeds = snapshot
            .nodes
            .iter()
            .filter(|node| {
                node.support
                    .iter()
                    .any(|support| candidate_scores.contains_key(support))
            })
            .map(|node| node.node_id.clone())
            .collect::<BTreeSet<_>>();
        if seeds.is_empty() {
            return empty_receipt(union, snapshot, policy);
        }

        let expanded = expand_nodes(snapshot, &node_map, &seeds, policy)?;
        let mut direct = BTreeMap::new();
        for node_id in &expanded {
            let node = node_map
                .get(node_id)
                .copied()
                .ok_or(EngramErrorV1::MissingNode)?;
            let drive = node
                .support
                .iter()
                .filter_map(|support| candidate_scores.get(support).copied())
                .try_fold(FixedQ32::ZERO, |acc, value| {
                    acc.checked_add(value)
                        .map_err(|_| EngramErrorV1::Arithmetic)
                })?
                .clamp(FixedQ32::ZERO, FixedQ32::ONE)
                .map_err(|_| EngramErrorV1::Arithmetic)?;
            direct.insert(node_id.clone(), drive);
        }

        let mut activation = expanded
            .iter()
            .map(|node_id| (node_id.clone(), FixedQ32::ZERO))
            .collect::<BTreeMap<_, _>>();
        let mut incoming_synapses = BTreeMap::new();
        for synapse in &snapshot.synapses {
            if synapse.weight != FixedQ32::ZERO
                && expanded.contains(&synapse.source_node_id)
                && expanded.contains(&synapse.target_node_id)
            {
                incoming_synapses
                    .entry(synapse.target_node_id.clone())
                    .or_insert_with(Vec::new)
                    .push(synapse);
            }
        }

        let mut last_paths = Vec::new();
        let mut traversed_synapses = 0_usize;
        for _step in 0..policy.maximum_settling_steps {
            let mut raw = BTreeMap::new();
            let mut paths = Vec::new();
            for node_id in &expanded {
                let node = node_map
                    .get(node_id)
                    .copied()
                    .ok_or(EngramErrorV1::MissingNode)?;
                let previous = activation.get(node_id).copied().unwrap_or(FixedQ32::ZERO);
                let mut value = direct
                    .get(node_id)
                    .copied()
                    .unwrap_or(FixedQ32::ZERO)
                    .checked_add(
                        previous
                            .checked_mul(policy.leak)
                            .map_err(|_| EngramErrorV1::Arithmetic)?,
                    )
                    .and_then(|value| value.checked_sub(node.threshold))
                    .map_err(|_| EngramErrorV1::Arithmetic)?;
                for synapse in incoming_synapses
                    .get(node_id)
                    .into_iter()
                    .flat_map(|synapses| synapses.iter().copied())
                {
                    traversed_synapses = traversed_synapses
                        .checked_add(/*rhs*/ 1)
                        .ok_or(EngramErrorV1::Arithmetic)?;
                    let source = activation
                        .get(&synapse.source_node_id)
                        .copied()
                        .unwrap_or(FixedQ32::ZERO);
                    if source <= FixedQ32::ZERO {
                        continue;
                    }
                    let magnitude = source
                        .checked_mul(abs_fixed(synapse.weight)?)
                        .map_err(|_| EngramErrorV1::Arithmetic)?;
                    let negative = synapse.relation.negative() || synapse.weight < FixedQ32::ZERO;
                    let contribution = if negative {
                        FixedQ32::ZERO
                            .checked_sub(magnitude)
                            .map_err(|_| EngramErrorV1::Arithmetic)?
                    } else {
                        magnitude
                    };
                    value = value
                        .checked_add(contribution)
                        .map_err(|_| EngramErrorV1::Arithmetic)?;
                    if contribution != FixedQ32::ZERO {
                        paths.push(EngramActivationPathV1 {
                            source_node_id: synapse.source_node_id.clone(),
                            target_node_id: synapse.target_node_id.clone(),
                            relation: synapse.relation,
                            contribution,
                        });
                    }
                }
                raw.insert(
                    node_id.clone(),
                    value
                        .clamp(FixedQ32::ZERO, FixedQ32::ONE)
                        .map_err(|_| EngramErrorV1::Arithmetic)?,
                );
            }
            activation = sparse_select(&raw, &node_map, policy)?;
            last_paths = paths;
        }

        let mut active_nodes = activation
            .iter()
            .filter_map(|(node_id, activation)| {
                (*activation > FixedQ32::ZERO && *activation >= policy.minimum_activation)
                    .then_some((node_id, activation))
            })
            .map(|(node_id, activation)| {
                let node = node_map
                    .get(node_id)
                    .copied()
                    .ok_or(EngramErrorV1::MissingNode)?;
                Ok(ActiveEngramNodeV1 {
                    node_id: node_id.clone(),
                    population: node.population,
                    activation: *activation,
                    confidence: node.confidence,
                    support: node.support.clone(),
                })
            })
            .collect::<Result<Vec<_>, EngramErrorV1>>()?;
        active_nodes.sort_by(|left, right| {
            right
                .activation
                .cmp(&left.activation)
                .then_with(|| left.node_id.cmp(&right.node_id))
        });
        active_nodes.truncate(usize::try_from(policy.maximum_active_nodes).unwrap_or(usize::MAX));
        let active_ids = active_nodes
            .iter()
            .map(|node| node.node_id.clone())
            .collect::<BTreeSet<_>>();

        let mut activation_paths = last_paths
            .into_iter()
            .filter(|path| {
                active_ids.contains(&path.source_node_id)
                    && active_ids.contains(&path.target_node_id)
            })
            .collect::<Vec<_>>();
        activation_paths.sort_by(|left, right| {
            abs_raw(right.contribution.raw())
                .cmp(&abs_raw(left.contribution.raw()))
                .then_with(|| left.source_node_id.cmp(&right.source_node_id))
                .then_with(|| left.target_node_id.cmp(&right.target_node_id))
                .then_with(|| left.relation.cmp(&right.relation))
        });
        activation_paths.dedup_by(|left, right| {
            left.source_node_id == right.source_node_id
                && left.target_node_id == right.target_node_id
                && left.relation == right.relation
        });
        activation_paths
            .truncate(usize::try_from(policy.maximum_activation_paths).unwrap_or(usize::MAX));

        let contradictions = snapshot
            .synapses
            .iter()
            .filter(|synapse| {
                synapse.relation == SynapseRelationV1::Contradicts
                    && synapse.weight != FixedQ32::ZERO
                    && active_ids.contains(&synapse.source_node_id)
                    && active_ids.contains(&synapse.target_node_id)
            })
            .map(|synapse| {
                let (left_node_id, right_node_id) =
                    if synapse.source_node_id <= synapse.target_node_id {
                        (
                            synapse.source_node_id.clone(),
                            synapse.target_node_id.clone(),
                        )
                    } else {
                        (
                            synapse.target_node_id.clone(),
                            synapse.source_node_id.clone(),
                        )
                    };
                EngramContradictionV1 {
                    left_node_id,
                    right_node_id,
                }
            })
            .collect::<BTreeSet<_>>()
            .into_iter()
            .collect::<Vec<_>>();

        let selected_support = active_nodes
            .iter()
            .flat_map(|node| node.support.iter().cloned())
            .filter(|support| candidate_scores.contains_key(support))
            .collect::<BTreeSet<_>>()
            .into_iter()
            .collect::<Vec<_>>();
        let coverage = ratio_probability(selected_support.len(), candidate_scores.len())?;
        let confidence = active_confidence(&active_nodes)?;
        let mut resources = EngramResourceReceiptV1 {
            candidate_records: u32::try_from(union.entries.len()).unwrap_or(u32::MAX),
            expanded_nodes: u32::try_from(expanded.len()).unwrap_or(u32::MAX),
            traversed_synapses: u32::try_from(traversed_synapses).unwrap_or(u32::MAX),
            active_nodes: u32::try_from(active_nodes.len()).unwrap_or(u32::MAX),
            settling_steps: policy.maximum_settling_steps,
            receipt_digest: Digest32::ZERO,
        };
        resources.receipt_digest = resources.compute_digest();
        let mut receipt = EngramRecallReceiptV1 {
            generation_vector_digest: snapshot.generation_vector_digest,
            engram_snapshot_digest: snapshot.snapshot_digest,
            dynamics_policy_digest: policy.digest(),
            active_nodes,
            activation_paths,
            contradictions,
            selected_support,
            coverage,
            confidence,
            settling_steps: policy.maximum_settling_steps,
            resources,
            receipt_digest: Digest32::ZERO,
            authority: AuthorityPosture::DENY_ALL,
        };
        receipt.receipt_digest = receipt.compute_receipt_digest();
        receipt.validate()?;
        Ok(receipt)
    }

    pub(super) fn recall_with_engram(
        cue: &MemoryCueV1,
        retrieval_policy: &RetrievalPolicyV1,
        candidates: Vec<RetrievalChannelCandidateV1>,
        engram_snapshot: &EngramSnapshotV1,
        dynamics_policy: &EngramDynamicsPolicyV1,
    ) -> Result<RecallPacketV1, EngramErrorV1> {
        cue.validate().map_err(EngramErrorV1::Recall)?;
        retrieval_policy.validate().map_err(EngramErrorV1::Recall)?;
        let union = build_candidate_union(cue, retrieval_policy, candidates)
            .map_err(EngramErrorV1::Recall)?;
        let score_admitted = score_admitted_entries(&union.entries, retrieval_policy);
        let admitted = risk_admitted_entries(&score_admitted, retrieval_policy);
        let admitted_union =
            build_admitted_union(&union, &admitted).map_err(EngramErrorV1::Recall)?;
        let engram = settle_engram(cue, &admitted_union, engram_snapshot, dynamics_policy)?;

        let (_, mut selections) = crate::engram::order_tests::original_select_engram_candidates(
            &admitted_union,
            retrieval_policy,
            &engram,
        );
        let contradiction_policy = if dynamics_policy.contradiction_forces_abstention {
            EngramContradictionPolicy::ForceAbstention
        } else {
            EngramContradictionPolicy::DeferToRetrieval
        };
        let disposition = engram_disposition(
            &union,
            retrieval_policy,
            &engram,
            &selections,
            contradiction_policy,
        );
        let omitted_count = if disposition == RecallDispositionV1::Recalled {
            u32::try_from(union.entries.len().saturating_sub(selections.len())).unwrap_or(u32::MAX)
        } else {
            selections.clear();
            0
        };

        let mut packet = RecallPacketV1 {
            cue_digest: union.cue_digest,
            policy_digest: union.policy_digest,
            candidate_union_digest: union.union_digest,
            generation_vector_digest: union.generation_vector_digest,
            disposition,
            selections,
            omitted_count,
            distinct_channels: admitted_union.distinct_channels,
            engram: Some(engram),
            packet_digest: Digest32::ZERO,
            authority: AuthorityPosture::DENY_ALL,
        };
        packet.packet_digest = packet.compute_packet_digest();
        packet.validate().map_err(EngramErrorV1::Recall)?;
        Ok(packet)
    }

    fn expand_nodes(
        snapshot: &EngramSnapshotV1,
        node_map: &BTreeMap<StableId, &EngramNodeV1>,
        seeds: &BTreeSet<StableId>,
        policy: &EngramDynamicsPolicyV1,
    ) -> Result<BTreeSet<StableId>, EngramErrorV1> {
        let mut selected = seeds.clone();
        let mut frontier = seeds.clone();
        let maximum_nodes = usize::try_from(policy.maximum_nodes).unwrap_or(usize::MAX);
        for _ in 0..policy.maximum_graph_hops {
            if frontier.is_empty() || selected.len() >= maximum_nodes {
                break;
            }
            let mut next = BTreeSet::new();
            for synapse in snapshot
                .synapses
                .iter()
                .filter(|synapse| synapse.weight != FixedQ32::ZERO)
            {
                let mut consider = Vec::new();
                if frontier.contains(&synapse.source_node_id) {
                    consider.push(synapse.target_node_id.clone());
                }
                if matches!(
                    synapse.relation,
                    SynapseRelationV1::Associative | SynapseRelationV1::Contradicts
                ) && frontier.contains(&synapse.target_node_id)
                {
                    consider.push(synapse.source_node_id.clone());
                }
                for node_id in consider {
                    if selected.len() >= maximum_nodes || selected.contains(&node_id) {
                        continue;
                    }
                    if !node_map.contains_key(&node_id) {
                        return Err(EngramErrorV1::MissingNode);
                    }
                    selected.insert(node_id.clone());
                    next.insert(node_id);
                }
            }
            frontier = next;
        }
        Ok(selected)
    }

    fn sparse_select(
        raw: &BTreeMap<StableId, FixedQ32>,
        node_map: &BTreeMap<StableId, &EngramNodeV1>,
        policy: &EngramDynamicsPolicyV1,
    ) -> Result<BTreeMap<StableId, FixedQ32>, EngramErrorV1> {
        let mut selected = BTreeMap::new();
        let maximum_per_population =
            usize::try_from(policy.maximum_active_per_population).unwrap_or(usize::MAX);
        for population in EngramPopulationV1::ALL {
            let mut group = raw
                .iter()
                .filter_map(|(node_id, value)| {
                    node_map
                        .get(node_id)
                        .filter(|node| node.population == population && *value > FixedQ32::ZERO)
                        .map(|_| (node_id.clone(), *value))
                })
                .collect::<Vec<_>>();
            group.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));
            group.truncate(maximum_per_population);
            for (rank, (node_id, value)) in group.into_iter().enumerate() {
                let inhibition = scalar_mul(policy.lateral_inhibition, rank)?;
                let inhibited = value
                    .checked_sub(inhibition)
                    .unwrap_or(FixedQ32::ZERO)
                    .clamp(FixedQ32::ZERO, FixedQ32::ONE)
                    .map_err(|_| EngramErrorV1::Arithmetic)?;
                selected.insert(node_id, inhibited);
            }
        }
        let mut ranked = selected.into_iter().collect::<Vec<_>>();
        ranked.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));
        ranked.truncate(usize::try_from(policy.maximum_active_nodes).unwrap_or(usize::MAX));
        let active = ranked.into_iter().collect::<BTreeMap<_, _>>();
        Ok(raw
            .keys()
            .map(|node_id| {
                (
                    node_id.clone(),
                    active.get(node_id).copied().unwrap_or(FixedQ32::ZERO),
                )
            })
            .collect())
    }

    fn synapse_key(synapse: &SynapseV1) -> (StableId, StableId, SynapseRelationV1) {
        (
            synapse.source_node_id.clone(),
            synapse.target_node_id.clone(),
            synapse.relation,
        )
    }

    fn strictly_sorted_by<T, K: Ord>(values: &[T], key: impl Fn(&T) -> K) -> bool {
        values
            .windows(/*size*/ 2)
            .all(|pair| key(&pair[0]) < key(&pair[1]))
    }
}

// Frozen flat validator used only for differential tests and timings.
impl EngramRecallReceiptV1 {
    fn flat_validate(&self) -> Result<(), EngramErrorV1> {
        if self.generation_vector_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_generation_vector"));
        }
        if self.engram_snapshot_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_snapshot"));
        }
        if self.dynamics_policy_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_policy"));
        }
        if self.settling_steps == 0 || self.settling_steps > MAX_ENGRAM_SETTLING_STEPS {
            return Err(EngramErrorV1::SettlingStepLimitExceeded);
        }
        if self.active_nodes.len() > MAX_ACTIVE_NODES {
            return Err(EngramErrorV1::ActiveNodeLimitExceeded);
        }
        if self.activation_paths.len() > MAX_ACTIVATION_PATHS {
            return Err(EngramErrorV1::ActivationPathLimitExceeded);
        }
        if self.selected_support.len() > MAX_GENERATION_BOUND_CANDIDATES {
            return Err(EngramErrorV1::PolicyBoundExceeded);
        }
        if self.contradictions.len() > MAX_ENGRAM_SYNAPSES {
            return Err(EngramErrorV1::SynapseLimitExceeded);
        }
        let mut active_ids = BTreeSet::new();
        let mut population_counts = BTreeMap::<EngramPopulationV1, usize>::new();
        let mut previous_active: Option<&ActiveEngramNodeV1> = None;
        for node in &self.active_nodes {
            if node.support.len() > MAX_GENERATION_BOUND_CANDIDATES {
                return Err(EngramErrorV1::PolicyBoundExceeded);
            }
            if node.activation <= FixedQ32::ZERO || node.activation > FixedQ32::ONE {
                return Err(EngramErrorV1::ScoreOutOfRange("active_node_activation"));
            }
            if node.support.is_empty() {
                return Err(EngramErrorV1::EmptySupport(node.node_id.to_string()));
            }
            if !strictly_sorted_unique(&node.support) {
                return Err(EngramErrorV1::NonCanonical("active_node_support"));
            }
            if !active_ids.insert(node.node_id.clone()) {
                return Err(EngramErrorV1::DuplicateNode(node.node_id.to_string()));
            }
            let population_count = population_counts
                .entry(node.population)
                .or_insert(/*default*/ 0);
            *population_count = population_count
                .checked_add(/*rhs*/ 1)
                .ok_or(EngramErrorV1::Arithmetic)?;
            if *population_count > MAX_ACTIVE_PER_POPULATION {
                return Err(EngramErrorV1::ActivePopulationLimitExceeded);
            }
            if let Some(left) = previous_active {
                let ordered = left.activation > node.activation
                    || (left.activation == node.activation && left.node_id < node.node_id);
                if !ordered {
                    return Err(EngramErrorV1::NonCanonical("active_nodes"));
                }
            }
            previous_active = Some(node);
        }

        let mut path_keys = BTreeSet::new();
        let mut previous_path: Option<&EngramActivationPathV1> = None;
        for path in &self.activation_paths {
            if path.source_node_id == path.target_node_id
                || !active_ids.contains(&path.source_node_id)
                || !active_ids.contains(&path.target_node_id)
            {
                return Err(EngramErrorV1::MissingSynapseEndpoint);
            }
            if path.contribution == FixedQ32::ZERO || abs_fixed(path.contribution)? > FixedQ32::ONE
            {
                return Err(EngramErrorV1::ScoreOutOfRange(
                    "activation_path_contribution",
                ));
            }
            if path.relation.negative() && path.contribution > FixedQ32::ZERO {
                return Err(EngramErrorV1::NonCanonical("activation_path_sign"));
            }
            if !path_keys.insert((
                path.source_node_id.clone(),
                path.target_node_id.clone(),
                path.relation,
            )) {
                return Err(EngramErrorV1::DuplicateSynapse);
            }
            if let Some(left) = previous_path
                && !activation_path_before(left, path)
            {
                return Err(EngramErrorV1::NonCanonical("activation_paths"));
            }
            previous_path = Some(path);
        }

        if !strictly_sorted_unique(&self.selected_support) {
            return Err(EngramErrorV1::NonCanonical("selected_support"));
        }
        if self.selected_support.iter().any(|support| {
            !self
                .active_nodes
                .iter()
                .any(|node| node.support.binary_search(support).is_ok())
        }) {
            return Err(EngramErrorV1::NonCanonical("selected_support"));
        }
        if !strictly_sorted_unique(&self.contradictions) {
            return Err(EngramErrorV1::NonCanonical("contradictions"));
        }
        if self.contradictions.iter().any(|contradiction| {
            contradiction.left_node_id >= contradiction.right_node_id
                || !active_ids.contains(&contradiction.left_node_id)
                || !active_ids.contains(&contradiction.right_node_id)
        }) {
            return Err(EngramErrorV1::NonCanonical("contradictions"));
        }
        if self.authority.grants_any() {
            return Err(EngramErrorV1::AuthorityGranted);
        }
        self.resources.validate()?;
        if usize::try_from(self.resources.traversed_synapses).unwrap_or(/*default*/ 0)
            < self.activation_paths.len().max(self.contradictions.len())
            || self.resources.settling_steps != self.settling_steps
            || usize::try_from(self.resources.active_nodes).unwrap_or(usize::MAX)
                != self.active_nodes.len()
            || usize::try_from(self.resources.expanded_nodes).unwrap_or(/*default*/ 0)
                < self.active_nodes.len()
            || usize::try_from(self.resources.candidate_records).unwrap_or(/*default*/ 0)
                < self.selected_support.len()
        {
            return Err(EngramErrorV1::NonCanonical("engram_resources"));
        }
        let expected_coverage = ratio_probability(
            self.selected_support.len(),
            usize::try_from(self.resources.candidate_records)
                .map_err(|_| EngramErrorV1::Arithmetic)?,
        )?;
        if self.coverage != expected_coverage {
            return Err(EngramErrorV1::NonCanonical("engram_coverage"));
        }
        if self.confidence != active_confidence(&self.active_nodes)? {
            return Err(EngramErrorV1::NonCanonical("engram_confidence"));
        }
        if self.receipt_digest != self.flat_digest() {
            return Err(EngramErrorV1::DigestMismatch("engram_recall"));
        }
        Ok(())
    }

    #[must_use]
    fn flat_digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(ENGRAM_RECALL_DOMAIN);
        push_digest(&mut bytes, self.generation_vector_digest);
        push_digest(&mut bytes, self.engram_snapshot_digest);
        push_digest(&mut bytes, self.dynamics_policy_digest);
        push_u64(&mut bytes, self.coverage.raw());
        push_u64(&mut bytes, self.confidence.raw());
        bytes.push(self.settling_steps);
        push_digest(&mut bytes, self.resources.receipt_digest);
        push_len(&mut bytes, self.active_nodes.len());
        for node in &self.active_nodes {
            push_id(&mut bytes, &node.node_id);
            bytes.push(population_code(node.population));
            push_i64(&mut bytes, node.activation.raw());
            push_u64(&mut bytes, node.confidence.raw());
            push_len(&mut bytes, node.support.len());
            for support in &node.support {
                push_id(&mut bytes, &support.record_id);
                push_u64(&mut bytes, support.record_revision.get());
            }
        }
        push_len(&mut bytes, self.activation_paths.len());
        for path in &self.activation_paths {
            push_id(&mut bytes, &path.source_node_id);
            push_id(&mut bytes, &path.target_node_id);
            bytes.push(relation_code(path.relation));
            push_i64(&mut bytes, path.contribution.raw());
        }
        push_len(&mut bytes, self.contradictions.len());
        for contradiction in &self.contradictions {
            push_id(&mut bytes, &contradiction.left_node_id);
            push_id(&mut bytes, &contradiction.right_node_id);
        }
        push_len(&mut bytes, self.selected_support.len());
        for support in &self.selected_support {
            push_id(&mut bytes, &support.record_id);
            push_u64(&mut bytes, support.record_revision.get());
        }
        Digest32::of_bytes(&bytes)
    }
}

#[test]
fn streamed_receipt_matches_flat_encoding_and_rechecks_the_tail() {
    for supports in [2, 127, 512] {
        let (_, _, mut receipt) =
            ranking_fixture_with_outside_support(/*nodes_per_population*/ 2, supports);
        assert_eq!(receipt.compute_receipt_digest(), receipt.flat_digest());
        assert_eq!(receipt.validate(), Ok(()));
        let tail = receipt
            .active_nodes
            .last_mut()
            .expect("last active")
            .support
            .last_mut()
            .expect("last support");
        tail.record_id = id(&"z".repeat(/*n*/ 128));
        tail.record_revision = revision(/*value*/ 17);
        assert_eq!(receipt.compute_receipt_digest(), receipt.flat_digest());
        assert_eq!(
            receipt.validate(),
            Err(EngramErrorV1::DigestMismatch("engram_recall"))
        );
        assert_eq!(receipt.validate(), receipt.flat_validate());
        receipt.receipt_digest = receipt.flat_digest();
        assert_eq!(receipt.validate(), Ok(()));
        receipt
            .active_nodes
            .last_mut()
            .expect("last active")
            .support
            .swap(/*a*/ 0, /*b*/ 1);
        receipt.receipt_digest = receipt.flat_digest();
        assert_eq!(
            receipt.validate(),
            Err(EngramErrorV1::NonCanonical("active_node_support"))
        );
        assert_eq!(receipt.validate(), receipt.flat_validate());
    }
}

#[test]
fn streamed_receipt_preserves_relation_and_support_framing() {
    let mut policy = EngramDynamicsPolicyV1::product_default().expect("policy");
    policy.lateral_inhibition = FixedQ32::ZERO;
    let cue = cue();
    let candidates = (1..=77)
        .map(|i| candidate(i, FixedQ32::ONE.raw()))
        .collect();
    let union = build_candidate_union(&cue, &retrieval_policy(/*maximum_results*/ 16), candidates)
        .expect("union");
    let snapshot = indexed_fixture();
    let mut receipt = settle_engram(&cue, &union, &snapshot, &policy).expect("settled");
    assert!(!receipt.activation_paths.is_empty());
    assert!(!receipt.contradictions.is_empty());
    assert_eq!(receipt.compute_receipt_digest(), receipt.flat_digest());
    assert_eq!(receipt.flat_validate(), Ok(()));
    let first = id("a");
    let mut others = Vec::new();
    for i in 0..2048 {
        others.push(EngramContradictionV1 {
            left_node_id: first.clone(),
            right_node_id: id(&format!("z:{i:05}")),
        });
    }
    receipt.contradictions = others;
    assert_eq!(receipt.compute_receipt_digest(), receipt.flat_digest());
    assert_eq!(receipt.validate(), receipt.flat_validate());
    assert_eq!(
        receipt.validate(),
        Err(EngramErrorV1::NonCanonical("contradictions"))
    );
}

#[test]
#[ignore = "alternating full receipt validation with out-of-cut support"]
fn target_host_hnmf_receipt_alternating_outside_support() {
    let (_, _, receipt) = ranking_fixture_with_outside_support(
        MAX_ACTIVE_PER_POPULATION,
        /*supports_per_node*/ 512,
    );
    assert_eq!(receipt.active_nodes.len(), 448);
    let support_events: usize = receipt.active_nodes.iter().map(|n| n.support.len()).sum();
    assert_eq!(support_events, 229_376);
    assert_eq!(receipt.flat_validate(), Ok(()));
    assert_eq!(receipt.validate(), Ok(()));
    let flat = || {
        let t = std::time::Instant::now();
        let result = std::hint::black_box(&receipt).flat_validate();
        let elapsed = t.elapsed().as_micros();
        assert_eq!(result, Ok(()));
        elapsed
    };
    let streamed = || {
        let t = std::time::Instant::now();
        let result = std::hint::black_box(&receipt).validate();
        let elapsed = t.elapsed().as_micros();
        assert_eq!(result, Ok(()));
        elapsed
    };
    let mut flat_us = Vec::new();
    let mut streamed_us = Vec::new();
    for pair in 0..20 {
        if pair % 2 == 0 {
            flat_us.push(flat());
            streamed_us.push(streamed());
        } else {
            streamed_us.push(streamed());
            flat_us.push(flat());
        }
    }
    let digest = receipt.receipt_digest;
    eprintln!(
        "{{\"schema\":\"hepta.memory-retrieval.target-host.v1\",\"phase\":\"hnmf-receipt-alternating\",\"pairs\":20,\"active_nodes\":448,\"support_events\":229376,\"receipt_digest\":\"{digest}\",\"flat_us\":{flat_us:?},\"streamed_us\":{streamed_us:?}}}"
    );
}

#[path = "engram_resource_budget_tests.rs"]
mod resource_budget_tests;

fn sparse_selection_widened_reference(
    nodes: &[EngramNodeV1],
    raw: &[FixedQ32],
    policy: &EngramDynamicsPolicyV1,
) -> Vec<FixedQ32> {
    let mut selected = Vec::new();
    for population in EngramPopulationV1::ALL {
        let mut group = nodes
            .iter()
            .zip(raw)
            .enumerate()
            .filter_map(|(ordinal, (node, value))| {
                (node.population == population && value.raw() > 0).then_some((ordinal, value.raw()))
            })
            .collect::<Vec<_>>();
        group.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));
        group.truncate(
            usize::try_from(policy.maximum_active_per_population).expect("bounded limit"),
        );
        for (rank, (ordinal, value)) in group.into_iter().enumerate() {
            let inhibition = i128::from(policy.lateral_inhibition.raw())
                * i128::try_from(rank).expect("bounded rank");
            let activation =
                (i128::from(value) - inhibition).clamp(0, i128::from(FixedQ32::ONE.raw()));
            selected.push((ordinal, i64::try_from(activation).expect("unit activation")));
        }
    }
    selected.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));
    selected.truncate(usize::try_from(policy.maximum_active_nodes).expect("bounded limit"));
    let mut output = vec![FixedQ32::ZERO; nodes.len()];
    for (ordinal, value) in selected {
        output[ordinal] = FixedQ32::from_raw(value);
    }
    output
}

#[test]
fn sparse_selection_matches_widened_reference_at_all_cutoffs() {
    let unit = FixedQ32::ONE.raw();
    let values = [
        i64::MIN,
        -unit,
        -1,
        0,
        1,
        unit - 1,
        unit,
        unit + 1,
        i64::MAX,
    ];
    for count in [0, 1, 7, 63, 64, 65, 447, 448, 449, MAX_ENGRAM_NODES] {
        let nodes = (0..count)
            .map(|ordinal| {
                node(
                    &format!("sparse:{ordinal:04}"),
                    EngramPopulationV1::ALL[ordinal % 7],
                    Vec::new(),
                    FixedQ32::ZERO,
                )
            })
            .collect::<Vec<_>>();
        let raw = (0..count)
            .map(|ordinal| FixedQ32::from_raw(values[(ordinal * 5 + count) % values.len()]))
            .collect::<Vec<_>>();
        for maximum_per_population in [1, 3, 64] {
            for maximum_active in [1, 7, 448] {
                for inhibition in [0, 1, unit] {
                    let mut policy = EngramDynamicsPolicyV1::product_default().expect("policy");
                    policy.maximum_active_per_population = maximum_per_population;
                    policy.maximum_active_nodes = maximum_active;
                    policy.lateral_inhibition = FixedQ32::from_raw(inhibition);
                    policy.validate().expect("valid selection policy");
                    let expected = sparse_selection_widened_reference(&nodes, &raw, &policy);
                    let mut actual = vec![FixedQ32::ONE; count];
                    sparse_select(&nodes, &raw, &mut actual, &policy).expect("selection");
                    assert_eq!(
                        actual, expected,
                        "count {count}, per population {maximum_per_population}, active {maximum_active}, inhibition {inhibition}"
                    );
                }
            }
        }
    }
}

#[test]
fn sparse_selection_preserves_pre_clamp_rank_and_post_inhibition_global_order() {
    let unit = FixedQ32::ONE.raw();
    let nodes = [
        node(
            "sparse:0",
            EngramPopulationV1::SensoryTrace,
            Vec::new(),
            FixedQ32::ZERO,
        ),
        node(
            "sparse:1",
            EngramPopulationV1::SensoryTrace,
            Vec::new(),
            FixedQ32::ZERO,
        ),
        node(
            "sparse:2",
            EngramPopulationV1::EpisodicBinding,
            Vec::new(),
            FixedQ32::ZERO,
        ),
    ];
    for (raw, per_population, active_limit, inhibition, expected) in [
        ([unit + 1, unit + 2, unit], 1, 1, 0, [0, unit, 0]),
        ([unit, unit, unit - 1], 2, 2, unit / 2, [unit, 0, unit - 1]),
        ([unit, unit, unit], 1, 1, 0, [unit, 0, 0]),
        ([i64::MIN, 0, -1], 64, 448, unit, [0, 0, 0]),
    ] {
        let raw = raw.map(FixedQ32::from_raw);
        let mut policy = EngramDynamicsPolicyV1::product_default().expect("policy");
        policy.maximum_active_per_population = per_population;
        policy.maximum_active_nodes = active_limit;
        policy.lateral_inhibition = FixedQ32::from_raw(inhibition);
        let mut actual = [FixedQ32::ONE; 3];
        sparse_select(&nodes, &raw, &mut actual, &policy).expect("selection");
        assert_eq!(actual, expected.map(FixedQ32::from_raw));
        assert_eq!(
            actual.as_slice(),
            sparse_selection_widened_reference(&nodes, &raw, &policy).as_slice()
        );
    }
}

#[test]
fn sparse_selection_flows_through_complete_settling_receipt_and_recall() {
    let cue = cue();
    let retrieval = retrieval_policy(/*maximum_results*/ 16);
    let candidates = (1..=455)
        .map(|number| candidate(number, FixedQ32::ONE.raw()))
        .collect::<Vec<_>>();
    let nodes = (0..455)
        .map(|ordinal| {
            node(
                &format!("sparse:{ordinal:04}"),
                EngramPopulationV1::ALL[ordinal % 7],
                vec![support(
                    u64::try_from(ordinal + 1).expect("bounded support"),
                )],
                FixedQ32::ZERO,
            )
        })
        .collect();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("sparse:all-population-boundaries"),
        nodes,
        Vec::new(),
    )
    .expect("snapshot");
    let union = build_candidate_union(&cue, &retrieval, candidates.clone()).expect("union");
    for maximum_active in [1, 63, 64, 447, 448] {
        let mut policy = EngramDynamicsPolicyV1::product_default().expect("policy");
        policy.maximum_active_nodes = maximum_active;
        policy.maximum_settling_steps = 1;
        policy.leak = FixedQ32::ZERO;
        policy.lateral_inhibition = FixedQ32::ZERO;
        let actual = settle_engram(&cue, &union, &snapshot, &policy).expect("settling");
        let expected =
            reference::settle_engram(&cue, &union, &snapshot, &policy).expect("reference");
        assert_eq!(actual, expected);
        assert_eq!(
            actual.active_nodes.len(),
            usize::try_from(maximum_active).expect("bounded count")
        );
        assert_eq!(
            recall_with_engram(&cue, &retrieval, candidates.clone(), &snapshot, &policy),
            reference::recall_with_engram(&cue, &retrieval, candidates.clone(), &snapshot, &policy)
        );
    }
}

#[path = "engram_coverage_tests.rs"]
mod coverage_tests;

#[path = "engram_active_order_tests.rs"]
mod active_order_tests;

#[path = "engram_sparse_order_tests.rs"]
mod sparse_order_tests;

#[path = "engram_abs_tests.rs"]
mod abs_tests;

#[path = "engram_confidence_tests.rs"]
mod confidence_tests;

#[path = "engram_rank_inhibition_tests.rs"]
mod rank_inhibition_tests;

#[path = "engram_path_order_tests.rs"]
mod path_order_tests;

#[path = "engram_path_compare_tests.rs"]
mod path_compare_tests;

#[path = "engram_support_strength_tests.rs"]
mod support_strength_tests;

#[cfg(feature = "hia-native")]
#[path = "engram_sparse_selection_admission_tests.rs"]
mod sparse_selection_admission_tests;
