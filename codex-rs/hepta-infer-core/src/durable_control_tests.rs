use super::*;
use std::io::SeekFrom;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

fn path(label: &str) -> PathBuf {
    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("time")
        .as_nanos();
    std::env::temp_dir().join(format!("hepta-infer-control-{label}-{nonce}.journal"))
}

fn request() -> InferenceRequest {
    InferenceRequest {
        request_id: "request.1".to_string(),
        principal_id: "principal.1".to_string(),
        model_digest: "1".repeat(64),
        payload_digest: "2".repeat(64),
        maximum_tokens: 128,
        deadline_ms: 10_000,
        semantic_digest: "3".repeat(64),
    }
}

fn reservation() -> Reservation {
    Reservation {
        reservation_id: "reservation.1".to_string(),
        quota_units: 100,
        maximum_tokens: 128,
        authority_epoch: 4,
        valid_until_ms: 9_000,
    }
}

fn assignment() -> Assignment {
    Assignment {
        worker_id: "worker.1".to_string(),
        worker_generation: 2,
        assignment_digest: "4".repeat(64),
    }
}

#[test]
fn reopens_exact_committed_state() {
    let path = path("reopen");
    {
        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("open");
        assert_eq!(
            control
                .submit(/*now_ms*/ 100, request())
                .expect("submit")
                .revision,
            1
        );
        assert_eq!(
            control
                .reserve(
                    /*now_ms*/ 100,
                    "request.1",
                    /*expected_revision*/ 1,
                    reservation()
                )
                .expect("reserve")
                .revision,
            2
        );
        assert_eq!(
            control
                .assign("request.1", /*expected_revision*/ 2, assignment())
                .expect("assign")
                .revision,
            3
        );
    }
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("reopen");
    let record = reopened.get("request.1").expect("record");
    assert_eq!(record.state, RequestState::Assigned);
    assert_eq!(record.revision, 3);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn cancellation_after_assignment_waits_for_observation_and_accounts_usage() {
    let path = path("cancel-race");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("open");
    control.submit(/*now_ms*/ 100, request()).expect("submit");
    control
        .reserve(
            /*now_ms*/ 100,
            "request.1",
            /*expected_revision*/ 1,
            reservation(),
        )
        .expect("reserve");
    control
        .assign("request.1", /*expected_revision*/ 2, assignment())
        .expect("assign");
    assert_eq!(
        control
            .cancel("request.1", /*expected_revision*/ 3)
            .expect("cancel")
            .state,
        RequestState::Cancelling
    );
    let observation = TerminalObservation {
        request_id: "request.1".to_string(),
        reservation_id: "reservation.1".to_string(),
        worker_id: "worker.1".to_string(),
        worker_generation: 2,
        model_digest: "1".repeat(64),
        payload_digest: "2".repeat(64),
        terminal_observed: true,
        terminal_status: Some(RequestState::Completed),
        output_digest: Some("5".repeat(64)),
        consumed_tokens: 64,
        usage_units: 50,
    };
    let receipt = control
        .settle(
            "request.1",
            /*expected_revision*/ 4,
            "6".repeat(64),
            observation,
        )
        .expect("settle");
    assert_eq!(receipt.state, RequestState::Completed);
    let record = control.get("request.1").expect("record");
    assert_eq!(record.consumed_tokens, 64);
    assert_eq!(record.usage_units, 50);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn missing_terminal_observation_becomes_indeterminate() {
    let path = path("indeterminate");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("open");
    control.submit(/*now_ms*/ 100, request()).expect("submit");
    control
        .reserve(
            /*now_ms*/ 100,
            "request.1",
            /*expected_revision*/ 1,
            reservation(),
        )
        .expect("reserve");
    control
        .assign("request.1", /*expected_revision*/ 2, assignment())
        .expect("assign");
    let observation = TerminalObservation {
        request_id: "request.1".to_string(),
        reservation_id: "reservation.1".to_string(),
        worker_id: "worker.1".to_string(),
        worker_generation: 2,
        model_digest: "1".repeat(64),
        payload_digest: "2".repeat(64),
        terminal_observed: false,
        terminal_status: None,
        output_digest: None,
        consumed_tokens: 10,
        usage_units: 8,
    };
    let receipt = control
        .settle(
            "request.1",
            /*expected_revision*/ 3,
            "6".repeat(64),
            observation,
        )
        .expect("settle");
    assert_eq!(receipt.state, RequestState::Indeterminate);
    assert!(!receipt.terminal_observed);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn one_writer_is_held_until_owner_drop() {
    let path = path("single-writer");
    let control = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("first owner");
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    // Model a descriptor inherited by a child process: it may stay open
    // after the logical owner exits, but cannot keep its writer lease.
    #[cfg(unix)]
    let inherited_file = control
        .file
        .try_clone()
        .expect("duplicate writer descriptor");
    drop(control);
    let reopened =
        DurableInferenceControl::open(&path, /*capacity*/ 32).expect("owner releases on drop");
    drop(reopened);
    #[cfg(unix)]
    drop(inherited_file);
    std::fs::remove_file(path).expect("cleanup");
}

#[test]
fn invalid_event_is_rejected_before_append() {
    let path = path("rejected-event");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("owner");
    assert_eq!(
        control.commit(Event::Cancel {
            request_id: "missing".to_string(),
            expected_revision: 1
        }),
        Err(Error::RequestNotFound)
    );
    assert_eq!(std::fs::metadata(&path).expect("metadata").len(), 0);
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 32)
        .expect("rejected event did not corrupt replay");
    drop(reopened);
    std::fs::remove_file(path).expect("cleanup");
}

// Inspect the original locked file without reopening its pathname. Restore the
// real cursor even after a read failure, and propagate restoration failures.
pub(super) fn held_journal_bytes(mut file: &File) -> std::io::Result<Vec<u8>> {
    let position = file.stream_position()?;
    let read = (|| {
        file.rewind()?;
        let mut bytes = Vec::new();
        file.read_to_end(&mut bytes)?;
        Ok(bytes)
    })();
    file.seek(SeekFrom::Start(position))?;
    read
}

#[path = "durable_incremental_tests.rs"]
mod incremental;

#[test]
fn held_journal_observation_preserves_physical_bytes_cursor_and_lock() {
    let path = path("held-journal-observation");
    let mut file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&path)
        .expect("physical journal fixture");
    file.try_lock().expect("exclusive journal lock");
    let original = b"original journal evidence\n".to_vec();
    file.write_all(&original).expect("write original bytes");
    let contender = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&path)
        .expect("independent contender handle");
    assert!(matches!(
        contender.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));

    file.seek(SeekFrom::Start(3)).expect("initial cursor");
    assert_eq!(held_journal_bytes(&file).expect("original bytes"), original);
    assert_eq!(file.stream_position().expect("restored cursor"), 3);
    let mut changed = original;
    changed[0] ^= 1;
    file.rewind().expect("rewind physical fixture");
    file.write_all(&changed)
        .expect("same-length physical mutation");
    file.seek(SeekFrom::Start(3)).expect("changed cursor");
    assert_eq!(held_journal_bytes(&file).expect("changed bytes"), changed);
    assert_eq!(file.stream_position().expect("restored cursor"), 3);
    assert!(matches!(
        contender.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    drop(file);

    let mut write_only = OpenOptions::new()
        .write(true)
        .open(&path)
        .expect("actual unreadable descriptor");
    write_only.try_lock().expect("exclusive write-only lock");
    write_only.seek(SeekFrom::Start(3)).expect("failure cursor");
    assert!(held_journal_bytes(&write_only).is_err());
    assert_eq!(write_only.stream_position().expect("restored cursor"), 3);
    assert!(matches!(
        contender.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    drop(write_only);
    contender.try_lock().expect("owner drop releases lock");
    drop(contender);
    fs::remove_file(path).expect("cleanup");
}

#[path = "durable_control_writer_lock_tests.rs"]
mod writer_lock;

// Raw padding/history fixtures still use the exact common append path.
impl DurableInferenceControl {
    pub(super) fn append(&mut self, encoded: &str) -> Result<(), Error> {
        self.append_with_optional_budgets(
            encoded,
            self.capture.pending_response_bytes(),
            self.material.pending_completion_bytes(),
        )
    }
}

#[path = "ordinary_liability_tests.rs"]
mod ordinary_liability;

#[cfg(feature = "qualification-owned-file-read")]
#[path = "durable_control_observation_tests.rs"]
mod observation;
