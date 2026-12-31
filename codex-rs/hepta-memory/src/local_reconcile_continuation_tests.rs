//! Adversarial reply tests, not HIA/native qualification. Root runs later.
use super::ContinuationPolicy;
use super::Decision;
use super::Frame;
use super::LocalLeaseOutboxError;
use super::LocalReconcileOutcome;
use super::REPLY_BYTES;
struct ReplyOnly([u64; 12]);
impl ContinuationPolicy for ReplyOnly {
    fn call(&mut self, _input: &[u8], output: &mut [u8]) -> Result<u32, LocalLeaseOutboxError> {
        for (index, word) in self.0.iter().enumerate() {
            output[index * 8..index * 8 + 8].copy_from_slice(&word.to_le_bytes());
        }
        Ok(REPLY_BYTES as u32)
    }
}
fn completed(phase: u64, response: u64) -> Frame {
    let mut frame = Frame::new(LocalReconcileOutcome::Committed, /*owner_scope*/ 73);
    frame.words[1] = phase;
    frame.words[2] = response;
    frame.words[33] = 42;
    if response == 2 || response == 3 {
        frame.words[34] = 1;
    }
    frame
}
fn reply(frame: &Frame, action: u64, sql: u64, error: u64, mode: u64) -> ReplyOnly {
    ReplyOnly([
        2,
        action,
        sql,
        error,
        42,
        mode,
        2,
        frame.words[34],
        73,
        0,
        frame.words[1],
        0,
    ])
}
#[test]
fn rejects_a_receipt_before_insert_and_commit() {
    // Previously this framing-valid reply could use the already-derived id
    // and return success while dropping an uncommitted transaction.
    let frame = completed(/*phase*/ 16, /*response*/ 1);
    let mut early = reply(
        &frame, /*action*/ 20, /*sql*/ 0, /*error*/ 0, /*mode*/ 1,
    );
    assert!(frame.next(&mut early).is_err());
}
#[test]
fn rejects_repeating_effects_or_crossing_replay_commit_modes() {
    for (phase, action, sql, mode) in [
        (17, 17, 10, 0),
        (18, 18, 0, 0),
        (19, 19, 0, 0),
        (18, 20, 0, 2),
        (19, 20, 0, 1),
    ] {
        let frame = completed(phase, /*response*/ 1);
        let mut repeated = reply(&frame, action, sql, /*error*/ 0, mode);
        assert!(frame.next(&mut repeated).is_err());
    }
}
#[test]
fn failed_or_unknown_completion_cannot_produce_success_or_an_effect() {
    for response in [2, 3] {
        let frame = completed(/*phase*/ 18, response);
        for (action, sql, mode) in [(20, 0, 1), (17, 10, 0), (18, 0, 0)] {
            let mut invalid = reply(&frame, action, sql, /*error*/ 0, mode);
            assert!(frame.next(&mut invalid).is_err());
        }
    }
    let frame = completed(/*phase*/ 18, /*response*/ 2);
    let mut error = reply(
        &frame, /*action*/ 0, /*sql*/ 0, /*error*/ 1, /*mode*/ 0,
    );
    assert_eq!(
        frame
            .next(&mut error)
            .expect("exact retained original error"),
        Decision {
            action: 0,
            sql_id: 0,
            error: 1,
            sequence: 42,
            receipt_mode: 0
        }
    );
    let frame = completed(/*phase*/ 19, /*response*/ 3);
    let mut unknown = reply(
        &frame, /*action*/ 21, /*sql*/ 0, /*error*/ 17, /*mode*/ 0,
    );
    assert_eq!(
        frame.next(&mut unknown).expect("unresolved owner recovery"),
        Decision {
            action: 21,
            sql_id: 0,
            error: 17,
            sequence: 42,
            receipt_mode: 0
        }
    );
}
#[test]
fn only_the_successful_corresponding_commit_yields_its_complete_receipt_decision() {
    for (phase, mode) in [(18, 1), (19, 2)] {
        let frame = completed(phase, /*response*/ 1);
        let mut committed = reply(
            &frame, /*action*/ 20, /*sql*/ 0, /*error*/ 0, mode,
        );
        assert_eq!(
            frame
                .next(&mut committed)
                .expect("corresponding completed commit"),
            Decision {
                action: 20,
                sql_id: 0,
                error: 0,
                sequence: 42,
                receipt_mode: mode
            }
        );
        let mut changed_sequence = reply(
            &frame, /*action*/ 20, /*sql*/ 0, /*error*/ 0, mode,
        );
        changed_sequence.0[4] = 43;
        assert!(frame.next(&mut changed_sequence).is_err());
        // A successful COMMIT has no business-error exit. In particular it
        // cannot be reclassified as the earlier negative-sequence failure.
        for code in 2..=18 {
            let mut impossible_error = reply(
                &frame, /*action*/ 0, /*sql*/ 0, code, /*mode*/ 0,
            );
            assert!(frame.next(&mut impossible_error).is_err());
        }
    }
}

#[test]
fn historical_text_uses_full_lengths_and_bounded_witnesses_without_changing_errors() {
    let long_fence = vec![b'f'; 65_537];
    let long_state = format!("rolled_back{}", "suffix".repeat(20_000));
    let mut frame = Frame::new(LocalReconcileOutcome::Committed, /*owner_scope*/ 73);
    frame.span(/*index*/ 4, &long_fence);
    frame.span(/*index*/ 5, &long_fence);
    frame.span(/*index*/ 6, &long_fence);
    frame.span(/*index*/ 9, long_state.as_bytes());
    let encoded = frame.encode().expect("bounded witness frame");
    let word = |index: usize| {
        u64::from_le_bytes(encoded[index * 8..index * 8 + 8].try_into().expect("word"))
    };
    assert_eq!(word(0), 2);
    assert_eq!(
        [word(35), word(36), word(37), word(38)],
        [65_537, 65_537, 65_537, long_state.len() as u64]
    );
    assert_eq!(
        [word(49), word(51), word(53), word(59)],
        [256, 256, 256, 11]
    );
    assert_eq!(encoded.len(), 512 + 3 * 256 + 11);
    for index in 4..=6 {
        let offset = word(40 + 2 * index) as usize;
        assert_eq!(&encoded[offset..offset + 256], &long_fence[..256]);
    }
    assert_eq!(&encoded[encoded.len() - 11..], b"rolled_back");
    let actual = super::semantic_error(
        /*code*/ 18,
        "occurrence",
        super::LocalOutcomeState::Indeterminate,
        Some(&long_state),
    );
    match actual {
        LocalLeaseOutboxError::Corrupt(message) => {
            assert_eq!(message, format!("unknown lease state {long_state:?}"))
        }
        other => panic!("unexpected original error: {other:?}"),
    }
}
