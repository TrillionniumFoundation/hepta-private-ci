use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use super::super::InMemoryPlannerJournalAnchorV1;
use super::super::PlannerJournalAnchorV1;
use super::super::PlannerJournalHeadV1;
use super::super::PlannerJournalStoreError;
use super::COMPARE_AND_ADVANCE;
use super::REPLY_BYTES;
use super::Reply;
use super::Request;
use super::WORKSPACE_BYTES;
use super::admit;
use super::decode;
use super::encode;
use super::validate;

fn make_head(sequence: u64, digest_byte: u8) -> PlannerJournalHeadV1 {
    PlannerJournalHeadV1 {
        sequence,
        entry_digest: Digest32::from_array([digest_byte; 32]),
    }
}

fn execute(request: &Request) -> ([u8; REPLY_BYTES], [u8; WORKSPACE_BYTES], u32) {
    let mut output = [0xa5; REPLY_BYTES];
    let mut workspace = [0; WORKSPACE_BYTES];
    let written =
        codex_utils_hia_native::control_journal_anchor(&request.bytes, &mut output, &mut workspace)
            .expect("the canonical request must execute");
    (output, workspace, written)
}

#[test]
fn native_codec_preserves_full_width_heads() {
    for sequence in [1, (1_u64 << 53) + 1, 1_u64 << 63, u64::MAX] {
        let head = make_head(sequence, /*digest_byte*/ 0x9d);
        let wire = encode(head).expect("encode head");
        assert_eq!(decode(&wire), Ok(head));
    }
    let empty = PlannerJournalHeadV1::empty();
    assert_eq!(decode(&encode(empty).expect("encode empty")), Ok(empty));
}

#[test]
fn native_codec_and_advancement_keep_distinct_original_domains() {
    let noncanonical_zero = make_head(/*sequence*/ 0, /*digest_byte*/ 0x21);
    let noncanonical_nonzero = make_head(u64::MAX, /*digest_byte*/ 0);
    for head in [noncanonical_zero, noncanonical_nonzero] {
        assert_eq!(
            decode(&encode(head).expect("encoding accepts every head")),
            Err(PlannerJournalStoreError::CorruptAnchor)
        );
    }
    assert_eq!(validate(noncanonical_zero, noncanonical_nonzero), Ok(()));
}

#[test]
fn native_compare_and_advance_preserves_conflict_priority_and_state() {
    let current = make_head(1_u64 << 63, /*digest_byte*/ 0x31);
    let expected = make_head((1_u64 << 63) + 1, /*digest_byte*/ 0x41);
    let regression = make_head(/*sequence*/ 1, /*digest_byte*/ 0x51);
    let next = make_head(u64::MAX, /*digest_byte*/ 0);
    let mut anchor = InMemoryPlannerJournalAnchorV1::from_head(current);
    assert_eq!(
        (
            anchor.compare_and_advance(expected, regression),
            anchor.load_head()
        ),
        (
            Err(PlannerJournalStoreError::Conflict {
                expected,
                actual: current
            }),
            Ok(current)
        )
    );
    assert_eq!(
        (
            anchor.compare_and_advance(current, regression),
            anchor.load_head()
        ),
        (
            Err(PlannerJournalStoreError::AnchorRegression {
                current,
                proposed: regression
            }),
            Ok(current)
        )
    );
    assert_eq!(
        (
            anchor.compare_and_advance(current, next),
            anchor.load_head()
        ),
        (Ok(()), Ok(next))
    );
    assert_eq!(
        (anchor.compare_and_advance(next, next), anchor.load_head()),
        (Ok(()), Ok(next))
    );
}

#[test]
fn typed_boundary_rejects_every_corrupted_cas_reply_byte() {
    let current = make_head((1_u64 << 53) + 1, /*digest_byte*/ 0x61);
    let next = make_head(u64::MAX, /*digest_byte*/ 0x71);
    let request = Request::heads(COMPARE_AND_ADVANCE, current, current, next);
    let (output, workspace, written) = execute(&request);
    assert_eq!(
        admit(&request, &output, &workspace, written),
        Ok(Reply {
            head: next,
            wire: [0; 48]
        })
    );
    for offset in 0..REPLY_BYTES {
        for bit in 0..8 {
            let mut corrupted = output;
            corrupted[offset] ^= 1 << bit;
            assert_eq!(
                admit(&request, &corrupted, &workspace, written),
                Err(PlannerJournalStoreError::NativeBoundary),
                "reply offset {offset}, bit {bit}"
            );
        }
    }
    for bad_length in [0, 431, 433, u32::MAX] {
        assert_eq!(
            admit(&request, &output, &workspace, bad_length),
            Err(PlannerJournalStoreError::NativeBoundary)
        );
    }
    for offset in 0..WORKSPACE_BYTES {
        let mut corrupted = workspace;
        corrupted[offset] = 1;
        assert_eq!(
            admit(&request, &output, &corrupted, written),
            Err(PlannerJournalStoreError::NativeBoundary)
        );
    }
}

#[test]
fn typed_boundary_binds_the_complete_error_payload() {
    let current = make_head(1_u64 << 63, /*digest_byte*/ 0x81);
    let expected = make_head((1_u64 << 63) + 1, /*digest_byte*/ 0x91);
    let next = make_head(/*sequence*/ 1, /*digest_byte*/ 0xa1);
    for (expected, error) in [
        (
            expected,
            PlannerJournalStoreError::Conflict {
                expected,
                actual: current,
            },
        ),
        (
            current,
            PlannerJournalStoreError::AnchorRegression {
                current,
                proposed: next,
            },
        ),
    ] {
        let request = Request::heads(COMPARE_AND_ADVANCE, current, expected, next);
        let (output, workspace, written) = execute(&request);
        assert_eq!(admit(&request, &output, &workspace, written), Err(error));
        for offset in 80..160 {
            let mut corrupted = output;
            corrupted[offset] ^= 1;
            assert_eq!(
                admit(&request, &corrupted, &workspace, written),
                Err(PlannerJournalStoreError::NativeBoundary)
            );
        }
    }
}

#[test]
fn typed_boundary_binds_all_encoded_sequence_and_digest_bytes() {
    let head = make_head(/*sequence*/ 1, /*digest_byte*/ 0x11);
    let request = Request::heads(
        super::ENCODE,
        head,
        PlannerJournalHeadV1::empty(),
        PlannerJournalHeadV1::empty(),
    );
    let (output, workspace, written) = execute(&request);
    assert!(admit(&request, &output, &workspace, written).is_ok());
    for offset in 176..216 {
        for bit in 0..8 {
            let mut changed = output;
            changed[offset] ^= 1 << bit;
            assert_eq!(
                admit(&request, &changed, &workspace, written),
                Err(PlannerJournalStoreError::NativeBoundary)
            );
        }
    }
}

#[test]
fn typed_boundary_binds_decoded_head_and_corrupt_status_to_input_wire() {
    let head = make_head(/*sequence*/ 1, /*digest_byte*/ 0x11);
    let wire = encode(head).expect("encode canonical head");
    let mut request = Request::new(super::DECODE);
    request.bytes[136..144].copy_from_slice(&48_u64.to_le_bytes());
    request.bytes[160..208].copy_from_slice(&wire);
    let (output, workspace, written) = execute(&request);
    assert_eq!(
        admit(&request, &output, &workspace, written),
        Ok(Reply {
            head,
            wire: [0; 48]
        })
    );
    for offset in 40..80 {
        for bit in 0..8 {
            let mut changed = output;
            changed[offset] ^= 1 << bit;
            assert_eq!(
                admit(&request, &changed, &workspace, written),
                Err(PlannerJournalStoreError::NativeBoundary)
            );
        }
    }
    let mut false_corrupt = output;
    false_corrupt[16..24].copy_from_slice(&1_u64.to_le_bytes());
    false_corrupt[32..40].fill(0);
    false_corrupt[40..80].fill(0);
    assert_eq!(
        admit(&request, &false_corrupt, &workspace, written),
        Err(PlannerJournalStoreError::NativeBoundary)
    );

    let mut invalid = Request::new(super::DECODE);
    invalid.bytes[136..144].copy_from_slice(&47_u64.to_le_bytes());
    let (mut false_success, workspace, written) = execute(&invalid);
    assert_eq!(
        admit(&invalid, &false_success, &workspace, written),
        Err(PlannerJournalStoreError::CorruptAnchor)
    );
    false_success[16..24].fill(0);
    false_success[32..40].copy_from_slice(&1_u64.to_le_bytes());
    super::put_head(&mut false_success, /*offset*/ 40, head);
    assert_eq!(
        admit(&invalid, &false_success, &workspace, written),
        Err(PlannerJournalStoreError::NativeBoundary)
    );
}

#[test]
fn typed_boundary_rejects_coherent_cas_success_and_error_forgeries() {
    let current = make_head(/*sequence*/ 10, /*digest_byte*/ 0x11);
    let mismatch = make_head(/*sequence*/ 11, /*digest_byte*/ 0x22);
    let regression = make_head(/*sequence*/ 9, /*digest_byte*/ 0x33);
    for expected in [current, mismatch] {
        let request = Request::heads(COMPARE_AND_ADVANCE, current, expected, regression);
        let (output, workspace, written) = execute(&request);
        let mut false_success = output;
        false_success[16..24].fill(0);
        false_success[24..32].copy_from_slice(&1_u64.to_le_bytes());
        super::put_head(&mut false_success, /*offset*/ 40, regression);
        false_success[80..160].fill(0);
        assert_eq!(
            admit(&request, &false_success, &workspace, written),
            Err(PlannerJournalStoreError::NativeBoundary)
        );
        if expected != current {
            let mut false_regression = output;
            false_regression[16..24].copy_from_slice(&2_u64.to_le_bytes());
            super::put_head(&mut false_regression, /*offset*/ 80, current);
            super::put_head(&mut false_regression, /*offset*/ 120, regression);
            assert_eq!(
                admit(&request, &false_regression, &workspace, written),
                Err(PlannerJournalStoreError::NativeBoundary)
            );
        }
    }
    let next = make_head(/*sequence*/ 11, /*digest_byte*/ 0x44);
    let request = Request::heads(COMPARE_AND_ADVANCE, current, current, next);
    let (output, workspace, written) = execute(&request);
    for status in [2_u64, 3_u64] {
        let mut false_error = output;
        false_error[16..24].copy_from_slice(&status.to_le_bytes());
        false_error[24..32].fill(0);
        super::put_head(&mut false_error, /*offset*/ 40, current);
        super::put_head(&mut false_error, /*offset*/ 80, current);
        let right = if status == 2 { next } else { current };
        super::put_head(&mut false_error, /*offset*/ 120, right);
        assert_eq!(
            admit(&request, &false_error, &workspace, written),
            Err(PlannerJournalStoreError::NativeBoundary)
        );
    }
}

#[test]
fn typed_boundary_rejects_coherent_validate_status_changes() {
    let current = make_head(/*sequence*/ 10, /*digest_byte*/ 0x51);
    for next in [
        make_head(/*sequence*/ 9, /*digest_byte*/ 0x61),
        make_head(/*sequence*/ 11, /*digest_byte*/ 0x71),
    ] {
        let request = Request::heads(
            super::VALIDATE,
            current,
            PlannerJournalHeadV1::empty(),
            next,
        );
        let (mut changed, workspace, written) = execute(&request);
        match super::word(&changed, /*offset*/ 16).expect("status word") {
            0 => {
                changed[16..24].copy_from_slice(&2_u64.to_le_bytes());
                super::put_head(&mut changed, /*offset*/ 80, current);
                super::put_head(&mut changed, /*offset*/ 120, next);
            }
            2 => {
                changed[16..24].fill(0);
                changed[80..160].fill(0);
            }
            status => panic!("unexpected validate status {status}"),
        }
        assert_eq!(
            admit(&request, &changed, &workspace, written),
            Err(PlannerJournalStoreError::NativeBoundary)
        );
    }
}
