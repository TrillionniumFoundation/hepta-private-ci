use super::*;
use native::Step;

#[derive(Debug, Eq, PartialEq)]
enum Outcome {
    Value(u64),
    Invalid,
    Panic,
}

fn outcome(f: impl FnOnce() -> Result<u64, AutomationError> + std::panic::UnwindSafe) -> Outcome {
    match std::panic::catch_unwind(f) {
        Ok(Ok(value)) => Outcome::Value(value),
        Ok(Err(AutomationError::Invalid)) => Outcome::Invalid,
        Ok(Err(error)) => panic!("unexpected boundary error: {error:?}"),
        Err(_) => Outcome::Panic,
    }
}

fn reply(step: Step, fields: [u64; 5], status: u64, value: u64) -> [u8; native::REPLY_BYTES] {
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
    let mut bytes = [0_u8; native::REPLY_BYTES];
    for (target, word) in bytes.chunks_exact_mut(8).zip(words) {
        target.copy_from_slice(&word.to_le_bytes());
    }
    bytes
}

#[test]
fn checked_arithmetic_preserves_full_u64_boundaries() {
    assert_eq!(baseline(u64::MAX, 0), Ok(u64::MAX));
    assert_eq!(baseline(u64::MAX, 1), Err(AutomationError::Invalid));
    assert_eq!(baseline(i64::MAX as u64, 1), Ok(1_u64 << 63));
    assert_eq!(first_after(1100, 100, 1450), Ok(1500));
    assert_eq!(latest_not_after(1100, 100, 1450), Ok(1400));
    assert_eq!(first_after(0, 1, u64::MAX), Err(AutomationError::Invalid));
    assert_eq!(first_after(1, u64::MAX, 1), Err(AutomationError::Invalid));
    assert_eq!(latest_not_after(0, 1, u64::MAX), Ok(u64::MAX));
    assert_eq!(latest_not_after(1, u64::MAX, u64::MAX), Ok(1));
    assert_eq!(first_after(u64::MAX, 1, u64::MAX - 1), Ok(u64::MAX));
}

#[test]
fn private_zero_division_is_distinct_from_checked_catch_up_error() {
    for calculate in [first_after, latest_not_after] {
        assert_eq!(calculate(1, 0, 0), Ok(1));
        assert_eq!(outcome(|| calculate(0, 0, 0)), Outcome::Panic);
        assert_eq!(outcome(|| calculate(0, 0, u64::MAX)), Outcome::Panic);
    }
    assert_eq!(
        initial_catch_up_remaining(0, 0, 0, 10),
        Err(AutomationError::Invalid)
    );
    assert_eq!(
        initial_catch_up_remaining(1, 0, 0, 10),
        Err(AutomationError::Invalid)
    );
}

#[test]
fn initial_catch_up_preserves_u16_cap_and_saturating_remaining() {
    assert_eq!(initial_catch_up_remaining(1000, 1000, 5000, 0), Ok(0));
    assert_eq!(initial_catch_up_remaining(1000, 1000, 5000, 1), Ok(0));
    assert_eq!(initial_catch_up_remaining(1000, 1000, 5000, 3), Ok(2));
    assert_eq!(initial_catch_up_remaining(1000, 1000, 5000, 10), Ok(4));
    assert_eq!(
        initial_catch_up_remaining(1, 1, u64::MAX, u16::MAX),
        Ok(u16::MAX - 1)
    );
    assert_eq!(
        initial_catch_up_remaining(0, 1, u64::MAX, u16::MAX),
        Err(AutomationError::Invalid)
    );
    assert_eq!(
        initial_catch_up_remaining(10, 1, 9, 10),
        Err(AutomationError::Invalid)
    );
}

#[test]
fn borrowed_reply_requires_exact_identity_and_protocol_status() {
    let fields = [1100, 100, 1450, 0, 0];
    let request = native::encode(Step::FirstAfter, fields);
    assert_eq!(request.len(), native::REQUEST_BYTES);
    let words: Vec<u64> = request
        .chunks_exact(8)
        .map(|part| u64::from_le_bytes(part.try_into().unwrap()))
        .collect();
    assert_eq!(words, vec![1, 2, 1100, 100, 1450, 0, 0, 0]);
    let correct = reply(Step::FirstAfter, fields, 0, 1500);
    assert_eq!(
        native::decode(&correct, 80, Step::FirstAfter, fields),
        Ok(1500)
    );
    for written in [0, 79, 81, u32::MAX - 1, u32::MAX] {
        assert_eq!(
            native::decode(&correct, written, Step::FirstAfter, fields),
            Err(AutomationError::Corrupt)
        );
    }
    for word in [0, 1, 4, 5, 6, 7, 8, 9] {
        let mut changed = correct;
        changed[word * 8] ^= 1;
        assert_eq!(
            native::decode(&changed, 80, Step::FirstAfter, fields),
            Err(AutomationError::Corrupt)
        );
    }
    for (status, value) in [(3, 0), (1, 1), (2, 1), (u64::MAX, 0)] {
        assert_eq!(
            native::decode(
                &reply(Step::FirstAfter, fields, status, value),
                80,
                Step::FirstAfter,
                fields
            ),
            Err(AutomationError::Corrupt)
        );
    }
    assert_eq!(
        native::decode(
            &reply(Step::FirstAfter, fields, 1, 0),
            80,
            Step::FirstAfter,
            fields
        ),
        Err(AutomationError::Invalid)
    );
    assert_eq!(
        native::decode(
            &reply(Step::FirstAfter, fields, 2, 0),
            80,
            Step::FirstAfter,
            fields
        ),
        Err(AutomationError::Corrupt)
    );
    let catch_fields = [0, 1, 10, u64::from(u16::MAX), 0];
    assert_eq!(
        native::decode(
            &reply(Step::InitialCatchUp, catch_fields, 0, 65536),
            80,
            Step::InitialCatchUp,
            catch_fields
        ),
        Err(AutomationError::Corrupt)
    );
    let zero_fields = [0, 0, 0, 0, 0];
    for step in [Step::FirstAfter, Step::LatestNotAfter] {
        assert_eq!(
            outcome(|| native::decode(&reply(step, zero_fields, 2, 0), 80, step, zero_fields)),
            Outcome::Panic
        );
    }
    for step in [Step::Baseline, Step::InitialCatchUp] {
        assert_eq!(
            native::decode(&reply(step, zero_fields, 2, 0), 80, step, zero_fields),
            Err(AutomationError::Corrupt)
        );
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_interval_math_matches_original_full_width_vectors() {
    let values = [
        0,
        1,
        2,
        999,
        1000,
        65535,
        u64::from(u32::MAX),
        i64::MAX as u64,
        u64::MAX - 1,
        u64::MAX,
    ];
    for first in values {
        for interval in values {
            assert_eq!(
                baseline(first, interval),
                oracle::baseline(first, interval),
                "baseline {first} {interval}"
            );
            for now in values {
                assert_eq!(
                    outcome(|| first_after(first, interval, now)),
                    outcome(|| oracle::first_after(first, interval, now)),
                    "first_after {first} {interval} {now}"
                );
                assert_eq!(
                    outcome(|| latest_not_after(first, interval, now)),
                    outcome(|| oracle::latest_not_after(first, interval, now)),
                    "latest_not_after {first} {interval} {now}"
                );
                for maximum in [0, 1, 2, 1024, u16::MAX] {
                    assert_eq!(
                        initial_catch_up_remaining(first, interval, now, maximum),
                        oracle::initial_catch_up_remaining(first, interval, now, maximum),
                        "catch_up {first} {interval} {now} {maximum}"
                    );
                }
            }
        }
    }
}
