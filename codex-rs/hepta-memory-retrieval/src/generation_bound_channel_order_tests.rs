//! Original-comparator transport and complete public-consumer regressions.
//! Injected replies exercise the real codec but do not qualify native code.

use std::cell::Cell;

use super::*;

const CHANNELS: [RetrievalChannelV1; 8] = [
    RetrievalChannelV1::Lexical,
    RetrievalChannelV1::Vector,
    RetrievalChannelV1::Entity,
    RetrievalChannelV1::Temporal,
    RetrievalChannelV1::Causal,
    RetrievalChannelV1::Procedural,
    RetrievalChannelV1::ContradictionSupport,
    RetrievalChannelV1::Graph,
];

fn records_for(
    candidates: &[RetrievalChannelCandidateV1],
) -> BTreeMap<(StableId, Revision), Digest32> {
    candidates
        .iter()
        .map(|candidate| {
            (
                (
                    candidate.record.record_id.clone(),
                    candidate.record.revision,
                ),
                candidate.record.record_digest(),
            )
        })
        .collect()
}

fn original_indices(candidates: &[RetrievalChannelCandidateV1]) -> Vec<usize> {
    let mut indices = (0..candidates.len()).collect::<Vec<_>>();
    indices.sort_by(|&left, &right| {
        let left = &candidates[left];
        let right = &candidates[right];
        left.channel
            .cmp(&right.channel)
            .then_with(|| left.channel_rank.cmp(&right.channel_rank))
            .then_with(|| left.record.record_id.cmp(&right.record.record_id))
            .then_with(|| left.record.revision.cmp(&right.record.revision))
    });
    indices
}

fn transport(
    candidates: &mut [RetrievalChannelCandidateV1],
    records: &BTreeMap<(StableId, Revision), Digest32>,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, RecallErrorV1>,
) -> Result<(), RecallErrorV1> {
    channel_order::order_with(candidates, records, |rows| {
        order_native::order_admitted_scores_with(rows, |row| row.0, invoke)
    })
}

fn write_reply(output: &mut [u8], indices: &[usize]) -> Result<u32, RecallErrorV1> {
    output[..8].copy_from_slice(&1_u64.to_le_bytes());
    output[8..16].copy_from_slice(&(indices.len() as u64).to_le_bytes());
    for (bytes, index) in output[16..].chunks_exact_mut(/*chunk_size*/ 8).zip(indices) {
        bytes.copy_from_slice(&(*index as u64).to_le_bytes());
    }
    u32::try_from(output.len()).map_err(|_| RecallErrorV1::Arithmetic)
}

fn codec_order(
    candidates: &mut [RetrievalChannelCandidateV1],
    records: &BTreeMap<(StableId, Revision), Digest32>,
) -> Result<(), RecallErrorV1> {
    let indices = original_indices(candidates);
    transport(candidates, records, |source, output, workspace| {
        assert_eq!(&source[..8], &1_u64.to_le_bytes());
        assert_eq!(&source[8..16], &(indices.len() as u64).to_le_bytes());
        assert_eq!(source.len(), 16 + 8 * indices.len());
        assert_eq!(output.len(), source.len());
        assert_eq!(workspace.len(), 8 * indices.len());
        write_reply(output, &indices)
    })
}

fn all_channel_policy() -> RetrievalPolicyV1 {
    let mut policy = policy();
    policy.channel_weights = CHANNELS
        .into_iter()
        .map(|channel| RetrievalChannelWeightV1 {
            channel,
            weight: match channel {
                RetrievalChannelV1::Temporal => FixedQ32::ZERO,
                RetrievalChannelV1::Vector | RetrievalChannelV1::Entity => {
                    FixedQ32::from_raw(1_i64 << 31)
                }
                _ => FixedQ32::ONE,
            },
            maximum_candidates: 16,
        })
        .collect();
    policy.minimum_distinct_channels = 1;
    policy.minimum_total_score = FixedQ32::ZERO;
    policy.maximum_results = MAX_GENERATION_BOUND_RESULTS as u32;
    policy.maximum_ood = ProbabilityQ32::ONE;
    policy
}

#[test]
fn channel_order_keeps_all_channels_full_rank_identity_and_stable_payload_ties()
-> Result<(), RecallErrorV1> {
    let mut matrix = Vec::new();
    for channel in CHANNELS {
        for rank in [1, 2, u32::MAX - 1, u32::MAX] {
            for identity in 0..16_u64 {
                let mut value = record(identity / 2);
                value.record_id = id(&format!("{:0128}", identity / 2));
                value.revision = revision(if identity % 2 == 0 { 1 } else { u64::MAX });
                if value.revision.get() > 1 {
                    value.predecessor_digest = Some(digest("previous-revision"));
                }
                matrix.push(candidate(value, channel, rank));
            }
        }
    }
    matrix.reverse();
    matrix.rotate_left(/*mid*/ 173);
    let full_rank = (0..MAX_GENERATION_BOUND_CANDIDATES)
        .rev()
        .map(|number| candidate(record(number as u64), RetrievalChannelV1::Graph, u32::MAX))
        .collect::<Vec<_>>();
    let tied = candidate(record(/*number*/ 1), RetrievalChannelV1::Lexical, u32::MAX);
    let ties = (1..=3)
        .map(|raw| {
            let mut value = tied.clone();
            value.normalized_score = FixedQ32::from_raw(raw);
            value.support_digest = digest(&format!("stable-payload-{raw}"));
            value
        })
        .collect::<Vec<_>>();
    let prefix = "x".repeat(/*n*/ 127);
    let punctuation = [
        "a".to_string(),
        "aA".to_string(),
        format!("{prefix}."),
        format!("{prefix}:"),
        format!("{prefix}A"),
        format!("{prefix}_"),
    ]
    .into_iter()
    .rev()
    .enumerate()
    .map(|(number, name)| {
        let mut value = record(number as u64);
        value.record_id = id(&name);
        candidate(value, RetrievalChannelV1::Lexical, /*rank*/ 1)
    })
    .collect::<Vec<_>>();
    for mut values in [Vec::new(), vec![tied], matrix, full_rank, ties, punctuation] {
        let records = records_for(&values);
        let expected = original_indices(&values)
            .into_iter()
            .map(|index| values[index].clone())
            .collect::<Vec<_>>();
        codec_order(&mut values, &records)?;
        assert_eq!(values, expected);
    }
    let mut cycle = ["b", "c", "a"]
        .into_iter()
        .enumerate()
        .map(|(index, name)| {
            let mut value = record(index as u64);
            value.record_id = id(name);
            candidate(
                value,
                RetrievalChannelV1::Graph,
                if index == 1 { u32::MAX - 1 } else { u32::MAX },
            )
        })
        .collect::<Vec<_>>();
    let expected = vec![cycle[1].clone(), cycle[2].clone(), cycle[0].clone()];
    let records = records_for(&cycle);
    transport(&mut cycle, &records, |source, output, _| {
        let expected_frame = [1_i64, 3, 510, 1021, 511]
            .into_iter()
            .flat_map(i64::to_le_bytes)
            .collect::<Vec<_>>();
        assert_eq!(source, expected_frame);
        write_reply(output, &[1, 2, 0])
    })?;
    assert_eq!(cycle, expected);
    Ok(())
}

#[test]
fn channel_order_rejects_late_or_noncanonical_replies_before_any_candidate_write() {
    let values = [3, 1, 2]
        .into_iter()
        .enumerate()
        .map(|(index, rank)| candidate(record(index as u64), RetrievalChannelV1::Lexical, rank))
        .collect::<Vec<_>>();
    let records = records_for(&values);
    for (written, version, count, indices) in [
        (0_u32, 1_u64, 3_u64, [1_u64, 2, 0]),
        (39, 1, 3, [1, 2, 0]),
        (41, 1, 3, [1, 2, 0]),
        (u32::MAX, 1, 3, [1, 2, 0]),
        (u32::MAX - 1, 1, 3, [1, 2, 0]),
        (40, 0, 3, [1, 2, 0]),
        (40, 2, 3, [1, 2, 0]),
        (40, 1, 2, [1, 2, 0]),
        (40, 1, 4, [1, 2, 0]),
        (40, 1, 3, [1, 2, 2]),
        (40, 1, 3, [1, 2, 3]),
        (40, 1, 3, [2, 1, 0]),
    ] {
        let mut actual = values.clone();
        assert_eq!(
            transport(&mut actual, &records, |_, output, _| {
                for (bytes, word) in output
                    .chunks_exact_mut(/*chunk_size*/ 8)
                    .zip([version, count, indices[0], indices[1], indices[2]])
                {
                    bytes.copy_from_slice(&word.to_le_bytes());
                }
                Ok(written)
            }),
            Err(RecallErrorV1::NativeBoundary)
        );
        assert_eq!(actual, values);
    }
    for failure in [RecallErrorV1::Arithmetic, RecallErrorV1::NativeBoundary] {
        let mut actual = values.clone();
        assert_eq!(
            transport(&mut actual, &records, |_, _, _| Err(failure.clone())),
            Err(failure)
        );
        assert_eq!(actual, values);
    }
    let mut ties = vec![values[0].clone(); 3];
    ties[1].support_digest = digest("tie-second");
    ties[2].support_digest = digest("tie-third");
    let before = ties.clone();
    let records = records_for(&ties);
    assert_eq!(
        transport(&mut ties, &records, |_, output, _| write_reply(
            output,
            &[0, 2, 1]
        )),
        Err(RecallErrorV1::NativeBoundary)
    );
    assert_eq!(ties, before);
}

#[test]
fn channel_order_preserves_complete_original_union_and_recall_at_zero_one_and_limit()
-> Result<(), RecallErrorV1> {
    let cue = cue();
    let policy = all_channel_policy();
    let mut full = Vec::new();
    for channel in CHANNELS {
        for number in 0..64_u64 {
            let mut record = record(number);
            record.record_id = id(&format!("{number:0128}"));
            let mut value = candidate(record, channel, number as u32 + 1);
            value.normalized_score =
                FixedQ32::from_raw([1, 3, FixedQ32::ONE.raw()][number as usize % 3]);
            value.ood = probability((number + 1) << 20);
            full.push(value);
        }
    }
    full.reverse();
    for values in [
        Vec::new(),
        vec![full.last().expect("nonempty full cut").clone()],
        full,
    ] {
        let before = (cue.clone(), policy.clone(), values.clone());
        let expected_union = original_union(&cue, &policy, values.clone());
        let expected_packet = original_recall(&cue, &policy, values.clone());
        let calls = Cell::new(/*value*/ 0);
        assert_eq!(
            build_candidate_union_with_channel_order(
                &cue,
                &policy,
                values.clone(),
                |rows, records| {
                    calls.set(calls.get() + 1);
                    codec_order(rows, records)
                }
            ),
            expected_union
        );
        assert_eq!(calls.get(), 1);
        assert_eq!(
            build_candidate_union(&cue, &policy, values.clone()),
            expected_union
        );
        assert_eq!(recall(&cue, &policy, values.clone()), expected_packet);
        if values.len() == MAX_GENERATION_BOUND_CANDIDATES {
            let union = expected_union?;
            assert_eq!(union.omitted_by_channel_limits, 384);
            assert_eq!(union.distinct_channels, 7);
            assert_eq!(union.entries.len(), 16);
        }
        assert_eq!((cue.clone(), policy.clone(), values), before);
    }
    Ok(())
}

#[test]
fn channel_order_keeps_whole_cut_errors_before_order_and_policy_errors_after_it() {
    let cue = cue();
    let mut policy = policy();
    policy.channel_weights.truncate(/*len*/ 1);
    policy.channel_weights[0].maximum_candidates = 1;
    policy.minimum_distinct_channels = 1;
    let valid = candidate(
        record(/*number*/ 1),
        RetrievalChannelV1::Lexical,
        /*rank*/ 1,
    );
    let disabled = candidate(
        record(/*number*/ 2),
        RetrievalChannelV1::Vector,
        /*rank*/ 1,
    );
    let mut invalid_cue = cue.clone();
    invalid_cue.objective_digest = Digest32::ZERO;
    let mut invalid_policy = policy.clone();
    invalid_policy.maximum_results = 0;
    let mut rank_zero = valid.clone();
    rank_zero.channel_rank = 0;
    let mut omitted = candidate(record(/*number*/ 3), RetrievalChannelV1::Lexical, u32::MAX);
    omitted.normalized_score = FixedQ32::from_raw(FixedQ32::ONE.raw() + 1);
    let mut stale = omitted.clone();
    stale.normalized_score = FixedQ32::ONE;
    stale.generation_vector_digest = digest("stale-generation");
    let mut conflict = valid.clone();
    conflict.record.content_digest = digest("conflicting-original-revision");
    for (cue, policy, values, expected) in [
        (
            invalid_cue,
            invalid_policy.clone(),
            vec![rank_zero.clone()],
            RecallErrorV1::EmptyDigest("objective"),
        ),
        (
            cue.clone(),
            invalid_policy,
            vec![rank_zero.clone()],
            RecallErrorV1::InvalidMaximumResults,
        ),
        (
            cue.clone(),
            policy.clone(),
            vec![rank_zero.clone(); MAX_GENERATION_BOUND_CANDIDATES + 1],
            RecallErrorV1::CandidateLimitExceeded,
        ),
        (
            cue.clone(),
            policy.clone(),
            vec![disabled.clone(), rank_zero],
            RecallErrorV1::ZeroChannelRank,
        ),
        (
            cue.clone(),
            policy.clone(),
            vec![disabled.clone(), valid.clone(), omitted],
            RecallErrorV1::ScoreOutOfRange("candidate_score"),
        ),
        (
            cue.clone(),
            policy.clone(),
            vec![disabled.clone(), valid.clone(), stale],
            RecallErrorV1::GenerationVectorMismatch("memory:3".to_string()),
        ),
        (
            cue.clone(),
            policy.clone(),
            vec![disabled.clone(), valid.clone(), conflict],
            RecallErrorV1::ConflictingRecordRevision("memory:1".to_string()),
        ),
    ] {
        let before = (cue.clone(), policy.clone(), values.clone());
        let calls = Cell::new(/*value*/ 0);
        assert_eq!(
            build_candidate_union_with_channel_order(&cue, &policy, values.clone(), |_, _| {
                calls.set(calls.get() + 1);
                Err(RecallErrorV1::Arithmetic)
            }),
            Err(expected.clone())
        );
        assert_eq!(calls.get(), 0);
        assert_eq!(original_union(&cue, &policy, values.clone()), Err(expected));
        assert_eq!((cue, policy, values), before);
    }
    let mut duplicate = valid.clone();
    duplicate.channel_rank = u32::MAX;
    for (values, expected) in [
        (
            vec![disabled.clone(), valid.clone()],
            RecallErrorV1::ChannelNotEnabled(RetrievalChannelV1::Vector),
        ),
        (
            vec![disabled, duplicate, valid],
            RecallErrorV1::DuplicateChannelCandidate("memory:1".to_string()),
        ),
    ] {
        let before = values.clone();
        let calls = Cell::new(/*value*/ 0);
        assert_eq!(
            build_candidate_union_with_channel_order(
                &cue,
                &policy,
                values.clone(),
                |rows, records| {
                    calls.set(calls.get() + 1);
                    codec_order(rows, records)
                }
            ),
            Err(expected.clone())
        );
        assert_eq!(calls.get(), 1);
        assert_eq!(original_union(&cue, &policy, values.clone()), Err(expected));
        assert_eq!(
            build_candidate_union_with_channel_order(&cue, &policy, values.clone(), |_, _| {
                Err(RecallErrorV1::Arithmetic)
            }),
            Err(RecallErrorV1::Arithmetic)
        );
        assert_eq!(values, before);
    }
}

// Frozen production functions from 12d8af9d. Only these private names and
// the original recall-to-union call are renamed. Existing final-entry
// ordering and validations remain shared, independently of the new cut sort.

fn original_union(
    cue: &MemoryCueV1,
    policy: &RetrievalPolicyV1,
    candidates: Vec<RetrievalChannelCandidateV1>,
) -> Result<CandidateUnionV1, RecallErrorV1> {
    cue.validate()?;
    policy.validate()?;
    if candidates.len() > MAX_GENERATION_BOUND_CANDIDATES {
        return Err(RecallErrorV1::CandidateLimitExceeded);
    }
    let generation_vector_digest = cue.snapshot_key.vector_digest;
    // Validate the entire observed cut before policy truncation. An omitted
    // channel event must not hide conflicting content for an exact revision.
    let mut records = BTreeMap::new();
    for candidate in &candidates {
        candidate.validate(generation_vector_digest)?;
        let identity = (
            candidate.record.record_id.clone(),
            candidate.record.revision,
        );
        let digest = candidate.record.record_digest();
        if records
            .insert(identity, digest)
            .is_some_and(|previous| previous != digest)
        {
            return Err(RecallErrorV1::ConflictingRecordRevision(
                candidate.record.record_id.to_string(),
            ));
        }
    }

    let policy_rows = policy
        .channel_weights
        .iter()
        .map(|row| (row.channel, row))
        .collect::<BTreeMap<_, _>>();
    let mut per_channel_counts = BTreeMap::<RetrievalChannelV1, u32>::new();
    let mut distinct_channels = BTreeSet::new();
    let mut omitted_by_channel_limits = 0_u32;
    let mut seen_channel_identity = BTreeSet::new();
    let mut union = BTreeMap::<(StableId, Revision), UnionBuilder>::new();

    let mut candidates = candidates;
    candidates.sort_by(|left, right| {
        left.channel
            .cmp(&right.channel)
            .then_with(|| left.channel_rank.cmp(&right.channel_rank))
            .then_with(|| left.record.record_id.cmp(&right.record.record_id))
            .then_with(|| left.record.revision.cmp(&right.record.revision))
    });

    for candidate in candidates {
        let Some(policy_row) = policy_rows.get(&candidate.channel) else {
            return Err(RecallErrorV1::ChannelNotEnabled(candidate.channel));
        };
        let identity = (
            candidate.record.record_id.clone(),
            candidate.record.revision,
        );
        if !seen_channel_identity.insert((candidate.channel, identity.clone())) {
            return Err(RecallErrorV1::DuplicateChannelCandidate(
                candidate.record.record_id.to_string(),
            ));
        }
        let count = per_channel_counts.entry(candidate.channel).or_insert(0);
        if *count >= policy_row.maximum_candidates {
            omitted_by_channel_limits = omitted_by_channel_limits
                .checked_add(1)
                .ok_or(RecallErrorV1::Arithmetic)?;
            continue;
        }
        *count += 1;
        if policy_row.weight == FixedQ32::ZERO {
            continue;
        }
        distinct_channels.insert(candidate.channel);
        let weighted = candidate
            .normalized_score
            .checked_mul(policy_row.weight)
            .map_err(|_| RecallErrorV1::Arithmetic)?;
        let builder = union.entry(identity).or_insert_with(|| UnionBuilder {
            record: candidate.record.clone(),
            channels: BTreeSet::new(),
            weighted_score: FixedQ32::ZERO,
            maximum_ood: ProbabilityQ32::ZERO,
            support_digests: BTreeSet::new(),
            contradiction_evidence: BTreeSet::new(),
        });
        if builder.record.record_digest() != candidate.record.record_digest() {
            return Err(RecallErrorV1::ConflictingRecordRevision(
                candidate.record.record_id.to_string(),
            ));
        }
        builder.channels.insert(candidate.channel);
        builder.weighted_score = builder
            .weighted_score
            .checked_add(weighted)
            .map_err(|_| RecallErrorV1::Arithmetic)?
            .clamp(FixedQ32::ZERO, FixedQ32::ONE)
            .map_err(|_| RecallErrorV1::Arithmetic)?;
        if candidate.ood > builder.maximum_ood {
            builder.maximum_ood = candidate.ood;
        }
        builder.support_digests.insert(candidate.support_digest);
        if let Some(evidence) = candidate.contradiction_evidence {
            builder.contradiction_evidence.insert(evidence);
        }
    }

    let mut entries = union
        .into_values()
        .map(UnionBuilder::finish)
        .collect::<Vec<_>>();
    #[cfg(feature = "hia-native")]
    order_native::order(&mut entries)?;
    #[cfg(not(feature = "hia-native"))]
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
        generation_vector_digest,
        entries,
        distinct_channels: u32::try_from(distinct_channels.len()).unwrap_or(u32::MAX),
        omitted_by_channel_limits,
        union_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    result.union_digest = result.compute_union_digest();
    result.validate()?;
    Ok(result)
}

fn original_recall(
    cue: &MemoryCueV1,
    policy: &RetrievalPolicyV1,
    candidates: Vec<RetrievalChannelCandidateV1>,
) -> Result<RecallPacketV1, RecallErrorV1> {
    let union = original_union(cue, policy, candidates)?;
    let score_admitted = score_admitted_entries(&union.entries, policy);
    let admitted = risk_admitted_entries(&score_admitted, policy);
    let minimum_channels = usize::try_from(policy.minimum_distinct_channels).unwrap_or(usize::MAX);
    let admitted_channels = admitted_distinct_channel_count(&admitted);
    let contradiction_count = contradiction_population_count(&admitted);
    let reason = if union.entries.is_empty() {
        Some(RecallAbstentionReasonV1::NoCandidate)
    } else if score_admitted.is_empty() {
        Some(RecallAbstentionReasonV1::ScoreBelowFloor)
    } else if admitted.is_empty() {
        Some(RecallAbstentionReasonV1::OutOfDistribution)
    } else if admitted_channels < minimum_channels {
        Some(RecallAbstentionReasonV1::InsufficientChannelCoverage)
    } else if policy.abstain_on_contradiction && contradiction_count > 0 {
        Some(RecallAbstentionReasonV1::ContradictoryEvidence)
    } else {
        None
    };

    let maximum_results = usize::try_from(policy.maximum_results).unwrap_or(0);
    let (disposition, selections, omitted_count) = match reason {
        Some(reason) => (RecallDispositionV1::Abstained(reason), Vec::new(), 0),
        None => {
            let selections = admitted
                .iter()
                .take(maximum_results)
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
                .collect::<Vec<_>>();
            let omitted_count = union.entries.len().saturating_sub(selections.len());
            (
                RecallDispositionV1::Recalled,
                selections,
                u32::try_from(omitted_count).unwrap_or(u32::MAX),
            )
        }
    };
    let mut packet = RecallPacketV1 {
        cue_digest: union.cue_digest,
        policy_digest: union.policy_digest,
        candidate_union_digest: union.union_digest,
        generation_vector_digest: union.generation_vector_digest,
        disposition,
        selections,
        omitted_count,
        distinct_channels: u32::try_from(admitted_channels).unwrap_or(u32::MAX),
        engram: None,
        packet_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    packet.packet_digest = packet.compute_packet_digest();
    packet.validate()?;
    Ok(packet)
}
