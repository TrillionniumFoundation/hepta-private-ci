use super::*;

use std::fs;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

static NEXT: AtomicU64 = AtomicU64::new(0);

// These opaque fixtures exercise local retention, not human consent or learning.
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn limits() -> ProductInputJournalLimitsV1 {
    ProductInputJournalLimitsV1 {
        max_input_bytes: 64,
        max_attempts: 2,
    }
}

struct Temporary(PathBuf);

impl Temporary {
    fn new() -> Self {
        Self(std::env::temp_dir().join(format!(
            "hepta-input-journal-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        )))
    }

    fn create(&self) -> File {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(&self.0)
            .expect("create fixture")
    }

    fn open(&self) -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(&self.0)
            .expect("open fixture")
    }

    fn bytes(&self) -> Vec<u8> {
        fs::read(&self.0).expect("read fixture")
    }
}

impl Drop for Temporary {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.0);
    }
}

#[test]
fn retains_owned_bytes_and_recovers_acknowledged_outcomes() {
    let file = Temporary::new();
    let mut journal =
        FileProductInputJournalV1::create(file.create(), digest("job"), limits()).unwrap();
    let minimum = journal.anchor();
    assert_eq!(
        journal.status(),
        ProductInputJournalStateV1 {
            status: ProductInputJournalStatusV1::Prepared,
            started_attempts: 0,
            poisoned: false,
        }
    );
    journal
        .mark_release_started(digest("original consumption"))
        .unwrap();
    let bytes = b"opaque actual input bytes".to_vec();
    let pointer = bytes.as_ptr();
    journal.retain_inputs(bytes).unwrap();
    assert_eq!(
        journal.input_bytes().unwrap().as_ptr(),
        pointer,
        "move the supplied allocation"
    );
    let first = journal.begin_compute().unwrap();
    journal
        .finish_compute(
            first,
            ProductComputeOutcomeV1::Success(digest("execution")),
            /*measured_ns*/ 17,
        )
        .unwrap();
    let second = journal.begin_compute().unwrap();
    journal
        .finish_compute(
            second,
            ProductComputeOutcomeV1::Failure(digest("error")),
            /*measured_ns*/ 0,
        )
        .unwrap();
    let expected_attempts = journal.attempts().to_vec();
    let expected_anchor = journal.anchor();
    let expected_status = journal.status();
    drop(journal);
    let recovered =
        FileProductInputJournalV1::recover(file.open(), digest("job"), limits(), minimum).unwrap();
    assert_eq!(recovered.anchor(), expected_anchor);
    assert_eq!(recovered.status(), expected_status);
    assert_eq!(recovered.attempts(), expected_attempts);
    assert_eq!(
        recovered.input_bytes(),
        Some(b"opaque actual input bytes".as_slice())
    );
    assert_eq!(
        recovered.consumption_digest(),
        Some(digest("original consumption"))
    );
    assert_eq!(recovered.last_success_digest(), Some(digest("execution")));
}

#[test]
fn explicit_new_attempt_preserves_unknown_and_consumes_its_limit() {
    let file = Temporary::new();
    let mut journal =
        FileProductInputJournalV1::create(file.create(), digest("job"), limits()).unwrap();
    journal.mark_release_started(digest("consumption")).unwrap();
    journal.retain_inputs(vec![1, 2, 3]).unwrap();
    let first = journal.begin_compute().unwrap();
    let second = journal.begin_compute().unwrap();
    let anchor = journal.anchor();
    assert!(matches!(
        journal.finish_compute(
            first,
            ProductComputeOutcomeV1::Success(digest("old")),
            /*measured_ns*/ 1
        ),
        Err(JournalError::InvalidTransition)
    ));
    assert!(matches!(
        journal.begin_compute(),
        Err(JournalError::Capacity)
    ));
    assert_eq!(journal.anchor(), anchor);
    journal
        .finish_compute(
            second,
            ProductComputeOutcomeV1::Failure(digest("failed")),
            /*measured_ns*/ 31,
        )
        .unwrap();
    let expected = [
        ProductComputeAttemptV1 {
            id: first,
            finished: None,
        },
        ProductComputeAttemptV1 {
            id: second,
            finished: Some(ProductComputeFinishV1 {
                outcome: ProductComputeOutcomeV1::Failure(digest("failed")),
                measured_ns: 31,
            }),
        },
    ];
    assert_eq!(journal.attempts(), expected);
    assert_eq!(journal.last_success_digest(), None);
    let minimum = journal.anchor();
    drop(journal);
    let mut recovered =
        FileProductInputJournalV1::recover(file.open(), digest("job"), limits(), minimum).unwrap();
    assert_eq!(recovered.attempts(), expected);
    assert!(matches!(
        recovered.begin_compute(),
        Err(JournalError::Capacity)
    ));
}

#[test]
fn rejects_duplicate_or_out_of_order_mutations_before_advancing() {
    let file = Temporary::new();
    let mut journal =
        FileProductInputJournalV1::create(file.create(), digest("job"), limits()).unwrap();
    let prepared = file.bytes();
    assert!(matches!(
        journal.begin_compute(),
        Err(JournalError::InvalidTransition)
    ));
    assert!(matches!(
        journal.retain_inputs(vec![1]),
        Err(JournalError::InvalidTransition)
    ));
    assert!(matches!(
        journal.mark_release_started(Digest32::ZERO),
        Err(JournalError::InvalidBinding)
    ));
    assert_eq!(file.bytes(), prepared);
    journal.mark_release_started(digest("consumption")).unwrap();
    let released = file.bytes();
    assert!(matches!(
        journal.mark_release_started(digest("second")),
        Err(JournalError::InvalidTransition)
    ));
    assert!(matches!(
        journal.retain_inputs(vec![0; 65]),
        Err(JournalError::Capacity)
    ));
    assert_eq!(file.bytes(), released);
    journal.retain_inputs(vec![1]).unwrap();
    assert!(matches!(
        journal.retain_inputs(vec![2]),
        Err(JournalError::InvalidTransition)
    ));
    let id = journal.begin_compute().unwrap();
    let started = file.bytes();
    assert!(matches!(
        journal.finish_compute(
            id,
            ProductComputeOutcomeV1::Failure(Digest32::ZERO),
            /*measured_ns*/ 0
        ),
        Err(JournalError::InvalidBinding)
    ));
    assert!(matches!(
        journal.finish_compute(
            id + 1,
            ProductComputeOutcomeV1::Success(digest("result")),
            /*measured_ns*/ 1
        ),
        Err(JournalError::InvalidTransition)
    ));
    assert_eq!(file.bytes(), started);
    journal
        .finish_compute(
            id,
            ProductComputeOutcomeV1::Success(digest("result")),
            /*measured_ns*/ 1,
        )
        .unwrap();
    let finished = file.bytes();
    assert!(matches!(
        journal.finish_compute(
            id,
            ProductComputeOutcomeV1::Success(digest("again")),
            /*measured_ns*/ 2
        ),
        Err(JournalError::InvalidTransition)
    ));
    assert_eq!(file.bytes(), finished);
}

#[test]
fn recovery_requires_the_exact_minimum_and_binds_job_and_limits() {
    let file = Temporary::new();
    let mut journal =
        FileProductInputJournalV1::create(file.create(), digest("job"), limits()).unwrap();
    let mut witnesses = vec![journal.anchor()];
    journal.mark_release_started(digest("consumption")).unwrap();
    witnesses.push(journal.anchor());
    let earlier_prefix = file.bytes();
    journal.retain_inputs(vec![8, 9]).unwrap();
    witnesses.push(journal.anchor());
    let final_anchor = journal.anchor();
    drop(journal);
    let bytes = file.bytes();
    for minimum in witnesses {
        let recovered =
            FileProductInputJournalV1::recover(file.open(), digest("job"), limits(), minimum)
                .unwrap();
        assert_eq!(recovered.anchor(), final_anchor);
    }
    let wrong = ProductInputJournalAnchorV1 {
        head: digest("unwitnessed"),
        ..final_anchor
    };
    assert!(matches!(
        FileProductInputJournalV1::recover(file.open(), digest("job"), limits(), wrong),
        Err(JournalError::AnchorNotFound)
    ));
    let wrong_sequence = ProductInputJournalAnchorV1 {
        sequence: final_anchor.sequence + 1,
        ..final_anchor
    };
    assert!(matches!(
        FileProductInputJournalV1::recover(file.open(), digest("job"), limits(), wrong_sequence),
        Err(JournalError::AnchorNotFound)
    ));
    assert!(matches!(
        FileProductInputJournalV1::recover(
            file.open(),
            digest("other job"),
            limits(),
            final_anchor
        ),
        Err(JournalError::InvalidBinding)
    ));
    let other_limits = ProductInputJournalLimitsV1 {
        max_attempts: 3,
        ..limits()
    };
    assert!(matches!(
        FileProductInputJournalV1::recover(file.open(), digest("job"), other_limits, final_anchor),
        Err(JournalError::InvalidBinding)
    ));
    assert!(matches!(
        FileProductInputJournalV1::create(file.open(), digest("job"), limits()),
        Err(JournalError::Conflict)
    ));
    assert_eq!(file.bytes(), bytes);
    let shorter = Temporary::new();
    fs::write(&shorter.0, &earlier_prefix).unwrap();
    assert!(matches!(
        FileProductInputJournalV1::recover(shorter.open(), digest("job"), limits(), final_anchor),
        Err(JournalError::AnchorNotFound)
    ));
    assert_eq!(shorter.bytes(), earlier_prefix);
}

#[test]
fn logical_capacity_reserves_finish_for_every_started_attempt() {
    for limits in [
        ProductInputJournalLimitsV1 {
            max_input_bytes: 0,
            ..limits()
        },
        ProductInputJournalLimitsV1 {
            max_input_bytes: 256 * 1024 * 1024 + 1,
            ..limits()
        },
        ProductInputJournalLimitsV1 {
            max_attempts: 0,
            ..limits()
        },
        ProductInputJournalLimitsV1 {
            max_attempts: 1025,
            ..limits()
        },
    ] {
        let file = Temporary::new();
        assert!(matches!(
            FileProductInputJournalV1::create(file.create(), digest("job"), limits),
            Err(JournalError::InvalidLimits)
        ));
        assert_eq!(file.bytes(), Vec::<u8>::new());
    }
    let file = Temporary::new();
    let mut journal =
        FileProductInputJournalV1::create(file.create(), digest("job"), limits()).unwrap();
    journal.mark_release_started(digest("consumption")).unwrap();
    journal
        .retain_inputs(vec![9; limits().max_input_bytes])
        .unwrap();
    for _ in 0..limits().max_attempts {
        let id = journal.begin_compute().unwrap();
        journal
            .finish_compute(
                id,
                ProductComputeOutcomeV1::Success(digest("success")),
                /*measured_ns*/ 3,
            )
            .unwrap();
    }
    assert_eq!(file.bytes().len() as u64, journal.capacity);
    let minimum = journal.anchor();
    drop(journal);
    let recovered =
        FileProductInputJournalV1::recover(file.open(), digest("job"), limits(), minimum).unwrap();
    assert_eq!(recovered.status().started_attempts, limits().max_attempts);
}

#[test]
fn actual_lock_is_exclusive_and_released_even_with_retained_descriptions() {
    let file = Temporary::new();
    let journal =
        FileProductInputJournalV1::create(file.create(), digest("job"), limits()).unwrap();
    let minimum = journal.anchor();
    let inherited = journal.file.0.try_clone().unwrap();
    assert!(matches!(
        FileProductInputJournalV1::recover(file.open(), digest("job"), limits(), minimum),
        Err(JournalError::LockUnavailable)
    ));
    drop(journal);
    let recovered =
        FileProductInputJournalV1::recover(file.open(), digest("job"), limits(), minimum).unwrap();
    drop(inherited);
    assert!(matches!(
        FileProductInputJournalV1::recover(file.open(), digest("job"), limits(), minimum),
        Err(JournalError::LockUnavailable)
    ));
    drop(recovered);
    let failed = file.open();
    let inherited = failed.try_clone().unwrap();
    assert!(matches!(
        FileProductInputJournalV1::recover(failed, digest("wrong job"), limits(), minimum),
        Err(JournalError::InvalidBinding)
    ));
    let recovered =
        FileProductInputJournalV1::recover(file.open(), digest("job"), limits(), minimum).unwrap();
    drop(inherited);
    assert_eq!(recovered.anchor(), minimum);
}

#[test]
fn malformed_frames_are_rejected_without_repairing_any_bytes() {
    let original = Temporary::new();
    let mut journal =
        FileProductInputJournalV1::create(original.create(), digest("job"), limits()).unwrap();
    let minimum = journal.anchor();
    journal.mark_release_started(digest("consumption")).unwrap();
    journal.retain_inputs(vec![1, 2]).unwrap();
    drop(journal);
    let bytes = original.bytes();
    let mut cases = Vec::new();
    for offset in [0, 72, 80, 116, 150] {
        let mut changed = bytes.clone();
        changed[offset] ^= 0xff;
        cases.push(changed);
    }
    let mut oversized = bytes.clone();
    oversized[112..116].copy_from_slice(&u32::MAX.to_be_bytes());
    cases.push(oversized);
    cases.push(bytes[..bytes.len() - 1].to_vec());
    cases.push(bytes[..71].to_vec());
    let mut trailing = bytes;
    trailing.push(0);
    cases.push(trailing);
    for changed in cases {
        let file = Temporary::new();
        fs::write(&file.0, &changed).unwrap();
        assert!(
            FileProductInputJournalV1::recover(file.open(), digest("job"), limits(), minimum)
                .is_err()
        );
        assert_eq!(file.bytes(), changed);
    }
}

#[test]
fn length_conflict_poisons_without_advancing_the_acknowledged_state() {
    let file = Temporary::new();
    let mut journal =
        FileProductInputJournalV1::create(file.create(), digest("job"), limits()).unwrap();
    let anchor = journal.anchor();
    OpenOptions::new()
        .append(true)
        .open(&file.0)
        .unwrap()
        .write_all(b"external suffix")
        .unwrap();
    let bytes = file.bytes();
    assert!(matches!(
        journal.mark_release_started(digest("consumption")),
        Err(JournalError::Conflict)
    ));
    assert_eq!(journal.anchor(), anchor);
    assert!(journal.status().poisoned);
    assert_eq!(journal.consumption_digest(), None);
    assert!(matches!(
        journal.mark_release_started(digest("retry")),
        Err(JournalError::Poisoned)
    ));
    assert_eq!(file.bytes(), bytes);
}

#[test]
fn failed_write_is_indeterminate_and_preserves_last_acknowledged_state() {
    let file = Temporary::new();
    let journal =
        FileProductInputJournalV1::create(file.create(), digest("job"), limits()).unwrap();
    let minimum = journal.anchor();
    drop(journal);
    let bytes = file.bytes();
    let read_only = File::open(&file.0).unwrap();
    let mut journal =
        FileProductInputJournalV1::recover(read_only, digest("job"), limits(), minimum).unwrap();
    assert!(matches!(
        journal.mark_release_started(digest("consumption")),
        Err(JournalError::Indeterminate(_))
    ));
    assert_eq!(journal.anchor(), minimum);
    assert!(journal.status().poisoned);
    assert_eq!(journal.consumption_digest(), None);
    assert!(matches!(
        journal.mark_release_started(digest("retry")),
        Err(JournalError::Poisoned)
    ));
    assert_eq!(file.bytes(), bytes);
}
