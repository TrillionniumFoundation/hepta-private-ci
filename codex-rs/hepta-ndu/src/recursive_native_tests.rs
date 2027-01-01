use super::super::RecursiveUtilityReceipt;
use super::super::UtilityEvent;
use super::super::evaluate_recursive_utility;
use super::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use std::cell::Cell;

mod original {
    use super::RecursiveUtilityError;
    use super::RecursiveUtilityPath;
    use super::RecursiveUtilityReceipt;
    use crate::NduError;
    use codex_hepta_types::AuthorityPosture;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::FixedQ32;
    use std::collections::BTreeSet;
    const SCALE: i128 = 1_i128 << 32;
    const HALF_SCALE: i128 = SCALE / 2;
    include!("../../../hia/tests/fixtures/ndu_recursive/original_mul.rs.txt");
    include!("../../../hia/tests/fixtures/ndu_recursive/original_evaluate.rs.txt");
}

#[derive(Clone, Copy)]
enum Corruption {
    Byte(usize),
    Word(usize, u64),
    Written(u32),
}

thread_local! {
    static CALLS: Cell<usize> = const { Cell::new(0) };
    static CORRUPTION: Cell<Option<Corruption>> = const { Cell::new(None) };
}

pub(super) fn observe_reply(written: u32, output: &mut [u8]) -> u32 {
    CALLS.with(|calls| calls.set(calls.get() + 1));
    match CORRUPTION.with(Cell::take) {
        Some(Corruption::Byte(at)) => {
            output[at] ^= 128;
            written
        }
        Some(Corruption::Word(at, value)) => {
            output[at * 8..at * 8 + 8].copy_from_slice(&value.to_le_bytes());
            written
        }
        Some(Corruption::Written(value)) => value,
        None => written,
    }
}

fn reset() {
    CALLS.with(|value| value.set(0));
    CORRUPTION.with(|value| value.set(None));
}

fn path(
    count: usize,
    lower: i64,
    upper: i64,
    terminal: i64,
    instant: i64,
    discount: i64,
) -> RecursiveUtilityPath {
    let digest = Digest32::from_array([3; 32]);
    RecursiveUtilityPath {
        objective_digest: digest,
        episode_digest: digest,
        coefficient_digest: digest,
        units_digest: digest,
        terminal_outcome_digest: digest,
        terminal: FixedQ32::from_raw(terminal),
        lower: FixedQ32::from_raw(lower),
        upper: FixedQ32::from_raw(upper),
        events: (0..count)
            .map(|index| {
                let mut bytes = [0; 32];
                let sequence = index as u64 + 1;
                bytes[..8].copy_from_slice(&sequence.to_be_bytes());
                UtilityEvent {
                    sequence,
                    event_digest: Digest32::from_array(bytes),
                    preference_digest: Digest32::from_array([7; 32]),
                    instant: FixedQ32::from_raw(instant),
                    discount: FixedQ32::from_raw(discount),
                }
            })
            .collect(),
    }
}

fn compare(input: &RecursiveUtilityPath) -> Result<RecursiveUtilityReceipt, RecursiveUtilityError> {
    let before = input.clone();
    let expected = original::evaluate_recursive_utility(input);
    reset();
    let actual = evaluate_recursive_utility(input);
    assert_eq!(&actual, &expected);
    assert_eq!(*input, before);
    #[cfg(feature = "hia-native")]
    CALLS.with(|calls| assert_eq!(calls.get(), usize::from(expected.is_ok())));
    actual
}

fn original_reply(input: &RecursiveUtilityPath) -> Vec<u8> {
    let receipt = original::evaluate_recursive_utility(input).expect("valid original fixture");
    let source = encode(input).expect("bounded frame");
    let mut output = Vec::new();
    for value in [
        1,
        0,
        input.events.len() as u64,
        u64::from(receipt.projection_count),
        (receipt.values.len() * 8) as u64,
        source.len() as u64,
    ] {
        output.extend_from_slice(&value.to_le_bytes());
    }
    output.extend_from_slice(&source);
    for value in receipt.values {
        output.extend_from_slice(&value.raw().to_le_bytes());
    }
    output.extend_from_slice(&[0; 16]);
    output
}

#[test]
fn complete_receipts_match_original_signed_and_rounding_boundaries() {
    let q = 1_i64 << 32;
    let values = [
        i64::MIN,
        i64::MIN + 1,
        -q,
        -q / 2,
        -3,
        -2,
        -1,
        0,
        1,
        2,
        3,
        q / 2,
        q,
        i64::MAX - 1,
        i64::MAX,
    ];
    let discounts = [0, 1, 2, q / 2 - 1, q / 2, q / 2 + 1, q - 1, q];
    for terminal in values {
        for instant in values {
            for discount in discounts {
                let input = path(3, i64::MIN, i64::MAX, terminal, instant, discount);
                let receipt = compare(&input).expect("valid full-width utility");
                assert_eq!(receipt.values.len(), 4);
                assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
            }
        }
    }
}

#[test]
fn exact_positive_and_negative_half_ties_keep_even_results() {
    let q = 1_i64 << 32;
    for (terminal, result) in [
        (-7, -4),
        (-5, -2),
        (-3, -2),
        (-1, 0),
        (1, 0),
        (3, 2),
        (5, 2),
        (7, 4),
    ] {
        let input = path(1, i64::MIN, i64::MAX, terminal, 0, q / 2);
        let receipt = compare(&input).expect("half tie");
        assert_eq!(receipt.values[0].raw(), result);
        assert_eq!(receipt.projection_count, 0);
    }
}

#[test]
fn horizon_512_preserves_wide_projection_and_alternating_values() {
    let q = 1_i64 << 32;
    for bound in [i64::MIN, i64::MAX] {
        let input = path(512, i64::MIN, i64::MAX, bound, bound, q);
        let receipt = compare(&input).expect("wide sum projects");
        assert_eq!(receipt.values, vec![FixedQ32::from_raw(bound); 513]);
        assert_eq!(receipt.projection_count, 512);
    }
    let mut input = path(512, i64::MIN, i64::MAX, -1, 0, q);
    for (index, event) in input.events.iter_mut().enumerate() {
        event.instant = FixedQ32::from_raw(if index % 2 == 0 { i64::MAX } else { i64::MIN });
        event.discount = FixedQ32::from_raw(if index % 3 == 0 { q / 2 } else { q });
    }
    compare(&input).expect("alternating bounded recurrence");
}

#[test]
fn narrow_bounds_and_zero_unit_discounts_preserve_projection() {
    let q = 1_i64 << 32;
    for (lower, upper) in [
        (i64::MIN, i64::MIN + 1),
        (-5, -1),
        (-1, 0),
        (0, 1),
        (1, 5),
        (i64::MAX - 1, i64::MAX),
    ] {
        for terminal in [lower, upper] {
            for instant in [lower, upper] {
                for discount in [0, 1, q / 2, q - 1, q] {
                    compare(&path(7, lower, upper, terminal, instant, discount))
                        .expect("closed interval projection");
                }
            }
        }
    }
}

#[test]
fn full_receipt_binds_each_original_context_and_event_field() {
    let input = path(3, -100, 100, 2, 3, 1_i64 << 31);
    let baseline = compare(&input).expect("baseline");
    for field in 0..5 {
        let mut changed = input.clone();
        let digest = Digest32::from_array([11 + field as u8; 32]);
        match field {
            0 => changed.objective_digest = digest,
            1 => changed.episode_digest = digest,
            2 => changed.coefficient_digest = digest,
            3 => changed.units_digest = digest,
            _ => changed.terminal_outcome_digest = digest,
        }
        let receipt = compare(&changed).expect("changed context");
        assert_ne!(receipt.evidence_digest, baseline.evidence_digest);
        assert_eq!(receipt.values, baseline.values);
    }
    for field in 0..5 {
        let mut changed = input.clone();
        match field {
            0 => changed.events[1].preference_digest = Digest32::from_array([19; 32]),
            1 => changed.events[1].event_digest = Digest32::from_array([19; 32]),
            2 => changed.events[1].instant = FixedQ32::from_raw(4),
            3 => changed.events[1].discount = FixedQ32::from_raw((1_i64 << 31) + 1),
            _ => changed.terminal = FixedQ32::from_raw(3),
        }
        assert_ne!(
            compare(&changed).expect("changed event").evidence_digest,
            baseline.evidence_digest
        );
    }
}

#[test]
fn public_error_priority_and_immutability_match_the_original_before_native() {
    let valid = path(2, -10, 10, 0, 0, 1_i64 << 32);
    for case in 0..12 {
        let mut input = valid.clone();
        let expected = match case {
            0 => {
                input.events.clear();
                input.lower = input.upper;
                input.objective_digest = Digest32::ZERO;
                RecursiveUtilityError::Horizon
            }
            1 => {
                input = path(513, 1, 1, 2, 3, -1);
                RecursiveUtilityError::Horizon
            }
            2 => {
                input.lower = input.upper;
                input.objective_digest = Digest32::ZERO;
                RecursiveUtilityError::InvalidBounds
            }
            3 => {
                input.terminal = FixedQ32::from_raw(11);
                input.objective_digest = Digest32::ZERO;
                RecursiveUtilityError::InvalidBounds
            }
            4 => {
                input.objective_digest = Digest32::ZERO;
                input.events[0].sequence = 0;
                RecursiveUtilityError::MissingDigest
            }
            5 => {
                input.events[0].sequence = 0;
                input.events[0].event_digest = Digest32::ZERO;
                RecursiveUtilityError::Sequence
            }
            6 => {
                input.events[0].event_digest = Digest32::ZERO;
                input.events[0].discount = FixedQ32::from_raw(-1);
                RecursiveUtilityError::MissingDigest
            }
            7 => {
                input.events[1].event_digest = input.events[0].event_digest;
                input.events[1].discount = FixedQ32::from_raw(-1);
                RecursiveUtilityError::DuplicateEvent
            }
            8 => {
                input.events[1].discount = FixedQ32::from_raw(-1);
                input.events[1].instant = FixedQ32::from_raw(11);
                RecursiveUtilityError::InvalidDiscount
            }
            9 => {
                input.events[0].instant = FixedQ32::from_raw(11);
                input.events[1].sequence = 0;
                RecursiveUtilityError::InvalidBounds
            }
            10 => {
                input.events[0].preference_digest = Digest32::ZERO;
                input.events[1].sequence = 0;
                RecursiveUtilityError::MissingDigest
            }
            _ => {
                input.events[1].sequence = 0;
                input.events[1].event_digest = input.events[0].event_digest;
                RecursiveUtilityError::Sequence
            }
        };
        assert_eq!(compare(&input), Err(expected));
    }
}

#[test]
fn encoding_preserves_full_signed_words_and_original_horizon() {
    let input = path(512, i64::MIN, i64::MAX, i64::MIN, i64::MAX, 1_i64 << 32);
    let source = encode(&input).expect("maximum frame");
    assert_eq!(source.len(), 8256);
    assert_eq!(
        (0..8).map(|i| word(&source, i)).collect::<Vec<_>>(),
        vec![1, 512, 1_u64 << 63, 1_u64 << 63, i64::MAX as u64, 0, 0, 0]
    );
    for index in 0..512 {
        assert_eq!(word(&source, 8 + 2 * index), i64::MAX as u64);
        assert_eq!(word(&source, 9 + 2 * index), 1_u64 << 32);
    }
    for count in [0, 513] {
        assert_eq!(
            encode(&path(count, -10, 10, 0, 0, 0)),
            Err(RecursiveUtilityError::Arithmetic)
        );
    }
}

#[test]
fn reply_decoder_rejects_every_framing_error_without_partial_receipts() {
    let input = path(2, -10, 10, 2, 1, 1_i64 << 31);
    let source = encode(&input).expect("frame");
    let output = original_reply(&input);
    let receipt = original::evaluate_recursive_utility(&input).expect("reference");
    assert_eq!(
        decode(&input, &source, output.len() as u32, &output),
        Ok((receipt.values, receipt.projection_count))
    );
    for written in [
        0,
        output.len() as u32 - 1,
        output.len() as u32 + 1,
        u32::MAX - 1,
        u32::MAX,
    ] {
        assert_eq!(
            decode(&input, &source, written, &output),
            Err(RecursiveUtilityError::Arithmetic)
        );
    }
    for len in 0..output.len() {
        assert_eq!(
            decode(&input, &source, len as u32, &output[..len]),
            Err(RecursiveUtilityError::Arithmetic)
        );
    }
    let mut extra = output.clone();
    extra.push(0);
    assert_eq!(
        decode(&input, &source, extra.len() as u32, &extra),
        Err(RecursiveUtilityError::Arithmetic)
    );

    for offset in (0..8)
        .chain(16..24)
        .chain(32..48 + source.len())
        .chain(output.len() - 16..output.len())
    {
        let mut changed = output.clone();
        changed[offset] ^= 128;
        assert_eq!(
            decode(&input, &source, changed.len() as u32, &changed),
            Err(RecursiveUtilityError::Arithmetic),
            "byte {offset}"
        );
    }
    for (index, value) in [
        (1, 1),
        (1, 2),
        (1, u64::MAX),
        (3, 3),
        (3, u64::MAX),
        ((48 + source.len()) / 8, i64::MAX as u64),
        ((48 + source.len()) / 8 + 2, 3),
    ] {
        let mut changed = output.clone();
        changed[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
        assert_eq!(
            decode(&input, &source, changed.len() as u32, &changed),
            Err(RecursiveUtilityError::Arithmetic)
        );
    }
}

#[test]
fn transport_failure_stays_arithmetic_and_exact_buffer_extents_are_used() {
    let input = path(512, i64::MIN, i64::MAX, 0, 0, 0);
    let before = input.clone();
    let expected = original::evaluate_recursive_utility(&input).expect("original");
    let response = original_reply(&input);
    reset();
    let actual = evaluate_with(&input, |source, output, workspace| {
        assert_eq!(source.len(), 8256);
        assert_eq!(output.len(), 12424);
        assert_eq!(workspace.len(), 4128);
        output.copy_from_slice(&response);
        Ok::<u32, ()>(output.len() as u32)
    });
    assert_eq!(actual, Ok((expected.values, expected.projection_count)));
    assert_eq!(input, before);
    assert_eq!(
        evaluate_with(&input, |_, _, _| Err::<u32, _>(())),
        Err(RecursiveUtilityError::Arithmetic)
    );
    for corruption in [
        Corruption::Byte(0),
        Corruption::Word(3, u64::MAX),
        Corruption::Written(u32::MAX),
    ] {
        CORRUPTION.with(|slot| slot.set(Some(corruption)));
        assert_eq!(
            evaluate_with(&input, |_, output, _| {
                output.copy_from_slice(&response);
                Ok::<u32, ()>(output.len() as u32)
            }),
            Err(RecursiveUtilityError::Arithmetic)
        );
    }
    reset();
}

#[cfg(feature = "hia-native")]
#[test]
fn malformed_actual_native_reply_returns_no_public_receipt_or_input_change() {
    let input = path(2, -10, 10, 2, 1, 1_i64 << 31);
    let source = encode(&input).expect("source");
    let before = input.clone();
    for corruption in [
        Corruption::Byte(0),
        Corruption::Byte(48),
        Corruption::Word(1, 1),
        Corruption::Word(1, u64::MAX),
        Corruption::Word(2, 3),
        Corruption::Word(3, 3),
        Corruption::Word(4, 0),
        Corruption::Word(5, 0),
        Corruption::Word((48 + source.len()) / 8, i64::MAX as u64),
        Corruption::Word((48 + source.len()) / 8 + 2, 3),
        Corruption::Written(0),
        Corruption::Written(u32::MAX),
    ] {
        reset();
        CORRUPTION.with(|value| value.set(Some(corruption)));
        assert_eq!(
            evaluate_recursive_utility(&input),
            Err(RecursiveUtilityError::Arithmetic)
        );
        assert_eq!(input, before);
        CALLS.with(|calls| assert_eq!(calls.get(), 1));
        assert!(CORRUPTION.with(|slot| slot.take().is_none()));
    }
    compare(&input).expect("later valid call has no stale transport state");
}

#[test]
fn independent_concurrent_paths_match_complete_original_receipts() {
    let workers = (0..8)
        .map(|worker| {
            std::thread::spawn(move || {
                for index in 0..16 {
                    let mut input = path(
                        31,
                        i64::MIN,
                        i64::MAX,
                        worker - index,
                        index - worker,
                        1_i64 << 31,
                    );
                    input.objective_digest = Digest32::from_array([worker as u8 + 1; 32]);
                    compare(&input).expect("independent original recurrence");
                }
            })
        })
        .collect::<Vec<_>>();
    for worker in workers {
        worker.join().expect("worker");
    }
}
