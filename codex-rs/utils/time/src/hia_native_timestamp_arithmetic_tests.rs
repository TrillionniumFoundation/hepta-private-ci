use super::Operation;
use super::REPLY_BYTES;
use super::ReplyError;
use super::admit;
use pretty_assertions::assert_eq;

fn reply(words: [u64; 9]) -> [u8; REPLY_BYTES] {
    let mut bytes = [0_u8; REPLY_BYTES];
    for (slot, word) in bytes.chunks_exact_mut(8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    bytes
}

#[test]
fn arithmetic_admission_checks_extent_operation_and_every_echo() {
    let request = [1, 1, 59, 1_500_000_000, 0, 250_000_000, 0, 0];
    let words = [
        1,
        1,
        1,
        59,
        1_750_000_000,
        59,
        1_500_000_000,
        0,
        250_000_000,
    ];
    let complete = reply(words);
    assert_eq!(
        admit(Operation::Add, &request, &complete, 72),
        Ok(Some((59, 1_750_000_000)))
    );
    assert_eq!(
        admit(Operation::Add, &request, &complete, 71),
        Err(ReplyError::Extent)
    );
    assert_eq!(
        admit(Operation::Add, &request, &complete[..71], 72),
        Err(ReplyError::Extent)
    );
    for at in 0..9 {
        let mut changed = words;
        changed[at] ^= 1;
        let expected = match at {
            0 => Some(ReplyError::Schema),
            1 => Some(ReplyError::Operation),
            5..=8 => Some(ReplyError::RequestEcho),
            2..=4 => None,
            _ => unreachable!(),
        };
        if let Some(expected) = expected {
            assert_eq!(
                admit(Operation::Add, &request, &reply(changed), 72),
                Err(expected)
            );
        }
    }
    assert_eq!(
        admit(Operation::Subtract, &request, &complete, 72),
        Err(ReplyError::Operation)
    );
}

#[test]
fn arithmetic_admission_keeps_absent_decisions_distinct_from_invalid_replies() {
    let request = [1, 2, 0, 0, i64::MIN as u64, 0, 0, 0];
    let words = [1, 2, 0, 0, 0, 0, 0, i64::MIN as u64, 0];
    assert_eq!(
        admit(Operation::Subtract, &request, &reply(words), 72),
        Ok(None)
    );
    for (at, value) in [(2, 2), (3, 1), (4, 1)] {
        let mut changed = words;
        changed[at] = value;
        assert_eq!(
            admit(Operation::Subtract, &request, &reply(changed), 72),
            Err(ReplyError::Decision)
        );
    }
    let difference_request = [1, 3, 0, 0, 0, 0, 0, 0];
    assert_eq!(
        admit(
            Operation::Difference,
            &difference_request,
            &reply([1, 3, 0, 0, 0, 0, 0, 0, 0]),
            72
        ),
        Err(ReplyError::Decision)
    );
}

#[test]
fn arithmetic_admission_validates_final_timestamp_and_duration_shapes() {
    let request = [1, 1, 0, 0, 0, 0, 0, 0];
    for (seconds, nanos) in [
        (-8_334_601_228_801_i64, 0_i64),
        (8_210_266_876_800, 0),
        (0, -1),
        (0, 1_000_000_000),
        (59, 2_000_000_000),
    ] {
        assert_eq!(
            admit(
                Operation::Add,
                &request,
                &reply([1, 1, 1, seconds as u64, nanos as u64, 0, 0, 0, 0]),
                72
            ),
            Err(ReplyError::Timestamp)
        );
    }
    let request = [1, 3, 0, 0, 0, 0, 0, 0];
    for (seconds, fraction) in [
        (1_i64, -1_i64),
        (-1, 1),
        (0, 1_000_000_000),
        (0, -1_000_000_000),
    ] {
        assert_eq!(
            admit(
                Operation::Difference,
                &request,
                &reply([1, 3, 1, seconds as u64, fraction as u64, 0, 0, 0, 0]),
                72
            ),
            Err(ReplyError::Duration)
        );
    }
    for (seconds, fraction) in [
        (1_i64, 1_i64),
        (-1, -1),
        (0, -999_999_999),
        (0, 999_999_999),
    ] {
        assert_eq!(
            admit(
                Operation::Difference,
                &request,
                &reply([1, 3, 1, seconds as u64, fraction as u64, 0, 0, 0, 0]),
                72
            ),
            Ok(Some((seconds, fraction)))
        );
    }
}
