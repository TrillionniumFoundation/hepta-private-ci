use super::super::TokenizationReceiptV1;
use super::*;
use codex_hepta_cognitive_types::MemoryKind;
use codex_hepta_cognitive_types::MemoryRecord;
use codex_hepta_cognitive_types::RecordState;
use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;

include!("../../../../hia/tests/fixtures/compact_retention/original_checked_add.rs.txt");

fn original(
    live_heads: Vec<CompactionInputRecordV2>,
    policy: &CompactionPolicyV2,
    protected: &BTreeSet<StableId>,
) -> Result<Selection, QualifiedCompactionError> {
    let (
        retained_inputs,
        omitted_inputs,
        retained_bytes,
        retained_tokens,
        live_source_bytes,
        live_source_tokens,
    ) = include!(
        "../../../../hia/tests/fixtures/compact_retention/original_loop_expression.rs.txt"
    );
    Ok(Selection {
        retained_inputs,
        omitted_inputs,
        retained_bytes,
        retained_tokens,
        live_source_bytes,
        live_source_tokens,
    })
}

fn policy(records: u32, bytes: u64, tokens: u64) -> CompactionPolicyV2 {
    let digest = Digest32::of_bytes(b"retention-original-fixture");
    CompactionPolicyV2 {
        policy_id: StableId::new("retention-policy").unwrap(),
        algorithm_digest: digest,
        compatibility_digest: digest,
        tokenizer_digest: digest,
        tokenizer_implementation_digest: digest,
        maximum_retained_records: records,
        maximum_retained_bytes: bytes,
        maximum_retained_tokens: tokens,
        maximum_payload_bytes: 1,
        maximum_payload_tokens: 1,
        protected_record_ids: Vec::new(),
    }
}

fn inputs(rows: &[(u64, u64, bool)]) -> (Vec<CompactionInputRecordV2>, BTreeSet<StableId>) {
    let digest = Digest32::of_bytes(b"retention-unchanged-record");
    let mut protected = BTreeSet::new();
    let inputs = rows
        .iter()
        .enumerate()
        .map(|(index, &(bytes, tokens, is_protected))| {
            let record_id = StableId::new(format!("retention:{index}")).unwrap();
            if is_protected {
                protected.insert(record_id.clone());
            }
            CompactionInputRecordV2 {
                record: MemoryRecord {
                    record_id,
                    revision: Revision::new(1).unwrap(),
                    kind: MemoryKind::Fact,
                    content_digest: digest,
                    predecessor_digest: None,
                    citations: Vec::new(),
                    state: RecordState::Live,
                },
                retention_priority: u32::MAX - index as u32,
                retention_reason_digest: digest,
                encoded_bytes: bytes,
                token_count: tokens,
                tokenization_receipt: TokenizationReceiptV1 {
                    subject_digest: digest,
                    tokenizer_digest: digest,
                    tokenizer_implementation_digest: digest,
                    encoded_bytes: bytes,
                    token_count: tokens,
                    signature: [index as u8; 64],
                },
            }
        })
        .collect();
    (inputs, protected)
}

fn assert_original(rows: &[(u64, u64, bool)], policy: &CompactionPolicyV2) {
    let (records, protected) = inputs(rows);
    assert_eq!(
        select(records.clone(), policy, &protected),
        original(records, policy, &protected)
    );
}

#[test]
fn frozen_original_thresholds_protected_failure_and_later_fitting_records() {
    for records in [0, 1, 2, 3, u32::MAX] {
        for bytes in [0, 1, 3, 4, 5, 6, u64::MAX] {
            for tokens in [0, 1, 2, 3, 4, u64::MAX] {
                for mask in 0..8 {
                    let rows = [
                        (4, 2, mask & 1 != 0),
                        (1, 1, mask & 2 != 0),
                        (1, 1, mask & 4 != 0),
                    ];
                    assert_original(&rows, &policy(records, bytes, tokens));
                }
            }
        }
    }
    let (rows, protected) = inputs(&[(9, 1, false), (1, 1, false), (2, 1, false)]);
    let expected = vec![rows[1].clone(), rows[2].clone()];
    assert_eq!(
        select(rows, &policy(3, 3, 3), &protected)
            .unwrap()
            .retained_inputs,
        expected
    );
}

#[test]
fn frozen_original_complete_u64_and_first_error_order() {
    for value in [
        0,
        1,
        (1_u64 << 32) - 1,
        1_u64 << 32,
        (1_u64 << 63) - 1,
        1_u64 << 63,
        u64::MAX - 1,
        u64::MAX,
    ] {
        for protected in [false, true] {
            assert_original(
                &[(value, 1, protected), (1, value, true)],
                &policy(u32::MAX, u64::MAX, u64::MAX),
            );
            assert_original(
                &[(1, value, protected), (value, 1, false)],
                &policy(1, value, value),
            );
        }
    }
    let (rows, protected) = inputs(&[(u64::MAX, 0, false), (1, 0, true)]);
    assert_eq!(
        select(rows, &policy(0, 0, 0), &protected),
        Err(QualifiedCompactionError::Arithmetic)
    );
    let (rows, protected) = inputs(&[(u64::MAX, 0, true), (1, 0, false)]);
    assert_eq!(
        select(rows, &policy(0, 0, 0), &protected),
        Err(QualifiedCompactionError::ProtectedReferencesExceedCapacity)
    );
    let mut state = 0x5245_5445_4e54_494f_u64;
    for case in 0..2048 {
        let mut next = || {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            state
        };
        let rows = (0..case % 13)
            .map(|_| {
                let bytes = next();
                let tokens = next();
                (
                    if case % 2 == 0 { bytes % 32 } else { bytes },
                    if case % 2 == 0 { tokens % 32 } else { tokens },
                    next() % 7 == 0,
                )
            })
            .collect::<Vec<_>>();
        let limit = policy((next() % 14) as u32, next(), next());
        assert_original(&rows, &limit);
    }
}

#[test]
fn frozen_original_preserves_all_65536_inputs_and_record_contents() {
    let rows = (0..65_536)
        .map(|index| (1, 1, index < 4096))
        .collect::<Vec<_>>();
    for maximum in [4096, 65_535, 65_536] {
        assert_original(&rows, &policy(maximum, 65_536, 65_536));
    }
    assert_original(&[], &policy(0, 0, 0));
}

#[test]
fn native_reply_admission_rejects_noncanonical_frames() {
    let (rows, protected) = inputs(&[(1, 1, false)]);
    let (source, workspace) = native::encode(&rows, &policy(1, 1, 1), &protected);
    let mut reply = vec![0_u8; 136];
    reply[64..128].copy_from_slice(&workspace[..64]);
    for (index, value) in [1_u64, 0, 1, 1, 1, 1, 1, 1].into_iter().enumerate() {
        reply[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
    }
    reply[128..].copy_from_slice(&1_u64.to_le_bytes());
    assert_eq!(
        native::decode(rows.clone(), &source, &workspace, 136, &reply),
        original(rows.clone(), &policy(1, 1, 1), &protected)
    );
    for index in [0, 8, 16, 24, 32, 40, 64, 72, 88, 127, 128] {
        let mut corrupt = reply.clone();
        corrupt[index] = 3;
        assert!(
            std::panic::catch_unwind(|| native::decode(
                rows.clone(),
                &source,
                &workspace,
                136,
                &corrupt
            ))
            .is_err()
        );
    }
    for written in [0, 135, 137, u32::MAX] {
        assert!(
            std::panic::catch_unwind(|| native::decode(
                rows.clone(),
                &source,
                &workspace,
                written,
                &reply
            ))
            .is_err()
        );
    }
    for (status, expected) in [
        (1_u64, "Arithmetic"),
        (2_u64, "ProtectedReferencesExceedCapacity"),
    ] {
        let mut error = reply.clone();
        error[8..16].copy_from_slice(&status.to_le_bytes());
        error[24..64].fill(0);
        error[128..].fill(0);
        assert_eq!(
            native::decode(rows.clone(), &source, &workspace, 136, &error)
                .unwrap_err()
                .to_string(),
            expected
        );
        error[128] = 1;
        assert!(
            std::panic::catch_unwind(|| native::decode(
                rows.clone(),
                &source,
                &workspace,
                136,
                &error
            ))
            .is_err()
        );
    }
}

#[test]
fn native_success_reply_cannot_exceed_echoed_policy() {
    let (rows, protected) = inputs(&[(1, 1, false), (1, 1, false)]);
    for limits in [policy(1, 2, 2), policy(2, 1, 2), policy(2, 2, 1)] {
        let (source, workspace) = native::encode(&rows, &limits, &protected);
        let mut reply = vec![0_u8; 144];
        reply[64..128].copy_from_slice(&workspace[..64]);
        for (index, value) in [1_u64, 0, 2, 2, 2, 2, 2, 2].into_iter().enumerate() {
            reply[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
        }
        reply[128..136].copy_from_slice(&1_u64.to_le_bytes());
        reply[136..144].copy_from_slice(&1_u64.to_le_bytes());
        assert!(
            std::panic::catch_unwind(|| native::decode(
                rows.clone(),
                &source,
                &workspace,
                144,
                &reply
            ))
            .is_err()
        );
    }
}
