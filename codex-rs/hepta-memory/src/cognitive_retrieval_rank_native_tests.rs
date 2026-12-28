use super::*;
use pretty_assertions::assert_eq;

type Ranked = Vec<(
    MemoryKey,
    u64,
    Vec<RetrievalChannel>,
    Vec<(RetrievalChannel, u32)>,
)>;

fn normalized(rows: Vec<(MemoryKey, AggregatedRank)>) -> Ranked {
    rows.into_iter()
        .map(|(key, value)| {
            (
                key,
                value.score,
                value.channels.into_iter().collect(),
                value.ranks.into_iter().collect(),
            )
        })
        .collect()
}

fn inputs(
    values: &[Vec<MemoryKey>; MAX_RETRIEVAL_OWNER_CHANNELS],
) -> [ChannelInput<'_>; MAX_RETRIEVAL_OWNER_CHANNELS] {
    std::array::from_fn(|index| {
        (
            CHANNELS[index],
            values[index].as_slice(),
            RetrievalLimitObservation::Exhausted,
        )
    })
}

fn original(values: &[Vec<MemoryKey>; MAX_RETRIEVAL_OWNER_CHANNELS]) -> Ranked {
    let mut ranked = BTreeMap::new();
    for (channel, keys) in CHANNELS.into_iter().zip(values) {
        super::super::add_rrf_channel(&mut ranked, keys, channel);
    }
    let mut ranked = ranked.into_iter().collect::<Vec<_>>();
    ranked.sort_by(|left, right| {
        right
            .1
            .score
            .cmp(&left.1.score)
            .then_with(|| left.0.cmp(&right.0))
    });
    normalized(ranked)
}

#[test]
fn native_rank_matches_original_for_duplicates_overlap_ties_and_key_order() {
    let keys = [
        ("z", 1),
        ("a", u64::MAX),
        ("a", 0),
        ("a", 1),
        ("é", 2),
        ("中", 1),
        ("ä", 1),
        ("𐍈", 3),
    ]
    .map(|(memory_id, revision)| MemoryKey {
        memory_id: memory_id.to_string(),
        revision,
    });
    let mut cases = vec![std::array::from_fn(|_| Vec::new())];
    cases.push([
        vec![
            keys[0].clone(),
            keys[0].clone(),
            keys[1].clone(),
            keys[2].clone(),
        ],
        vec![keys[2].clone(), keys[1].clone(), keys[0].clone()],
        vec![keys[4].clone(), keys[5].clone()],
        vec![keys[5].clone(), keys[4].clone()],
        vec![keys[6].clone(), keys[7].clone()],
        vec![keys[7].clone(), keys[6].clone()],
        vec![keys[3].clone(); 32],
    ]);
    cases.push(std::array::from_fn(|channel| {
        (0..32)
            .map(|index| MemoryKey {
                memory_id: format!("key-{:03}", 223 - channel * 32 - index),
                revision: index as u64,
            })
            .collect()
    }));
    cases.push(std::array::from_fn(|_| {
        (0..32)
            .map(|index| keys[index % keys.len()].clone())
            .collect()
    }));
    let mut state = 0x525246_u64;
    for _ in 0..256 {
        cases.push(std::array::from_fn(|_| {
            state = state
                .wrapping_mul(/*rhs*/ 6364136223846793005)
                .wrapping_add(/*rhs*/ 1);
            let count = (state % 33) as usize;
            (0..count)
                .map(|_| {
                    state = state
                        .wrapping_mul(/*rhs*/ 6364136223846793005)
                        .wrapping_add(/*rhs*/ 1);
                    keys[(state as usize) % keys.len()].clone()
                })
                .collect()
        }));
    }
    for values in cases {
        let native = rank(&inputs(&values)).expect("native rank");
        assert_eq!(normalized(native), original(&values));
    }
}

#[test]
fn native_rank_failure_and_corrupt_replies_are_boundary_errors_without_fallback() {
    let mut values = std::array::from_fn(|_| Vec::new());
    values[0] = vec![
        MemoryKey {
            memory_id: "a".to_string(),
            revision: 1,
        },
        MemoryKey {
            memory_id: "b".to_string(),
            revision: 1,
        },
    ];
    let channels = inputs(&values);
    for failure in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(u64::MAX),
    ] {
        assert!(matches!(
            rank_with(&channels, |_, _, _| Err(failure)),
            Err(CognitiveStoreError::NativeBoundary(_))
        ));
    }
    for (offset, value) in [
        (0, 0_u64),
        (8, 0),
        (16, 2),
        (24, 0),
        (24, 12345),
        (24, u64::MAX),
        (32, 0),
        (32, 128),
        (40, 33),
        (96, 0),
    ] {
        let result = rank_with(&channels, |source, output, workspace| {
            let written =
                codex_utils_hia_native::cognitive_retrieval_rank(source, output, workspace)?;
            output[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
            Ok(written)
        });
        assert!(matches!(
            result,
            Err(CognitiveStoreError::NativeBoundary(_))
        ));
    }
    let result = rank_with(&channels, |source, output, workspace| {
        codex_utils_hia_native::cognitive_retrieval_rank(source, output, workspace)
            .map(|written| written - 1)
    });
    assert!(matches!(
        result,
        Err(CognitiveStoreError::NativeBoundary(_))
    ));
}

#[test]
fn producer_bound_and_channel_order_drift_refuse_before_native_execution() {
    let mut values = std::array::from_fn(|_| Vec::new());
    values[0] = vec![
        MemoryKey {
            memory_id: "a".to_string(),
            revision: 1
        };
        33
    ];
    let result = rank_with(&inputs(&values), |_, _, _| {
        panic!("over-bound producer reached native")
    });
    assert!(matches!(
        result,
        Err(CognitiveStoreError::NativeBoundary(_))
    ));
    values[0].truncate(/*len*/ 1);
    let mut channels = inputs(&values);
    channels.swap(/*a*/ 0, /*b*/ 1);
    let result = rank_with(&channels, |_, _, _| {
        panic!("reordered channels reached native")
    });
    assert!(matches!(
        result,
        Err(CognitiveStoreError::NativeBoundary(_))
    ));
}
