use super::*;

use pretty_assertions::assert_eq;

use crate::product_input_journal::FileProductInputJournalV1;
use crate::product_input_journal::ProductInputJournalLimitsV1;

#[test]
fn legacy_and_v2_files_are_rejected_by_the_other_reader_without_migration() {
    let legacy_file = Temporary::new();
    let old_limits = ProductInputJournalLimitsV1 {
        max_input_bytes: limits().max_input_bytes,
        max_attempts: limits().max_attempts,
    };
    let mut legacy =
        FileProductInputJournalV1::create(legacy_file.create(), digest("job"), old_limits).unwrap();
    legacy.mark_release_started(digest("consumption")).unwrap();
    legacy.retain_inputs(vec![1, 2]).unwrap();
    let attempt = legacy.begin_compute().unwrap();
    legacy
        .finish_compute(
            attempt,
            ProductComputeOutcomeV1::Success(digest("old execution")),
            /*measured_ns*/ 17,
        )
        .unwrap();
    let legacy_anchor = legacy.anchor();
    drop(legacy);
    let old_bytes = legacy_file.bytes();
    assert!(matches!(
        FileProductEvaluationJournalV2::recover(
            legacy_file.open(),
            digest("job"),
            limits(),
            legacy_anchor,
        ),
        Err(JournalError::InvalidBinding)
    ));
    assert_eq!(legacy_file.bytes(), old_bytes);
    let legacy = FileProductInputJournalV1::recover(
        legacy_file.open(),
        digest("job"),
        old_limits,
        legacy_anchor,
    )
    .unwrap();
    assert_eq!(legacy.last_success_digest(), Some(digest("old execution")));
    drop(legacy);

    let file = Temporary::new();
    let journal = file.with_inputs();
    let anchor = journal.anchor();
    drop(journal);
    let bytes = file.bytes();
    assert!(matches!(
        FileProductInputJournalV1::recover(file.open(), digest("job"), old_limits, anchor,),
        Err(JournalError::InvalidBinding)
    ));
    assert_eq!(file.bytes(), bytes);
}

#[test]
fn invalid_limits_are_rejected_before_any_header_write() {
    for policy in [
        ProductEvaluationJournalLimitsV2 {
            max_input_bytes: 0,
            ..limits()
        },
        ProductEvaluationJournalLimitsV2 {
            max_input_bytes: 256 * 1024 * 1024 + 1,
            ..limits()
        },
        ProductEvaluationJournalLimitsV2 {
            max_result_bytes: 0,
            ..limits()
        },
        ProductEvaluationJournalLimitsV2 {
            max_result_bytes: 16 * 1024 * 1024 + 1,
            ..limits()
        },
        ProductEvaluationJournalLimitsV2 {
            max_attempts: 0,
            ..limits()
        },
        ProductEvaluationJournalLimitsV2 {
            max_attempts: 1025,
            ..limits()
        },
    ] {
        let file = Temporary::new();
        assert!(matches!(
            FileProductEvaluationJournalV2::create(file.create(), digest("job"), policy,),
            Err(JournalError::InvalidLimits)
        ));
        assert_eq!(file.bytes(), Vec::<u8>::new());
    }
}

#[test]
fn minimum_anchor_and_the_result_limit_are_both_part_of_recovery_binding() {
    let file = Temporary::new();
    let mut journal = file.with_inputs();
    let minimum = journal.anchor();
    let prefix = file.bytes();
    let id = journal.begin_compute().unwrap();
    journal
        .finish_with_result(
            id,
            digest("execution"),
            /*measured_ns*/ 13,
            StoredInputOriginV2::FreshProvider,
            journal.raw_inputs_digest().unwrap(),
            vec![3, 5],
        )
        .unwrap();
    let anchor = journal.anchor();
    drop(journal);
    let bytes = file.bytes();
    let recovered =
        FileProductEvaluationJournalV2::recover(file.open(), digest("job"), limits(), minimum)
            .unwrap();
    assert_eq!(recovered.anchor(), anchor);
    drop(recovered);
    for wrong in [
        ProductInputJournalAnchorV1 {
            head: digest("unwitnessed"),
            ..anchor
        },
        ProductInputJournalAnchorV1 {
            sequence: anchor.sequence + 1,
            ..anchor
        },
    ] {
        assert!(matches!(
            FileProductEvaluationJournalV2::recover(file.open(), digest("job"), limits(), wrong,),
            Err(JournalError::AnchorNotFound)
        ));
    }
    let changed_limits = ProductEvaluationJournalLimitsV2 {
        max_result_bytes: limits().max_result_bytes + 1,
        ..limits()
    };
    assert!(matches!(
        FileProductEvaluationJournalV2::recover(file.open(), digest("job"), changed_limits, anchor,),
        Err(JournalError::InvalidBinding)
    ));
    assert!(matches!(
        FileProductEvaluationJournalV2::recover(file.open(), digest("other job"), limits(), anchor,),
        Err(JournalError::InvalidBinding)
    ));
    assert!(matches!(
        FileProductEvaluationJournalV2::create(file.open(), digest("job"), limits(),),
        Err(JournalError::Conflict)
    ));
    assert_eq!(file.bytes(), bytes);
    let shorter = Temporary::new();
    fs::write(&shorter.0, &prefix).unwrap();
    assert!(matches!(
        FileProductEvaluationJournalV2::recover(shorter.open(), digest("job"), limits(), anchor,),
        Err(JournalError::AnchorNotFound)
    ));
    assert_eq!(shorter.bytes(), prefix);
}

#[test]
fn the_actual_file_lock_is_released_after_drop_and_failed_recovery() {
    let file = Temporary::new();
    let journal = file.with_inputs();
    let minimum = journal.anchor();
    let inherited = journal.file.0.try_clone().unwrap();
    assert!(matches!(
        FileProductEvaluationJournalV2::recover(file.open(), digest("job"), limits(), minimum,),
        Err(JournalError::LockUnavailable)
    ));
    drop(journal);
    let recovered =
        FileProductEvaluationJournalV2::recover(file.open(), digest("job"), limits(), minimum)
            .unwrap();
    drop(inherited);
    assert!(matches!(
        FileProductEvaluationJournalV2::recover(file.open(), digest("job"), limits(), minimum,),
        Err(JournalError::LockUnavailable)
    ));
    drop(recovered);
    let failed = file.open();
    let inherited = failed.try_clone().unwrap();
    assert!(matches!(
        FileProductEvaluationJournalV2::recover(failed, digest("wrong job"), limits(), minimum,),
        Err(JournalError::InvalidBinding)
    ));
    let recovered =
        FileProductEvaluationJournalV2::recover(file.open(), digest("job"), limits(), minimum)
            .unwrap();
    drop(inherited);
    assert_eq!(recovered.anchor(), minimum);
}

#[test]
fn incomplete_or_changed_result_frames_are_never_repaired_or_returned() {
    let original = Temporary::new();
    let mut journal = original.with_inputs();
    let minimum = journal.anchor();
    let id = journal.begin_compute().unwrap();
    let start = original.bytes().len();
    journal
        .finish_with_result(
            id,
            digest("execution"),
            /*measured_ns*/ 19,
            StoredInputOriginV2::FreshProvider,
            journal.raw_inputs_digest().unwrap(),
            vec![3, 7, 11],
        )
        .unwrap();
    drop(journal);
    let bytes = original.bytes();
    let mut cases = Vec::new();
    // Mutate an actual emitted frame, never a production receipt or authority.
    // Relative offsets cover sequence, previous head, tag, id, success kind,
    // execution digest, time, origin, actual-input digest, result and checksum.
    for offset in [
        0,
        8,
        44,
        45,
        49,
        50,
        82,
        90,
        91,
        123,
        bytes.len() - start - 1,
    ] {
        let mut changed = bytes.clone();
        changed[start + offset] ^= 0xff;
        cases.push(changed);
    }
    for declared_size in [0_u32, 79, u32::MAX] {
        let mut changed = bytes.clone();
        changed[start + 40..start + 44].copy_from_slice(&declared_size.to_be_bytes());
        cases.push(changed);
    }
    for end in [start + 44, start + 45, start + 122, bytes.len() - 1] {
        cases.push(bytes[..end].to_vec());
    }
    let mut extra = bytes;
    extra.push(0);
    cases.push(extra);
    for changed in cases {
        let file = Temporary::new();
        fs::write(&file.0, &changed).unwrap();
        assert!(
            FileProductEvaluationJournalV2::recover(file.open(), digest("job"), limits(), minimum,)
                .is_err()
        );
        assert_eq!(file.bytes(), changed);
    }
}

#[test]
fn a_second_result_tag_is_refused_before_its_body_is_interpreted() {
    let file = Temporary::new();
    let mut journal = file.with_inputs();
    let id = journal.begin_compute().unwrap();
    let start = file.bytes().len();
    journal
        .finish_with_result(
            id,
            digest("execution"),
            /*measured_ns*/ 7,
            StoredInputOriginV2::FreshProvider,
            journal.raw_inputs_digest().unwrap(),
            vec![3],
        )
        .unwrap();
    let mut duplicate = file.bytes()[start..].to_vec();
    journal.begin_compute().unwrap();
    let minimum = journal.anchor();
    drop(journal);
    duplicate[..8].copy_from_slice(&(minimum.sequence + 1).to_be_bytes());
    duplicate[8..40].copy_from_slice(minimum.head.as_array());
    // Keep the old body/checksum: the already-full slot must reject before
    // inspecting or allocating the next result, not after checksum validation.
    OpenOptions::new()
        .append(true)
        .open(&file.0)
        .unwrap()
        .write_all(&duplicate)
        .unwrap();
    let bytes = file.bytes();
    assert!(matches!(
        FileProductEvaluationJournalV2::recover(file.open(), digest("job"), limits(), minimum,),
        Err(JournalError::InvalidTransition)
    ));
    assert_eq!(file.bytes(), bytes);
}

#[test]
fn a_failed_result_write_keeps_the_attempt_unknown_and_closes_the_writer() {
    let file = Temporary::new();
    let mut journal = file.with_inputs();
    let id = journal.begin_compute().unwrap();
    let minimum = journal.anchor();
    let raw = journal.raw_inputs_digest().unwrap();
    drop(journal);
    let bytes = file.bytes();
    let mut recovered = FileProductEvaluationJournalV2::recover(
        File::open(&file.0).unwrap(),
        digest("job"),
        limits(),
        minimum,
    )
    .unwrap();
    assert!(matches!(
        recovered.finish_with_result(
            id,
            digest("execution"),
            /*measured_ns*/ 11,
            StoredInputOriginV2::FreshProvider,
            raw,
            vec![1],
        ),
        Err(JournalError::Indeterminate(_))
    ));
    assert_eq!(recovered.anchor(), minimum);
    assert_eq!(recovered.result(), None);
    assert_eq!(
        recovered.attempts(),
        &[ProductComputeAttemptV1 { id, finished: None }]
    );
    assert!(recovered.status().poisoned);
    assert!(matches!(
        recovered.finish_compute(
            id,
            ProductComputeOutcomeV1::Failure(digest("must not append")),
            /*measured_ns*/ 13,
        ),
        Err(JournalError::Poisoned)
    ));
    assert_eq!(file.bytes(), bytes);
}

#[test]
fn a_length_conflict_does_not_overwrite_the_first_result_or_complete_new_work() {
    let file = Temporary::new();
    let mut journal = file.with_inputs();
    let first = journal.begin_compute().unwrap();
    let raw = journal.raw_inputs_digest().unwrap();
    journal
        .finish_with_result(
            first,
            digest("execution"),
            /*measured_ns*/ 17,
            StoredInputOriginV2::FreshProvider,
            raw,
            vec![5],
        )
        .unwrap();
    let second = journal.begin_compute().unwrap();
    let anchor = journal.anchor();
    OpenOptions::new()
        .append(true)
        .open(&file.0)
        .unwrap()
        .write_all(b"external suffix")
        .unwrap();
    let bytes = file.bytes();
    assert!(matches!(
        journal.finish_compute(
            second,
            ProductComputeOutcomeV1::Failure(digest("failure")),
            /*measured_ns*/ 19,
        ),
        Err(JournalError::Conflict)
    ));
    assert_eq!(journal.anchor(), anchor);
    assert!(journal.status().poisoned);
    assert_eq!(
        journal.attempts().last().unwrap(),
        &ProductComputeAttemptV1 {
            id: second,
            finished: None,
        }
    );
    assert_eq!(
        journal.result(),
        Some(StoredProductResultRefV2 {
            attempt_id: first,
            execution_digest: digest("execution"),
            measured_ns: 17,
            origin: StoredInputOriginV2::FreshProvider,
            raw_inputs_digest: raw,
            bytes: &[5],
        })
    );
    assert!(matches!(
        journal.begin_compute(),
        Err(JournalError::Poisoned)
    ));
    assert_eq!(file.bytes(), bytes);
}
