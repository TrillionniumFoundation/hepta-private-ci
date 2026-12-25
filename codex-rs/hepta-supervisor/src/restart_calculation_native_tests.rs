#![allow(
    clippy::expect_used,
    reason = "native boundary regressions must fail immediately"
)]

use super::REPLY_BYTES;
use super::Step;
use super::decode;
use pretty_assertions::assert_eq;

fn encode(step: Step, fields: [u64; 8], status: u64, values: [u64; 3]) -> [u8; REPLY_BYTES] {
    let words = [
        1,
        step as u64,
        status,
        values[0],
        values[1],
        values[2],
        fields[0],
        fields[1],
        fields[2],
        fields[3],
        fields[4],
        fields[5],
        fields[6],
        fields[7],
        0,
    ];
    let mut output = [0; REPLY_BYTES];
    for (bytes, word) in output.chunks_exact_mut(8).zip(words) {
        bytes.copy_from_slice(&word.to_le_bytes());
    }
    output
}

#[test]
fn reply_requires_complete_identity_echo_and_reserved_zero() {
    let fields = [1, 100, 0, 2, 100, 100, 0, 100];
    let good = encode(Step::Claim, fields, /* status */ 0, [1, 100, 0]);
    let reply = decode(&good, REPLY_BYTES as u32, Step::Claim, fields).expect("valid reply");
    assert_eq!(reply.values, [1, 100, 0]);
    for index in [0, 1, 6, 7, 8, 9, 10, 11, 12, 13, 14] {
        let mut bad = good;
        bad[index * 8] ^= 1;
        assert!(decode(&bad, REPLY_BYTES as u32, Step::Claim, fields).is_err());
    }
    for length in [0, 119, 121, u32::MAX - 1, u32::MAX] {
        assert!(decode(&good, length, Step::Claim, fields).is_err());
    }
}

#[test]
fn claim_reply_rejects_unknown_status_and_noncanonical_values() {
    let fields = [1, 100, 0, 2, 100, 100, 0, 100];
    for (status, values) in [
        (0, [0, 100, 0]),
        (0, [3, 100, 0]),
        (0, [1, 0, 0]),
        (0, [1, 100, 1]),
        (1, [3, 100, 0]),
        (1, [0, 0, 0]),
        (2, [1, 0, 0]),
        (3, [0, 1, 0]),
        (4, [0, 0, 1]),
        (5, [0, 0, 0]),
        (u64::MAX, [0, 0, 0]),
    ] {
        assert!(
            decode(
                &encode(Step::Claim, fields, status, values),
                REPLY_BYTES as u32,
                Step::Claim,
                fields
            )
            .is_err()
        );
    }
    for status in 2..=4 {
        assert_eq!(
            decode(
                &encode(Step::Claim, fields, status, [0; 3]),
                REPLY_BYTES as u32,
                Step::Claim,
                fields
            )
            .expect("domain error")
            .status,
            status
        );
    }
}

#[test]
fn duration_reply_rejects_normalization_and_cross_step_statuses() {
    let fields = [1, u64::MAX, 999_999_999, 0, 0, 0, 0, 0];
    let good = encode(
        Step::Backoff,
        fields,
        /* status */ 0,
        [u64::MAX, 999_999_999, 0],
    );
    assert_eq!(
        decode(&good, REPLY_BYTES as u32, Step::Backoff, fields)
            .expect("max duration")
            .values,
        [u64::MAX, 999_999_999, 0]
    );
    for (status, values) in [
        (0, [0, 1_000_000_000, 0]),
        (0, [0, 0, 1]),
        (1, [0; 3]),
        (4, [0; 3]),
        (5, [1, 0, 0]),
        (6, [0; 3]),
    ] {
        assert!(
            decode(
                &encode(Step::Backoff, fields, status, values),
                REPLY_BYTES as u32,
                Step::Backoff,
                fields
            )
            .is_err()
        );
    }
    assert_eq!(
        decode(
            &encode(Step::Backoff, fields, /* status */ 5, [0; 3]),
            REPLY_BYTES as u32,
            Step::Backoff,
            fields
        )
        .expect("overflow")
        .status,
        5
    );
}
