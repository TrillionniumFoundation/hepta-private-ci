use super::*;
use pretty_assertions::assert_eq;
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
        let mut control = DurableInferenceControl::open(&path, 32).expect("open");
        assert_eq!(control.submit(100, request()).expect("submit").revision, 1);
        assert_eq!(
            control
                .reserve(100, "request.1", 1, reservation())
                .expect("reserve")
                .revision,
            2
        );
        assert_eq!(
            control
                .assign("request.1", 2, assignment())
                .expect("assign")
                .revision,
            3
        );
    }
    let reopened = DurableInferenceControl::open(&path, 32).expect("reopen");
    let record = reopened.get("request.1").expect("record");
    assert_eq!(record.state, RequestState::Assigned);
    assert_eq!(record.revision, 3);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn cancellation_after_assignment_waits_for_observation_and_accounts_usage() {
    let path = path("cancel-race");
    let mut control = DurableInferenceControl::open(&path, 32).expect("open");
    control.submit(100, request()).expect("submit");
    control
        .reserve(100, "request.1", 1, reservation())
        .expect("reserve");
    control
        .assign("request.1", 2, assignment())
        .expect("assign");
    assert_eq!(
        control.cancel("request.1", 3).expect("cancel").state,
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
        .settle("request.1", 4, "6".repeat(64), observation)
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
    let mut control = DurableInferenceControl::open(&path, 32).expect("open");
    control.submit(100, request()).expect("submit");
    control
        .reserve(100, "request.1", 1, reservation())
        .expect("reserve");
    control
        .assign("request.1", 2, assignment())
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
        .settle("request.1", 3, "6".repeat(64), observation)
        .expect("settle");
    assert_eq!(receipt.state, RequestState::Indeterminate);
    assert!(!receipt.terminal_observed);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn one_writer_is_held_until_owner_drop() {
    let path = path("single-writer");
    let control = DurableInferenceControl::open(&path, 32).expect("first owner");
    assert!(matches!(
        DurableInferenceControl::open(&path, 32),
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
    let reopened = DurableInferenceControl::open(&path, 32).expect("owner releases on drop");
    drop(reopened);
    #[cfg(unix)]
    drop(inherited_file);
    std::fs::remove_file(path).expect("cleanup");
}

#[test]
fn invalid_event_is_rejected_before_append() {
    let path = path("rejected-event");
    let mut control = DurableInferenceControl::open(&path, 32).expect("owner");
    assert_eq!(
        control.commit(Event::Cancel {
            request_id: "missing".to_string(),
            expected_revision: 1
        }),
        Err(Error::RequestNotFound)
    );
    assert_eq!(std::fs::metadata(&path).expect("metadata").len(), 0);
    drop(control);
    let reopened =
        DurableInferenceControl::open(&path, 32).expect("rejected event did not corrupt replay");
    drop(reopened);
    std::fs::remove_file(path).expect("cleanup");
}

#[test]
fn single_record_commits_preserve_other_requests_and_reopen_exactly() {
    let path = path("single-record-staging");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("owner");
    control.submit(/*now_ms*/ 100, request()).expect("first");
    let first = control.get("request.1").cloned();
    let mut second = request();
    second.request_id = "request.2".into();
    control.submit(/*now_ms*/ 100, second).expect("second");
    assert_eq!(control.get("request.1").cloned(), first);
    control
        .reserve(
            /*now_ms*/ 100,
            "request.2",
            /*expected_revision*/ 1,
            reservation(),
        )
        .expect("reserve second");
    assert_eq!(control.get("request.1").cloned(), first);
    control
        .assign("request.2", /*expected_revision*/ 2, assignment())
        .expect("assign second");
    assert_eq!(control.get("request.1").cloned(), first);
    control
        .cancel("request.2", /*expected_revision*/ 3)
        .expect("cancel second");
    assert_eq!(control.get("request.1").cloned(), first);
    control
        .settle(
            "request.2",
            /*expected_revision*/ 4,
            "6".repeat(/*n*/ 64),
            TerminalObservation {
                request_id: "request.2".into(),
                reservation_id: "reservation.1".into(),
                worker_id: "worker.1".into(),
                worker_generation: 2,
                model_digest: "1".repeat(/*n*/ 64),
                payload_digest: "2".repeat(/*n*/ 64),
                terminal_observed: false,
                terminal_status: None,
                output_digest: None,
                consumed_tokens: 10,
                usage_units: 8,
            },
        )
        .expect("indeterminate second");
    assert_eq!(control.get("request.1").cloned(), first);
    let expected = control.records.clone();
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("reopen");
    assert_eq!(reopened.records, expected);
    drop(reopened);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn staged_overflow_and_capacity_rejections_publish_nothing() {
    let path = path("staged-rejection");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("owner");
    control.submit(/*now_ms*/ 100, request()).expect("first");
    let mut second = request();
    second.request_id = "request.2".into();
    control.submit(/*now_ms*/ 100, second).expect("second");
    control
        .records
        .get_mut("request.1")
        .expect("first")
        .revision = u64::MAX;
    let before = control.records.clone();
    let bytes = fs::read(&path).expect("journal");
    assert_eq!(
        control.reserve(/*now_ms*/ 100, "request.1", u64::MAX, reservation()),
        Err(Error::ArithmeticOverflow)
    );
    assert_eq!(control.records, before);
    assert_eq!(fs::read(&path).expect("unchanged journal"), bytes);
    control
        .records
        .get_mut("request.1")
        .expect("first")
        .revision = 1;
    let before = control.records.clone();
    control.journal_bytes = MAX_JOURNAL_BYTES;
    assert_eq!(
        control.cancel("request.1", /*expected_revision*/ 1),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.records, before);
    assert_eq!(fs::read(&path).expect("unchanged journal"), bytes);
    assert!(!control.poisoned);
    control.journal_bytes = bytes.len() as u64;
    #[cfg(unix)]
    {
        control.file = File::open(&path).expect("read-only journal");
        control.file.try_lock().expect("writer lease");
        assert!(matches!(
            control.cancel("request.1", /*expected_revision*/ 1),
            Err(Error::Io(_))
        ));
        assert_eq!(control.records, before);
        assert_eq!(
            control.cancel("request.2", /*expected_revision*/ 1),
            Err(Error::WriterUnavailable)
        );
        assert_eq!(fs::read(&path).expect("unchanged journal"), bytes);
    }
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("reopen");
    assert_eq!(reopened.records, before);
    drop(reopened);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn request_id_overlap_checks_both_smaller_sides_and_empty_maps() {
    for (left, right, expected) in [
        (vec![], vec!["a"], false),
        (vec!["a"], vec![], false),
        (vec!["a"], vec!["b", "c"], false),
        (vec!["b", "c"], vec!["a"], false),
        (vec!["a", "b"], vec!["b"], true),
        (vec!["b"], vec!["a", "b"], true),
        (vec!["a"], vec!["a"], true),
    ] {
        let left = left.into_iter().map(|id| (id.to_string(), ())).collect();
        let right = right.into_iter().map(|id| (id.to_string(), ())).collect();
        assert_eq!(staging::request_ids_overlap(&left, &right), expected);
    }
}
