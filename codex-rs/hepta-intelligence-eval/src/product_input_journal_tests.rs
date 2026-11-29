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
