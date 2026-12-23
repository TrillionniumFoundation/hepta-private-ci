use super::*;
use pretty_assertions::assert_eq;

fn ordering_policy() -> RetrievalPolicyV1 {
    let mut value = policy();
    value.channel_weights = vec![RetrievalChannelWeightV1 {
        channel: RetrievalChannelV1::Lexical,
        weight: FixedQ32::ONE,
        maximum_candidates: MAX_GENERATION_BOUND_CANDIDATES as u32,
    }];
    value.minimum_distinct_channels = 1;
    value.minimum_total_score = FixedQ32::ZERO;
    value.maximum_ood = ProbabilityQ32::ONE;
    value.maximum_results = MAX_GENERATION_BOUND_RESULTS as u32;
    value
}

// This is the unchanged pre-migration comparator. The expected complete union
// is built independently from one valid, weight-one channel, not native output.
fn original_union(
    cue: &MemoryCueV1,
    policy: &RetrievalPolicyV1,
    candidates: &[RetrievalChannelCandidateV1],
) -> CandidateUnionV1 {
    let mut entries = candidates
        .iter()
        .map(|candidate| CandidateUnionEntryV1 {
            record: candidate.record.clone(),
            channels: vec![candidate.channel],
            weighted_score: candidate.normalized_score,
            maximum_ood: candidate.ood,
            support_digests: vec![candidate.support_digest],
            contradiction_evidence: candidate.contradiction_evidence.into_iter().collect(),
        })
        .collect::<Vec<_>>();
    entries.sort_by(|left, right| {
        right
            .weighted_score
            .cmp(&left.weighted_score)
            .then_with(|| left.record.record_id.cmp(&right.record.record_id))
            .then_with(|| left.record.revision.cmp(&right.record.revision))
    });
    let mut result = CandidateUnionV1 {
        cue_digest: cue.digest(),
        policy_digest: policy.digest(),
        generation_vector_digest: cue.snapshot_key.vector_digest,
        distinct_channels: u32::from(!entries.is_empty()),
        entries,
        omitted_by_channel_limits: 0,
        union_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    result.union_digest = result.compute_union_digest();
    result.validate().expect("independent original union is valid");
    result
}

#[test]
fn union_order_matches_original_at_empty_singleton_and_full_candidate_bound() {
    let cue = cue();
    let policy = ordering_policy();
    for count in [0, 1, 2, 31, 32, 127, 128, 511, 512] {
        let candidates = (0..count)
            .map(|index| {
                let mut value = candidate(
                    record(index as u64),
                    RetrievalChannelV1::Lexical,
                    (index + 1) as u32,
                );
                value.normalized_score = FixedQ32::from_raw(
                    [0, 1, 1_i64 << 31, FixedQ32::ONE.raw()][index % 4],
                );
                value
            })
            .collect::<Vec<_>>();
        let expected = original_union(&cue, &policy, &candidates);
        assert_eq!(
            build_candidate_union(&cue, &policy, candidates.clone()),
            Ok(expected.clone())
        );
        let mut reversed = candidates;
        reversed.reverse();
        assert_eq!(
            build_candidate_union(&cue, &policy, reversed),
            Ok(expected)
        );
    }
}

#[test]
fn union_order_preserves_prefix_ids_maximum_id_and_unsigned_revisions() {
    let cue = cue();
    let policy = ordering_policy();
    let maximum_id = "a".repeat(128);
    let identities = [
        ("memory:1", 2),
        ("memory:10", 1),
        ("memory:1", u64::MAX),
        ("memory:100", 1),
        ("memory:1", 1),
        (maximum_id.as_str(), 1),
    ];
    let candidates = identities
        .into_iter()
        .enumerate()
        .map(|(index, (name, number))| {
            let mut item = record(index as u64);
            item.record_id = id(name);
            item.revision = revision(number);
            item.predecessor_digest = (number > 1).then(|| digest("original-predecessor"));
            candidate(item, RetrievalChannelV1::Lexical, (index + 1) as u32)
        })
        .collect::<Vec<_>>();
    let expected = original_union(&cue, &policy, &candidates);
    assert_eq!(
        expected
            .entries
            .iter()
            .map(|entry| (entry.record.record_id.as_str(), entry.record.revision.get()))
            .collect::<Vec<_>>(),
        vec![
            (maximum_id.as_str(), 1),
            ("memory:1", 1),
            ("memory:1", 2),
            ("memory:1", u64::MAX),
            ("memory:10", 1),
            ("memory:100", 1),
        ]
    );
    for rotation in 0..candidates.len() {
        let mut rotated = candidates.clone();
        rotated.rotate_left(rotation);
        assert_eq!(
            build_candidate_union(&cue, &policy, rotated),
            Ok(expected.clone())
        );
    }
}

#[test]
fn union_order_moves_whole_entries_without_losing_evidence_or_authority() {
    let cue = cue();
    let policy = ordering_policy();
    let candidates = (0..32)
        .map(|index| {
            let mut value = candidate(
                record(index),
                RetrievalChannelV1::Lexical,
                (index + 1) as u32,
            );
            value.normalized_score = FixedQ32::from_raw((index % 3) as i64);
            value.ood = probability(index);
            value.contradiction_evidence = Some(ContradictionEvidenceV1 {
                proposition_digest: digest(&format!("order-proposition:{index}")),
                polarity: ContradictionPolarityV1::Supports,
            });
            value
        })
        .collect::<Vec<_>>();
    let expected = original_union(&cue, &policy, &candidates);
    let actual = build_candidate_union(&cue, &policy, candidates).expect("valid union");
    assert_eq!(actual, expected);
    assert_eq!(actual.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(actual.union_digest, expected.union_digest);
}

#[cfg(feature = "hia-native")]
#[test]
fn union_native_adapter_requires_original_unique_identity_order_and_bound() {
    use super::super::candidate_union_order_native;

    let candidates = vec![
        candidate(record(1), RetrievalChannelV1::Lexical, 1),
        candidate(record(2), RetrievalChannelV1::Lexical, 2),
    ];
    let expected = original_union(&cue(), &ordering_policy(), &candidates);
    assert_eq!(
        candidate_union_order_native::order(expected.entries.clone()),
        Ok(expected.entries.clone())
    );
    let mut reversed = expected.entries.clone();
    reversed.reverse();
    assert_eq!(
        candidate_union_order_native::order(reversed),
        Err(RecallErrorV1::NativeBoundary)
    );
    assert_eq!(
        candidate_union_order_native::order(vec![expected.entries[0].clone(); 2]),
        Err(RecallErrorV1::NativeBoundary)
    );
    assert_eq!(
        candidate_union_order_native::order(vec![
            expected.entries[0].clone();
            MAX_GENERATION_BOUND_CANDIDATES + 1
        ]),
        Err(RecallErrorV1::NativeBoundary)
    );
}
