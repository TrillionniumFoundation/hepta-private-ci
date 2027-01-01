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
        let mut control = DurableInferenceControl::open(&path, 32).fixture_value("open");
        assert_eq!(
            control
                .submit(100, request())
                .fixture_value("submit")
                .revision,
            1
        );
        assert_eq!(
            control
                .reserve(100, "request.1", 1, reservation())
                .fixture_value("reserve")
                .revision,
            2
        );
        assert_eq!(
            control
                .assign("request.1", 2, assignment())
                .fixture_value("assign")
                .revision,
            3
        );
    }
    let reopened = DurableInferenceControl::open(&path, 32).fixture_value("reopen");
    let record = reopened.get("request.1").fixture_value("record");
    assert_eq!(record.state, RequestState::Assigned);
    assert_eq!(record.revision, 3);
    fs::remove_file(path).fixture_value("cleanup");
}

#[test]
fn cancellation_after_assignment_waits_for_observation_and_accounts_usage() {
    let path = path("cancel-race");
    let mut control = DurableInferenceControl::open(&path, 32).fixture_value("open");
    control.submit(100, request()).fixture_value("submit");
    control
        .reserve(100, "request.1", 1, reservation())
        .fixture_value("reserve");
    control
        .assign("request.1", 2, assignment())
        .fixture_value("assign");
    assert_eq!(
        control.cancel("request.1", 3).fixture_value("cancel").state,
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
    let mut control = DurableInferenceControl::open(&path, 32).fixture_value("open");
    control.submit(100, request()).fixture_value("submit");
    control
        .reserve(100, "request.1", 1, reservation())
        .fixture_value("reserve");
    control
        .assign("request.1", 2, assignment())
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
        .settle("request.1", 3, "6".repeat(64), observation)
        .fixture_value("settle");
    assert_eq!(receipt.state, RequestState::Indeterminate);
    assert!(!receipt.terminal_observed);
    fs::remove_file(path).fixture_value("cleanup");
}

#[test]
fn one_writer_is_held_until_owner_drop() {
    let path = path("single-writer");
    let control = DurableInferenceControl::open(&path, 32).fixture_value("first owner");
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
        .fixture_value("duplicate writer descriptor");
    drop(control);
    let reopened = DurableInferenceControl::open(&path, 32).fixture_value("owner releases on drop");
    drop(reopened);
    #[cfg(unix)]
    drop(inherited_file);
    std::fs::remove_file(path).fixture_value("cleanup");
}

#[test]
fn invalid_event_is_rejected_before_append() {
    let path = path("rejected-event");
    let mut control = DurableInferenceControl::open(&path, 32).fixture_value("owner");
    assert_eq!(
        control.commit(Event::Cancel {
            request_id: "missing".to_string(),
            expected_revision: 1
        }),
        Err(Error::RequestNotFound)
    );
    assert_eq!(std::fs::metadata(&path).fixture_value("metadata").len(), 0);
    drop(control);
    let reopened = DurableInferenceControl::open(&path, 32)
        .fixture_value("rejected event did not corrupt replay");
    drop(reopened);
    std::fs::remove_file(path).fixture_value("cleanup");
}

#[cfg(target_os = "linux")]
#[test]
fn successful_write_then_failed_sync_fences_publication_until_reopen() {
    use pretty_assertions::assert_eq;
    use std::io::Read;
    use std::os::fd::OwnedFd;
    use std::os::unix::net::UnixStream;

    let path = path("sync-after-write");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("owner");
    control
        .submit(/*now_ms*/ 100, request())
        .expect("initial durable state");
    let records_before = control.records.clone();
    let journal_bytes_before = control.journal_bytes;
    let journal_before = journal_bytes(&control.file).expect("initial journal");

    let (writer, mut peer) = UnixStream::pair().expect("connected descriptor pair");
    peer.set_nonblocking(/*nonblocking*/ true)
        .expect("bounded observation");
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
        .expect("the entire encoded write reached the peer");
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
        DurableInferenceControl::open(&path, /*capacity*/ 32).expect("explicit reopen");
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
        .expect("reopened owner can durably advance");
    assert_eq!(
        (receipt.revision, receipt.state),
        (2, RequestState::Reserved)
    );
    drop(reopened);
    fs::remove_file(path).expect("cleanup");
}
