//! Full-object final-order checks against the original a85 selector.
//!
//! Protocol replies below are independent Rust fixtures. They exercise the
//! actual host codec and selection code, and do not claim native execution.

use super::*;

use codex_hepta_cognitive_types::MemoryKind;
use codex_hepta_cognitive_types::MemoryRecord;
use codex_hepta_cognitive_types::RecordState;
use codex_hepta_cognitive_types::lane_c::CognitiveSnapshotKeyV1;
use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_types::Generation;

use crate::GeneratedCandidateInputV1;
use crate::GeneratedRecallV1;
use crate::RetrievalAssignmentCompletenessV1;
use crate::RetrievalAssignmentObservationV1;
use crate::RetrievalCandidateIdentityV1;
use crate::RetrievalChannelV1;
use crate::RetrievalChannelWeightV1;
use crate::RetrievalGeneratorBatchV1;
use crate::RetrievalGeneratorOwnerV1;
use crate::RetrievalGeneratorReceiptV1;
use crate::RetrievalSourceCompletenessV1;
use crate::observe_retrieval_assignment;
use crate::recall_generated_with_engram;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid fixture id: {error}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn revision(value: u64) -> Revision {
    Revision::new(value).unwrap_or_else(|error| panic!("valid fixture revision: {error}"))
}

fn generation(value: u64) -> Generation {
    Generation::new(value).unwrap_or_else(|error| panic!("valid fixture generation: {error}"))
}

fn cue() -> MemoryCueV1 {
    let snapshot_key = CognitiveSnapshotKeyV1::new(LaneCGenerationVectorV1 {
        scope_id: id("scope:engram-order"),
        purpose_id: id("purpose:recall"),
        memory_ledger_frontier: 10,
        knowledge_fact_frontier: 8,
        tombstone_frontier: 4,
        source_ledger_frontier: 11,
        knowledge_graph_generation: generation(2),
        compact_checkpoint_generation: generation(1),
        prompt_registry_revision: revision(3),
        retrieval_profile_digest: digest("retrieval-profile"),
        encoder_preprocessor_digest: digest("encoder-profile"),
        authority_epoch: 5,
        model_digest: digest("model"),
        tokenizer_digest: digest("tokenizer"),
        template_digest: digest("template"),
        tool_schema_digest: digest("tool-schema"),
    })
    .expect("valid snapshot key");
    MemoryCueV1 {
        cue_id: id("cue:engram-order"),
        objective_digest: digest("objective"),
        approved_context_digest: digest("approved-context"),
        request_digest: digest("request"),
        snapshot_key,
        cue_profile_digest: digest("cue-profile"),
    }
}

fn policy() -> RetrievalPolicyV1 {
    RetrievalPolicyV1 {
        policy_id: id("policy:engram-order"),
        channel_weights: vec![RetrievalChannelWeightV1 {
            channel: RetrievalChannelV1::Lexical,
            weight: FixedQ32::ONE,
            maximum_candidates: 512,
        }],
        maximum_results: 16,
        minimum_total_score: FixedQ32::ZERO,
        maximum_ood: ProbabilityQ32::ONE,
        minimum_distinct_channels: 1,
        abstain_on_contradiction: true,
    }
}

fn candidate(
    cue: &MemoryCueV1,
    name: &str,
    rev: u64,
    rank: u32,
    score: i64,
) -> RetrievalChannelCandidateV1 {
    RetrievalChannelCandidateV1 {
        record: MemoryRecord {
            record_id: id(name),
            revision: revision(rev),
            kind: MemoryKind::Fact,
            content_digest: digest(&format!("content:{name}:{rev}")),
            predecessor_digest: (rev > 1).then(|| digest(&format!("predecessor:{name}:{rev}"))),
            citations: Vec::new(),
            state: RecordState::Live,
        },
        channel: RetrievalChannelV1::Lexical,
        channel_rank: rank,
        normalized_score: FixedQ32::from_raw(score),
        ood: ProbabilityQ32::ZERO,
        support_digest: digest(&format!("support:{name}:{rev}")),
        contradiction_evidence: None,
        generation_vector_digest: cue.snapshot_key.vector_digest,
    }
}

fn dynamics() -> EngramDynamicsPolicyV1 {
    let mut value = EngramDynamicsPolicyV1::product_default().expect("dynamics");
    value.maximum_settling_steps = 1;
    value.leak = FixedQ32::ZERO;
    value.lateral_inhibition = FixedQ32::ZERO;
    value.minimum_activation = FixedQ32::ZERO;
    value
}

fn support_for_candidate(candidate: &RetrievalChannelCandidateV1) -> EngramSupportV1 {
    EngramSupportV1 {
        record_id: candidate.record.record_id.clone(),
        record_revision: candidate.record.revision,
    }
}

fn shared_snapshot(
    cue: &MemoryCueV1,
    candidates: &[RetrievalChannelCandidateV1],
) -> EngramSnapshotV1 {
    let mut support = candidates
        .iter()
        .map(support_for_candidate)
        .collect::<Vec<_>>();
    support.sort();
    let nodes = if support.is_empty() {
        Vec::new()
    } else {
        vec![EngramNodeV1 {
            node_id: id("node:shared"),
            population: EngramPopulationV1::SemanticConcept,
            support,
            threshold: FixedQ32::ZERO,
            confidence: ProbabilityQ32::ONE,
            generation_vector_digest: cue.snapshot_key.vector_digest,
        }]
    };
    EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("shared-engram-generation"),
        nodes,
        Vec::new(),
    )
    .expect("shared snapshot")
}

fn generated_input(
    cue: &MemoryCueV1,
    candidates: Vec<RetrievalChannelCandidateV1>,
) -> GeneratedCandidateInputV1 {
    let receipt = RetrievalGeneratorReceiptV1::new(
        RetrievalGeneratorOwnerV1::CognitiveLexical,
        cue.snapshot_key.vector_digest,
        digest("owner-generation"),
        u32::try_from(candidates.len()).expect("bounded fixture count"),
        RetrievalSourceCompletenessV1::Exhausted,
    )
    .expect("generator receipt");
    GeneratedCandidateInputV1::new(vec![RetrievalGeneratorBatchV1 {
        receipt,
        candidates,
    }])
    .expect("generator input")
}

fn reply(indices: &[usize]) -> Vec<u8> {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(&1_u64.to_le_bytes());
    bytes.extend_from_slice(&(indices.len() as u64).to_le_bytes());
    for index in indices {
        bytes.extend_from_slice(&(*index as u64).to_le_bytes());
    }
    bytes
}

fn original_rank_indices(ranked: &[(&CandidateUnionEntryV1, FixedQ32)]) -> Vec<usize> {
    let mut indices = (0..ranked.len()).collect::<Vec<_>>();
    indices.sort_by(|left_index, right_index| {
        let (left, left_activation) = ranked[*left_index];
        let (right, right_activation) = ranked[*right_index];
        right_activation
            .cmp(&left_activation)
            .then_with(|| right.weighted_score.cmp(&left.weighted_score))
            .then_with(|| left.record.record_id.cmp(&right.record.record_id))
            .then_with(|| left.record.revision.cmp(&right.record.revision))
    });
    indices
}

fn codec_selection(
    union: &CandidateUnionV1,
    policy: &RetrievalPolicyV1,
    receipt: &EngramRecallReceiptV1,
) -> Result<(Vec<EngramSupportV1>, Vec<RecallSelectionV1>), RecallErrorV1> {
    select_engram_candidates_with_order(union, policy, receipt, |ranked| {
        let indices = original_rank_indices(ranked);
        let expected = indices
            .iter()
            .map(|index| ranked[*index])
            .collect::<Vec<_>>();
        let fixture = reply(&indices);
        let mut expected_source = [1_u64, ranked.len() as u64]
            .into_iter()
            .flat_map(u64::to_le_bytes)
            .collect::<Vec<_>>();
        for (_, activation) in ranked.iter() {
            expected_source.extend_from_slice(&activation.raw().to_le_bytes());
        }
        crate::generation_bound::order_admitted_scores_with(
            ranked,
            |(_, activation)| activation.raw(),
            |source, output, workspace| {
                assert_eq!(source, expected_source);
                assert_eq!(workspace.len(), 8 * indices.len());
                assert_eq!(output.len(), fixture.len());
                output.copy_from_slice(&fixture);
                Ok(fixture.len() as u32)
            },
        )?;
        assert_eq!(&*ranked, expected.as_slice());
        Ok(())
    })
}

#[test]
fn codec_selection_preserves_single_q32_bits_full_ids_and_revisions() {
    let cue = cue();
    let policy = policy();
    let long_a = format!("{}A", "x".repeat(127));
    let long_b = format!("{}B", "x".repeat(127));
    let identities = [
        (long_a.as_str(), 1, FixedQ32::ONE.raw()),
        (long_a.as_str(), 2, FixedQ32::ONE.raw()),
        (long_b.as_str(), 1, FixedQ32::ONE.raw()),
        ("memory:lowest", 1, 1),
        ("memory:next", 1, 2),
        ("memory:near", 1, FixedQ32::ONE.raw() - 1),
    ];
    let candidates = identities
        .iter()
        .enumerate()
        .map(|(index, (name, rev, _))| {
            candidate(&cue, name, *rev, (index + 1) as u32, FixedQ32::ONE.raw())
        })
        .collect::<Vec<_>>();
    let nodes = candidates
        .iter()
        .zip(identities)
        .enumerate()
        .map(|(index, (candidate, (_, _, activation)))| EngramNodeV1 {
            node_id: id(&format!("node:{index:03}")),
            population: EngramPopulationV1::SemanticConcept,
            support: vec![support_for_candidate(candidate)],
            threshold: FixedQ32::from_raw(FixedQ32::ONE.raw() - activation),
            confidence: ProbabilityQ32::ONE,
            generation_vector_digest: cue.snapshot_key.vector_digest,
        })
        .collect();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("precision-engram-generation"),
        nodes,
        Vec::new(),
    )
    .expect("precision snapshot");
    let union = build_candidate_union(&cue, &policy, candidates).expect("union");
    let receipt = settle_engram(&cue, &union, &snapshot, &dynamics()).expect("receipt");
    let before = (union.clone(), policy.clone(), receipt.clone());
    let expected = original_select_engram_candidates(&union, &policy, &receipt);
    let actual = codec_selection(&union, &policy, &receipt).expect("codec selection");
    assert_eq!(actual, expected);
    let strengths = actual
        .1
        .iter()
        .map(|selection| {
            receipt
                .support_strength(&selection.record_id, selection.record_revision)
                .expect("selected support")
                .raw()
        })
        .collect::<Vec<_>>();
    assert_eq!(
        strengths,
        vec![
            FixedQ32::ONE.raw(),
            FixedQ32::ONE.raw(),
            FixedQ32::ONE.raw(),
            FixedQ32::ONE.raw() - 1,
            2,
            1
        ]
    );
    assert_eq!((union, policy, receipt), before);
}

#[test]
fn codec_selection_rejects_a_late_tie_reversal_beyond_the_result_limit() {
    let cue = cue();
    let policy = policy();
    let candidates = (0..MAX_GENERATION_BOUND_CANDIDATES)
        .map(|index| {
            candidate(
                &cue,
                &format!("memory:{index:03}"),
                1,
                (index + 1) as u32,
                FixedQ32::ONE.raw(),
            )
        })
        .collect::<Vec<_>>();
    let snapshot = shared_snapshot(&cue, &candidates);
    let union = build_candidate_union(&cue, &policy, candidates).expect("union");
    let receipt = settle_engram(&cue, &union, &snapshot, &dynamics()).expect("receipt");
    assert_eq!(receipt.active_nodes.len(), 1);
    assert_eq!(receipt.selected_support.len(), 512);
    let before = (union.clone(), policy.clone(), receipt.clone());
    let result = select_engram_candidates_with_order(&union, &policy, &receipt, |ranked| {
        let original = ranked.to_vec();
        let mut indices = original_rank_indices(ranked);
        indices.swap(/*a*/ 510, /*b*/ 511);
        let fixture = reply(&indices);
        let result = crate::generation_bound::order_admitted_scores_with(
            ranked,
            |(_, activation)| activation.raw(),
            |_, output, _| {
                output.copy_from_slice(&fixture);
                Ok(fixture.len() as u32)
            },
        );
        assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
        assert_eq!(&*ranked, original.as_slice());
        result
    });
    assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
    for failure in [RecallErrorV1::Arithmetic, RecallErrorV1::NativeBoundary] {
        assert_eq!(
            select_engram_candidates_with_order(&union, &policy, &receipt, |_| {
                Err(failure.clone())
            }),
            Err(failure)
        );
    }
    assert_eq!((union, policy, receipt), before);
}

#[test]
fn generated_packets_and_assignments_match_original_selector_at_full_candidate_bound() {
    let cue = cue();
    let policy = policy();
    let dynamics = dynamics();
    for count in [0, 1, MAX_GENERATION_BOUND_CANDIDATES] {
        let candidates = (0..count)
            .map(|index| {
                candidate(
                    &cue,
                    &format!("memory:{index:03}"),
                    1,
                    (index + 1) as u32,
                    [FixedQ32::ONE.raw(), FixedQ32::ONE.raw() / 2, 1, 0][index % 4],
                )
            })
            .collect::<Vec<_>>();
        let snapshot = shared_snapshot(&cue, &candidates);
        let input = generated_input(&cue, candidates);
        let flattened = input.flattened_candidates().expect("flattened candidates");
        let union = build_candidate_union(&cue, &policy, flattened.clone()).expect("union");
        let receipt = settle_engram(&cue, &union, &snapshot, &dynamics).expect("receipt");
        assert_eq!(
            codec_selection(&union, &policy, &receipt).expect("codec selection"),
            original_select_engram_candidates(&union, &policy, &receipt)
        );
        let packet =
            original_recall_with_engram(&cue, &policy, flattened.clone(), &snapshot, &dynamics)
                .expect("original packet");
        let mut expected = GeneratedRecallV1 {
            packet,
            generator_receipts: input
                .batches
                .iter()
                .map(|batch| batch.receipt.clone())
                .collect(),
            source_completeness_digest: input.source_completeness_digest,
            receipt_digest: Digest32::ZERO,
            authority: AuthorityPosture::DENY_ALL,
        };
        expected.receipt_digest = expected.compute_receipt_digest();
        expected.validate().expect("original generated receipt");
        let actual = recall_generated_with_engram(&cue, &policy, &input, &snapshot, &dynamics)
            .expect("generated recall");
        assert_eq!(actual, expected);

        let mut enumerated = flattened
            .iter()
            .map(|candidate| RetrievalCandidateIdentityV1 {
                record_id: candidate.record.record_id.clone(),
                record_revision: candidate.record.revision,
                record_digest: candidate.record.record_digest(),
            })
            .collect::<Vec<_>>();
        enumerated.sort();
        let mut selected = expected
            .packet
            .selections
            .iter()
            .map(|selection| RetrievalCandidateIdentityV1 {
                record_id: selection.record_id.clone(),
                record_revision: selection.record_revision,
                record_digest: selection.record_digest,
            })
            .collect::<Vec<_>>();
        selected.sort();
        let mut expected_assignment = RetrievalAssignmentObservationV1 {
            cue_digest: cue.digest(),
            policy_digest: policy.digest(),
            source_completeness_digest: input.source_completeness_digest,
            candidate_union_digest: expected.packet.candidate_union_digest,
            recall_packet_digest: expected.packet.packet_digest,
            enumerated_candidates: enumerated.clone(),
            legal_candidates: enumerated,
            selected_candidates: selected,
            omitted_by_policy_limits: 0,
            completeness: RetrievalAssignmentCompletenessV1::Complete,
            assignment_propensity: ProbabilityQ32::ONE,
            observation_digest: Digest32::ZERO,
            authority: AuthorityPosture::DENY_ALL,
        };
        expected_assignment.observation_digest = expected_assignment.compute_observation_digest();
        expected_assignment
            .validate()
            .expect("original assignment fields");
        assert_eq!(
            observe_retrieval_assignment(&cue, &policy, &input, &actual).expect("assignment"),
            expected_assignment
        );
        if count == 512 {
            assert_eq!(actual.packet.selections.len(), 16);
            assert_eq!(actual.packet.omitted_count, 496);
            assert_eq!(receipt.active_nodes.len(), 1);
            assert_eq!(receipt.selected_support.len(), 512);
        }
    }
}

// Frozen from a85b1415a6a93d122c90d7605520e5d4707c5b0a engram.rs.
// The original complete comparator and selector body remain unchanged.
pub(super) fn original_select_engram_candidates(
    union: &CandidateUnionV1,
    policy: &RetrievalPolicyV1,
    engram: &EngramRecallReceiptV1,
) -> (Vec<EngramSupportV1>, Vec<RecallSelectionV1>) {
    let active_strength = active_support_strength(union, engram);
    let mut eligible_support = union
        .entries
        .iter()
        .map(support_for_entry)
        .filter(|support| active_strength.contains_key(support))
        .collect::<Vec<_>>();
    eligible_support.sort();
    let mut ranked = union
        .entries
        .iter()
        .filter_map(|entry| {
            let activation = active_strength.get(&support_for_entry(entry)).copied()?;
            (entry.weighted_score >= policy.minimum_total_score).then_some((entry, activation))
        })
        .collect::<Vec<_>>();
    ranked.sort_by(|(left, left_activation), (right, right_activation)| {
        right_activation
            .cmp(left_activation)
            .then_with(|| right.weighted_score.cmp(&left.weighted_score))
            .then_with(|| left.record.record_id.cmp(&right.record.record_id))
            .then_with(|| left.record.revision.cmp(&right.record.revision))
    });
    let selections = ranked
        .into_iter()
        .take(usize::try_from(policy.maximum_results).unwrap_or(0))
        .map(|(entry, _)| RecallSelectionV1 {
            record_id: entry.record.record_id.clone(),
            record_revision: entry.record.revision,
            record_digest: entry.record.record_digest(),
            weighted_score: entry.weighted_score,
            maximum_ood: entry.maximum_ood,
            channels: entry.channels.clone(),
            support_digests: entry.support_digests.clone(),
            contradiction_evidence: entry.contradiction_evidence.clone(),
        })
        .collect();
    (eligible_support, selections)
}

// Original packet construction; only its selector resolves to the frozen
// oracle above. Settling and union are outside this final-order migration.
fn original_recall_with_engram(
    cue: &MemoryCueV1,
    retrieval_policy: &RetrievalPolicyV1,
    candidates: Vec<RetrievalChannelCandidateV1>,
    engram_snapshot: &EngramSnapshotV1,
    dynamics_policy: &EngramDynamicsPolicyV1,
) -> Result<RecallPacketV1, EngramErrorV1> {
    cue.validate().map_err(EngramErrorV1::Recall)?;
    retrieval_policy.validate().map_err(EngramErrorV1::Recall)?;
    let union =
        build_candidate_union(cue, retrieval_policy, candidates).map_err(EngramErrorV1::Recall)?;
    let score_admitted = score_admitted_entries(&union.entries, retrieval_policy);
    let admitted = risk_admitted_entries(&score_admitted, retrieval_policy);
    let admitted_union = build_admitted_union(&union, &admitted).map_err(EngramErrorV1::Recall)?;
    let engram = settle_engram(cue, &admitted_union, engram_snapshot, dynamics_policy)?;

    let (_, mut selections) =
        original_select_engram_candidates(&admitted_union, retrieval_policy, &engram);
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
