use super::Operation;
use super::REPLY_BYTES;
use super::ReplyError;
use super::admit;
use pretty_assertions::assert_eq;

fn reply(words: [u64; 9]) -> [u8; REPLY_BYTES] {
    let mut bytes = [0_u8; REPLY_BYTES];
    for (slot, word) in bytes.chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    bytes
}

#[test]
fn epoch_admission_checks_extent_tags_and_every_operand_echo() {
    let request = [1, 1, 1_000, 0, 0, 0, 0, 0];
    let words = [1, 1, 1, 1, 0, 0, 1_000, 0, 0];
    let complete = reply(words);
    assert_eq!(
        admit(
            Operation::FromMillis,
            &request,
            &complete,
            /*written*/ 72
        ),
        Ok(Some([1, 0, 0]))
    );
    assert_eq!(
        admit(
            Operation::FromMillis,
            &request,
            &complete,
            /*written*/ 71
        ),
        Err(ReplyError::Extent)
    );
    assert_eq!(
        admit(
            Operation::FromMillis,
            &request,
            &complete[..71],
            /*written*/ 72
        ),
        Err(ReplyError::Extent)
    );
    for (at, expected) in [
        (0, ReplyError::Schema),
        (1, ReplyError::Operation),
        (6, ReplyError::RequestEcho),
        (7, ReplyError::RequestEcho),
        (8, ReplyError::RequestEcho),
    ] {
        let mut changed = words;
        changed[at] ^= 1;
        assert_eq!(
            admit(
                Operation::FromMillis,
                &request,
                &reply(changed),
                /*written*/ 72
            ),
            Err(expected)
        );
    }
}

#[test]
fn epoch_admission_keeps_optional_absence_and_mandatory_results_distinct() {
    for operation in [
        Operation::FromMillis,
        Operation::Nanos,
        Operation::Duration,
        Operation::FromClock,
    ] {
        let request = [1, operation as u64, 0, 0, 0, 0, 0, 0];
        let words = [1, operation as u64, 0, 0, 0, 0, 0, 0, 0];
        assert_eq!(
            admit(operation, &request, &reply(words), /*written*/ 72),
            Ok(None)
        );
        for at in 2..6 {
            let mut changed = words;
            changed[at] = 2;
            assert_eq!(
                admit(operation, &request, &reply(changed), /*written*/ 72),
                Err(ReplyError::Decision)
            );
        }
    }
    for operation in [Operation::Millis, Operation::ToClock] {
        let request = [1, operation as u64, 0, 0, 0, 0, 0, 0];
        let words = [1, operation as u64, 0, 0, 0, 0, 0, 0, 0];
        assert_eq!(
            admit(operation, &request, &reply(words), /*written*/ 72),
            Err(ReplyError::Decision)
        );
    }
}

#[test]
fn epoch_admission_rejects_invalid_timestamp_scalar_duration_and_clock_shapes() {
    for (operation, result, expected) in [
        (
            Operation::FromMillis,
            [(-8_334_601_228_801_i64) as u64, 0, 0],
            ReplyError::Timestamp,
        ),
        (
            Operation::FromClock,
            [0, 1_000_000_000, 0],
            ReplyError::Timestamp,
        ),
        (Operation::FromMillis, [0, 0, 1], ReplyError::Timestamp),
        (Operation::Millis, [0, 1, 0], ReplyError::Scalar),
        (Operation::Nanos, [0, 0, 1], ReplyError::Scalar),
        (
            Operation::Duration,
            [i64::MAX as u64 + 1, 0, 0],
            ReplyError::Duration,
        ),
        (
            Operation::Duration,
            [9_223_372_036_854_775, 807_000_001, 0],
            ReplyError::Duration,
        ),
        (
            Operation::Duration,
            [0, 1_000_000_000, 0],
            ReplyError::Duration,
        ),
        (Operation::ToClock, [2, 0, 1], ReplyError::Clock),
        (Operation::ToClock, [1, 0, 0], ReplyError::Clock),
        (
            Operation::ToClock,
            [1, 8_334_601_228_800, 1],
            ReplyError::Clock,
        ),
        (
            Operation::ToClock,
            [0, 8_210_266_876_801, 0],
            ReplyError::Clock,
        ),
        (Operation::ToClock, [0, 0, 1_000_000_000], ReplyError::Clock),
    ] {
        let request = [1, operation as u64, 0, 0, 0, 0, 0, 0];
        let words = [
            1,
            operation as u64,
            1,
            result[0],
            result[1],
            result[2],
            0,
            0,
            0,
        ];
        assert_eq!(
            admit(operation, &request, &reply(words), /*written*/ 72),
            Err(expected)
        );
    }
}
