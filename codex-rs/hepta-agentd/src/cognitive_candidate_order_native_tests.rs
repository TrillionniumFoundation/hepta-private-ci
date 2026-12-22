use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevalidationBinding;
use codex_hepta_memory::MemoryRevisionId;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::RetrievalChannel;
use codex_hepta_memory::RetrievalChannelRank;
use codex_hepta_memory::StableMemoryId;
use pretty_assertions::assert_eq;

use super::*;

fn keys<'a>(rows: &[(&'a str, u64, u64)]) -> Vec<CandidateKey<'a>> {
    rows.iter()
        .map(|&(memory_id, revision, score)| CandidateKey {
            memory_id,
            revision,
            score,
        })
        .collect()
}

fn rust_oracle(keys: &[CandidateKey<'_>]) -> Vec<usize> {
    let mut expected = (0..keys.len()).collect::<Vec<_>>();
    expected.sort_by(|&left, &right| {
        keys[right]
            .score
            .cmp(&keys[left].score)
            .then_with(|| keys[left].memory_id.cmp(keys[right].memory_id))
            .then_with(|| keys[left].revision.cmp(&keys[right].revision))
    });
    expected
}

#[test]
fn native_candidate_order_matches_unsigned_extremes_and_stable_identity_ties() {
    let keys = keys(&[
        ("z", 5, 0),
        ("a", 2, u64::MAX),
        ("a", 1, u64::MAX),
        ("a", 1, u64::MAX),
        ("c", 0, 1_u64 << 63),
        ("b", 0, (1_u64 << 63) - 1),
        ("x", 2, u64::MAX),
        ("a", 0, (1_u64 << 63) + 1),
        ("a", 0, 1),
        ("10", u64::MAX, 1),
        ("2", 0, 1),
    ]);
    let actual = ordered_indices(&keys).expect("actual HIA ordering");
    assert_eq!(actual, vec![2, 3, 1, 6, 7, 4, 5, 9, 10, 8, 0]);
    assert_eq!(actual, rust_oracle(&keys));
}

#[test]
fn native_candidate_order_matches_complete_owner_and_kernel_capacity_cuts() {
    let scores = [
        0,
        1,
        (1_u64 << 63) - 1,
        1_u64 << 63,
        (1_u64 << 63) + 1,
        u64::MAX,
    ];
    for count in [0, 1, 2, 31, 224, 1024] {
        let ids = (0..count)
            .map(|index| format!("memory-{}", index % 17))
            .collect::<Vec<_>>();
        let mut keys = ids
            .iter()
            .enumerate()
            .map(|(index, memory_id)| CandidateKey {
                memory_id,
                revision: (index % 5) as u64,
                score: scores[(index * 7 + index / 3) % scores.len()],
            })
            .collect::<Vec<_>>();
        assert_eq!(
            ordered_indices(&keys).expect("real HIA complete cut"),
            rust_oracle(&keys)
        );
        keys.reverse();
        assert_eq!(
            ordered_indices(&keys).expect("real HIA reversed complete cut"),
            rust_oracle(&keys)
        );
    }
}

#[test]
fn native_candidate_order_preserves_all_original_candidate_fields() {
    let candidates = [
        (3_u64, 2_u64, 0_u64),
        (1, 2, u64::MAX),
        (1, 1, u64::MAX),
        (2, 1, 1_u64 << 63),
    ]
    .into_iter()
    .enumerate()
    .map(
        |(ordinal, (identity, revision, score))| ObservedRetrievalCandidate {
            revalidation: MemoryRevalidationBinding {
                memory: MemoryRevisionId {
                    memory_id: StableMemoryId::parse(format!("memory:v2:{identity:064x}"))
                        .expect("synthetic identity encoding"),
                    revision,
                },
                scope: CognitiveScope::AgentPrivate,
                content_sha256: Sha256Digest::for_bytes(&ordinal.to_le_bytes()),
                verification: MemoryVerification::Verified,
                lifecycle: MemoryLifecycleState::Active,
                valid_from_unix_seconds: ordinal as i64,
                valid_to_unix_seconds: Some(i64::MAX),
                citations: Vec::new(),
                kg_projection_generation: None,
                kg_projection_generation_sha256: None,
            },
            reciprocal_rank_score: score,
            channels: vec![RetrievalChannel::MemoryFts, RetrievalChannel::Recency],
            channel_ranks: vec![RetrievalChannelRank {
                channel: RetrievalChannel::MemoryFts,
                rank: ordinal as u32 + 1,
            }],
        },
    )
    .collect::<Vec<_>>();
    let expected = [2, 1, 3, 0]
        .into_iter()
        .map(|index| candidates[index].clone())
        .collect::<Vec<_>>();
    assert_eq!(
        order(candidates).expect("actual HIA candidate permutation"),
        expected
    );
}

#[test]
fn native_candidate_order_rejects_excess_without_truncation_or_score_fallback() {
    let candidates = vec![
        CandidateKey {
            memory_id: "same",
            revision: 1,
            score: u64::MAX
        };
        1025
    ];
    assert_eq!(
        ordered_indices(&candidates).unwrap_err(),
        "native learned ordering exceeds the cognitive read bound"
    );
}

#[test]
fn candidate_reply_rejects_incomplete_duplicate_and_out_of_range_permutations() {
    let keys = keys(&[("a", 1, 3), ("b", 1, 2), ("c", 1, 1)]);
    for bad in [
        vec![],
        vec![0, 1],
        vec![0, 1, 2, 3],
        vec![0, 0, 2],
        vec![0, 1, usize::MAX],
    ] {
        assert!(validate_order(&keys, &[0, 1, 2], &bad).is_err());
    }
    for bad_identity in [vec![0, 1], vec![0, 0, 2], vec![0, 1, usize::MAX]] {
        assert!(validate_order(&keys, &bad_identity, &[0, 1, 2]).is_err());
    }
    assert_eq!(
        validate_order(&keys, &[0, 1, 2], &[0, 1, 2]).unwrap(),
        vec![0, 1, 2]
    );
}

#[test]
fn candidate_reply_rejects_wrong_score_identity_revision_and_stability_order() {
    let cases = [
        [("a", 1, u64::MAX), ("b", 1, 0)],
        [("a", 1, 7), ("b", 1, 7)],
        [("a", 1, 7), ("a", 2, 7)],
        [("a", 1, 7), ("a", 1, 7)],
    ];
    for rows in cases {
        let keys = keys(&rows);
        assert!(validate_order(&keys, &[0, 1], &[1, 0]).is_err());
        assert_eq!(validate_order(&keys, &[0, 1], &[0, 1]).unwrap(), vec![0, 1]);
    }
}
