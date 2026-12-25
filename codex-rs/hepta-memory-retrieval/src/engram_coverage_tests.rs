use super::*;
use pretty_assertions::assert_eq;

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
        assert_eq!(
            coverage::probability(count, 0),
            Err(EngramErrorV1::Arithmetic)
        );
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
