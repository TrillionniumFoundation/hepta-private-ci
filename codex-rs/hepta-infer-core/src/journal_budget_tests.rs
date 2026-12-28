use super::*;
use pretty_assertions::assert_eq;

fn budget(values: [u64; 6], line: u64, total: u64) -> Budget {
    Budget {
        journal_bytes: values[0],
        encoded_bytes: values[1],
        capture_reserved_bytes: values[2],
        neuron_reserved_bytes: values[3],
        new_response_reserved_bytes: values[4],
        dispatch_output_headroom_bytes: values[5],
        maximum_line_bytes: line,
        maximum_journal_bytes: total,
    }
}

#[test]
fn unsigned_boundaries_and_overflow_precedence_match_widened_arithmetic() {
    for first in 0..6 {
        for second in 0..6 {
            for left in [0, 1, u64::MAX - 1, u64::MAX] {
                for right in [0, 1, 2, u64::MAX] {
                    for limit in [0, 1, u64::MAX] {
                        let mut values = [0; 6];
                        values[first] = left;
                        values[second] = right;
                        let total: u128 = values.iter().map(|value| u128::from(*value)).sum();
                        let expected = if total > u128::from(u64::MAX) {
                            Err(Error::ArithmeticOverflow)
                        } else if values[1] > limit || total > u128::from(limit) {
                            Err(Error::CapacityExceeded)
                        } else {
                            Ok(())
                        };
                        assert_eq!(budget(values, limit, limit).validate(), expected);
                    }
                }
            }
        }
    }
}

#[test]
fn reply_admission_rejects_changed_echo_reserved_header_length_and_unknown_status() {
    let source = encode(budget([u64::MAX, 1, 2, 3, 4, 5], u64::MAX, u64::MAX));
    let mut reply = [0; REPLY_BYTES];
    reply[..8].copy_from_slice(&1_u64.to_le_bytes());
    reply[16..96].copy_from_slice(&source);
    for (status, expected) in [
        (0_u64, Ok(())),
        (1, Err(Error::ArithmeticOverflow)),
        (2, Err(Error::CapacityExceeded)),
    ] {
        reply[8..16].copy_from_slice(&status.to_le_bytes());
        assert_eq!(decode(&source, REPLY_BYTES as u32, &reply), expected);
    }
    for index in (0..8).chain(16..REPLY_BYTES) {
        let mut changed = reply;
        changed[index] ^= 1;
        assert!(
            std::panic::catch_unwind(|| decode(&source, REPLY_BYTES as u32, &changed)).is_err()
        );
    }
    for status in [3_u64, 256, u64::MAX] {
        let mut changed = reply;
        changed[8..16].copy_from_slice(&status.to_le_bytes());
        assert!(
            std::panic::catch_unwind(|| decode(&source, REPLY_BYTES as u32, &changed)).is_err()
        );
    }
    for written in [0, 111, 113, u32::MAX] {
        assert!(std::panic::catch_unwind(|| decode(&source, written, &reply)).is_err());
    }
}

#[cfg(feature = "hia-native")]
#[derive(Clone, Copy)]
pub(in crate::durable_control) enum Fault {
    Written,
    Byte(usize),
}

#[cfg(feature = "hia-native")]
thread_local! {
    static FAULT: std::cell::Cell<Option<Fault>> = const { std::cell::Cell::new(None) };
}

#[cfg(feature = "hia-native")]
pub(super) fn corrupt_reply(written: u32, reply: &mut [u8; REPLY_BYTES]) -> u32 {
    match FAULT.get() {
        None => written,
        Some(Fault::Written) => written + 1,
        Some(Fault::Byte(index)) => {
            reply[index] ^= 0xff;
            written
        }
    }
}

#[cfg(feature = "hia-native")]
pub(in crate::durable_control) fn with_fault<T>(fault: Fault, action: impl FnOnce() -> T) -> T {
    struct Reset;
    impl Drop for Reset {
        fn drop(&mut self) {
            FAULT.set(None);
        }
    }
    assert!(FAULT.replace(Some(fault)).is_none());
    let _reset = Reset;
    action()
}
