use super::*;
use pretty_assertions::assert_eq;

fn encoded_reply(source: &[u8], output: &mut [u8], header: [u64; 4]) {
    for (word, destination) in header.iter().zip(output[..32].chunks_exact_mut(8)) {
        destination.copy_from_slice(&word.to_le_bytes());
    }
    output[32..].copy_from_slice(source);
}

fn rejected_without_state_change(
    duplicate: bool,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) {
    let mut states = BTreeMap::from([
        ("key".to_string(), LocalOutcomeState::Queued),
        ("untouched".to_string(), LocalOutcomeState::Committed),
    ]);
    let before = states.clone();
    let pair = ("key".to_string(), "indeterminate".to_string());
    let mut seen = BTreeSet::from([("key".to_string(), "admitted".to_string())]);
    if duplicate {
        seen.insert(pair.clone());
    }
    let mut expected_seen = seen.clone();
    expected_seen.insert(pair);
    let result = advance_with(&mut states, &mut seen, "key", "indeterminate", invoke);
    assert!(matches!(
        result,
        Err(LocalLeaseOutboxError::Store(
            CognitiveStoreError::NativeBoundary(_)
        ))
    ));
    assert_eq!(states, before);
    assert_eq!(seen, expected_seen);
}

#[test]
fn invocation_failures_preserve_seen_insertion_without_corruption_or_fallback() {
    for duplicate in [false, true] {
        for error in [
            NativeAbiError::InvalidRequest,
            NativeAbiError::InsufficientBuffer,
            NativeAbiError::InvalidResult(u64::MAX),
            NativeAbiError::BufferTooLarge {
                buffer: codex_utils_hia_native::NativeBuffer::Source,
                actual: usize::MAX,
            },
        ] {
            rejected_without_state_change(duplicate, |_, _, _| Err(error));
        }
    }
}

#[test]
fn malformed_reply_bytes_and_lengths_cannot_change_a_state() {
    for offset in 0..OUTPUT_BYTES {
        rejected_without_state_change(/*duplicate*/ false, |source, output, workspace| {
            assert!(workspace.is_empty());
            encoded_reply(source, output, [1, 0, 1, 0]);
            output[offset] ^= 0x80;
            Ok(OUTPUT_BYTES as u32)
        });
    }
    for written in [0, 1, 71, 73, u32::MAX] {
        rejected_without_state_change(/*duplicate*/ false, |source, output, _| {
            encoded_reply(source, output, [1, 0, 1, 0]);
            Ok(written)
        });
    }
}

#[test]
fn valid_but_wrong_successors_and_corruption_codes_are_boundary_errors() {
    for reply in [
        [1, 0, 0, 0],
        [1, 0, 2, 0],
        [1, 0, 3, 0],
        [1, 0, 4, 0],
        [1, 0, 5, 0],
        [1, 0, 1, 1],
        [1, 1, 0, 0],
        [1, 1, 0, 1],
        [1, 1, 0, 2],
        [1, 1, 0, 3],
        [1, 1, 0, 4],
        [1, 1, 0, 5],
        [1, 1, 1, 1],
        [1, 2, 0, 0],
    ] {
        rejected_without_state_change(/*duplicate*/ false, |source, output, _| {
            encoded_reply(source, output, reply);
            Ok(OUTPUT_BYTES as u32)
        });
    }
    for reply in [[1, 0, 1, 0], [1, 1, 0, 2], [1, 1, 0, 3], [1, 1, 0, 4]] {
        rejected_without_state_change(/*duplicate*/ true, |source, output, _| {
            encoded_reply(source, output, reply);
            Ok(OUTPUT_BYTES as u32)
        });
    }
}

#[test]
fn typed_notes_fence_uses_native_rejection_only_from_indeterminate() {
    for current in [
        None,
        Some(LocalOutcomeState::Queued),
        Some(LocalOutcomeState::Indeterminate),
        Some(LocalOutcomeState::Committed),
        Some(LocalOutcomeState::Rejected),
        Some(LocalOutcomeState::RolledBack),
    ] {
        for duplicate in [false, true] {
            let mut states =
                BTreeMap::from([("untouched".to_string(), LocalOutcomeState::Committed)]);
            if let Some(current) = current {
                states.insert("key".to_string(), current);
            }
            let before = states.clone();
            let pair = ("key".to_string(), "notes_fence_excluded".to_string());
            let mut seen = BTreeSet::new();
            if duplicate {
                seen.insert(pair.clone());
            }
            let result = advance(&mut states, &mut seen, "key", "notes_fence_excluded");
            if !duplicate && current == Some(LocalOutcomeState::Indeterminate) {
                assert!(result.is_ok());
                let mut expected = before;
                expected.insert("key".to_string(), LocalOutcomeState::Rejected);
                assert_eq!(states, expected);
            } else {
                assert!(matches!(result, Err(LocalLeaseOutboxError::Corrupt(_))));
                assert_eq!(states, before);
            }
            assert!(seen.contains(&pair));
        }
    }
}

#[test]
fn typed_notes_fence_invalid_native_reply_never_supplies_a_rust_result() {
    let mut states = BTreeMap::from([("key".to_string(), LocalOutcomeState::Indeterminate)]);
    let before = states.clone();
    let mut seen = BTreeSet::new();
    let result = advance_with(
        &mut states,
        &mut seen,
        "key",
        "notes_fence_excluded",
        |source, output, _| {
            assert_eq!(&source[16..24], &1_u64.to_le_bytes());
            assert_eq!(&source[24..32], &3_u64.to_le_bytes());
            encoded_reply(source, output, [1, 0, 2, 0]);
            Ok(OUTPUT_BYTES as u32)
        },
    );
    assert!(matches!(
        result,
        Err(LocalLeaseOutboxError::Store(
            CognitiveStoreError::NativeBoundary(_)
        ))
    ));
    assert_eq!(states, before);
    assert!(seen.contains(&("key".to_string(), "notes_fence_excluded".to_string())));
}

#[test]
fn retirement_metadata_requires_committed_once_and_never_changes_outcome() {
    for current in [
        None,
        Some(LocalOutcomeState::Queued),
        Some(LocalOutcomeState::Indeterminate),
        Some(LocalOutcomeState::Committed),
        Some(LocalOutcomeState::Rejected),
        Some(LocalOutcomeState::RolledBack),
    ] {
        for duplicate in [false, true] {
            let mut states =
                BTreeMap::from([("untouched".to_string(), LocalOutcomeState::Committed)]);
            if let Some(current) = current {
                states.insert("key".to_string(), current);
            }
            let before = states.clone();
            let kind = super::super::retirement_ack::RETIREMENT_ACK_KIND;
            let pair = ("key".to_string(), kind.to_string());
            let mut seen = BTreeSet::new();
            if duplicate {
                seen.insert(pair.clone());
            }
            let result = super::super::advance_outcome_state(&mut states, &mut seen, "key", kind);
            if !duplicate && current == Some(LocalOutcomeState::Committed) {
                assert!(result.is_ok());
            } else {
                assert!(matches!(result, Err(LocalLeaseOutboxError::Corrupt(_))));
            }
            assert_eq!(states, before);
            assert!(seen.contains(&pair));
        }
    }
}
