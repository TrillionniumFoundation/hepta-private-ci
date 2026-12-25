use pretty_assertions::assert_eq;

use super::*;

fn reply(step: Step, status: u64, value: u64, fields: [u64; 5]) -> [u8; REPLY_BYTES] {
    let words = [
        1,
        step as u64,
        status,
        value,
        fields[0],
        fields[1],
        fields[2],
        fields[3],
        fields[4],
        0,
    ];
    let mut result = [0_u8; REPLY_BYTES];
    for (target, word) in result.chunks_exact_mut(8).zip(words) {
        target.copy_from_slice(&word.to_le_bytes());
    }
    result
}

#[test]
fn request_preserves_full_width_fields_and_signed_clock_bits() {
    let fields = [u64::MAX, 1 << 63, 0, u64::MAX - 1, 1];
    let actual = encode(Step::Deadline, fields);
    let expected: Vec<u8> = [1, 5, u64::MAX, 1 << 63, 0, u64::MAX - 1, 1, 0]
        .into_iter()
        .flat_map(u64::to_le_bytes)
        .collect();
    assert_eq!(actual.as_slice(), expected);
}

#[test]
fn reply_is_bound_to_all_input_words_and_exact_extent() {
    let fields = [u64::MAX - 1, 0, 0, 0, 0];
    let valid = reply(Step::Counter, /*status*/ 0, u64::MAX, fields);
    assert_eq!(
        decode_reply(&valid, /*written*/ 80, Step::Counter, fields).unwrap(),
        Reply {
            status: 0,
            value: u64::MAX
        }
    );
    for written in [0, 1, 79, 81, u32::MAX] {
        assert!(matches!(
            decode_reply(&valid, written, Step::Counter, fields),
            Err(DurableOperationError::NativeBoundary)
        ));
    }
    for word in [0, 1, 4, 5, 6, 7, 8, 9] {
        let mut changed = valid;
        changed[word * 8] ^= 1;
        assert!(matches!(
            decode_reply(&changed, /*written*/ 80, Step::Counter, fields),
            Err(DurableOperationError::NativeBoundary)
        ));
    }
}

#[test]
fn reply_decisions_are_specific_to_the_requested_transition() {
    for (step, status, value) in [
        (Step::Eligibility, 0, 2),
        (Step::Eligibility, 1, 0),
        (Step::Generation, 2, 0),
        (Step::Generation, 1, 1),
        (Step::Attempts, 0, 0),
        (Step::Attempts, 0, 17),
        (Step::Attempts, 2, 1),
        (Step::Counter, 0, 0),
        (Step::Counter, 3, 1),
        (Step::Deadline, 2, 0),
        (Step::Deadline, 3, 1),
    ] {
        let fields = [1, 0, 0, 0, 0];
        assert!(matches!(
            decode_reply(
                &reply(step, status, value, fields),
                /*written*/ 80,
                step,
                fields
            ),
            Err(DurableOperationError::NativeBoundary)
        ));
    }
}

#[test]
fn each_original_outcome_keeps_its_reply_class() {
    for (step, status, value) in [
        (Step::Eligibility, 0, 0),
        (Step::Eligibility, 0, 1),
        (Step::Generation, 0, 0),
        (Step::Generation, 1, 0),
        (Step::Attempts, 0, 16),
        (Step::Attempts, 2, 0),
        (Step::Counter, 0, 1 << 63),
        (Step::Counter, 3, 0),
        (Step::Deadline, 0, u64::MAX),
        (Step::Deadline, 3, 0),
    ] {
        let fields = [1, 0, 0, 0, 0];
        assert_eq!(
            decode_reply(
                &reply(step, status, value, fields),
                /*written*/ 80,
                step,
                fields
            )
            .unwrap(),
            Reply { status, value }
        );
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_transition_keeps_signed_eligibility_and_wide_counter_boundaries() {
    use crate::DurableOperationState;
    use crate::claim_transition;

    assert!(claim_transition::eligible(DurableOperationState::Prepared, "queued", -1, 0).unwrap());
    assert!(
        !claim_transition::eligible(DurableOperationState::Prepared, "queuedx", -1, 0).unwrap()
    );
    assert!(!claim_transition::eligible(DurableOperationState::Prepared, "queue", -1, 0).unwrap());
    assert!(!claim_transition::eligible(DurableOperationState::Prepared, "éééé", -1, 0).unwrap());
    claim_transition::generation(
        /*owner*/ u64::MAX,
        /*ledger*/ u64::MAX,
        /*outbox*/ 0,
    )
    .unwrap();
    assert!(matches!(
        claim_transition::generation(/*owner*/ 1, /*ledger*/ 0, /*outbox*/ 2),
        Err(DurableOperationError::StaleGeneration)
    ));
    assert_eq!(claim_transition::next_attempt(15).unwrap(), Some(16));
    assert_eq!(claim_transition::next_attempt(u32::MAX).unwrap(), None);
    assert_eq!(
        claim_transition::next_counter(i64::MAX as u64).unwrap(),
        1 << 63
    );
    assert!(matches!(
        claim_transition::next_counter(u64::MAX),
        Err(DurableOperationError::Capacity)
    ));
    assert_eq!(
        claim_transition::deadline(/*now*/ -1, /*lease_ms*/ 1).unwrap(),
        0
    );
    assert!(matches!(
        claim_transition::deadline(i64::MAX, /*lease_ms*/ 1),
        Err(DurableOperationError::Capacity)
    ));
}
