//! Complete generator payloads, original error order, and public consumers.
//! Injected replies verify host transport only; they do not qualify HIA execution.

use std::cell::Cell;

use super::*;
use crate::EngramNodeV1;
use crate::EngramPopulationV1;
use crate::EngramSupportV1;
use crate::observe_retrieval_assignment;

const OWNERS: [RetrievalGeneratorOwnerV1; 8] = [
    RetrievalGeneratorOwnerV1::CognitiveLexical,
    RetrievalGeneratorOwnerV1::CognitiveEntity,
    RetrievalGeneratorOwnerV1::CognitiveTemporal,
    RetrievalGeneratorOwnerV1::CognitiveAssociative,
    RetrievalGeneratorOwnerV1::EncoderVector,
    RetrievalGeneratorOwnerV1::KnowledgeGraphCausal,
    RetrievalGeneratorOwnerV1::KnowledgeGraphProcedural,
    RetrievalGeneratorOwnerV1::KnowledgeGraphContradiction,
];

fn payload_batch(owner: RetrievalGeneratorOwnerV1, ordinal: u64) -> RetrievalGeneratorBatchV1 {
    let mut value = record(ordinal + 1);
    value.record_id = id(&format!("{ordinal:0128}"));
    value.revision = revision(u64::MAX - ordinal);
    value.predecessor_digest = Some(digest(&format!("predecessor:{ordinal}")));
    batch(
        owner,
        vec![candidate(
            value,
            owner.channel(),
            /*rank*/ 1,
            &format!("payload:{ordinal}"),
        )],
        if ordinal.is_multiple_of(2) {
            RetrievalSourceCompletenessV1::Exhausted
        } else {
            RetrievalSourceCompletenessV1::LimitReached
        },
    )
}

fn codec_order<T>(
    rows: &mut [T],
    owner: impl Fn(&T) -> RetrievalGeneratorOwnerV1,
) -> Result<(), GeneratorErrorV1> {
    let owners = rows.iter().map(&owner).collect::<Vec<_>>();
    let mut indices = (0..rows.len()).collect::<Vec<_>>();
    // This is the original stable enum-key ordering, independent of the new
    // adapter's wire-code function and the native implementation.
    indices.sort_by_key(|index| owners[*index]);
    let mut expected_frame = Vec::new();
    expected_frame.extend_from_slice(&1_u64.to_le_bytes());
    expected_frame.extend_from_slice(&(owners.len() as u64).to_le_bytes());
    for owner in &owners {
        expected_frame.extend_from_slice(&(-(*owner as i64)).to_le_bytes());
    }
    generator_order::order_with(rows, owner, |source, output, workspace| {
        assert_eq!(source, expected_frame);
        assert_eq!(
            (output.len(), workspace.len()),
            (16 + 8 * indices.len(), 8 * indices.len())
        );
        output[..8].copy_from_slice(&1_u64.to_le_bytes());
        output[8..16].copy_from_slice(&(indices.len() as u64).to_le_bytes());
        for (destination, index) in indices.iter().enumerate() {
            output[16 + 8 * destination..24 + 8 * destination]
                .copy_from_slice(&(*index as u64).to_le_bytes());
        }
        Ok(u32::try_from(output.len()).expect("bounded reply length"))
    })
}

#[test]
fn generator_order_keeps_all_tags_stable_ties_and_complete_payloads() {
    for left_owner in OWNERS {
        for right_owner in OWNERS {
            let mut rows = vec![
                payload_batch(left_owner, /*ordinal*/ 0),
                payload_batch(right_owner, /*ordinal*/ 1),
            ];
            let mut expected = rows.clone();
            expected.sort_by_key(|row| row.receipt.generator);
            codec_order(&mut rows, |row| row.receipt.generator).expect("complete pair reply");
            assert_eq!(rows, expected);
        }
    }
    let original = OWNERS
        .into_iter()
        .enumerate()
        .map(|(index, owner)| payload_batch(owner, index as u64))
        .collect::<Vec<_>>();
    for offset in 0..OWNERS.len() {
        let mut rows = original.clone();
        rows.rotate_left(offset);
        rows.reverse();
        let mut expected = rows.clone();
        expected.sort_by_key(|row| row.receipt.generator);
        let original_rows = rows.clone();
        let mut receipts = rows.iter().map(|row| &row.receipt).collect::<Vec<_>>();
        codec_order(&mut receipts, |receipt| receipt.generator).expect("complete receipt reply");
        assert_eq!(
            receipts,
            expected.iter().map(|row| &row.receipt).collect::<Vec<_>>()
        );
        assert_eq!(rows, original_rows);
        codec_order(&mut rows, |row| row.receipt.generator).expect("complete batch reply");
        assert_eq!(rows, expected);
    }
    let mut cycle = vec![
        payload_batch(
            RetrievalGeneratorOwnerV1::CognitiveEntity,
            /*ordinal*/ 1,
        ),
        payload_batch(
            RetrievalGeneratorOwnerV1::KnowledgeGraphCausal,
            /*ordinal*/ 5,
        ),
        payload_batch(
            RetrievalGeneratorOwnerV1::CognitiveLexical,
            /*ordinal*/ 0,
        ),
    ];
    let expected = vec![cycle[2].clone(), cycle[0].clone(), cycle[1].clone()];
    codec_order(&mut cycle, |row| row.receipt.generator).expect("three-cycle reply");
    assert_eq!(cycle, expected);
    let mut tied = (0..8)
        .map(|ordinal| payload_batch(OWNERS[0], ordinal))
        .collect::<Vec<_>>();
    let before = tied.clone();
    codec_order(&mut tied, |row| row.receipt.generator).expect("stable ties");
    assert_eq!(tied, before);
    let mut empty: Vec<RetrievalGeneratorBatchV1> = Vec::new();
    codec_order(&mut empty, |row| row.receipt.generator).expect("empty private transport");
    assert!(empty.is_empty());
}

#[test]
fn generator_order_rejects_late_replies_before_moving_batches_or_receipts() {
    let original = (0..8)
        .map(|ordinal| payload_batch(OWNERS[0], ordinal))
        .collect::<Vec<_>>();
    for (written, version, count, penultimate, last) in [
        (0_u32, 1_u64, 8_u64, 6_u64, 7_u64),
        (79, 1, 8, 6, 7),
        (81, 1, 8, 6, 7),
        (u32::MAX, 1, 8, 6, 7),
        (u32::MAX - 1, 1, 8, 6, 7),
        (80, 0, 8, 6, 7),
        (80, 2, 8, 6, 7),
        (80, 1, 7, 6, 7),
        (80, 1, 9, 6, 7),
        (80, 1, 8, 6, 6),
        (80, 1, 8, 6, 8),
        (80, 1, 8, 7, 6),
    ] {
        let reply = |_source: &[u8], output: &mut [u8], workspace: &mut [u8]| {
            assert_eq!((output.len(), workspace.len()), (80, 64));
            output[..8].copy_from_slice(&version.to_le_bytes());
            output[8..16].copy_from_slice(&count.to_le_bytes());
            for (destination, index) in [0_u64, 1, 2, 3, 4, 5, penultimate, last]
                .into_iter()
                .enumerate()
            {
                output[16 + 8 * destination..24 + 8 * destination]
                    .copy_from_slice(&index.to_le_bytes());
            }
            Ok(written)
        };
        let mut rows = original.clone();
        assert_eq!(
            generator_order::order_with(&mut rows, |row| row.receipt.generator, reply),
            Err(GeneratorErrorV1::Recall(RecallErrorV1::NativeBoundary))
        );
        assert_eq!(rows, original);
        let mut receipts = original.iter().map(|row| &row.receipt).collect::<Vec<_>>();
        let before = receipts.clone();
        assert_eq!(
            generator_order::order_with(&mut receipts, |receipt| receipt.generator, reply),
            Err(GeneratorErrorV1::Recall(RecallErrorV1::NativeBoundary))
        );
        assert_eq!(receipts, before);
    }
    for failure in [RecallErrorV1::Arithmetic, RecallErrorV1::NativeBoundary] {
        let mut rows = original.clone();
        assert_eq!(
            generator_order::order_with(
                &mut rows,
                |row| row.receipt.generator,
                |_, _, _| Err(failure.clone())
            ),
            Err(GeneratorErrorV1::Recall(failure))
        );
        assert_eq!(rows, original);
    }
    let mut oversized = vec![original[0].clone(); MAX_RETRIEVAL_GENERATORS + 1];
    let before = oversized.clone();
    let calls = Cell::new(/*value*/ 0);
    assert_eq!(
        generator_order::order_with(
            &mut oversized,
            |row| row.receipt.generator,
            |_, _, _| {
                calls.set(calls.get() + 1);
                Ok(0)
            }
        ),
        Err(GeneratorErrorV1::Recall(RecallErrorV1::Arithmetic))
    );
    assert_eq!(calls.get(), 0);
    assert_eq!(oversized, before);
}

#[test]
fn generator_canonicalization_preserves_original_error_order_and_wide_private_digest() {
    let lexical = payload_batch(OWNERS[0], /*ordinal*/ 0);
    let entity = payload_batch(OWNERS[1], /*ordinal*/ 1);
    for count in [0, MAX_RETRIEVAL_GENERATORS + 1] {
        let batches = vec![lexical.clone(); count];
        let calls = Cell::new(/*value*/ 0);
        assert_eq!(
            GeneratedCandidateInputV1::new_with_order(batches.clone(), |_| {
                calls.set(calls.get() + 1);
                Err(GeneratorErrorV1::Recall(RecallErrorV1::Arithmetic))
            }),
            Err(GeneratorErrorV1::InvalidGeneratorCount)
        );
        assert_eq!(calls.get(), 0);
        assert_eq!(
            GeneratedCandidateInputV1::new(batches.clone()),
            original_input(batches)
        );
    }
    let mut invalid_candidate = lexical.clone();
    invalid_candidate.candidates[0].channel_rank = 0;
    let mut invalid_vector = entity.clone();
    invalid_vector.receipt.generation_vector_digest = Digest32::ZERO;
    let mut invalid_owner = lexical.clone();
    invalid_owner.receipt.owner_generation_digest = Digest32::ZERO;
    let mut invalid_same_vector = lexical.clone();
    invalid_same_vector.receipt.generation_vector_digest = Digest32::ZERO;
    for (batches, expected) in [
        (
            vec![invalid_vector, invalid_candidate.clone()],
            GeneratorErrorV1::EmptyDigest("generator_vector"),
        ),
        (
            vec![entity.clone(), invalid_candidate],
            GeneratorErrorV1::ZeroChannelRank,
        ),
        (
            vec![invalid_owner.clone(), invalid_same_vector.clone()],
            GeneratorErrorV1::EmptyDigest("generator_owner_generation"),
        ),
        (
            vec![invalid_same_vector, invalid_owner.clone()],
            GeneratorErrorV1::EmptyDigest("generator_vector"),
        ),
        (
            vec![lexical.clone(), invalid_owner],
            GeneratorErrorV1::EmptyDigest("generator_owner_generation"),
        ),
        (
            vec![lexical.clone(), lexical.clone()],
            GeneratorErrorV1::DuplicateGenerator(OWNERS[0]),
        ),
    ] {
        let before = batches.clone();
        assert_eq!(original_input(batches.clone()), Err(expected.clone()));
        assert_eq!(
            GeneratedCandidateInputV1::new(batches.clone()),
            Err(expected.clone())
        );
        assert_eq!(
            GeneratedCandidateInputV1::new_with_order(batches.clone(), |rows| {
                codec_order(rows, |row| row.receipt.generator)
            }),
            Err(expected)
        );
        assert_eq!(batches, before);
        assert_eq!(
            completeness_digest_with_order(&batches, |rows| {
                codec_order(rows, |row| row.generator)
            }),
            original_completeness_digest(&batches)
        );
    }
    let invalid = vec![{
        let mut row = lexical.clone();
        row.receipt.generation_vector_digest = Digest32::ZERO;
        row
    }];
    assert_eq!(
        GeneratedCandidateInputV1::new_with_order(invalid.clone(), |_| {
            Err(GeneratorErrorV1::Recall(RecallErrorV1::Arithmetic))
        }),
        Err(GeneratorErrorV1::Recall(RecallErrorV1::Arithmetic))
    );
    assert_eq!(
        completeness_digest_with_order(&invalid, |_| {
            Err(GeneratorErrorV1::Recall(RecallErrorV1::Arithmetic))
        }),
        Err(GeneratorErrorV1::Recall(RecallErrorV1::Arithmetic))
    );
    let canonical = original_input(vec![entity, lexical.clone()]).expect("original complete input");
    let mut noncanonical = canonical.clone();
    noncanonical.batches.reverse();
    assert_eq!(
        noncanonical.validate(),
        Err(GeneratorErrorV1::NonCanonicalGeneratorOrder)
    );
    assert_eq!(noncanonical.validate(), original_validate(&noncanonical));
    let mut late = canonical;
    late.source_completeness_digest = Digest32::ZERO;
    assert_eq!(
        late.validate(),
        Err(GeneratorErrorV1::DigestMismatch("source_completeness"))
    );
    assert_eq!(late.validate(), original_validate(&late));
    assert_eq!(completeness_digest(&[]), original_completeness_digest(&[]));
    assert!(completeness_digest(&[]).is_ok());
    let wide = vec![lexical; MAX_RETRIEVAL_GENERATORS + 1];
    assert_eq!(
        completeness_digest(&wide),
        Err(GeneratorErrorV1::DuplicateGenerator(OWNERS[0]))
    );
    assert_eq!(
        completeness_digest(&wide),
        original_completeness_digest(&wide)
    );
    assert_eq!(
        completeness_digest_with_order(&wide, |rows| codec_order(rows, |row| row.generator)),
        Err(GeneratorErrorV1::Recall(RecallErrorV1::Arithmetic))
    );
}

#[test]
fn generator_order_preserves_complete_public_consumers_at_zero_one_and_candidate_limit() {
    let cue = cue();
    let policy = RetrievalPolicyV1 {
        policy_id: id("policy:all-generators"),
        channel_weights: OWNERS
            .into_iter()
            .map(|owner| RetrievalChannelWeightV1 {
                channel: owner.channel(),
                weight: FixedQ32::ONE,
                maximum_candidates: 64,
            })
            .collect(),
        maximum_results: 16,
        minimum_total_score: FixedQ32::from_raw(/*raw*/ 1),
        maximum_ood: ProbabilityQ32::ONE,
        minimum_distinct_channels: 1,
        abstain_on_contradiction: true,
    };
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("generator-order-engram"),
        [
            EngramPopulationV1::SemanticConcept,
            EngramPopulationV1::EpisodicBinding,
        ]
        .into_iter()
        .enumerate()
        .map(|(index, population)| EngramNodeV1 {
            node_id: id(&format!("generator-node:{index}")),
            population,
            support: vec![EngramSupportV1 {
                record_id: record(index as u64 + 1).record_id,
                record_revision: revision(/*value*/ 1),
            }],
            threshold: FixedQ32::ZERO,
            confidence: ProbabilityQ32::ONE,
            generation_vector_digest: cue.snapshot_key.vector_digest,
        })
        .collect(),
        Vec::new(),
    )
    .expect("complete real snapshot");
    let dynamics = EngramDynamicsPolicyV1::product_default().expect("original dynamics");
    let context_before = (
        cue.clone(),
        policy.clone(),
        snapshot.clone(),
        dynamics.clone(),
    );
    for count in [0, 1, MAX_GENERATION_BOUND_CANDIDATES] {
        let mut batches = OWNERS
            .into_iter()
            .enumerate()
            .map(|(owner_index, owner)| {
                let rows = (0..count)
                    .filter(|index| index % OWNERS.len() == owner_index)
                    .enumerate()
                    .map(|(rank, index)| {
                        candidate(
                            record(index as u64 + 1),
                            owner.channel(),
                            rank as u32 + 1,
                            &format!("complete-source:{index}"),
                        )
                    })
                    .collect();
                batch(
                    owner,
                    rows,
                    if owner_index % 2 == 0 {
                        RetrievalSourceCompletenessV1::Exhausted
                    } else {
                        RetrievalSourceCompletenessV1::LimitReached
                    },
                )
            })
            .collect::<Vec<_>>();
        batches.reverse();
        let before = batches.clone();
        let expected = original_input(batches.clone()).expect("frozen original constructor");
        let actual = GeneratedCandidateInputV1::new(batches.clone()).expect("public constructor");
        assert_eq!(actual, expected);
        let injected = GeneratedCandidateInputV1::new_with_order(batches.clone(), |rows| {
            codec_order(rows, |row| row.receipt.generator)
        })
        .expect("actual constructor with exact transport");
        assert_eq!(injected, expected);
        assert_eq!(
            completeness_digest_with_order(&batches, |rows| {
                codec_order(rows, |row| row.generator)
            }),
            original_completeness_digest(&batches)
        );
        let expected_union = build_candidate_union_from_generated(&cue, &policy, &expected)
            .expect("original-input union");
        let actual_union = build_candidate_union_from_generated(&cue, &policy, &actual)
            .expect("actual-input union");
        assert_eq!(actual_union, expected_union);
        assert_eq!(actual_union.union.entries.len(), count);
        let expected_recall =
            recall_generated(&cue, &policy, &expected).expect("original-input recall");
        let actual_recall = recall_generated(&cue, &policy, &actual).expect("actual-input recall");
        assert_eq!(actual_recall, expected_recall);
        assert_eq!(
            observe_retrieval_assignment(&cue, &policy, &actual, &actual_recall)
                .expect("actual assignment"),
            observe_retrieval_assignment(&cue, &policy, &expected, &expected_recall)
                .expect("original-input assignment"),
        );
        let expected_engram =
            recall_generated_with_engram(&cue, &policy, &expected, &snapshot, &dynamics)
                .expect("original-input engram recall");
        let actual_engram =
            recall_generated_with_engram(&cue, &policy, &actual, &snapshot, &dynamics)
                .expect("actual-input engram recall");
        assert_eq!(actual_engram, expected_engram);
        assert_eq!(
            observe_retrieval_assignment(&cue, &policy, &actual, &actual_engram)
                .expect("actual engram assignment"),
            observe_retrieval_assignment(&cue, &policy, &expected, &expected_engram)
                .expect("original-input engram assignment"),
        );
        assert_eq!(batches, before);
    }
    assert_eq!((cue, policy, snapshot, dynamics), context_before);
}

// Frozen complete 69f6dfda generator algorithms; only names and receiver form change.
fn original_input(
    mut batches: Vec<RetrievalGeneratorBatchV1>,
) -> Result<GeneratedCandidateInputV1, GeneratorErrorV1> {
    if batches.is_empty() || batches.len() > MAX_RETRIEVAL_GENERATORS {
        return Err(GeneratorErrorV1::InvalidGeneratorCount);
    }
    batches.sort_by_key(|batch| batch.receipt.generator);
    let source_completeness_digest = original_completeness_digest(&batches)?;
    let value = GeneratedCandidateInputV1 {
        batches,
        source_completeness_digest,
    };
    original_validate(&value)?;
    Ok(value)
}

fn original_validate(value: &GeneratedCandidateInputV1) -> Result<(), GeneratorErrorV1> {
    if value.batches.is_empty() || value.batches.len() > MAX_RETRIEVAL_GENERATORS {
        return Err(GeneratorErrorV1::InvalidGeneratorCount);
    }
    let mut generators = BTreeSet::new();
    let mut previous = None;
    let mut total_candidates = 0_usize;
    for batch in &value.batches {
        batch.validate()?;
        total_candidates = total_candidates
            .checked_add(batch.candidates.len())
            .ok_or(GeneratorErrorV1::CandidateLimitExceeded)?;
        if total_candidates > MAX_GENERATION_BOUND_CANDIDATES {
            return Err(GeneratorErrorV1::CandidateLimitExceeded);
        }
        if !generators.insert(batch.receipt.generator) {
            return Err(GeneratorErrorV1::DuplicateGenerator(
                batch.receipt.generator,
            ));
        }
        if previous.is_some_and(|value| value >= batch.receipt.generator) {
            return Err(GeneratorErrorV1::NonCanonicalGeneratorOrder);
        }
        previous = Some(batch.receipt.generator);
    }
    if value.source_completeness_digest != original_completeness_digest(&value.batches)? {
        return Err(GeneratorErrorV1::DigestMismatch("source_completeness"));
    }
    Ok(())
}

fn original_completeness_digest(
    batches: &[RetrievalGeneratorBatchV1],
) -> Result<Digest32, GeneratorErrorV1> {
    let mut receipts = batches
        .iter()
        .map(|batch| &batch.receipt)
        .collect::<Vec<_>>();
    receipts.sort_by_key(|receipt| receipt.generator);
    let mut bytes = Vec::new();
    bytes.extend_from_slice(SOURCE_COMPLETENESS_DOMAIN);
    push_len(&mut bytes, receipts.len());
    let mut seen = BTreeSet::new();
    for receipt in receipts {
        receipt.validate()?;
        if !seen.insert(receipt.generator) {
            return Err(GeneratorErrorV1::DuplicateGenerator(receipt.generator));
        }
        push_digest(&mut bytes, receipt.receipt_digest);
    }
    Ok(Digest32::of_bytes(&bytes))
}
