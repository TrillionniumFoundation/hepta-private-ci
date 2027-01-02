use super::*;

use crate::RetrievalChannelWeightV1;
use codex_hepta_cognitive_types::Citation;
use codex_hepta_cognitive_types::MemoryKind;
use codex_hepta_cognitive_types::MemoryRecord;
use codex_hepta_cognitive_types::RecordState;
use codex_hepta_cognitive_types::lane_c::CognitiveSnapshotKeyV1;
use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;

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
        scope_id: id("scope:generator"),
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
    .unwrap_or_else(|error| panic!("valid snapshot key: {error}"))
}

fn cue() -> MemoryCueV1 {
    compile_cue(
        id("cue:generator"),
        digest("objective"),
        digest("approved-context"),
        digest("request"),
        snapshot_key(),
        digest("cue-profile"),
    )
    .unwrap_or_else(|error| panic!("valid cue: {error}"))
}

fn record(number: u64) -> MemoryRecord {
    MemoryRecord {
        record_id: id(&format!("memory:{number}")),
        revision: revision(/*value*/ 1),
        kind: MemoryKind::Fact,
        content_digest: digest(&format!("content-{number}")),
        predecessor_digest: None,
        citations: vec![Citation {
            source_id: id(&format!("source:{number}")),
            source_digest: digest(&format!("source-{number}")),
        }],
        state: RecordState::Live,
    }
}

fn candidate(
    record: MemoryRecord,
    channel: RetrievalChannelV1,
    rank: u32,
    support: &str,
) -> RetrievalChannelCandidateV1 {
    RetrievalChannelCandidateV1 {
        record,
        channel,
        channel_rank: rank,
        normalized_score: FixedQ32::ONE,
        ood: ProbabilityQ32::ZERO,
        support_digest: digest(support),
        contradiction_evidence: None,
        generation_vector_digest: cue().snapshot_key.vector_digest,
    }
}

fn batch(
    generator: RetrievalGeneratorOwnerV1,
    candidates: Vec<RetrievalChannelCandidateV1>,
    completeness: RetrievalSourceCompletenessV1,
) -> RetrievalGeneratorBatchV1 {
    let receipt = RetrievalGeneratorReceiptV1::new(
        generator,
        cue().snapshot_key.vector_digest,
        digest(&format!("owner-generation-{generator:?}")),
        u32::try_from(candidates.len()).unwrap_or(u32::MAX),
        completeness,
    )
    .unwrap_or_else(|error| panic!("valid receipt: {error}"));
    RetrievalGeneratorBatchV1 {
        receipt,
        candidates,
    }
}

fn policy() -> RetrievalPolicyV1 {
    RetrievalPolicyV1 {
        policy_id: id("policy:generator"),
        channel_weights: vec![
            RetrievalChannelWeightV1 {
                channel: RetrievalChannelV1::Lexical,
                weight: FixedQ32::ONE,
                maximum_candidates: 16,
            },
            RetrievalChannelWeightV1 {
                channel: RetrievalChannelV1::Entity,
                weight: FixedQ32::ONE,
                maximum_candidates: 16,
            },
            RetrievalChannelWeightV1 {
                channel: RetrievalChannelV1::Temporal,
                weight: FixedQ32::ONE,
                maximum_candidates: 16,
            },
        ],
        maximum_results: 8,
        minimum_total_score: FixedQ32::from_raw(/*raw*/ 1),
        maximum_ood: ProbabilityQ32::ONE,
        minimum_distinct_channels: 2,
        abstain_on_contradiction: true,
    }
}

fn lexical_policy() -> RetrievalPolicyV1 {
    RetrievalPolicyV1 {
        policy_id: id("policy:lexical"),
        channel_weights: vec![RetrievalChannelWeightV1 {
            channel: RetrievalChannelV1::Lexical,
            weight: FixedQ32::ONE,
            maximum_candidates: 16,
        }],
        maximum_results: 8,
        minimum_total_score: FixedQ32::from_raw(/*raw*/ 1),
        maximum_ood: ProbabilityQ32::ONE,
        minimum_distinct_channels: 1,
        abstain_on_contradiction: true,
    }
}

#[test]
fn compile_cue_is_the_validated_constructor() {
    let cue = cue();
    cue.validate().expect("compiled cue validates");
    assert_eq!(cue.snapshot_key, snapshot_key());
    assert_eq!(
        compile_cue(
            id("cue:bad"),
            Digest32::ZERO,
            digest("context"),
            digest("request"),
            snapshot_key(),
            digest("profile"),
        ),
        Err(RecallErrorV1::EmptyDigest("objective"))
    );
}

#[test]
fn generator_completeness_is_bound_even_with_identical_candidates() {
    let record = record(/*number*/ 1);
    let exhausted = GeneratedCandidateInputV1::new(vec![batch(
        RetrievalGeneratorOwnerV1::CognitiveLexical,
        vec![candidate(
            record.clone(),
            RetrievalChannelV1::Lexical,
            /*rank*/ 1,
            "support",
        )],
        RetrievalSourceCompletenessV1::Exhausted,
    )])
    .expect("exhausted input");
    let limited = GeneratedCandidateInputV1::new(vec![batch(
        RetrievalGeneratorOwnerV1::CognitiveLexical,
        vec![candidate(
            record,
            RetrievalChannelV1::Lexical,
            /*rank*/ 1,
            "support",
        )],
        RetrievalSourceCompletenessV1::LimitReached,
    )])
    .expect("limited input");
    assert_ne!(
        exhausted.source_completeness_digest,
        limited.source_completeness_digest
    );
}

#[test]
fn associative_and_entity_owner_batches_merge_without_double_counting_channel() {
    let record = record(/*number*/ 1);
    let input = GeneratedCandidateInputV1::new(vec![
        batch(
            RetrievalGeneratorOwnerV1::CognitiveEntity,
            vec![candidate(
                record.clone(),
                RetrievalChannelV1::Entity,
                /*rank*/ 1,
                "entity-support",
            )],
            RetrievalSourceCompletenessV1::Exhausted,
        ),
        batch(
            RetrievalGeneratorOwnerV1::CognitiveAssociative,
            vec![candidate(
                record,
                RetrievalChannelV1::Graph,
                /*rank*/ 1,
                "graph-support",
            )],
            RetrievalSourceCompletenessV1::Exhausted,
        ),
    ])
    .expect("merged input");
    let flattened = input.flattened_candidates().expect("flatten");
    assert_eq!(flattened.len(), 2);
    assert_eq!(flattened[0].channel, RetrievalChannelV1::Entity);
    assert_eq!(flattened[1].channel, RetrievalChannelV1::Graph);
}

#[test]
fn tampered_generator_receipt_fails_closed() {
    let mut receipt = RetrievalGeneratorReceiptV1::new(
        RetrievalGeneratorOwnerV1::CognitiveTemporal,
        cue().snapshot_key.vector_digest,
        digest("owner-generation"),
        /*candidate_count*/ 0,
        RetrievalSourceCompletenessV1::Exhausted,
    )
    .expect("receipt");
    receipt.candidate_count = 1;
    assert_eq!(
        receipt.validate(),
        Err(GeneratorErrorV1::DigestMismatch("generator_receipt"))
    );
}

#[test]
fn generator_rank_and_total_candidate_bounds_fail_closed() {
    let invalid_rank = batch(
        RetrievalGeneratorOwnerV1::CognitiveLexical,
        vec![candidate(
            record(/*number*/ 1),
            RetrievalChannelV1::Lexical,
            /*rank*/ 2,
            "rank-out-of-range",
        )],
        RetrievalSourceCompletenessV1::Exhausted,
    );
    assert_eq!(
        invalid_rank.validate(),
        Err(GeneratorErrorV1::ChannelRankOutOfRange)
    );

    let lexical = (1..=256_u64)
        .map(|number| {
            candidate(
                record(number),
                RetrievalChannelV1::Lexical,
                u32::try_from(number).expect("rank"),
                "lexical",
            )
        })
        .collect::<Vec<_>>();
    let entity = (257..=513_u64)
        .enumerate()
        .map(|(index, number)| {
            candidate(
                record(number),
                RetrievalChannelV1::Entity,
                u32::try_from(index + 1).expect("rank"),
                "entity",
            )
        })
        .collect::<Vec<_>>();
    assert_eq!(
        GeneratedCandidateInputV1::new(vec![
            batch(
                RetrievalGeneratorOwnerV1::CognitiveLexical,
                lexical,
                RetrievalSourceCompletenessV1::LimitReached,
            ),
            batch(
                RetrievalGeneratorOwnerV1::CognitiveEntity,
                entity,
                RetrievalSourceCompletenessV1::LimitReached,
            ),
        ]),
        Err(GeneratorErrorV1::CandidateLimitExceeded)
    );
}

#[test]
fn generated_receipt_rejects_cross_generation_rebinding() {
    let input = GeneratedCandidateInputV1::new(vec![batch(
        RetrievalGeneratorOwnerV1::CognitiveLexical,
        vec![candidate(
            record(/*number*/ 1),
            RetrievalChannelV1::Lexical,
            /*rank*/ 1,
            "support",
        )],
        RetrievalSourceCompletenessV1::Exhausted,
    )])
    .expect("input");
    let cue = cue();
    let mut generated = build_candidate_union_from_generated(&cue, &lexical_policy(), &input)
        .expect("generated union");

    let replacement = RetrievalGeneratorReceiptV1::new(
        RetrievalGeneratorOwnerV1::CognitiveLexical,
        digest("different-generation"),
        digest("different-owner-generation"),
        /*candidate_count*/ 1,
        RetrievalSourceCompletenessV1::Exhausted,
    )
    .expect("replacement receipt");
    generated.generator_receipts = vec![replacement];
    let mut bytes = SOURCE_COMPLETENESS_DOMAIN.to_vec();
    push_len(&mut bytes, generated.generator_receipts.len());
    push_digest(&mut bytes, generated.generator_receipts[0].receipt_digest);
    generated.source_completeness_digest = Digest32::of_bytes(&bytes);
    generated.receipt_digest = generated.compute_receipt_digest();
    assert_eq!(
        generated.validate(),
        Err(GeneratorErrorV1::GenerationVectorMismatch)
    );
}

#[test]
fn generator_batch_requires_one_exact_rank_per_candidate() {
    let duplicate_rank = batch(
        RetrievalGeneratorOwnerV1::CognitiveLexical,
        vec![
            candidate(
                record(/*number*/ 1),
                RetrievalChannelV1::Lexical,
                /*rank*/ 1,
                "rank-one-a",
            ),
            candidate(
                record(/*number*/ 2),
                RetrievalChannelV1::Lexical,
                /*rank*/ 1,
                "rank-one-b",
            ),
        ],
        RetrievalSourceCompletenessV1::Exhausted,
    );
    assert_eq!(
        duplicate_rank.validate(),
        Err(GeneratorErrorV1::DuplicateChannelRank(1))
    );
}

#[test]
fn active_policy_requires_exact_owner_generator_coverage() {
    let input = GeneratedCandidateInputV1::new(vec![batch(
        RetrievalGeneratorOwnerV1::CognitiveLexical,
        vec![candidate(
            record(/*number*/ 1),
            RetrievalChannelV1::Lexical,
            /*rank*/ 1,
            "lexical-only",
        )],
        RetrievalSourceCompletenessV1::Exhausted,
    )])
    .expect("input");
    assert_eq!(
        build_candidate_union_from_generated(&cue(), &policy(), &input),
        Err(GeneratorErrorV1::MissingGeneratorForChannel(
            RetrievalChannelV1::Entity
        ))
    );

    let input = GeneratedCandidateInputV1::new(vec![
        batch(
            RetrievalGeneratorOwnerV1::CognitiveLexical,
            vec![candidate(
                record(/*number*/ 1),
                RetrievalChannelV1::Lexical,
                /*rank*/ 1,
                "lexical",
            )],
            RetrievalSourceCompletenessV1::Exhausted,
        ),
        batch(
            RetrievalGeneratorOwnerV1::CognitiveEntity,
            Vec::new(),
            RetrievalSourceCompletenessV1::Exhausted,
        ),
    ])
    .expect("input");
    assert_eq!(
        build_candidate_union_from_generated(&cue(), &lexical_policy(), &input),
        Err(GeneratorErrorV1::UnexpectedGeneratorForChannel(
            RetrievalChannelV1::Entity
        ))
    );
}

#[test]
fn enabled_generator_unavailability_fails_closed() {
    let input = GeneratedCandidateInputV1::new(vec![
        batch(
            RetrievalGeneratorOwnerV1::CognitiveLexical,
            vec![candidate(
                record(/*number*/ 1),
                RetrievalChannelV1::Lexical,
                /*rank*/ 1,
                "lexical",
            )],
            RetrievalSourceCompletenessV1::Exhausted,
        ),
        batch(
            RetrievalGeneratorOwnerV1::CognitiveEntity,
            Vec::new(),
            RetrievalSourceCompletenessV1::Unavailable,
        ),
    ])
    .expect("bounded unavailable batch");

    let mut enabled_policy = policy();
    enabled_policy.channel_weights.retain(|channel| {
        matches!(
            channel.channel,
            RetrievalChannelV1::Lexical | RetrievalChannelV1::Entity
        )
    });
    assert_eq!(
        build_candidate_union_from_generated(&cue(), &enabled_policy, &input),
        Err(GeneratorErrorV1::RequiredGeneratorUnavailable(
            RetrievalChannelV1::Entity
        ))
    );
}

#[test]
fn property_all_generator_batch_permutations_have_one_recall() {
    let first = record(/*number*/ 1);
    let second = record(/*number*/ 2);
    let batches = [
        batch(
            RetrievalGeneratorOwnerV1::CognitiveLexical,
            vec![
                candidate(
                    first.clone(),
                    RetrievalChannelV1::Lexical,
                    /*rank*/ 1,
                    "lexical-1",
                ),
                candidate(
                    second.clone(),
                    RetrievalChannelV1::Lexical,
                    /*rank*/ 2,
                    "lexical-2",
                ),
            ],
            RetrievalSourceCompletenessV1::Exhausted,
        ),
        batch(
            RetrievalGeneratorOwnerV1::CognitiveEntity,
            vec![
                candidate(
                    first,
                    RetrievalChannelV1::Entity,
                    /*rank*/ 1,
                    "entity-1",
                ),
                candidate(
                    second.clone(),
                    RetrievalChannelV1::Entity,
                    /*rank*/ 2,
                    "entity-2",
                ),
            ],
            RetrievalSourceCompletenessV1::LimitReached,
        ),
        batch(
            RetrievalGeneratorOwnerV1::CognitiveTemporal,
            vec![candidate(
                second,
                RetrievalChannelV1::Temporal,
                /*rank*/ 1,
                "temporal-2",
            )],
            RetrievalSourceCompletenessV1::Exhausted,
        ),
    ];
    let cue = cue();
    let policy = policy();
    let mut order = vec![0_usize, 1, 2];
    let mut expected = None;
    loop {
        let input = GeneratedCandidateInputV1::new(
            order.iter().map(|index| batches[*index].clone()).collect(),
        )
        .expect("input");
        let recall = recall_generated(&cue, &policy, &input).expect("recall");
        if let Some(expected) = &expected {
            assert_eq!(expected, &recall);
        } else {
            expected = Some(recall);
        }
        if !next_permutation(&mut order) {
            break;
        }
    }
}

fn next_permutation(values: &mut [usize]) -> bool {
    let Some(pivot) = (0..values.len().saturating_sub(1))
        .rev()
        .find(|index| values[*index] < values[*index + 1])
    else {
        return false;
    };
    let swap = (pivot + 1..values.len())
        .rev()
        .find(|index| values[*index] > values[pivot])
        .expect("permutation successor");
    values.swap(pivot, swap);
    values[pivot + 1..].reverse();
    true
}

#[test]
fn product_generation_construction_is_confined_to_owner_adapter() {
    use std::path::Path;

    fn scan(root: &Path, retrieval_crate: &Path, allowed: &[&str], violations: &mut Vec<String>) {
        let Ok(entries) = std::fs::read_dir(root) else {
            return;
        };
        for entry in entries.flatten() {
            let path = entry.path();
            if path.is_dir() {
                if path.file_name().is_some_and(|name| name == "target") {
                    continue;
                }
                scan(&path, retrieval_crate, allowed, violations);
                continue;
            }
            if path.extension().is_none_or(|extension| extension != "rs")
                || path.starts_with(retrieval_crate)
            {
                continue;
            }
            let normalized = path.to_string_lossy().replace('\\', "/");
            if allowed.iter().any(|suffix| normalized.ends_with(suffix)) {
                continue;
            }
            let Ok(source) = std::fs::read_to_string(&path) else {
                continue;
            };
            for needle in [
                "RetrievalGeneratorReceiptV1::new(",
                "RetrievalGeneratorBatchV1 {",
                "RetrievalChannelCandidateV1 {",
                "GeneratedCandidateInputV1::new(",
                "build_candidate_union_from_generated(",
                "recall_generated_with_engram(",
            ] {
                if source.contains(needle) {
                    violations.push(format!(
                        "{normalized}: direct product generator use {needle}"
                    ));
                }
            }
        }
    }

    let retrieval_crate = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let workspace = retrieval_crate
        .parent()
        .expect("memory.retrieval must live inside the codex-rs workspace");
    let mut violations = Vec::new();
    scan(
        workspace,
        &retrieval_crate,
        &[
            "/hepta-memory/src/cognitive_retrieval_adapter.rs",
            "/hepta-memory/src/cognitive_retrieval_adapter_tests.rs",
        ],
        &mut violations,
    );
    assert!(
        violations.is_empty(),
        "product retrieval candidates must originate at the canonical SQLite owner adapter: {violations:#?}"
    );
}

#[test]
fn recomputed_generator_receipts_cannot_exceed_total_candidate_ceiling() {
    let input = GeneratedCandidateInputV1::new(vec![
        batch(
            RetrievalGeneratorOwnerV1::CognitiveLexical,
            Vec::new(),
            RetrievalSourceCompletenessV1::Exhausted,
        ),
        batch(
            RetrievalGeneratorOwnerV1::CognitiveEntity,
            Vec::new(),
            RetrievalSourceCompletenessV1::Exhausted,
        ),
        batch(
            RetrievalGeneratorOwnerV1::CognitiveTemporal,
            Vec::new(),
            RetrievalSourceCompletenessV1::Exhausted,
        ),
    ])
    .expect("input");
    let mut generated =
        build_candidate_union_from_generated(&cue(), &policy(), &input).expect("union");
    for receipt in &mut generated.generator_receipts {
        receipt.candidate_count = 256;
        receipt.receipt_digest = receipt.compute_receipt_digest();
    }
    let mut bytes = SOURCE_COMPLETENESS_DOMAIN.to_vec();
    push_len(&mut bytes, generated.generator_receipts.len());
    for receipt in &generated.generator_receipts {
        push_digest(&mut bytes, receipt.receipt_digest);
    }
    generated.source_completeness_digest = Digest32::of_bytes(&bytes);
    generated.receipt_digest = generated.compute_receipt_digest();
    assert_eq!(
        generated.validate(),
        Err(GeneratorErrorV1::CandidateLimitExceeded)
    );

    let mut recalled = recall_generated(&cue(), &policy(), &input).expect("recall");
    recalled.generator_receipts = generated.generator_receipts;
    recalled.source_completeness_digest = generated.source_completeness_digest;
    recalled.receipt_digest = recalled.compute_receipt_digest();
    assert_eq!(
        recalled.validate(),
        Err(GeneratorErrorV1::CandidateLimitExceeded)
    );
}

#[test]
fn channel_truncation_cannot_hide_conflicting_record_revision() {
    let lexical = candidate(
        record(/*number*/ 1),
        RetrievalChannelV1::Lexical,
        /*rank*/ 1,
        "lexical",
    );
    let first_entity = candidate(
        record(/*number*/ 2),
        RetrievalChannelV1::Entity,
        /*rank*/ 1,
        "entity-1",
    );
    let mut conflicting = candidate(
        record(/*number*/ 1),
        RetrievalChannelV1::Entity,
        /*rank*/ 2,
        "entity-2",
    );
    conflicting.record.content_digest = digest("conflicting-content");
    let mut policy = policy();
    policy.channel_weights[1].maximum_candidates = 1;
    let candidates = vec![lexical.clone(), first_entity.clone(), conflicting.clone()];
    assert_eq!(
        build_candidate_union(&cue(), &policy, candidates),
        Err(RecallErrorV1::ConflictingRecordRevision(
            "memory:1".to_string()
        ))
    );
    let input = GeneratedCandidateInputV1::new(vec![
        batch(
            RetrievalGeneratorOwnerV1::CognitiveLexical,
            vec![lexical],
            RetrievalSourceCompletenessV1::Exhausted,
        ),
        batch(
            RetrievalGeneratorOwnerV1::CognitiveEntity,
            vec![first_entity, conflicting],
            RetrievalSourceCompletenessV1::Exhausted,
        ),
        batch(
            RetrievalGeneratorOwnerV1::CognitiveTemporal,
            Vec::new(),
            RetrievalSourceCompletenessV1::Exhausted,
        ),
    ])
    .expect("structurally valid batches");
    assert_eq!(
        build_candidate_union_from_generated(&cue(), &policy, &input),
        Err(GeneratorErrorV1::Recall(
            RecallErrorV1::ConflictingRecordRevision("memory:1".to_string())
        ))
    );
}

#[test]
fn recomputed_wrappers_reject_unobserved_candidates_and_unavailable_owners() {
    let input = GeneratedCandidateInputV1::new(vec![batch(
        RetrievalGeneratorOwnerV1::CognitiveLexical,
        vec![candidate(
            record(/*number*/ 1),
            RetrievalChannelV1::Lexical,
            /*rank*/ 1,
            "lexical",
        )],
        RetrievalSourceCompletenessV1::Exhausted,
    )])
    .expect("input");
    let original_union =
        build_candidate_union_from_generated(&cue(), &lexical_policy(), &input).expect("union");
    let original_recall = recall_generated(&cue(), &lexical_policy(), &input).expect("recall");
    for completeness in [
        RetrievalSourceCompletenessV1::Exhausted,
        RetrievalSourceCompletenessV1::Unavailable,
    ] {
        let empty = batch(
            RetrievalGeneratorOwnerV1::CognitiveLexical,
            Vec::new(),
            completeness,
        );
        let source_digest = completeness_digest(std::slice::from_ref(&empty)).expect("digest");
        let mut union = original_union.clone();
        union.generator_receipts = vec![empty.receipt.clone()];
        union.source_completeness_digest = source_digest;
        union.receipt_digest = union.compute_receipt_digest();
        let mut recall = original_recall.clone();
        recall.generator_receipts = vec![empty.receipt];
        recall.source_completeness_digest = source_digest;
        recall.receipt_digest = recall.compute_receipt_digest();
        let error = if completeness == RetrievalSourceCompletenessV1::Unavailable {
            GeneratorErrorV1::RequiredGeneratorUnavailable(RetrievalChannelV1::Lexical)
        } else {
            GeneratorErrorV1::CandidateCountMismatch
        };
        assert_eq!(union.validate(), Err(error.clone()));
        assert_eq!(recall.validate(), Err(error));
    }
}

#[test]
fn engram_execution_errors_preserve_native_boundary_after_generator_admission() {
    let input = GeneratedCandidateInputV1::new(vec![batch(
        RetrievalGeneratorOwnerV1::CognitiveLexical,
        vec![candidate(
            record(1),
            RetrievalChannelV1::Lexical,
            1,
            "native-boundary-support",
        )],
        RetrievalSourceCompletenessV1::Exhausted,
    )])
    .expect("valid owner input");
    let cue = cue();
    let policy = lexical_policy();
    for (failure, expected) in [
        (
            crate::EngramErrorV1::Recall(RecallErrorV1::NativeBoundary),
            GeneratorErrorV1::Recall(RecallErrorV1::NativeBoundary),
        ),
        (
            crate::EngramErrorV1::Arithmetic,
            GeneratorErrorV1::Engram("Arithmetic".to_string()),
        ),
    ] {
        let calls = std::cell::Cell::new(0);
        let result = recall_generated_engram_with(&cue, &policy, &input, |candidates| {
            calls.set(calls.get() + 1);
            assert_eq!(candidates.len(), 1);
            assert_eq!(candidates[0].record, record(1));
            assert_eq!(
                candidates[0].generation_vector_digest,
                cue.snapshot_key.vector_digest
            );
            Err(failure)
        });
        assert_eq!(result, Err(expected));
        assert_eq!(calls.get(), 1);
    }

    let mut tampered = input;
    tampered.batches[0].receipt.candidate_count = 2;
    assert_eq!(
        recall_generated_engram_with(&cue, &policy, &tampered, |_| {
            panic!("invalid generator receipt reached recall")
        }),
        Err(GeneratorErrorV1::DigestMismatch("generator_receipt"))
    );
}

#[path = "generator_order_tests.rs"]
mod order_tests;
