use std::cell::Cell;

use pretty_assertions::assert_eq;

use super::*;
use crate::recall::native_test_support as support;

thread_local! {
    static REJECT_REPLY: Cell<bool> = const { Cell::new(false) };
    static REJECTED_CALLS: Cell<usize> = const { Cell::new(0) };
}

pub(super) fn native_reply_length(written: u32) -> u32 {
    REJECT_REPLY.with(|reject| {
        if reject.get() {
            REJECTED_CALLS.with(|calls| calls.set(calls.get() + 1));
            0
        } else {
            written
        }
    })
}

pub(in crate::recall) fn with_rejected_native_reply<T>(action: impl FnOnce() -> T) -> (T, usize) {
    struct Restore {
        prior_reject: bool,
        prior_calls: usize,
    }
    impl Drop for Restore {
        fn drop(&mut self) {
            REJECT_REPLY.with(|value| value.set(self.prior_reject));
            REJECTED_CALLS.with(|value| value.set(self.prior_calls));
        }
    }
    let restore = Restore {
        prior_reject: REJECT_REPLY.with(|value| value.replace(true)),
        prior_calls: REJECTED_CALLS.with(|value| value.replace(0)),
    };
    let result = action();
    let calls = REJECTED_CALLS.with(Cell::get);
    drop(restore);
    (result, calls)
}

fn candidates(values: &[support::Item]) -> Vec<Candidate<'_>> {
    values
        .iter()
        .enumerate()
        .map(|(index, item)| Candidate {
            revision: &item.revision,
            source_updated_at_unix_seconds: item.time,
            token_count: item.tokens,
            overlap: (values.len() - index) as u64,
        })
        .collect()
}

fn write_word(output: &mut [u8], index: usize, value: u64) {
    output[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn invocation_errors_are_rejected_without_an_alternate_selection() {
    let values = support::items(/*count*/ 3);
    let candidates = candidates(&values);
    let limits = support::limits(/*items*/ 3, /*per_source*/ 3, /*tokens*/ 999);
    for error in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(u64::MAX),
        NativeAbiError::BufferTooLarge {
            buffer: codex_utils_hia_native::NativeBuffer::Source,
            actual: usize::MAX,
        },
    ] {
        let calls = Cell::new(0_usize);
        let result = select_with(&candidates, /*query_tokens*/ 3, &limits, |_, _, _| {
            calls.set(calls.get() + 1);
            Err(error)
        });
        assert!(result.is_err());
        assert_eq!(calls.get(), 1);
    }
}

#[test]
fn every_reply_byte_and_invalid_length_is_bound_to_the_source() {
    let values = support::items(/*count*/ 3);
    let candidates = candidates(&values);
    let limits = support::limits(/*items*/ 3, /*per_source*/ 3, /*tokens*/ 999);
    for offset in 0..160 {
        let result = select_with(
            &candidates,
            /*query_tokens*/ 3,
            &limits,
            |source, output, workspace| {
                let written =
                    codex_utils_hia_native::memory_recall_decision(source, output, workspace)?;
                assert_eq!(written, 160);
                output[offset] ^= 0x80;
                Ok(written)
            },
        );
        assert!(result.is_err(), "offset={offset}");
    }
    for written in [0, 1, 111, 159, 161, u32::MAX] {
        let result = select_with(
            &candidates,
            /*query_tokens*/ 3,
            &limits,
            |source, output, workspace| {
                let _ = codex_utils_hia_native::memory_recall_decision(source, output, workspace)?;
                Ok(written)
            },
        );
        assert!(result.is_err(), "written={written}");
    }
}

#[test]
fn a_well_formed_reply_cannot_omit_a_candidate_that_fits() {
    let values = support::items(/*count*/ 3);
    let candidates = candidates(&values);
    let limits = support::limits(/*items*/ 3, /*per_source*/ 3, /*tokens*/ 999);
    let result = select_with(
        &candidates,
        /*query_tokens*/ 3,
        &limits,
        |source, output, workspace| {
            let _ = codex_utils_hia_native::memory_recall_decision(source, output, workspace)?;
            write_word(output, /*index*/ 7, /*value*/ 2);
            write_word(output, /*index*/ 8, /*value*/ 1);
            write_word(output, /*index*/ 10, /*value*/ 2);
            let last_kind = source_index(candidates[2].revision.provenance.source_kind);
            write_word(output, 11 + last_kind, /*value*/ 0);
            Ok(144)
        },
    );
    assert!(result.is_err());
}

#[test]
fn a_later_candidate_cannot_replace_an_earlier_eligible_one() {
    let values = support::items(/*count*/ 3);
    let candidates = candidates(&values);
    let limits = support::limits(/*items*/ 1, /*per_source*/ 1, /*tokens*/ 999);
    let result = select_with(
        &candidates,
        /*query_tokens*/ 3,
        &limits,
        |source, output, workspace| {
            let _ = codex_utils_hia_native::memory_recall_decision(source, output, workspace)?;
            write_word(output, /*index*/ 14, /*value*/ 2);
            write_word(output, /*index*/ 15, /*value*/ 333_333);
            let kind = source_index(candidates[2].revision.provenance.source_kind);
            for source in 0..3 {
                write_word(output, 11 + source, u64::from(source == kind));
            }
            Ok(128)
        },
    );
    assert!(result.is_err());
}

#[test]
fn unadmitted_candidate_frames_never_enter_native_code() {
    let values = support::items(/*count*/ 3);
    let mut candidates = candidates(&values);
    let limits = support::limits(/*items*/ 3, /*per_source*/ 3, /*tokens*/ 999);
    for query_tokens in [0, MAX_QUERY_TOKENS + 1] {
        assert!(
            select_with(&candidates, query_tokens, &limits, |_, _, _| {
                panic!("unadmitted frame called native")
            })
            .is_err()
        );
    }
    candidates.reverse();
    assert!(
        select_with(&candidates, /*query_tokens*/ 3, &limits, |_, _, _| {
            panic!("unordered identity frame called native")
        })
        .is_err()
    );
}
