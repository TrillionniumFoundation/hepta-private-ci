use super::*;

fn framed_reply(source: &[u8; SOURCE_BYTES], status: u64) -> [u8; REPLY_BYTES] {
    let mut reply = [0; REPLY_BYTES];
    reply[..8].copy_from_slice(&1_u64.to_le_bytes());
    reply[8..16].copy_from_slice(&status.to_le_bytes());
    reply[16..144].copy_from_slice(source);
    reply
}

#[test]
fn complete_counter_domains_survive_both_encodings() {
    let values = [
        u64::MAX,
        1_u64 << 63,
        (1_u64 << 63) - 1,
        1_u64 << 32,
        (1_u64 << 32) - 1,
        0,
        1,
        u64::MAX - 1,
        17,
        19,
        2,
        31,
        29,
        2,
    ];
    let mut legacy_values = [0; 8];
    legacy_values.copy_from_slice(&values[..8]);
    for counts in [Counts::Legacy(legacy_values), Counts::Durable(values)] {
        let source = encode(counts);
        let decoded: Vec<_> = source
            .chunks_exact(8)
            .map(|bytes| {
                let mut word = [0; 8];
                word.copy_from_slice(bytes);
                u64::from_le_bytes(word)
            })
            .collect();
        let expected = match counts {
            Counts::Legacy(values) => [vec![1, 0], values.to_vec(), vec![0; 6]].concat(),
            Counts::Durable(values) => [vec![1, 1], values.to_vec()].concat(),
        };
        assert_eq!(decoded, expected);
    }
}

#[test]
fn complete_echo_cannot_forge_success_or_change_error_precedence() {
    for (counts, status, expected) in [
        (Counts::Legacy([0; 8]), 0, Ok(())),
        (
            Counts::Legacy([1, 0, 0, 0, 0, 0, 0, 0]),
            1,
            Err(AccountingError::InvalidLossAccounting),
        ),
        (
            Counts::Legacy([1, 0, 0, 0, 0, 1, 0, 0]),
            1,
            Err(AccountingError::InvalidLossAccounting),
        ),
        (
            Counts::Legacy([0, 0, 0, 0, 0, 1, 0, 0]),
            2,
            Err(AccountingError::ProtectedReferenceLost),
        ),
        (Counts::Legacy([9, 0, 0, 0, 9, 7, 7, 2]), 0, Ok(())),
        (
            Counts::Durable([0, 0, 0, 0, 0, 1, 0, 0, 0, u64::MAX, 1, 0, 0, 0]),
            1,
            Err(AccountingError::InvalidLossAccounting),
        ),
    ] {
        let source = encode(counts);
        assert_eq!(
            decode(&source, REPLY_BYTES as u32, &framed_reply(&source, status)),
            expected
        );
        for changed_status in (0..3).filter(|value| *value != status) {
            let changed = framed_reply(&source, changed_status);
            assert!(
                std::panic::catch_unwind(|| decode(&source, REPLY_BYTES as u32, &changed)).is_err()
            );
        }
    }
}

#[test]
fn every_schema_echo_and_reserved_byte_is_bound() {
    let source = encode(Counts::Legacy([0; 8]));
    let original = framed_reply(&source, 0);
    for position in (0..8).chain(16..REPLY_BYTES) {
        let mut changed = original;
        changed[position] ^= 1;
        assert!(
            std::panic::catch_unwind(|| decode(&source, REPLY_BYTES as u32, &changed)).is_err()
        );
    }
}

#[test]
fn short_invalid_and_wide_unknown_statuses_are_rejected() {
    let source = encode(Counts::Durable([0; 14]));
    let reply = framed_reply(&source, 0);
    for written in [
        0,
        1,
        REPLY_BYTES as u32 - 1,
        REPLY_BYTES as u32 + 1,
        u32::MAX - 1,
        u32::MAX,
    ] {
        assert!(std::panic::catch_unwind(|| decode(&source, written, &reply)).is_err());
    }
    for status in [3, 1_u64 << 32, (1_u64 << 32) + 1, 1_u64 << 63, u64::MAX] {
        let reply = framed_reply(&source, status);
        assert!(std::panic::catch_unwind(|| decode(&source, REPLY_BYTES as u32, &reply)).is_err());
    }
}
