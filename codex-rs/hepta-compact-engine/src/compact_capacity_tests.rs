use super::CompactionCapacityUsageV2;
use super::CompactionCapacityViolationV2;
use super::compact_capacity_native;

mod original {
    include!("../../../hia/tests/fixtures/compact_capacity/original_capacity.rs.txt");
}

const LIMITS: [usize; 6] = [
    64 * 1024 * 1024,
    128 * 1024 * 1024,
    128 * 1024 * 1024,
    64 * 1024 * 1024,
    320 * 1024 * 1024,
    448 * 1024 * 1024,
];

fn usage(values: [usize; 6]) -> CompactionCapacityUsageV2 {
    CompactionCapacityUsageV2 {
        semantic_payload_bytes: values[0],
        source_metadata_bytes: values[1],
        receipts_and_proof_bytes: values[2],
        archive_bytes: values[3],
        durable_transaction_bytes: values[4],
        transient_memory_bytes: values[5],
    }
}

fn assert_original(values: [usize; 6]) {
    let expected = original::CompactionCapacityUsageV2 {
        semantic_payload_bytes: values[0],
        source_metadata_bytes: values[1],
        receipts_and_proof_bytes: values[2],
        archive_bytes: values[3],
        durable_transaction_bytes: values[4],
        transient_memory_bytes: values[5],
    }
    .validate()
    .map_err(|error| error.to_string());
    assert_eq!(
        usage(values).validate().map_err(|error| error.to_string()),
        expected,
        "{values:?}"
    );
}

#[test]
fn original_capacity_threshold_product_and_first_error_order() {
    for mut row in 0..729 {
        let values = std::array::from_fn(|index| {
            let value = LIMITS[index] - 1 + row % 3;
            row /= 3;
            value
        });
        assert_original(values);
    }
    for mask in 0_u8..64 {
        let values = std::array::from_fn(|index| {
            if mask & (1 << index) == 0 {
                LIMITS[index]
            } else {
                usize::MAX
            }
        });
        assert_original(values);
    }
    assert_eq!(usage(LIMITS).validate(), Ok(()));
    assert_eq!(
        usage([usize::MAX; 6]).validate(),
        Err(CompactionCapacityViolationV2::SemanticPayload)
    );
}

#[test]
fn original_capacity_complete_usize_encoding_and_extremes() {
    for index in 0..6 {
        for count in [0, 1, usize::MAX / 2, usize::MAX / 2 + 1, usize::MAX] {
            let mut values = LIMITS;
            values[index] = count;
            assert_original(values);
            let source = compact_capacity_native::encode(usage(values));
            assert_eq!(
                &source[8 + index * 8..16 + index * 8],
                &(count as u64).to_le_bytes()
            );
        }
    }
    let mut state = 0x434f_4d50_4143_5455_u64;
    for _ in 0..4096 {
        let values = std::array::from_fn(|_| {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            state as usize
        });
        assert_original(values);
    }
}

fn reply(source: &[u8; 64], status: u64) -> [u8; 96] {
    let mut bytes = [0; 96];
    bytes[..8].copy_from_slice(&1_u64.to_le_bytes());
    bytes[8..16].copy_from_slice(&status.to_le_bytes());
    bytes[16..80].copy_from_slice(source);
    bytes
}

#[test]
fn native_reply_framing_and_unknown_status_are_invariant_failures() {
    let source = compact_capacity_native::encode(usage(LIMITS));
    let valid = reply(&source, 0);
    assert_eq!(compact_capacity_native::decode(&source, 96, &valid), Ok(()));
    for written in [0, 95, 97, u32::MAX] {
        assert!(
            std::panic::catch_unwind(|| compact_capacity_native::decode(&source, written, &valid))
                .is_err()
        );
    }
    for index in [0, 7, 16, 23, 24, 63, 72, 79, 80, 95] {
        let mut corrupt = valid;
        corrupt[index] ^= 1;
        assert!(
            std::panic::catch_unwind(|| compact_capacity_native::decode(&source, 96, &corrupt))
                .is_err()
        );
    }
    for status in [7, 255, 1_u64 << 63, u64::MAX] {
        let corrupt = reply(&source, status);
        assert!(
            std::panic::catch_unwind(|| compact_capacity_native::decode(&source, 96, &corrupt))
                .is_err()
        );
    }
}

#[test]
fn native_statuses_preserve_original_error_messages() {
    let source = compact_capacity_native::encode(usage(LIMITS));
    for (index, expected) in [
        "semantic payload capacity exceeded",
        "source metadata capacity exceeded",
        "receipt/proof capacity exceeded",
        "archive capacity exceeded",
        "durable transaction capacity exceeded",
        "transient memory capacity exceeded",
    ]
    .into_iter()
    .enumerate()
    {
        let actual =
            compact_capacity_native::decode(&source, 96, &reply(&source, index as u64 + 1));
        assert_eq!(actual.unwrap_err().to_string(), expected);
    }
}
