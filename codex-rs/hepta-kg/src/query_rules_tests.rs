use super::super as generation;
use super::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use generation::KnowledgeGenerationErrorV2;
use generation::KnowledgeQueryAdmissionErrorV2;
use generation::KnowledgeRelationQueryV2;
use pretty_assertions::assert_eq;
#[cfg(feature = "hia-native")]
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;

#[allow(dead_code)]
mod original {
    include!("../../../hia/tests/fixtures/knowledge_query_rules/original_functions.rs.txt");
}

fn words(source: [u8; SOURCE_BYTES]) -> [u64; 16] {
    std::array::from_fn(|index| word(&source, index))
}

fn support() -> KnowledgeSupportV2 {
    KnowledgeSupportV2 {
        source_id: StableId::new("source:query-rules").expect("id"),
        source_revision: Revision::new(/* value */ 1).expect("revision"),
        source_fact_digest: Digest32::from_array([1; 32]),
        validity_digest: Digest32::from_array([2; 32]),
        valid_from_unix_seconds: None,
        valid_to_unix_seconds: None,
        tombstoned: false,
    }
}

fn check_validation(support: &KnowledgeSupportV2) {
    let expected = match original::evaluate(words(encode_support(
        /* operation */ 1, support, /* now */ 0,
    )))[0]
    {
        0 => Ok(()),
        1 => Err(KnowledgeGenerationErrorV2::EmptyDigest("support_fact")),
        2 => Err(KnowledgeGenerationErrorV2::EmptyDigest("support_validity")),
        3 => Err(KnowledgeGenerationErrorV2::InvalidValidityWindow),
        status => panic!("unexpected original support status: {status}"),
    };
    assert_eq!(support.validate(), expected);
}

#[test]
fn support_validation_and_visibility_preserve_original_signed_boundaries() {
    let times = [i64::MIN, i64::MIN + 1, -1, 0, 1, i64::MAX - 1, i64::MAX];
    let bounds = std::iter::once(None)
        .chain(times.map(Some))
        .collect::<Vec<_>>();
    for start in &bounds {
        for end in &bounds {
            for fact in [Digest32::ZERO, Digest32::from_array([1; 32])] {
                for validity in [Digest32::ZERO, Digest32::from_array([2; 32])] {
                    let mut value = support();
                    value.valid_from_unix_seconds = *start;
                    value.valid_to_unix_seconds = *end;
                    value.source_fact_digest = fact;
                    value.validity_digest = validity;
                    check_validation(&value);
                    for now in times {
                        let expected = original::evaluate(words(encode_support(
                            /* operation */ 2, &value, now,
                        )));
                        assert_eq!(value.visible_at(now), expected[1] == 1);
                    }
                }
            }
        }
    }
}

#[test]
fn every_digest_bit_and_error_priority_match_original() {
    for byte in 0..32 {
        for bit in 0..8 {
            let mut bytes = [0; 32];
            bytes[byte] = 1 << bit;
            let mut value = support();
            value.source_fact_digest = Digest32::from_array(bytes);
            check_validation(&value);
            value.validity_digest = Digest32::from_array(bytes);
            value.valid_from_unix_seconds = Some(i64::MAX);
            value.valid_to_unix_seconds = Some(i64::MIN);
            check_validation(&value);
            value.validity_digest = Digest32::ZERO;
            check_validation(&value);
            value.source_fact_digest = Digest32::ZERO;
            check_validation(&value);
        }
    }
}

#[test]
fn budgets_preserve_original_error_fields_saturation_and_failed_state() {
    let numbers = [0, 1, 999_999, 1_000_000, 1_000_001, u64::MAX - 1, u64::MAX];
    let bounds = std::iter::once(None)
        .chain(numbers.map(Some))
        .collect::<Vec<_>>();
    let amounts = [
        0,
        1,
        999_999,
        1_000_000,
        1_000_001,
        usize::MAX - 1,
        usize::MAX,
    ];
    for maximum in bounds {
        let expected = original::evaluate(words(encode_budget(
            /* operation */ 3, maximum, /* used */ 0, /* amount */ 0,
        )));
        let expected = match expected[0] {
            0 => Ok((Some(expected[1]), 0)),
            4 => Err(KnowledgeQueryAdmissionErrorV2::InvalidBudget {
                requested_support_work: expected[1],
                maximum_support_work: expected[2],
            }),
            status => panic!("unexpected original external status: {status}"),
        };
        assert_eq!(
            generation::SupportWorkBudget::external(maximum)
                .map(|value| (value.maximum, value.used)),
            expected
        );
        for used in numbers {
            for amount in amounts {
                let expected = original::evaluate(words(encode_budget(
                    /* operation */ 4,
                    maximum,
                    used,
                    saturating_u64(amount),
                )));
                let mut budget = generation::SupportWorkBudget { maximum, used };
                let actual = budget.charge(amount);
                let expected_result = match expected[0] {
                    0 => Ok(()),
                    5 => Err(KnowledgeQueryAdmissionErrorV2::BudgetExceeded {
                        maximum_support_work: maximum.expect("bounded rejection"),
                        attempted_support_work: expected[2],
                    }),
                    status => panic!("unexpected original charge status: {status}"),
                };
                assert_eq!(
                    (actual, budget.maximum, budget.used),
                    (expected_result, maximum, expected[1])
                );
            }
        }
    }
}

fn query(seed_count: usize, relation_count: usize) -> KnowledgeRelationQueryV2 {
    KnowledgeRelationQueryV2 {
        query_id: StableId::new("query:rules").expect("id"),
        generation_digest: Digest32::ZERO,
        seed_node_ids: vec![StableId::new("node:rules").expect("id"); seed_count],
        relation_kinds: vec![generation::KnowledgeRelationKindV2::Supports; relation_count],
        valid_at_unix_seconds: None,
        maximum_edges: 1,
    }
}

#[test]
fn actual_query_vectors_match_original_shape_limits() {
    for seeds in [
        0,
        generation::MAX_KNOWLEDGE_NODES_V2 - 1,
        generation::MAX_KNOWLEDGE_NODES_V2,
        generation::MAX_KNOWLEDGE_NODES_V2 + 1,
    ] {
        for relations in [
            0,
            generation::MAX_KNOWLEDGE_EDGES_V2 - 1,
            generation::MAX_KNOWLEDGE_EDGES_V2,
            generation::MAX_KNOWLEDGE_EDGES_V2 + 1,
        ] {
            let value = query(seeds, relations);
            let expected = match original::evaluate(words(encode_shape(seeds, relations)))[0] {
                0 => Ok(()),
                6 => Err(KnowledgeGenerationErrorV2::InvalidQueryLimit),
                status => panic!("unexpected original shape status: {status}"),
            };
            assert_eq!(generation::admit_external_query_shape(&value), expected);
        }
    }
}

#[test]
fn external_query_keeps_budget_before_shape_before_generation_errors() {
    let graph = generation::KnowledgeGenerationV2 {
        generation: Generation::new(/* value */ 1).expect("generation"),
        source_snapshot_digest: Digest32::ZERO,
        generation_vector_digest: Digest32::ZERO,
        graph_profile_digest: Digest32::ZERO,
        nodes: Vec::new(),
        edges: Vec::new(),
        generation_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    let oversized = query(
        generation::MAX_KNOWLEDGE_NODES_V2 + 1,
        /* relation_count */ 0,
    );
    assert_eq!(
        generation::query_relations_external(&graph, oversized.clone(), Some(0)),
        Err(KnowledgeQueryAdmissionErrorV2::InvalidBudget {
            requested_support_work: 0,
            maximum_support_work: generation::MAX_QUERY_SUPPORT_WORK_V2,
        })
    );
    assert_eq!(
        generation::query_relations_external(&graph, oversized, Some(1)),
        Err(KnowledgeQueryAdmissionErrorV2::Query(
            KnowledgeGenerationErrorV2::InvalidQueryLimit
        ))
    );
    assert_eq!(
        generation::query_relations_external(
            &graph,
            query(/* seed_count */ 0, /* relation_count */ 0),
            Some(1)
        ),
        Err(KnowledgeQueryAdmissionErrorV2::Query(
            KnowledgeGenerationErrorV2::EmptyDigest("source_snapshot")
        ))
    );
}

#[test]
fn encoding_preserves_option_zero_full_width_and_digest_byte_order() {
    let mut value = support();
    value.valid_from_unix_seconds = Some(i64::MIN);
    value.valid_to_unix_seconds = Some(i64::MAX);
    value.source_fact_digest = Digest32::from_array(std::array::from_fn(|index| index as u8));
    let encoded = encode_support(/* operation */ 1, &value, /* now */ 0);
    assert_eq!(&encoded[64..96], value.source_fact_digest.as_array());
    assert_eq!(
        &words(encoded)[..8],
        &[1, 1, 1, 1 << 63, 1, i64::MAX as u64, 0, 0]
    );
    assert_eq!(
        &encode_support(/* operation */ 2, &value, i64::MIN)[64..],
        &[0; 64]
    );
    let none = words(encode_budget(
        /* operation */ 4,
        None,
        u64::MAX,
        u64::MAX,
    ));
    let zero = words(encode_budget(
        /* operation */ 4,
        Some(0),
        u64::MAX,
        u64::MAX,
    ));
    assert_eq!(&none[..6], &[1, 4, 0, 0, u64::MAX, u64::MAX]);
    assert_eq!(&zero[..6], &[1, 4, 1, 0, u64::MAX, u64::MAX]);
}

fn original_reply(source: [u8; SOURCE_BYTES]) -> [u8; REPLY_BYTES] {
    let [status, value, aux] = original::evaluate(words(source));
    let mut reply = [0; REPLY_BYTES];
    for (slot, word) in reply[..48].chunks_exact_mut(/* chunk_size */ 8).zip([
        1,
        word(&source, /* index */ 1),
        status,
        value,
        aux,
        0,
    ]) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    reply[48..176].copy_from_slice(&source);
    reply
}

#[test]
fn reply_admission_rejects_wrong_size_tag_echo_reserved_and_semantic_shape() {
    let requests = [
        encode_support(/* operation */ 1, &support(), /* now */ 0),
        encode_support(/* operation */ 2, &support(), /* now */ 0),
        encode_budget(
            /* operation */ 3, None, /* used */ 0, /* amount */ 0,
        ),
        encode_budget(
            /* operation */ 3,
            Some(0),
            /* used */ 0,
            /* amount */ 0,
        ),
        encode_budget(
            /* operation */ 4,
            Some(2),
            /* used */ 1,
            /* amount */ 1,
        ),
        encode_budget(
            /* operation */ 4,
            Some(0),
            /* used */ 0,
            /* amount */ 1,
        ),
        encode_shape(/* seeds */ 0, /* relations */ 0),
    ];
    for source in requests {
        let reply = original_reply(source);
        let expected = original::evaluate(words(source));
        assert_eq!(
            decode(&source, REPLY_BYTES as u32, &reply),
            Reply {
                status: expected[0],
                value: expected[1],
                aux: expected[2]
            }
        );
        for written in [0, REPLY_BYTES as u32 - 1, REPLY_BYTES as u32 + 1, u32::MAX] {
            assert!(catch_unwind(|| decode(&source, written, &reply)).is_err());
        }
        for offset in (0..16).chain(40..192) {
            let mut bad = reply;
            bad[offset] ^= 1;
            assert!(
                catch_unwind(|| decode(&source, REPLY_BYTES as u32, &bad)).is_err(),
                "framing byte {offset}"
            );
        }
        let mut bad = reply;
        bad[16..24].copy_from_slice(&u64::MAX.to_le_bytes());
        assert!(catch_unwind(|| decode(&source, REPLY_BYTES as u32, &bad)).is_err());
        let mut bad = reply;
        let offset = if word(&source, /* index */ 1) == 3 {
            32
        } else if word(&source, /* index */ 1) == 4 && expected[0] == 0 {
            32
        } else {
            24
        };
        bad[offset..offset + 8].copy_from_slice(&u64::MAX.to_le_bytes());
        assert!(catch_unwind(|| decode(&source, REPLY_BYTES as u32, &bad)).is_err());
    }
}

#[cfg(feature = "hia-native")]
#[derive(Clone, Copy)]
enum Corruption {
    Byte(usize),
    Written(u32),
}

#[cfg(feature = "hia-native")]
thread_local! {
    static CORRUPTION: std::cell::Cell<Option<Corruption>> = const { std::cell::Cell::new(None) };
}

#[cfg(feature = "hia-native")]
pub(super) fn corrupt_reply(written: u32, reply: &mut [u8; REPLY_BYTES]) -> u32 {
    match CORRUPTION.with(std::cell::Cell::take) {
        Some(Corruption::Byte(offset)) => {
            reply[offset] ^= 128;
            written
        }
        Some(Corruption::Written(value)) => value,
        None => written,
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn malformed_native_charge_reply_panics_before_used_changes() {
    for corruption in [
        Corruption::Byte(0),
        Corruption::Byte(8),
        Corruption::Byte(16),
        Corruption::Byte(40),
        Corruption::Byte(48),
        Corruption::Byte(176),
        Corruption::Written(0),
        Corruption::Written(REPLY_BYTES as u32 - 1),
    ] {
        let mut budget = generation::SupportWorkBudget {
            maximum: Some(2),
            used: 1,
        };
        CORRUPTION.with(|slot| slot.set(Some(corruption)));
        let result = catch_unwind(AssertUnwindSafe(|| budget.charge(/* amount */ 1)));
        assert!(result.is_err());
        assert_eq!((budget.maximum, budget.used), (Some(2), 1));
    }
    let mut budget = generation::SupportWorkBudget {
        maximum: Some(0),
        used: 0,
    };
    CORRUPTION.with(|slot| slot.set(Some(Corruption::Byte(24))));
    assert!(catch_unwind(AssertUnwindSafe(|| budget.charge(/* amount */ 1))).is_err());
    assert_eq!((budget.maximum, budget.used), (Some(0), 0));
}
