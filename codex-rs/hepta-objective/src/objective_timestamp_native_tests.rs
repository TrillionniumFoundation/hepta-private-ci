use pretty_assertions::assert_eq;

use super::MAX_UTC_MICROS;
use super::decode_reply;
use crate::ObjectiveAdmissionError;
use crate::ObjectiveError;

fn reply(words: [u64; 4]) -> [u8; 32] {
    let mut output = [0_u8; 32];
    for (word, bytes) in words.into_iter().zip(output.chunks_exact_mut(8)) {
        bytes.copy_from_slice(&word.to_le_bytes());
    }
    output
}

fn require_native_boundary(result: Result<Option<u64>, ObjectiveError>) {
    let error = result.expect_err("malformed reply must reject at the native boundary");
    assert_eq!(error, ObjectiveError::NativeBoundary);
    assert_eq!(error.code(), "OBJ-E010");
    assert!(!error.retryable());
    let admission = ObjectiveAdmissionError::from(error);
    assert_eq!(
        admission,
        ObjectiveAdmissionError::Compiler(ObjectiveError::NativeBoundary)
    );
    assert_eq!(admission.code(), "OBJ-E010");
    assert!(!admission.retryable());
}

#[test]
fn native_timestamp_reply_distinguishes_epoch_and_semantic_rejection() {
    assert_eq!(
        decode_reply(
            &reply([1, 0, 20, 0]),
            /*written*/ 32,
            /*original_length*/ 20
        ),
        Ok(Some(0))
    );
    assert_eq!(
        decode_reply(
            &reply([1, 0, 27, MAX_UTC_MICROS]),
            /*written*/ 32,
            /*original_length*/ 27
        ),
        Ok(Some(MAX_UTC_MICROS))
    );
    assert_eq!(
        decode_reply(
            &reply([1, 1, 20, 0]),
            /*written*/ 32,
            /*original_length*/ 20
        ),
        Ok(None)
    );
    assert_eq!(
        decode_reply(&reply([1, 1, u64::MAX, 0]), /*written*/ 32, u64::MAX),
        Ok(None)
    );
}

#[test]
fn native_timestamp_reply_rejects_wrong_extent_protocol_echo_or_status() {
    let valid = reply([1, 0, 20, 0]);
    for written in [0, 31, 33, u32::MAX] {
        require_native_boundary(decode_reply(&valid, written, /*original_length*/ 20));
    }
    for length in 0..32 {
        require_native_boundary(decode_reply(
            &valid[..length],
            /*written*/ 32,
            /*original_length*/ 20,
        ));
    }
    let mut extra = valid.to_vec();
    extra.push(0);
    require_native_boundary(decode_reply(
        &extra, /*written*/ 32, /*original_length*/ 20,
    ));
    for words in [
        [0, 0, 20, 0],
        [2, 0, 20, 0],
        [1, 0, 19, 0],
        [1, 2, 20, 0],
        [1, u64::MAX, 20, 0],
        [1, 1, 20, 1],
        [1, 0, 20, MAX_UTC_MICROS + 1],
    ] {
        require_native_boundary(decode_reply(
            &reply(words),
            /*written*/ 32,
            /*original_length*/ 20,
        ));
    }
    for length in [0, 19, 21, 28, u64::MAX] {
        require_native_boundary(decode_reply(
            &reply([1, 0, length, 0]),
            /*written*/ 32,
            length,
        ));
    }
}
