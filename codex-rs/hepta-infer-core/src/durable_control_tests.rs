use super::*;
use crate::fixture::FixtureValue;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

pub(super) fn journal_bytes(mut file: &File) -> std::io::Result<Vec<u8>> {
    use std::io::Read;
    use std::io::Seek;
    use std::io::SeekFrom;

    // Use the original owner handle so Windows keeps the exclusive lease
    // throughout byte comparison. Restore the cursor used by the writer.
    let offset = file.stream_position()?;
    file.rewind()?;
    let mut bytes = Vec::new();
    let result = file.read_to_end(&mut bytes);
    file.seek(SeekFrom::Start(offset))?;
    result.map(|_| bytes)
}

fn path(label: &str) -> PathBuf {
    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .fixture_value("time")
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
        let mut control =
            DurableInferenceControl::open(&path, /*capacity*/ 32).fixture_value("open");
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
                .fixture_value("assign")
                .revision,
            3
        );
    }
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 32).fixture_value("reopen");
    let record = reopened.get("request.1").fixture_value("record");
    assert_eq!(record.state, RequestState::Assigned);
    assert_eq!(record.revision, 3);
    fs::remove_file(path).fixture_value("cleanup");
}

#[test]
fn cancellation_after_assignment_waits_for_observation_and_accounts_usage() {
    let path = path("cancel-race");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).fixture_value("open");
    control
        .submit(/*now_ms*/ 100, request())
        .fixture_value("submit");
    control
        .reserve(
            /*now_ms*/ 100,
            "request.1",
            /*expected_revision*/ 1,
            reservation(),
        )
        .fixture_value("reserve");
    control
        .assign("request.1", /*expected_revision*/ 2, assignment())
        .fixture_value("assign");
    assert_eq!(
        control
            .cancel("request.1", /*expected_revision*/ 3)
            .fixture_value("cancel")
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
        .fixture_value("settle");
    assert_eq!(receipt.state, RequestState::Completed);
    let record = control.get("request.1").fixture_value("record");
    assert_eq!(record.consumed_tokens, 64);
    assert_eq!(record.usage_units, 50);
    fs::remove_file(path).fixture_value("cleanup");
}

#[test]
fn missing_terminal_observation_becomes_indeterminate() {
    let path = path("indeterminate");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).fixture_value("open");
    control
        .submit(/*now_ms*/ 100, request())
        .fixture_value("submit");
    control
        .reserve(
            /*now_ms*/ 100,
            "request.1",
            /*expected_revision*/ 1,
            reservation(),
        )
        .fixture_value("reserve");
    control
        .assign("request.1", /*expected_revision*/ 2, assignment())
        .fixture_value("assign");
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
        .fixture_value("settle");
    assert_eq!(receipt.state, RequestState::Indeterminate);
    assert!(!receipt.terminal_observed);
    fs::remove_file(path).fixture_value("cleanup");
}

#[test]
fn one_writer_is_held_until_owner_drop() {
    let path = path("single-writer");
    let control =
        DurableInferenceControl::open(&path, /*capacity*/ 32).fixture_value("first owner");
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
        .fixture_value("duplicate writer descriptor");
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 32)
        .fixture_value("owner releases on drop");
    drop(reopened);
    #[cfg(unix)]
    drop(inherited_file);
    std::fs::remove_file(path).fixture_value("cleanup");
}

#[test]
fn invalid_event_is_rejected_before_append() {
    let path = path("rejected-event");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).fixture_value("owner");
    assert_eq!(
        control.commit(Event::Cancel {
            request_id: "missing".to_string(),
            expected_revision: 1
        }),
        Err(Error::RequestNotFound)
    );
    assert_eq!(std::fs::metadata(&path).fixture_value("metadata").len(), 0);
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 32)
        .fixture_value("rejected event did not corrupt replay");
    drop(reopened);
    std::fs::remove_file(path).fixture_value("cleanup");
}

// Read through the descriptor that owns the exclusive lock. Windows correctly
// rejects a separately opened handle, even from this process. Preserve the
// append/replay cursor and keep the original lock held throughout inspection.
pub(super) fn held_journal_bytes(mut file: &File) -> std::io::Result<Vec<u8>> {
    use std::io::Read;
    use std::io::Seek;
    use std::io::SeekFrom;

    let position = file.stream_position()?;
    file.rewind()?;
    let mut bytes = Vec::new();
    let read = file.read_to_end(&mut bytes);
    let restored = file.seek(SeekFrom::Start(position));
    read?;
    restored?;
    Ok(bytes)
}

#[test]
fn owner_drop_releases_lock_with_duplicate_descriptor() {
    let path = path("inherited-writer-lock");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).fixture_value("owner");
    control
        .submit(/*now_ms*/ 100, request())
        .fixture_value("submit");
    let expected = control.get("request.1").cloned();
    // A concurrent fork can retain this same open file description until exec.
    let inherited = control
        .file
        .try_clone()
        .fixture_value("duplicate descriptor");
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    drop(control);

    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 32)
        .fixture_value("owner releases its lock");
    assert_eq!(reopened.get("request.1"), expected.as_ref());
    drop(inherited);
    // Closing an old descriptor must not release the new owner's lock.
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    drop(reopened);
    let final_owner =
        DurableInferenceControl::open(&path, /*capacity*/ 32).fixture_value("next owner");
    assert_eq!(final_owner.get("request.1"), expected.as_ref());
    drop(final_owner);
    fs::remove_file(path).fixture_value("cleanup");
}

#[cfg(feature = "qualification-owned-file-read")]
#[test]
fn qualification_observes_physical_same_length_changes_and_retains_the_lock_and_cursor() {
    let path = path("physical-observation");
    // This negative-control fixture needs in-place write access. Production
    // append-only descriptors intentionally cannot perform that mutation on Windows.
    let mut options = OpenOptions::new();
    options.create_new(true).read(true).write(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let file = options.open(&path).fixture_value("read/write fixture");
    let mut control = DurableInferenceControl::replay_file(
        file,
        path.clone(),
        /*capacity*/ 32,
        /*writer_lock*/ None,
    )
    .fixture_value("owner");
    control
        .submit(/*now_ms*/ 100, request())
        .fixture_value("submit");
    let cached = control.get("request.1").cloned();
    let original = control
        .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
        .fixture_value("bytes");
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    let mut changed = original.clone();
    changed[0] ^= 1;
    // Mutate the same locked descriptor without reopening or changing its length.
    // Cached state or file length cannot stand in for the byte observation.
    control.file.rewind().fixture_value("rewind fixture");
    control
        .file
        .write_all(&changed)
        .fixture_value("replace fixture bytes");
    control
        .file
        .seek(std::io::SeekFrom::Start(3))
        .fixture_value("cursor");
    assert_eq!(
        control
            .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
            .expect("changed bytes"),
        changed
    );
    assert_eq!(control.file.stream_position().expect("restored cursor"), 3);
    assert_ne!(changed, original);
    assert_eq!(control.get("request.1"), cached.as_ref());
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    drop(control);
    fs::remove_file(path).fixture_value("cleanup");
}

#[cfg(feature = "qualification-owned-file-read")]
#[test]
fn qualification_bound_failure_preserves_the_cursor_and_fences_further_writes() {
    let path = path("bounded-observation");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).fixture_value("owner");
    control
        .submit(/*now_ms*/ 100, request())
        .fixture_value("submit");
    let bytes = control
        .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
        .fixture_value("bytes");
    control
        .file
        .seek(std::io::SeekFrom::Start(3))
        .fixture_value("cursor");
    assert_eq!(
        control.qualification_file_bytes(/*max_bytes*/ 1),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.file.stream_position().expect("restored cursor"), 3);
    assert!(control.poisoned);
    assert_eq!(
        control
            .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
            .expect("physical bytes"),
        bytes
    );
    assert!(control.poisoned);
    assert_eq!(
        control.cancel("request.1", /*expected_revision*/ 1),
        Err(Error::WriterUnavailable)
    );
    drop(control);
    fs::remove_file(path).fixture_value("cleanup");
}

#[derive(Debug, Default)]
struct RecordedWalMetrics(std::sync::Mutex<Vec<PhaseMetricEventV1>>);

impl PhaseMetricSinkV1 for RecordedWalMetrics {
    fn record(
        &self,
        event: PhaseMetricEventV1,
    ) -> Result<(), codex_hepta_types::PhaseMetricSinkErrorV1> {
        self.0
            .lock()
            .map_err(|_| codex_hepta_types::PhaseMetricSinkErrorV1::Unavailable)?
            .push(event);
        Ok(())
    }

    fn healthy(&self) -> bool {
        true
    }

    fn flush(&self) -> Result<(), codex_hepta_types::PhaseMetricSinkErrorV1> {
        Ok(())
    }
}

#[test]
fn native_and_legacy_wal_fsync_emit_non_authorizing_phase_metrics() {
    let path = path("wal-metrics");
    let sink = std::sync::Arc::new(RecordedWalMetrics::default());
    let mut owner = DurableInferenceControl::open(&path, 32)
        .required_value()
        .with_metrics_sink(sink.clone());
    assert!(owner.production_metrics_ready());
    owner.submit(100, request()).fixture_value("legacy fsync");
    owner
        .reserve_native(
            native::NativeRequest {
                request_id: "native.1".to_string(),
                principal_id: "principal.1".to_string(),
                worker_generation: 2,
                model: "model".to_string(),
                payload_digest: "a".repeat(64),
            },
            1,
        )
        .fixture_value("native fsync");
    assert!(owner.flush_production_metrics());
    {
        let events = sink.0.lock().required_value();
        assert_eq!(events.len(), 2);
        assert_eq!(events[0].phase, PhaseMetricKindV1::Wal);
        assert!(events[0].succeeded);
        assert!(!events[0].scope_digest.is_zero());
        assert!(!events[0].operation_digest.is_zero());
    }
    drop(owner);
    let reopened = DurableInferenceControl::open(&path, 32).required_value();
    assert_eq!(reopened.get("request.1").unwrap().revision, 1);
    assert!(reopened.native_record("native.1").is_some());
    assert!(!reopened.production_metrics_ready());
    drop(reopened);
    fs::remove_file(path).required_value();
}

#[derive(Debug)]
struct RejectWalMetrics;

impl PhaseMetricSinkV1 for RejectWalMetrics {
    fn record(
        &self,
        _event: PhaseMetricEventV1,
    ) -> Result<(), codex_hepta_types::PhaseMetricSinkErrorV1> {
        Err(codex_hepta_types::PhaseMetricSinkErrorV1::Unavailable)
    }

    fn healthy(&self) -> bool {
        false
    }

    fn flush(&self) -> Result<(), codex_hepta_types::PhaseMetricSinkErrorV1> {
        Err(codex_hepta_types::PhaseMetricSinkErrorV1::Unavailable)
    }
}

#[test]
fn evidence_outage_is_not_an_authorization_failure_or_wal_retry() {
    let path = path("wal-telemetry-failed");
    let mut owner = DurableInferenceControl::open(&path, 32)
        .required_value()
        .with_metrics_sink(std::sync::Arc::new(RejectWalMetrics));
    assert!(!owner.production_metrics_ready());
    assert_eq!(owner.submit(100, request()).unwrap().revision, 1);
    assert!(!owner.production_metrics_ready());
    assert!(!owner.flush_production_metrics());
    // The WAL is still held under an exclusive writer lock. Reopening it
    // with fs::read is forbidden by Windows share-mode semantics.
    let committed_length = owner.file.metadata().required_value().len();
    assert_eq!(owner.submit(100, request()).unwrap().revision, 1);
    assert_eq!(
        owner.file.metadata().unwrap().len(),
        committed_length,
        "idempotent submit must not append another WAL event"
    );
    drop(owner);
    let reopened = DurableInferenceControl::open(&path, 32).required_value();
    assert_eq!(reopened.get("request.1").unwrap().revision, 1);
    drop(reopened);
    fs::remove_file(path).required_value();
}

// Direct library callers cannot bypass the higher-level worker's unsupported
// platform denial by opening the production WAL independently.
#[cfg(not(unix))]
#[test]
fn production_control_refuses_unsupported_platform() {
    let path = path("non-unix-production");
    assert!(matches!(
        DurableInferenceControl::open_production(&path, 32),
        Err(Error::InvalidIdentity(_))
    ));
    assert!(!path.exists());
}
#[test]
fn checkpoint_roundtrips_every_reachable_legacy_state_shape() {
    fn request_for(id: &str) -> InferenceRequest {
        InferenceRequest {
            request_id: id.to_string(),
            principal_id: "principal.legacy".to_string(),
            model_digest: "1".repeat(64),
            payload_digest: "2".repeat(64),
            maximum_tokens: 128,
            deadline_ms: 10_000,
            semantic_digest: "3".repeat(64),
        }
    }

    fn reservation_for(id: &str) -> Reservation {
        Reservation {
            reservation_id: format!("reservation.{id}"),
            quota_units: 100,
            maximum_tokens: 128,
            authority_epoch: 4,
            valid_until_ms: 9_000,
        }
    }

    fn assignment_for(id: &str) -> Assignment {
        Assignment {
            worker_id: format!("worker.{id}"),
            worker_generation: 2,
            assignment_digest: "4".repeat(64),
        }
    }

    fn observation_for(
        id: &str,
        status: Option<RequestState>,
        terminal_observed: bool,
    ) -> TerminalObservation {
        TerminalObservation {
            request_id: id.to_string(),
            reservation_id: format!("reservation.{id}"),
            worker_id: format!("worker.{id}"),
            worker_generation: 2,
            model_digest: "1".repeat(64),
            payload_digest: "2".repeat(64),
            terminal_observed,
            terminal_status: status,
            output_digest: terminal_observed.then(|| "5".repeat(64)),
            consumed_tokens: 64,
            usage_units: 50,
        }
    }

    fn submit_reserved_assigned(
        control: &mut DurableInferenceControl,
        id: &str,
    ) -> Result<(), Error> {
        control.submit(100, request_for(id))?;
        control.reserve(100, id, 1, reservation_for(id))?;
        control.assign(id, 2, assignment_for(id))?;
        Ok(())
    }

    let path = path("checkpoint-all-legacy-states");
    let mut control = DurableInferenceControl::open(&path, 64).required_value();

    control.submit(100, request_for("pending")).required_value();

    control
        .submit(100, request_for("reserved"))
        .required_value();
    control
        .reserve(100, "reserved", 1, reservation_for("reserved"))
        .required_value();

    submit_reserved_assigned(&mut control, "assigned").fixture_value("submit, reserve and assign");

    control
        .submit(100, request_for("cancel-pending"))
        .required_value();
    control.cancel("cancel-pending", 1).required_value();

    control
        .submit(100, request_for("cancel-reserved"))
        .required_value();
    control
        .reserve(
            100,
            "cancel-reserved",
            1,
            reservation_for("cancel-reserved"),
        )
        .required_value();
    control.cancel("cancel-reserved", 2).required_value();

    submit_reserved_assigned(&mut control, "cancelling")
        .fixture_value("submit, reserve and assign");
    control.cancel("cancelling", 3).required_value();

    submit_reserved_assigned(&mut control, "completed").fixture_value("submit, reserve and assign");
    control
        .settle(
            "completed",
            3,
            "6".repeat(64),
            observation_for("completed", Some(RequestState::Completed), true),
        )
        .required_value();

    submit_reserved_assigned(&mut control, "failed").fixture_value("submit, reserve and assign");
    control
        .settle(
            "failed",
            3,
            "6".repeat(64),
            observation_for("failed", Some(RequestState::Failed), true),
        )
        .required_value();

    submit_reserved_assigned(&mut control, "cancelled-terminal")
        .fixture_value("submit, reserve and assign");
    control.cancel("cancelled-terminal", 3).required_value();
    control
        .settle(
            "cancelled-terminal",
            4,
            "6".repeat(64),
            observation_for("cancelled-terminal", Some(RequestState::Cancelled), true),
        )
        .required_value();

    submit_reserved_assigned(&mut control, "indeterminate")
        .fixture_value("submit, reserve and assign");
    control
        .settle(
            "indeterminate",
            3,
            "6".repeat(64),
            observation_for("indeterminate", None, false),
        )
        .required_value();

    let expected = control.records.clone();
    let expected_headroom = control.journal_capacity_status().reserved_headroom_bytes;
    let receipt = control.compact_journal().required_value();
    assert_eq!(receipt.legacy_records, expected.len());
    assert_eq!(receipt.native_records, 0);
    assert_eq!(receipt.reserved_headroom_bytes, expected_headroom);
    drop(control);

    let reopened = DurableInferenceControl::open(&path, 64).required_value();
    assert_eq!(reopened.records, expected);
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        expected_headroom
    );
    drop(reopened);
    std::fs::remove_file(path).required_value();
}

#[path = "durable_incremental_tests.rs"]
mod incremental;

#[test]
fn single_record_commits_preserve_other_requests_and_reopen_exactly() {
    use pretty_assertions::assert_eq;
    let path = path("single-record-staging");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).fixture_value("owner");
    control
        .submit(/*now_ms*/ 100, request())
        .fixture_value("first");
    let first = control.get("request.1").cloned();
    let mut second = request();
    second.request_id = "request.2".into();
    control
        .submit(/*now_ms*/ 100, second)
        .fixture_value("second");
    assert_eq!(control.get("request.1").cloned(), first);
    control
        .reserve(
            /*now_ms*/ 100,
            "request.2",
            /*expected_revision*/ 1,
            reservation(),
        )
        .fixture_value("reserve second");
    assert_eq!(control.get("request.1").cloned(), first);
    control
        .assign("request.2", /*expected_revision*/ 2, assignment())
        .fixture_value("assign second");
    assert_eq!(control.get("request.1").cloned(), first);
    control
        .cancel("request.2", /*expected_revision*/ 3)
        .fixture_value("cancel second");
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
        .fixture_value("indeterminate second");
    assert_eq!(control.get("request.1").cloned(), first);
    let expected = control.records.clone();
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).fixture_value("reopen");
    assert_eq!(reopened.records, expected);
    drop(reopened);
    fs::remove_file(path).fixture_value("cleanup");
}

#[test]
fn staged_overflow_and_capacity_rejections_publish_nothing() {
    use pretty_assertions::assert_eq;
    let path = path("staged-rejection");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).fixture_value("owner");
    control
        .submit(/*now_ms*/ 100, request())
        .fixture_value("first");
    let mut second = request();
    second.request_id = "request.2".into();
    control
        .submit(/*now_ms*/ 100, second)
        .fixture_value("second");
    control
        .records
        .get_mut("request.1")
        .fixture_value("first")
        .revision = u64::MAX;
    let before = control.records.clone();
    let bytes = held_journal_bytes(&control.file).fixture_value("journal");
    assert_eq!(
        control.reserve(/*now_ms*/ 100, "request.1", u64::MAX, reservation()),
        Err(Error::ArithmeticOverflow)
    );
    assert_eq!(control.records, before);
    assert_eq!(
        held_journal_bytes(&control.file).expect("unchanged journal"),
        bytes
    );
    control
        .records
        .get_mut("request.1")
        .fixture_value("first")
        .revision = 1;
    let before = control.records.clone();
    control.journal_bytes = MAX_JOURNAL_BYTES;
    assert_eq!(
        control.cancel("request.1", /*expected_revision*/ 1),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.records, before);
    assert_eq!(
        held_journal_bytes(&control.file).expect("unchanged journal"),
        bytes
    );
    assert!(!control.poisoned);
    control.journal_bytes = bytes.len() as u64;
    #[cfg(unix)]
    {
        control.file = File::open(&path).fixture_value("read-only journal");
        control.file.try_lock().fixture_value("writer lease");
        assert!(matches!(
            control.cancel("request.1", /*expected_revision*/ 1),
            Err(Error::Io(_))
        ));
        assert_eq!(control.records, before);
        assert_eq!(
            control.cancel("request.2", /*expected_revision*/ 1),
            Err(Error::WriterUnavailable)
        );
        assert_eq!(
            held_journal_bytes(&control.file).expect("unchanged journal"),
            bytes
        );
    }
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).fixture_value("reopen");
    assert_eq!(reopened.records, before);
    drop(reopened);
    fs::remove_file(path).fixture_value("cleanup");
}

#[test]
fn request_id_overlap_checks_both_smaller_sides_and_empty_maps() {
    use pretty_assertions::assert_eq;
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
        assert_eq!(
            checkpoint_replay::request_ids_overlap_for_test(&left, &right),
            expected
        );
    }
}

#[cfg(target_os = "linux")]
#[test]
fn successful_write_then_failed_sync_fences_publication_until_reopen() {
    use pretty_assertions::assert_eq;
    use std::io::Read;
    use std::os::fd::OwnedFd;
    use std::os::unix::net::UnixStream;

    let path = path("sync-after-write");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).fixture_value("owner");
    control
        .submit(/*now_ms*/ 100, request())
        .fixture_value("initial durable state");
    let records_before = control.records.clone();
    let journal_bytes_before = control.journal_bytes;
    let journal_before = journal_bytes(&control.file).fixture_value("initial journal");

    let (writer, mut peer) = UnixStream::pair().fixture_value("connected descriptor pair");
    peer.set_nonblocking(/*nonblocking*/ true)
        .fixture_value("bounded observation");
    // Retain the original locked description while routing this one owner's
    // actual append and sync through a descriptor with real kernel semantics.
    // Writes to this live socket succeed; Linux fsync rejects it with EINVAL.
    let original_file = std::mem::replace(&mut control.file, File::from(OwnedFd::from(writer)));
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    let expected = format!(
        "{}\n",
        encode_event(&Event::Reserve {
            request_id: "request.1".to_string(),
            expected_revision: 1,
            reservation: reservation(),
        })
    );
    assert_eq!(
        control.reserve(
            /*now_ms*/ 100,
            "request.1",
            /*expected_revision*/ 1,
            reservation()
        ),
        Err(Error::Io(
            std::io::Error::from_raw_os_error(/*code*/ 22).to_string()
        ))
    );
    let mut observed = vec![0_u8; expected.len()];
    peer.read_exact(&mut observed)
        .fixture_value("the entire encoded write reached the peer");
    assert_eq!(observed, expected.as_bytes());
    assert_eq!(
        (control.poisoned, &control.records, control.journal_bytes),
        (true, &records_before, journal_bytes_before)
    );
    assert_eq!(
        control.reserve(
            /*now_ms*/ 100,
            "request.1",
            /*expected_revision*/ 1,
            reservation()
        ),
        Err(Error::WriterUnavailable)
    );
    assert!(matches!(
        peer.read(&mut [0_u8; 1]),
        Err(error) if error.kind() == std::io::ErrorKind::WouldBlock
    ));
    assert_eq!(
        journal_bytes(&original_file).expect("original journal retained"),
        journal_before
    );

    // Restore the still-locked journal before ending the poisoned owner so its
    // existing Drop releases the real lease. No production retry is introduced.
    let socket_file = std::mem::replace(&mut control.file, original_file);
    drop(socket_file);
    assert_eq!(
        control.reserve(
            /*now_ms*/ 100,
            "request.1",
            /*expected_revision*/ 1,
            reservation()
        ),
        Err(Error::WriterUnavailable)
    );
    drop(control);
    let mut reopened =
        DurableInferenceControl::open(&path, /*capacity*/ 32).fixture_value("explicit reopen");
    assert_eq!(
        (&reopened.records, reopened.journal_bytes),
        (&records_before, journal_bytes_before)
    );
    let receipt = reopened
        .reserve(
            /*now_ms*/ 100,
            "request.1",
            /*expected_revision*/ 1,
            reservation(),
        )
        .fixture_value("reopened owner can durably advance");
    assert_eq!(
        (receipt.revision, receipt.state),
        (2, RequestState::Reserved)
    );
    drop(reopened);
    fs::remove_file(path).fixture_value("cleanup");
}
