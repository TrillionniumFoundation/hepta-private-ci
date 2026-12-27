use super::super::coverage;
use super::*;

use std::cell::Cell;

use crate::GeneratedCandidateInputV1;
use crate::GeneratedRecallV1;
use crate::RetrievalGeneratorBatchV1;
use crate::RetrievalGeneratorOwnerV1;
use crate::RetrievalGeneratorReceiptV1;
use crate::RetrievalSourceCompletenessV1;
use crate::recall_generated_with_engram;

// Independent raw expectation from the original ef04 usize/u128 ratio. No
// FixedQ32 operation, Probability constructor or new helper produces this value.
fn original_raw(numerator: usize, denominator: usize) -> Result<u64, EngramErrorV1> {
    if denominator == 0 {
        return Ok(0);
    }
    let numerator = u128::try_from(numerator).map_err(|_| EngramErrorV1::Arithmetic)?;
    let denominator = u128::try_from(denominator).map_err(|_| EngramErrorV1::Arithmetic)?;
    let raw = numerator
        .checked_mul(1_u128 << 32)
        .ok_or(EngramErrorV1::Arithmetic)?
        / denominator;
    let raw = u64::try_from(raw).map_err(|_| EngramErrorV1::Arithmetic)?;
    if raw > (1_u64 << 32) {
        return Err(EngramErrorV1::Arithmetic);
    }
    Ok(raw)
}

#[test]
fn bounded_coverage_matches_independent_raw_on_the_complete_count_square() {
    for denominator in 0..=MAX_GENERATION_BOUND_CANDIDATES {
        for numerator in 0..=MAX_GENERATION_BOUND_CANDIDATES {
            let expected = original_raw(numerator, denominator);
            assert_eq!(
                coverage::probability(numerator, denominator).map(ProbabilityQ32::raw),
                expected,
                "selected backend: {numerator}/{denominator}"
            );
            // In an ordinary build this exercises the same typed path using
            // FixedQ32's original Rust owner; it is not native qualification.
            assert_eq!(
                coverage::probability_with(numerator, denominator, coverage::typed_probability)
                    .map(ProbabilityQ32::raw),
                expected,
                "typed path: {numerator}/{denominator}"
            );
        }
    }
}

#[test]
fn zero_denominator_precedes_bounds_and_never_calls_the_backend() {
    for numerator in [0, 1, 512, 513, usize::MAX] {
        let calls = Cell::new(/*value*/ 0);
        let result = coverage::probability_with(numerator, /*denominator*/ 0, |_, _| {
            calls.set(calls.get() + 1);
            Err(EngramErrorV1::Arithmetic)
        });
        assert_eq!((result, calls.get()), (Ok(ProbabilityQ32::ZERO), 0));
        assert_eq!(
            coverage::probability(numerator, /*denominator*/ 0),
            Ok(ProbabilityQ32::ZERO)
        );
    }
}

#[test]
fn bounded_refusal_and_backend_failure_propagate_without_fallback() {
    for (numerator, denominator) in [(513, 512), (1, 513), (usize::MAX, usize::MAX)] {
        let calls = Cell::new(/*value*/ 0);
        let result = coverage::probability_with(numerator, denominator, |_, _| {
            calls.set(calls.get() + 1);
            Ok(ProbabilityQ32::ONE)
        });
        assert_eq!((result, calls.get()), (Err(EngramErrorV1::Arithmetic), 0));
        assert_eq!(
            coverage::probability(numerator, denominator),
            Err(EngramErrorV1::Arithmetic)
        );
    }
    let calls = Cell::new(/*value*/ 0);
    let result = coverage::probability_with(/*numerator*/ 2, /*denominator*/ 3, |n, d| {
        calls.set(calls.get() + 1);
        assert_eq!((n, d), (2, 3));
        Err(EngramErrorV1::Arithmetic)
    });
    assert_eq!((result, calls.get()), (Err(EngramErrorV1::Arithmetic), 1));
}

#[test]
fn original_wide_ratio_retains_its_usize_domain_and_quantization() {
    let maximum = usize::MAX;
    for (numerator, denominator) in [
        (maximum, 0),
        (maximum, maximum),
        (maximum, maximum - 1),
        (maximum, 1),
        (maximum / 2, maximum),
        (513, 513),
    ] {
        assert_eq!(
            ratio_probability(numerator, denominator).map(ProbabilityQ32::raw),
            original_raw(numerator, denominator),
            "original wide ratio: {numerator}/{denominator}"
        );
    }
    assert_eq!(
        ratio_probability(maximum, maximum).map(ProbabilityQ32::raw),
        Ok(1_u64 << 32)
    );
    if usize::BITS == 64 {
        // This is a successful original n>d case, not a probability overflow.
        assert_eq!(
            ratio_probability(maximum, maximum - 1).map(ProbabilityQ32::raw),
            Ok(1_u64 << 32)
        );
    }
}

struct CoverageFixture {
    cue: MemoryCueV1,
    retrieval: RetrievalPolicyV1,
    candidates: Vec<RetrievalChannelCandidateV1>,
    snapshot: EngramSnapshotV1,
    dynamics: EngramDynamicsPolicyV1,
}

fn coverage_fixture(selected: usize, candidates: usize) -> CoverageFixture {
    let cue = cue();
    let retrieval = retrieval_policy(/*maximum_results*/ 16);
    let candidates = (1..=candidates)
        .map(|number| {
            candidate(
                u64::try_from(number).expect("bounded candidate number"),
                FixedQ32::ONE.raw(),
            )
        })
        .collect::<Vec<_>>();
    let mut supports = (1..=selected)
        .map(|number| support(u64::try_from(number).expect("bounded support number")))
        .collect::<Vec<_>>();
    if selected < MAX_GENERATION_BOUND_CANDIDATES {
        supports.push(support(/*number*/ 513));
    }
    supports.sort();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("coverage-engram-generation"),
        vec![node(
            "node:coverage",
            EngramPopulationV1::SemanticConcept,
            supports,
            FixedQ32::ZERO,
        )],
        Vec::new(),
    )
    .expect("coverage snapshot");
    let mut dynamics = EngramDynamicsPolicyV1::product_default().expect("dynamics");
    dynamics.maximum_settling_steps = 1;
    dynamics.leak = FixedQ32::ZERO;
    dynamics.lateral_inhibition = FixedQ32::ZERO;
    dynamics.minimum_activation = FixedQ32::ZERO;
    CoverageFixture {
        cue,
        retrieval,
        candidates,
        snapshot,
        dynamics,
    }
}

#[test]
fn coverage_preserves_complete_original_receipts_and_packets() {
    for (selected, count) in [
        (0, 0),
        (0, 3),
        (1, 1),
        (1, 3),
        (2, 3),
        (511, 512),
        (512, 512),
    ] {
        let fixture = coverage_fixture(selected, count);
        let union =
            build_candidate_union(&fixture.cue, &fixture.retrieval, fixture.candidates.clone())
                .expect("coverage union");
        let expected_receipt =
            reference::settle_engram(&fixture.cue, &union, &fixture.snapshot, &fixture.dynamics)
                .expect("original settling succeeds");
        let receipt = settle_engram(&fixture.cue, &union, &fixture.snapshot, &fixture.dynamics)
            .expect("current settling succeeds");
        assert_eq!(
            receipt.coverage.raw(),
            original_raw(selected, count).expect("independent coverage")
        );
        let expected_packet = reference::recall_with_engram(
            &fixture.cue,
            &fixture.retrieval,
            fixture.candidates.clone(),
            &fixture.snapshot,
            &fixture.dynamics,
        )
        .expect("original recall succeeds");
        let packet = recall_with_engram(
            &fixture.cue,
            &fixture.retrieval,
            fixture.candidates,
            &fixture.snapshot,
            &fixture.dynamics,
        )
        .expect("current recall succeeds");
        assert_eq!((receipt, packet), (expected_receipt, expected_packet));
    }
}

#[test]
fn coverage_preserves_the_complete_generated_recall() {
    for (selected, count) in [(0, 0), (0, 3), (1, 3), (2, 3), (511, 512), (512, 512)] {
        let fixture = coverage_fixture(selected, count);
        let generator = RetrievalGeneratorReceiptV1::new(
            RetrievalGeneratorOwnerV1::CognitiveLexical,
            fixture.cue.snapshot_key.vector_digest,
            digest("coverage-owner-generation"),
            u32::try_from(count).expect("bounded candidate count"),
            RetrievalSourceCompletenessV1::Exhausted,
        )
        .expect("generator receipt");
        let input = GeneratedCandidateInputV1::new(vec![RetrievalGeneratorBatchV1 {
            receipt: generator,
            candidates: fixture.candidates.clone(),
        }])
        .expect("generated candidate input");
        let packet = reference::recall_with_engram(
            &fixture.cue,
            &fixture.retrieval,
            input
                .flattened_candidates()
                .expect("original generated candidate normalization"),
            &fixture.snapshot,
            &fixture.dynamics,
        )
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
        let actual = recall_generated_with_engram(
            &fixture.cue,
            &fixture.retrieval,
            &input,
            &fixture.snapshot,
            &fixture.dynamics,
        )
        .expect("generated recall succeeds");
        assert_eq!(actual, expected);
    }
}

#[test]
fn receipt_validation_preserves_errors_before_and_after_coverage() {
    let fixture = coverage_fixture(/*selected*/ 2, /*candidates*/ 3);
    let union =
        build_candidate_union(&fixture.cue, &fixture.retrieval, fixture.candidates).expect("union");
    let receipt =
        reference::settle_engram(&fixture.cue, &union, &fixture.snapshot, &fixture.dynamics)
            .expect("original receipt");
    let mut cases = Vec::new();
    let mut wrong = receipt.clone();
    wrong.generation_vector_digest = Digest32::ZERO;
    wrong.coverage = ProbabilityQ32::ZERO;
    cases.push((
        wrong,
        EngramErrorV1::EmptyDigest("engram_generation_vector"),
    ));
    let mut wrong = receipt.clone();
    wrong.resources.candidate_records = 513;
    wrong.coverage = ProbabilityQ32::ZERO;
    cases.push((wrong, EngramErrorV1::PolicyBoundExceeded));
    let mut wrong = receipt.clone();
    wrong.resources.receipt_digest = Digest32::ZERO;
    wrong.coverage = ProbabilityQ32::ZERO;
    cases.push((wrong, EngramErrorV1::DigestMismatch("engram_resource")));
    let mut wrong = receipt.clone();
    wrong.resources.candidate_records = 1;
    wrong.resources.receipt_digest = wrong.resources.compute_digest();
    wrong.coverage = ProbabilityQ32::ZERO;
    cases.push((wrong, EngramErrorV1::NonCanonical("engram_resources")));
    let mut wrong = receipt.clone();
    wrong.coverage = ProbabilityQ32::ZERO;
    wrong.confidence = ProbabilityQ32::ZERO;
    wrong.receipt_digest = Digest32::ZERO;
    cases.push((wrong, EngramErrorV1::NonCanonical("engram_coverage")));
    let mut wrong = receipt.clone();
    wrong.confidence = ProbabilityQ32::ZERO;
    wrong.receipt_digest = Digest32::ZERO;
    cases.push((wrong, EngramErrorV1::NonCanonical("engram_confidence")));
    let mut wrong = receipt;
    wrong.receipt_digest = Digest32::ZERO;
    cases.push((wrong, EngramErrorV1::DigestMismatch("engram_recall")));
    for (value, error) in cases {
        assert_eq!(value.validate(), Err(error.clone()));
        assert_eq!(value.flat_validate(), Err(error));
    }
}

#[test]
fn settling_rejects_the_original_bad_union_before_snapshot_and_policy() {
    let fixture = coverage_fixture(/*selected*/ 1, /*candidates*/ 1);
    let mut union =
        build_candidate_union(&fixture.cue, &fixture.retrieval, fixture.candidates).expect("union");
    union.omitted_by_channel_limits = 513;
    let mut snapshot = fixture.snapshot;
    snapshot.snapshot_digest = Digest32::ZERO;
    let mut dynamics = fixture.dynamics;
    dynamics.maximum_settling_steps = 0;
    let expected = Err(EngramErrorV1::Recall(RecallErrorV1::CandidateLimitExceeded));
    assert_eq!(
        settle_engram(&fixture.cue, &union, &snapshot, &dynamics),
        expected
    );
    assert_eq!(
        reference::settle_engram(&fixture.cue, &union, &snapshot, &dynamics),
        expected
    );
}

#[test]
fn coverage_fixed_division_matches_original_for_every_bounded_count_pair() {
    for numerator in 0..=MAX_GENERATION_BOUND_CANDIDATES {
        for denominator in 0..=MAX_GENERATION_BOUND_CANDIDATES {
            assert_eq!(
                coverage::probability(numerator, denominator),
                ratio_probability(numerator, denominator),
                "numerator={numerator}, denominator={denominator}"
            );
        }
    }
}

#[test]
fn coverage_counts_keep_original_owner_errors_before_arithmetic() {
    for count in [MAX_GENERATION_BOUND_CANDIDATES + 1, usize::MAX] {
        assert_eq!(coverage::probability(count, 0), Ok(ProbabilityQ32::ZERO));
        assert_eq!(
            coverage::probability(0, count),
            Err(EngramErrorV1::Arithmetic)
        );
        assert_eq!(ratio_probability(count, 0), Ok(ProbabilityQ32::ZERO));
    }
    let cue = cue();
    let policy = retrieval_policy(1);
    let mut union = build_candidate_union(&cue, &policy, vec![candidate(1, FixedQ32::ONE.raw())])
        .expect("union");
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("coverage-guard"),
        vec![node(
            "node:guard",
            EngramPopulationV1::SemanticConcept,
            vec![support(1)],
            FixedQ32::ZERO,
        )],
        Vec::new(),
    )
    .expect("snapshot");
    let dynamics = EngramDynamicsPolicyV1::product_default().expect("dynamics");
    let receipt = settle_engram(&cue, &union, &snapshot, &dynamics).expect("receipt");
    union.entries = vec![union.entries[0].clone(); MAX_GENERATION_BOUND_CANDIDATES + 1];
    union.union_digest = union.compute_union_digest();
    assert_eq!(
        settle_engram(&cue, &union, &snapshot, &dynamics),
        Err(EngramErrorV1::Recall(RecallErrorV1::CandidateLimitExceeded))
    );
    let mut wrong_denominator = receipt.clone();
    wrong_denominator.resources.candidate_records =
        u32::try_from(MAX_GENERATION_BOUND_CANDIDATES + 1).expect("bounded count");
    wrong_denominator.resources.receipt_digest = wrong_denominator.resources.compute_digest();
    wrong_denominator.receipt_digest = wrong_denominator.compute_receipt_digest();
    assert_eq!(
        wrong_denominator.validate(),
        Err(EngramErrorV1::PolicyBoundExceeded)
    );
    let mut wrong_numerator = receipt;
    wrong_numerator.selected_support = vec![support(1); MAX_GENERATION_BOUND_CANDIDATES + 1];
    wrong_numerator.receipt_digest = wrong_numerator.compute_receipt_digest();
    assert_eq!(
        wrong_numerator.validate(),
        Err(EngramErrorV1::PolicyBoundExceeded)
    );
}

#[test]
fn coverage_ratio_preserves_real_settling_and_complete_recall_packets() {
    let cue = cue();
    let policy = retrieval_policy(3);
    let mut dynamics = EngramDynamicsPolicyV1::product_default().expect("dynamics");
    dynamics.leak = FixedQ32::ZERO;
    dynamics.lateral_inhibition = FixedQ32::ZERO;
    for count in [0, 1, 2, 3, 7, 31, 64, 65, 127, 128, 511, 512] {
        let candidates = (1..=count)
            .map(|number| candidate(number, FixedQ32::ONE.raw() / 2))
            .collect::<Vec<_>>();
        let union = build_candidate_union(&cue, &policy, candidates.clone()).expect("union");
        let selected_counts = [0, 1_u64.min(count), count / 2, count]
            .into_iter()
            .collect::<BTreeSet<_>>();
        for selected in selected_counts {
            let mut supports = (1..=selected).map(support).collect::<Vec<_>>();
            supports.sort();
            let nodes = if selected == 0 {
                Vec::new()
            } else {
                vec![node(
                    "node:coverage",
                    EngramPopulationV1::SemanticConcept,
                    supports.clone(),
                    FixedQ32::ZERO,
                )]
            };
            let snapshot = EngramSnapshotV1::new(
                cue.snapshot_key.vector_digest,
                digest("coverage-generation"),
                nodes,
                Vec::new(),
            )
            .expect("snapshot");
            let expected_coverage = ratio_probability(
                usize::try_from(selected).expect("bounded selected count"),
                usize::try_from(count).expect("bounded candidate count"),
            )
            .expect("valid coverage");
            let actual = settle_engram(&cue, &union, &snapshot, &dynamics).expect("settle");
            let mut expected =
                reference::settle_engram(&cue, &union, &snapshot, &dynamics).expect("reference");
            expected.coverage = expected_coverage;
            expected.receipt_digest = expected.compute_receipt_digest();
            assert_eq!(actual, expected);
            assert_eq!(actual.selected_support, supports);
            assert_eq!(actual.validate(), Ok(()));
            assert_eq!(actual.authority, AuthorityPosture::DENY_ALL);

            let packet =
                recall_with_engram(&cue, &policy, candidates.clone(), &snapshot, &dynamics)
                    .expect("real recall");
            let mut expected_packet = reference::recall_with_engram(
                &cue,
                &policy,
                candidates.clone(),
                &snapshot,
                &dynamics,
            )
            .expect("reference recall");
            let expected_engram = expected_packet.engram.as_mut().expect("engram");
            expected_engram.coverage = expected_coverage;
            expected_engram.receipt_digest = expected_engram.compute_receipt_digest();
            expected_packet.packet_digest = expected_packet.compute_packet_digest();
            assert_eq!(packet, expected_packet);
            assert_eq!(packet.validate(), Ok(()));
            assert_eq!(packet.authority, AuthorityPosture::DENY_ALL);

            let mut tampered = actual;
            let wrong_raw = if expected_coverage == ProbabilityQ32::ONE {
                expected_coverage.raw() - 1
            } else {
                expected_coverage.raw() + 1
            };
            tampered.coverage = ProbabilityQ32::from_raw(wrong_raw).expect("in range");
            tampered.receipt_digest = tampered.compute_receipt_digest();
            assert_eq!(
                tampered.validate(),
                Err(EngramErrorV1::NonCanonical("engram_coverage"))
            );
        }
    }
}
