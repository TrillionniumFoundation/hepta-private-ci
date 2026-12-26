use super::*;

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

static NEXT_FILE: AtomicU64 = AtomicU64::new(0);

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn limits() -> ProductEvaluationJournalLimitsV2 {
    ProductEvaluationJournalLimitsV2 {
        max_input_bytes: 64,
        max_result_bytes: 32,
        max_attempts: 4,
    }
}

struct Temporary(PathBuf);

impl Temporary {
    fn new() -> Self {
        let suffix = NEXT_FILE.fetch_add(1, Ordering::Relaxed);
        Self(std::env::temp_dir().join(format!(
            "hepta-evaluation-journal-v2-{}-{suffix}",
            std::process::id(),
        )))
    }

    fn create(&self) -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(&self.0)
            .unwrap()
    }

    fn open(&self) -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(&self.0)
            .unwrap()
    }

    fn bytes(&self) -> Vec<u8> {
        fs::read(&self.0).unwrap()
    }

    fn with_inputs(&self) -> FileProductEvaluationJournalV2 {
        let mut journal =
            FileProductEvaluationJournalV2::create(self.create(), digest("job"), limits()).unwrap();
        journal.mark_release_started(digest("consumption")).unwrap();
        journal.retain_inputs(vec![7, 9, 11]).unwrap();
        journal
    }
}

impl Drop for Temporary {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.0);
    }
}

#[test]
fn one_success_frame_moves_the_owned_result_and_recovers_every_field() {
    let file = Temporary::new();
    let mut journal =
        FileProductEvaluationJournalV2::create(file.create(), digest("job"), limits()).unwrap();
    let minimum = journal.anchor();
    journal.mark_release_started(digest("consumption")).unwrap();
    let input = vec![1, 2, 3, 4];
    let input_pointer = input.as_ptr();
    let raw = Digest32::of_bytes(&input);
    journal.retain_inputs(input).unwrap();
    assert_eq!(journal.input_bytes().unwrap().as_ptr(), input_pointer);
    assert_eq!(journal.raw_inputs_digest(), Some(raw));
    let id = journal.begin_compute().unwrap();
    let before = file.bytes().len();
    let bytes = vec![19, 23, 29, 31];
    let pointer = bytes.as_ptr();
    journal
        .finish_with_result(
            id,
            digest("execution"),
            /*measured_ns*/ 97,
            StoredInputOriginV2::FreshProvider,
            raw,
            bytes,
        )
        .unwrap();
    let expected = StoredProductResultRefV2 {
        attempt_id: id,
        execution_digest: digest("execution"),
        measured_ns: 97,
        origin: StoredInputOriginV2::FreshProvider,
        raw_inputs_digest: raw,
        bytes: &[19, 23, 29, 31],
    };
    assert_eq!(journal.result(), Some(expected));
    assert_eq!(journal.result().unwrap().bytes.as_ptr(), pointer);
    assert_eq!(file.bytes().len() - before, 155 + expected.bytes.len());
    assert_eq!(
        journal.attempts(),
        &[ProductComputeAttemptV1 {
            id,
            finished: Some(ProductComputeFinishV1 {
                outcome: ProductComputeOutcomeV1::Success(digest("execution")),
                measured_ns: 97,
            }),
        }]
    );
    let anchor = journal.anchor();
    let status = journal.status();
    drop(journal);
    let bytes = file.bytes();
    let recovered =
        FileProductEvaluationJournalV2::recover(file.open(), digest("job"), limits(), minimum)
            .unwrap();
    assert_eq!(recovered.result(), Some(expected));
    assert_eq!(recovered.anchor(), anchor);
    assert_eq!(recovered.status(), status);
    assert_eq!(recovered.input_bytes(), Some(&[1, 2, 3, 4][..]));
    assert_eq!(file.bytes(), bytes);
}

#[test]
fn unknown_and_failed_attempts_keep_the_first_result_and_consume_their_slots() {
    let file = Temporary::new();
    let mut journal = file.with_inputs();
    let first = journal.begin_compute().unwrap();
    let second = journal.begin_compute().unwrap();
    let raw = journal.raw_inputs_digest().unwrap();
    journal
        .finish_with_result(
            second,
            digest("execution"),
            /*measured_ns*/ 23,
            StoredInputOriginV2::RetainedInputs,
            raw,
            vec![4, 8],
        )
        .unwrap();
    let third = journal.begin_compute().unwrap();
    journal
        .finish_compute(
            third,
            ProductComputeOutcomeV1::Failure(digest("failure")),
            /*measured_ns*/ 31,
        )
        .unwrap();
    let fourth = journal.begin_compute().unwrap();
    let expected_attempts = [
        ProductComputeAttemptV1 {
            id: first,
            finished: None,
        },
        ProductComputeAttemptV1 {
            id: second,
            finished: Some(ProductComputeFinishV1 {
                outcome: ProductComputeOutcomeV1::Success(digest("execution")),
                measured_ns: 23,
            }),
        },
        ProductComputeAttemptV1 {
            id: third,
            finished: Some(ProductComputeFinishV1 {
                outcome: ProductComputeOutcomeV1::Failure(digest("failure")),
                measured_ns: 31,
            }),
        },
        ProductComputeAttemptV1 {
            id: fourth,
            finished: None,
        },
    ];
    let expected_result = StoredProductResultRefV2 {
        attempt_id: second,
        execution_digest: digest("execution"),
        measured_ns: 23,
        origin: StoredInputOriginV2::RetainedInputs,
        raw_inputs_digest: raw,
        bytes: &[4, 8],
    };
    assert_eq!(journal.attempts(), expected_attempts.as_slice());
    assert_eq!(journal.result(), Some(expected_result));
    let bytes = file.bytes();
    assert!(matches!(
        journal.begin_compute(),
        Err(JournalError::Capacity)
    ));
    assert_eq!(file.bytes(), bytes);
    let anchor = journal.anchor();
    drop(journal);
    let recovered =
        FileProductEvaluationJournalV2::recover(file.open(), digest("job"), limits(), anchor)
            .unwrap();
    assert_eq!(recovered.attempts(), expected_attempts.as_slice());
    assert_eq!(recovered.result(), Some(expected_result));
    assert_eq!(
        recovered.status(),
        ProductInputJournalStateV1 {
            status: ProductInputJournalStatusV1::Computing { attempt_id: fourth },
            started_attempts: 4,
            poisoned: false,
        }
    );
}

#[test]
fn digest_only_success_requires_a_result_and_preserves_its_original_metadata() {
    let file = Temporary::new();
    let mut journal = file.with_inputs();
    let first = journal.begin_compute().unwrap();
    let before = file.bytes();
    assert!(matches!(
        journal.finish_compute(
            first,
            ProductComputeOutcomeV1::Success(digest("execution")),
            /*measured_ns*/ 1,
        ),
        Err(JournalError::InvalidTransition)
    ));
    assert_eq!(file.bytes(), before);
    journal
        .finish_with_result(
            first,
            digest("execution"),
            /*measured_ns*/ 2,
            StoredInputOriginV2::FreshProvider,
            journal.raw_inputs_digest().unwrap(),
            vec![3],
        )
        .unwrap();
    let second = journal.begin_compute().unwrap();
    let before = file.bytes();
    assert!(matches!(
        journal.finish_compute(
            second,
            ProductComputeOutcomeV1::Success(digest("different")),
            /*measured_ns*/ 4,
        ),
        Err(JournalError::InvalidBinding)
    ));
    assert_eq!(file.bytes(), before);
    journal
        .finish_compute(
            second,
            ProductComputeOutcomeV1::Success(digest("execution")),
            /*measured_ns*/ 5,
        )
        .unwrap();
    assert_eq!(
        journal.result(),
        Some(StoredProductResultRefV2 {
            attempt_id: first,
            execution_digest: digest("execution"),
            measured_ns: 2,
            origin: StoredInputOriginV2::FreshProvider,
            raw_inputs_digest: journal.raw_inputs_digest().unwrap(),
            bytes: &[3],
        })
    );
    let anchor = journal.anchor();
    let attempts = journal.attempts().to_vec();
    drop(journal);
    let recovered =
        FileProductEvaluationJournalV2::recover(file.open(), digest("job"), limits(), anchor)
            .unwrap();
    assert_eq!(recovered.attempts(), attempts);
    assert_eq!(recovered.result().unwrap().attempt_id, first);
}

#[test]
fn invalid_result_binding_and_a_second_full_result_never_advance_the_file() {
    let file = Temporary::new();
    let mut journal = file.with_inputs();
    let id = journal.begin_compute().unwrap();
    let raw = journal.raw_inputs_digest().unwrap();
    let before = file.bytes();
    let anchor = journal.anchor();
    for (attempt, execution, input, bytes) in [
        (id + 1, digest("execution"), raw, vec![1]),
        (id, Digest32::ZERO, raw, vec![1]),
        (id, digest("execution"), digest("different input"), vec![1]),
        (id, digest("execution"), raw, vec![]),
        (
            id,
            digest("execution"),
            raw,
            vec![1; limits().max_result_bytes + 1],
        ),
    ] {
        assert!(
            journal
                .finish_with_result(
                    attempt,
                    execution,
                    /*measured_ns*/ 7,
                    StoredInputOriginV2::RetainedInputs,
                    input,
                    bytes,
                )
                .is_err()
        );
        assert_eq!(journal.anchor(), anchor);
        assert_eq!(journal.result(), None);
        assert_eq!(file.bytes(), before);
    }
    journal
        .finish_with_result(
            id,
            digest("execution"),
            /*measured_ns*/ 11,
            StoredInputOriginV2::RetainedInputs,
            raw,
            vec![2],
        )
        .unwrap();
    let next = journal.begin_compute().unwrap();
    let before = file.bytes();
    assert!(matches!(
        journal.finish_with_result(
            next,
            digest("execution"),
            /*measured_ns*/ 13,
            StoredInputOriginV2::RetainedInputs,
            raw,
            vec![2],
        ),
        Err(JournalError::InvalidTransition)
    ));
    assert_eq!(file.bytes(), before);
    assert_eq!(journal.attempts().last().unwrap().finished, None);
    assert_eq!(journal.result().unwrap().attempt_id, id);
}

#[test]
fn full_capacity_covers_every_finish_and_a_first_or_last_result() {
    let limits = limits();
    for result_attempt in [1, limits.max_attempts] {
        let file = Temporary::new();
        let mut journal =
            FileProductEvaluationJournalV2::create(file.create(), digest("job"), limits).unwrap();
        journal.mark_release_started(digest("consumption")).unwrap();
        journal
            .retain_inputs(vec![7; limits.max_input_bytes])
            .unwrap();
        for _ in 0..limits.max_attempts {
            let id = journal.begin_compute().unwrap();
            if id == result_attempt {
                journal
                    .finish_with_result(
                        id,
                        digest("execution"),
                        /*measured_ns*/ 19,
                        StoredInputOriginV2::RetainedInputs,
                        journal.raw_inputs_digest().unwrap(),
                        vec![9; limits.max_result_bytes],
                    )
                    .unwrap();
            } else {
                journal
                    .finish_compute(
                        id,
                        ProductComputeOutcomeV1::Failure(digest("failure")),
                        /*measured_ns*/ 23,
                    )
                    .unwrap();
            }
        }
        let expected = 72
            + 109
            + (77 + limits.max_input_bytes as u64)
            + u64::from(limits.max_attempts) * (81 + 122)
            + 33
            + limits.max_result_bytes as u64;
        assert_eq!(file.bytes().len() as u64, expected);
        assert_eq!(journal.capacity, expected);
        assert!(matches!(
            journal.begin_compute(),
            Err(JournalError::Capacity)
        ));
        let anchor = journal.anchor();
        drop(journal);
        let recovered =
            FileProductEvaluationJournalV2::recover(file.open(), digest("job"), limits, anchor)
                .unwrap();
        assert_eq!(recovered.result().unwrap().attempt_id, result_attempt);
        assert_eq!(recovered.status().started_attempts, limits.max_attempts);
    }
}

#[path = "product_evaluation_journal_v2_recovery_tests.rs"]
mod recovery;
