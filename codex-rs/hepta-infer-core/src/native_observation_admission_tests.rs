use super::super::DurableInferenceControl;
use super::super::Event;
use super::super::JOURNAL_PREFIX;
use super::super::NativeDispatch;
use super::super::NativeDispatchRejection;
use super::super::NativeDispatchRejectionStatus;
use super::super::NativeRequest;
use super::super::NativeReservationState;
use super::Error;
use super::FIXED_BYTES;
use super::MAX_OUTPUT_BYTES;
use super::NativeBoundaryStatus;
use super::NativeOwnerAuthority;
use super::NativeRunOutput;
use super::NativeRunRecord;
use super::NativeRunStatus;
use super::Normalization;
use super::REPLY_EXTRA;
use super::Step;
use super::WINDOW_BYTES;
use std::collections::BTreeMap;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::path::PathBuf;

mod original {
    use super::Error;
    use super::NativeBoundaryStatus;
    use super::NativeOwnerAuthority;
    use super::NativeReservationState;
    use super::NativeRunOutput;
    use super::NativeRunRecord;
    use super::NativeRunStatus;

    include!("../../../hia/tests/fixtures/native_observation_admission/original_helpers.rs.txt");
    include!(
        "../../../hia/tests/fixtures/native_observation_admission/original_apply_observation.rs.txt"
    );

    pub(super) fn apply(
        record: &mut NativeRunRecord,
        output: NativeRunOutput,
    ) -> Result<(), Error> {
        apply_observation(record, output)
    }
}

const REQUEST: &str = "observation-request";

fn request() -> NativeRequest {
    NativeRequest {
        request_id: REQUEST.into(),
        principal_id: "observation-principal".into(),
        worker_generation: 4,
        model: "actual-model".into(),
        payload_digest: "a".repeat(64),
    }
}

fn dispatch() -> NativeDispatch {
    NativeDispatch {
        thread_id: "thread-1".into(),
        model_provider: "provider".into(),
        context_digest: "b".repeat(64),
        owner_context_digest: Some("c".repeat(64)),
        codex_payload_digest: Some("e".repeat(64)),
        codex_request_digest: Some("c".repeat(64)),
        app_server_version: Some("1.2.3".into()),
        protocol_id: Some("codex.app-server.v2".into()),
        codex_source_admission_digest: Some("f".repeat(64)),
        codex_home_digest: Some("1".repeat(64)),
        codex_connection_id: Some(7),
        codex_session_id: Some("session-1".into()),
        codex_deadline_ms: Some(10_000),
        codex_authority_epoch: Some(9),
        codex_revocation_revision: Some(3),
        codex_revocation_head_sha256: Some("3".repeat(64)),
        codex_authority_witness_sha256: Some("2".repeat(64)),
    }
}

fn historical_dispatch() -> NativeDispatch {
    let mut value = dispatch();
    value.codex_authority_epoch = None;
    value.codex_revocation_revision = None;
    value.codex_revocation_head_sha256 = None;
    value
}

fn output() -> NativeRunOutput {
    NativeRunOutput {
        thread_id: "thread-1".into(),
        turn_id: "turn-1".into(),
        model: "actual-model".into(),
        model_provider: "provider".into(),
        status: NativeRunStatus::Completed,
        boundary_status: NativeBoundaryStatus::Succeeded,
        output: "observed text".into(),
        observed_output_tokens: Some(1),
        terminal_observed: true,
        stop_reason: None,
        owner_authority: NativeOwnerAuthority::ObservedReady,
        codex_terminal_correlation_digest: Some("d".repeat(64)),
    }
}

fn record() -> NativeRunRecord {
    NativeRunRecord {
        request: request(),
        revision: 3,
        state: NativeReservationState::Running,
        dispatch: Some(dispatch()),
        turn_id: Some("turn-1".into()),
        cancel_requested: false,
        pre_dispatch_stop: None,
        dispatch_rejection: None,
        observation: None,
        prepared_input_v2: None,
        prepared_input_v3: None,
        execution_binding: None,
        protected_output: None,
        reconciliation: None,
        retirement: None,
    }
}

fn compare_original(
    record: NativeRunRecord,
    observed: NativeRunOutput,
) -> Result<NativeRunRecord, Error> {
    let mut expected = record.clone();
    let expected_result = original::apply(&mut expected, observed.clone());
    let mut actual = record.clone();
    let actual_result = super::super::apply_observation(&mut actual, observed);
    assert_eq!(actual_result, expected_result);
    assert_eq!(
        actual, expected,
        "full record differs from the frozen original"
    );
    if actual_result.is_err() {
        assert_eq!(actual, record, "failure exposed a partial normalization");
    }
    actual_result.map(|()| actual)
}

#[test]
fn complete_records_and_optional_stop_reasons_match_the_original() {
    for historical in [false, true] {
        for cancel in [false, true] {
            for reason in [None, Some(String::new()), Some("kept reason".into())] {
                let mut value = record();
                value.dispatch = Some(if historical {
                    historical_dispatch()
                } else {
                    dispatch()
                });
                value.cancel_requested = cancel;
                let mut observed = output();
                observed.stop_reason = reason;
                let accepted = compare_original(value, observed).unwrap();
                assert_eq!(accepted.revision, 3);
                assert_eq!(accepted.state, NativeReservationState::Released);
            }
        }
    }
    for status in [
        NativeRunStatus::Completed,
        NativeRunStatus::Failed,
        NativeRunStatus::Interrupted,
        NativeRunStatus::Indeterminate,
    ] {
        for boundary in [
            NativeBoundaryStatus::Succeeded,
            NativeBoundaryStatus::Failed,
            NativeBoundaryStatus::Interrupted,
            NativeBoundaryStatus::Cancelled,
            NativeBoundaryStatus::TimedOut,
            NativeBoundaryStatus::Quarantined,
            NativeBoundaryStatus::Indeterminate,
        ] {
            for terminal in [false, true] {
                let mut observed = output();
                observed.status = status;
                observed.boundary_status = boundary;
                observed.terminal_observed = terminal;
                let _ = compare_original(record(), observed);
            }
        }
    }
    for tokens in [
        None,
        Some(0),
        Some(1),
        Some(u64::from(u32::MAX) + 1),
        Some(u64::MAX),
    ] {
        for next in [None, Some(0), Some(1), Some(u64::MAX)] {
            let mut previous = output();
            previous.observed_output_tokens = tokens;
            let mut value = record();
            value.observation = Some(previous);
            let mut observed = output();
            observed.observed_output_tokens = next;
            let _ = compare_original(value, observed);
        }
    }
}

#[test]
fn utf8_lengths_full_prefix_tails_and_error_priority_match_the_original() {
    let mut values = Vec::new();
    let mut observed = output();
    observed.thread_id = "other-thread".into();
    observed.output = "x".repeat(MAX_OUTPUT_BYTES + 1);
    observed.codex_terminal_correlation_digest = Some("g".repeat(64));
    values.push((record(), observed, Error::AssignmentMismatch));
    let mut observed = output();
    observed.output = "x".repeat(MAX_OUTPUT_BYTES + 1);
    observed.codex_terminal_correlation_digest = Some("g".repeat(64));
    values.push((record(), observed, Error::CapacityExceeded));
    let mut observed = output();
    observed.stop_reason = Some("é".repeat(2048) + "x");
    observed.codex_terminal_correlation_digest = Some("g".repeat(64));
    values.push((record(), observed, Error::CapacityExceeded));
    let mut observed = output();
    observed.codex_terminal_correlation_digest = Some("g".repeat(64));
    observed.owner_authority = NativeOwnerAuthority::Lost {
        reason: String::new(),
    };
    values.push((
        record(),
        observed,
        Error::InvalidDigest("native codex terminal correlation"),
    ));
    let mut observed = output();
    observed.codex_terminal_correlation_digest = None;
    observed.owner_authority = NativeOwnerAuthority::Lost {
        reason: String::new(),
    };
    values.push((record(), observed, Error::TerminalObservationMissing));
    let mut observed = output();
    observed.owner_authority = NativeOwnerAuthority::Lost {
        reason: String::new(),
    };
    observed.status = NativeRunStatus::Indeterminate;
    values.push((
        record(),
        observed,
        Error::InvalidIdentity("owner authority loss reason"),
    ));
    let mut observed = output();
    observed.status = NativeRunStatus::Indeterminate;
    values.push((record(), observed, Error::TerminalObservationMissing));
    let mut value = record();
    value.turn_id = None;
    let mut observed = output();
    observed.turn_id = "é".repeat(64);
    values.push((value, observed, Error::InvalidIdentity("native turn")));
    for (value, observed, expected) in values {
        assert_eq!(compare_original(value, observed), Err(expected));
    }
    for capacity in [128, 256] {
        let stored = "a".repeat(capacity);
        let changed = "a".repeat(capacity - 1) + "b";
        let mut value = record();
        let mut observed = output();
        if capacity == 128 {
            value.dispatch.as_mut().unwrap().thread_id = stored;
            observed.thread_id = changed;
        } else {
            value.request.model = stored;
            observed.model = changed;
        }
        assert_eq!(
            compare_original(value, observed),
            Err(Error::AssignmentMismatch)
        );
    }
    for suffix in ["x", "y"] {
        let mut previous = output();
        previous.owner_authority = NativeOwnerAuthority::Lost {
            reason: "é".repeat(2047) + "ax",
        };
        let mut value = record();
        value.observation = Some(previous);
        let mut observed = output();
        observed.owner_authority = NativeOwnerAuthority::Lost {
            reason: "é".repeat(2047) + "a" + suffix,
        };
        let result = compare_original(value, observed);
        assert_eq!(result.is_ok(), suffix == "x");
    }
}

fn big_text() -> String {
    let value = "中".repeat(349_525) + "x";
    assert_eq!(value.len(), MAX_OUTPUT_BYTES);
    value
}

#[test]
fn windows_preserve_full_u64_lengths_and_all_original_output_bytes() {
    let mut observed = output();
    observed.output = big_text();
    observed.turn_id = "é".repeat(64) + "x";
    observed.stop_reason = Some("é".repeat(2048) + "x");
    let mut value = record();
    value.turn_id = None;
    let mut previous = observed.clone();
    previous.turn_id = "previous-turn".into();
    previous.stop_reason = None;
    value.observation = Some(previous.clone());
    let metadata = super::encode_metadata(&value, &observed);
    assert_eq!(super::word(&metadata, 144), 4097);
    assert_eq!(super::word(&metadata, 1432), 129);
    assert_eq!(super::word(&metadata, 208), MAX_OUTPUT_BYTES as u64);
    assert_eq!(super::word(&metadata, 216), MAX_OUTPUT_BYTES as u64);
    assert_eq!(&metadata[1440..1568], &observed.turn_id.as_bytes()[..128]);
    let before = metadata;
    let mut current_bytes = Vec::new();
    let mut previous_bytes = Vec::new();
    for (offset, width) in [
        (0, WINDOW_BYTES),
        (WINDOW_BYTES, WINDOW_BYTES),
        (2 * WINDOW_BYTES, 10_016),
    ] {
        let source = super::encode_window(
            &metadata,
            observed.output.as_bytes(),
            previous.output.as_bytes(),
            offset,
        );
        assert_eq!(source.len(), FIXED_BYTES + 2 * width);
        assert!(source.len() + REPLY_EXTRA <= MAX_OUTPUT_BYTES);
        assert_eq!(super::word(&source, 9920), u64::from(offset != 0));
        assert_eq!(super::word(&source, 9928), offset as u64);
        assert_eq!(super::word(&source, 9936), width as u64);
        assert_eq!(super::word(&source, 9944), width as u64);
        current_bytes.extend_from_slice(&source[FIXED_BYTES..FIXED_BYTES + width]);
        previous_bytes.extend_from_slice(&source[FIXED_BYTES + width..]);
    }
    assert_eq!(current_bytes, observed.output.as_bytes());
    assert_eq!(previous_bytes, previous.output.as_bytes());
    assert_eq!(metadata, before);
    let mut empty = output();
    empty.output.clear();
    let metadata = super::encode_metadata(&record(), &empty);
    let source = super::encode_window(&metadata, b"", b"", 0);
    assert_eq!(source.len(), FIXED_BYTES);
}

fn reply(source: &[u8], code: u64, state: u64, next: usize) -> Vec<u8> {
    let mut value = vec![0; source.len() + REPLY_EXTRA];
    for (offset, word) in [
        (0, 2),
        (8, code),
        (16, source.len() as u64),
        (24, state),
        (32, next as u64),
    ] {
        super::put_word(&mut value, offset, word);
    }
    value[48..48 + source.len()].copy_from_slice(source);
    value
}

#[test]
fn decoder_requires_ordered_continuation_full_echo_and_final_coverage() {
    let mut observed = output();
    observed.output = "x".repeat(MAX_OUTPUT_BYTES);
    let mut value = record();
    value.observation = Some(observed.clone());
    let metadata = super::encode_metadata(&value, &observed);
    for offset in [0, WINDOW_BYTES, 2 * WINDOW_BYTES] {
        let source = super::encode_window(
            &metadata,
            observed.output.as_bytes(),
            observed.output.as_bytes(),
            offset,
        );
        let end = (offset + WINDOW_BYTES).min(MAX_OUTPUT_BYTES);
        let complete = end == MAX_OUTPUT_BYTES;
        let valid = reply(
            &source,
            if complete { 0 } else { 1024 },
            if complete { 2 } else { 1 },
            if complete { 0 } else { end },
        );
        assert_eq!(
            super::decode(&source, valid.len() as u32, &valid),
            Ok(if complete {
                Step::Complete(Normalization::Unchanged)
            } else {
                Step::Continue(end)
            })
        );
        for changed in [
            reply(&source, 1024, 2, end),
            reply(&source, 1024, 1, offset),
            reply(&source, 1024, 1, end + 1),
            reply(&source, 1024, 1, 2 * WINDOW_BYTES + 1),
            reply(&source, 0, 1, 0),
            reply(&source, 1280, 2, 0),
        ] {
            assert!(
                std::panic::catch_unwind(|| super::decode(&source, changed.len() as u32, &changed))
                    .is_err()
            );
        }
        if !complete {
            for code in [0, 256, 512] {
                let early = reply(&source, code, 2, 0);
                assert!(
                    std::panic::catch_unwind(|| super::decode(&source, early.len() as u32, &early))
                        .is_err()
                );
            }
        } else {
            let late = reply(&source, 1024, 1, MAX_OUTPUT_BYTES);
            assert!(
                std::panic::catch_unwind(|| super::decode(&source, late.len() as u32, &late))
                    .is_err()
            );
        }
        for index in [
            0,
            16,
            24,
            32,
            40,
            47,
            48,
            48 + 9919,
            48 + 9928,
            48 + source.len() - 1,
            valid.len() - 16,
            valid.len() - 1,
        ] {
            let mut changed = valid.clone();
            changed[index] ^= 0x80;
            assert!(
                std::panic::catch_unwind(|| super::decode(&source, changed.len() as u32, &changed))
                    .is_err(),
                "byte {index}"
            );
        }
        for written in [
            0,
            valid.len() as u32 - 1,
            valid.len() as u32 + 1,
            u32::MAX - 1,
            u32::MAX,
        ] {
            assert!(std::panic::catch_unwind(|| super::decode(&source, written, &valid)).is_err());
        }
    }
}

#[test]
fn each_window_tail_and_late_predicates_match_the_original_without_partial_actions() {
    let full = "a".repeat(MAX_OUTPUT_BYTES);
    for position in [
        WINDOW_BYTES - 1,
        WINDOW_BYTES,
        2 * WINDOW_BYTES - 1,
        2 * WINDOW_BYTES,
        MAX_OUTPUT_BYTES - 1,
    ] {
        let mut previous = output();
        previous.output = full.clone();
        let mut value = record();
        value.observation = Some(previous);
        let mut observed = output();
        observed.output = full.clone();
        observed.output.replace_range(position..position + 1, "b");
        #[cfg(feature = "hia-native")]
        let trace = Trace::new();
        assert_eq!(compare_original(value, observed), Err(Error::Conflict));
        #[cfg(feature = "hia-native")]
        assert_eq!(
            trace.finish(),
            (0..=position / WINDOW_BYTES)
                .map(|i| i * WINDOW_BYTES)
                .collect::<Vec<_>>()
        );
    }
    for mode in 0..7 {
        let mut previous = output();
        previous.output = full.clone();
        let mut value = record();
        value.turn_id = None;
        let mut observed = output();
        observed.output = full.clone();
        observed
            .output
            .replace_range(MAX_OUTPUT_BYTES - 1..MAX_OUTPUT_BYTES, "b");
        observed.turn_id = "bad turn".into();
        match mode {
            0 => {}
            1 => {
                previous.observed_output_tokens = Some(u64::MAX);
                observed.observed_output_tokens = Some(0);
            }
            2 => {
                previous.observed_output_tokens = Some(u64::MAX);
                observed.observed_output_tokens = Some(0);
                previous.codex_terminal_correlation_digest = Some("e".repeat(64));
            }
            3 => {
                value.dispatch = Some(historical_dispatch());
                previous.boundary_status = NativeBoundaryStatus::Quarantined;
            }
            4 => {
                value.cancel_requested = true;
                previous.boundary_status = NativeBoundaryStatus::Cancelled;
                observed.stop_reason = Some(String::new());
            }
            5 => {
                observed.output = full.clone();
                previous.observed_output_tokens = Some(u64::MAX);
                observed.observed_output_tokens = Some(0);
            }
            6 => {
                observed.output = full.clone();
                previous.codex_terminal_correlation_digest = Some("e".repeat(64));
            }
            _ => unreachable!(),
        }
        value.observation = Some(previous);
        #[cfg(feature = "hia-native")]
        let trace = Trace::new();
        assert_eq!(compare_original(value, observed), Err(Error::Conflict));
        #[cfg(feature = "hia-native")]
        assert_eq!(trace.finish(), [0, WINDOW_BYTES, 2 * WINDOW_BYTES]);
    }
    let mut previous = output();
    previous.output = big_text();
    let mut value = record();
    value.turn_id = None;
    value.observation = Some(previous.clone());
    let mut observed = previous;
    observed.turn_id = "bad turn".into();
    #[cfg(feature = "hia-native")]
    let trace = Trace::new();
    assert_eq!(
        compare_original(value, observed),
        Err(Error::InvalidIdentity("native turn"))
    );
    #[cfg(feature = "hia-native")]
    assert_eq!(trace.finish(), [0, WINDOW_BYTES, 2 * WINDOW_BYTES]);
}

struct Fixture {
    directory: PathBuf,
    path: PathBuf,
}

impl Fixture {
    fn new() -> Self {
        use std::sync::atomic::AtomicU64;
        use std::sync::atomic::Ordering;
        use std::time::SystemTime;
        use std::time::UNIX_EPOCH;
        static NEXT: AtomicU64 = AtomicU64::new(0);
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let sequence = NEXT.fetch_add(1, Ordering::Relaxed);
        let directory = std::env::temp_dir().join(format!(
            "hepta-native-observe-{}-{nonce}-{sequence}",
            std::process::id()
        ));
        std::fs::create_dir(&directory).unwrap();
        let path = directory.join("control.journal");
        Self { directory, path }
    }

    fn owner(&self, dispatch_value: NativeDispatch, started: bool) -> DurableInferenceControl {
        let mut control = DurableInferenceControl::open(&self.path, 8).unwrap();
        control.reserve_native(request(), 8).unwrap();
        control.dispatch_native(REQUEST, dispatch_value).unwrap();
        if started {
            control.native_started(REQUEST, "turn-1".into()).unwrap();
        }
        control
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.directory);
    }
}

// Duplicate the owned handle instead of opening a second handle under Windows'
// held journal lock. Restore the shared file cursor before dropping the clone.
fn owned_bytes(control: &DurableInferenceControl) -> Vec<u8> {
    let mut file = control.file.try_clone().unwrap();
    let position = file.stream_position().unwrap();
    file.seek(SeekFrom::Start(0)).unwrap();
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes).unwrap();
    file.seek(SeekFrom::Start(position)).unwrap();
    bytes
}

#[derive(Debug, Eq, PartialEq)]
struct Snapshot {
    records: BTreeMap<String, NativeRunRecord>,
    maximum_in_flight: Option<usize>,
    journal_bytes: u64,
    poisoned: bool,
    bytes: Vec<u8>,
}

fn snapshot(control: &DurableInferenceControl) -> Snapshot {
    Snapshot {
        records: control.native.records.clone(),
        maximum_in_flight: control.native.maximum_in_flight,
        journal_bytes: control.journal_bytes,
        poisoned: control.poisoned,
        bytes: owned_bytes(control),
    }
}

fn refused(
    control: &mut DurableInferenceControl,
    expected: Error,
    invoke: impl FnOnce(&mut DurableInferenceControl) -> Result<NativeRunRecord, Error>,
) {
    let before = snapshot(control);
    assert_eq!(invoke(control), Err(expected));
    assert_eq!(snapshot(control), before);
}

fn encoded_observation(observed: &NativeRunOutput) -> Vec<u8> {
    let event = Event::Observe {
        request_id: REQUEST.into(),
        output: observed.clone(),
        protected_output: None,
    };
    format!(
        "{JOURNAL_PREFIX}{}\n",
        serde_json::to_string(&event).unwrap()
    )
    .into_bytes()
}

#[test]
fn real_writer_appends_the_raw_event_once_and_reopens_the_complete_normalized_record() {
    for variant in 0..5 {
        let fixture = Fixture::new();
        let mut control = fixture.owner(
            if variant == 3 {
                historical_dispatch()
            } else {
                dispatch()
            },
            true,
        );
        if (1..=3).contains(&variant) {
            control.cancel_native(REQUEST).unwrap();
        }
        let mut observed = output();
        if variant == 2 {
            observed.stop_reason = Some(String::new());
        }
        if variant == 4 {
            observed.status = NativeRunStatus::Indeterminate;
            observed.boundary_status = NativeBoundaryStatus::Indeterminate;
            observed.terminal_observed = false;
            observed.output.clear();
            observed.observed_output_tokens = None;
            observed.owner_authority = NativeOwnerAuthority::Unverified;
            observed.codex_terminal_correlation_digest = None;
        }
        let before = snapshot(&control);
        let mut expected = control.native_record(REQUEST).unwrap().clone();
        original::apply(&mut expected, observed.clone()).unwrap();
        expected.revision += 1;
        let actual = control.settle_native(REQUEST, observed.clone()).unwrap();
        assert_eq!(actual, expected);
        assert_eq!(control.native_record(REQUEST), Some(&expected));
        let mut bytes = before.bytes;
        bytes.extend_from_slice(&encoded_observation(&observed));
        assert_eq!(owned_bytes(&control), bytes);
        assert_eq!(control.journal_bytes, bytes.len() as u64);
        let committed = snapshot(&control);
        assert_eq!(control.settle_native(REQUEST, observed), Ok(expected));
        assert_eq!(snapshot(&control), committed);
        drop(control);
        let reopened = DurableInferenceControl::open(&fixture.path, 8).unwrap();
        assert_eq!(snapshot(&reopened), committed);
    }
}

fn invalid_outputs() -> Vec<(NativeRunOutput, Error)> {
    let mut cases = Vec::new();
    let mut value = output();
    value.thread_id = "wrong-thread".into();
    value.output = "x".repeat(MAX_OUTPUT_BYTES + 1);
    cases.push((value, Error::AssignmentMismatch));
    let mut value = output();
    value.stop_reason = Some("é".repeat(2048) + "x");
    value.codex_terminal_correlation_digest = Some("g".repeat(64));
    cases.push((value, Error::CapacityExceeded));
    let mut value = output();
    value.codex_terminal_correlation_digest = Some("g".repeat(64));
    value.owner_authority = NativeOwnerAuthority::Lost {
        reason: String::new(),
    };
    cases.push((
        value,
        Error::InvalidDigest("native codex terminal correlation"),
    ));
    let mut value = output();
    value.codex_terminal_correlation_digest = None;
    value.owner_authority = NativeOwnerAuthority::Lost {
        reason: String::new(),
    };
    cases.push((value, Error::TerminalObservationMissing));
    let mut value = output();
    value.owner_authority = NativeOwnerAuthority::Lost {
        reason: "x".repeat(4097),
    };
    value.status = NativeRunStatus::Indeterminate;
    cases.push((value, Error::InvalidIdentity("owner authority loss reason")));
    let mut value = output();
    value.status = NativeRunStatus::Indeterminate;
    cases.push((value, Error::TerminalObservationMissing));
    cases
}

#[test]
fn original_rejections_never_append_and_invalid_replay_preserves_the_closed_file() {
    for (observed, expected) in invalid_outputs() {
        let fixture = Fixture::new();
        let mut control = fixture.owner(dispatch(), true);
        let mut reference = control.native_record(REQUEST).unwrap().clone();
        assert_eq!(
            original::apply(&mut reference, observed.clone()),
            Err(expected.clone())
        );
        refused(&mut control, expected.clone(), |owner| {
            owner.settle_native(REQUEST, observed.clone())
        });
        let mut bytes = owned_bytes(&control);
        drop(control);
        bytes.extend_from_slice(&encoded_observation(&observed));
        std::fs::write(&fixture.path, &bytes).unwrap();
        assert_eq!(
            DurableInferenceControl::open(&fixture.path, 8).unwrap_err(),
            expected
        );
        assert_eq!(std::fs::read(&fixture.path).unwrap(), bytes);
    }
}

#[test]
fn real_writer_preserves_three_window_updates_late_conflicts_and_replay() {
    let fixture = Fixture::new();
    let mut control = fixture.owner(dispatch(), true);
    let mut first = output();
    first.output = big_text();
    control.settle_native(REQUEST, first.clone()).unwrap();
    let before = snapshot(&control);
    let mut refined = first;
    refined.observed_output_tokens = Some(u64::MAX);
    let mut expected = control.native_record(REQUEST).unwrap().clone();
    original::apply(&mut expected, refined.clone()).unwrap();
    expected.revision += 1;
    #[cfg(feature = "hia-native")]
    let trace = Trace::new();
    assert_eq!(
        control.settle_native(REQUEST, refined.clone()),
        Ok(expected)
    );
    #[cfg(feature = "hia-native")]
    assert_eq!(trace.finish(), [0, WINDOW_BYTES, 2 * WINDOW_BYTES]);
    // The usage-only record keeps the original full-output admission while
    // persisting the source branch's bounded refinement wire format.
    let refinement = Event::RefineUsage {
        request_id: REQUEST.into(),
        expected_revision: before.records[REQUEST].revision,
        observed_output_tokens: u64::MAX,
    };
    let encoded = format!(
        "{JOURNAL_PREFIX}{}\n",
        serde_json::to_string(&refinement).unwrap()
    );
    assert!(encoded.len() < 512);
    let mut bytes = before.bytes;
    bytes.extend_from_slice(encoded.as_bytes());
    assert_eq!(owned_bytes(&control), bytes);
    for changed_digest in [false, true] {
        let mut invalid = refined.clone();
        invalid
            .output
            .replace_range(MAX_OUTPUT_BYTES - 1..MAX_OUTPUT_BYTES, "y");
        invalid.observed_output_tokens = Some(0);
        if changed_digest {
            invalid.codex_terminal_correlation_digest = Some("e".repeat(64));
        }
        #[cfg(feature = "hia-native")]
        let trace = Trace::new();
        refused(&mut control, Error::Conflict, |owner| {
            owner.settle_native(REQUEST, invalid)
        });
        #[cfg(feature = "hia-native")]
        assert_eq!(trace.finish(), [0, WINDOW_BYTES, 2 * WINDOW_BYTES]);
    }
    let committed = snapshot(&control);
    drop(control);
    let reopened = DurableInferenceControl::open(&fixture.path, 8).unwrap();
    assert_eq!(snapshot(&reopened), committed);
}

#[test]
fn lookup_and_rejected_dispatch_remain_before_observation_admission() {
    let fixture = Fixture::new();
    let mut control = fixture.owner(dispatch(), false);
    control.poisoned = true;
    #[cfg(feature = "hia-native")]
    let trace = Trace::new();
    refused(&mut control, Error::RequestNotFound, |owner| {
        owner.settle_native("missing-request", output())
    });
    #[cfg(feature = "hia-native")]
    assert!(trace.finish().is_empty());
    control.poisoned = false;
    control
        .reject_native_before_start(
            REQUEST,
            NativeDispatchRejection {
                status: NativeDispatchRejectionStatus::Overloaded,
                reason: "not admitted".into(),
                response_digest: "c".repeat(64),
                retry_safe_before_admission: true,
            },
        )
        .unwrap();
    let mut invalid = output();
    invalid.thread_id = "wrong-thread".into();
    #[cfg(feature = "hia-native")]
    let trace = Trace::new();
    refused(&mut control, Error::InvalidTransition, |owner| {
        owner.settle_native(REQUEST, invalid)
    });
    #[cfg(feature = "hia-native")]
    assert!(trace.finish().is_empty());
}

#[test]
fn duplicate_normalization_revision_overflow_and_append_failure_keep_their_original_order() {
    let fixture = Fixture::new();
    let mut control = fixture.owner(dispatch(), true);
    control.cancel_native(REQUEST).unwrap();
    let raw = output();
    let normalized = control.settle_native(REQUEST, raw.clone()).unwrap();
    assert_eq!(
        normalized.observation.as_ref().unwrap().boundary_status,
        NativeBoundaryStatus::Cancelled
    );
    control.poisoned = true;
    let committed = snapshot(&control);
    #[cfg(feature = "hia-native")]
    let trace = Trace::new();
    assert_eq!(
        control.settle_native(REQUEST, normalized.observation.clone().unwrap()),
        Ok(normalized.clone())
    );
    #[cfg(feature = "hia-native")]
    assert!(trace.finish().is_empty());
    assert_eq!(snapshot(&control), committed);
    #[cfg(feature = "hia-native")]
    let trace = Trace::new();
    assert_eq!(control.settle_native(REQUEST, raw.clone()), Ok(normalized));
    #[cfg(feature = "hia-native")]
    assert_eq!(trace.finish(), [0]);
    assert_eq!(snapshot(&control), committed);

    // Inject the unreachable counter only in this test's in-memory record.
    // Exact-duplicate bypass remains before admission/overflow/append, whereas
    // normalized retries must still perform the original checked increment.
    control.native.records.get_mut(REQUEST).unwrap().revision = u64::MAX;
    let maximum = control.native_record(REQUEST).unwrap().clone();
    let before = snapshot(&control);
    #[cfg(feature = "hia-native")]
    let trace = Trace::new();
    assert_eq!(
        control.settle_native(REQUEST, maximum.observation.clone().unwrap()),
        Ok(maximum)
    );
    #[cfg(feature = "hia-native")]
    assert!(trace.finish().is_empty());
    assert_eq!(snapshot(&control), before);
    refused(&mut control, Error::ArithmeticOverflow, |owner| {
        owner.settle_native(REQUEST, raw.clone())
    });
    let mut invalid = raw;
    invalid.thread_id = "wrong-thread".into();
    refused(&mut control, Error::AssignmentMismatch, |owner| {
        owner.settle_native(REQUEST, invalid)
    });

    let separate = Fixture::new();
    let mut poisoned = separate.owner(dispatch(), true);
    poisoned.poisoned = true;
    refused(&mut poisoned, Error::WriterUnavailable, |owner| {
        owner.settle_native(REQUEST, output())
    });
}

#[test]
fn stored_maximum_fields_are_admitted_and_replayed_through_the_original_writer() {
    let fixture = Fixture::new();
    let mut control = DurableInferenceControl::open(&fixture.path, 8).unwrap();
    let mut requested = request();
    requested.model = "é".repeat(128);
    control.reserve_native(requested.clone(), 8).unwrap();
    let mut assigned = dispatch();
    assigned.thread_id = "t".repeat(128);
    assigned.model_provider = "p".repeat(128);
    control.dispatch_native(REQUEST, assigned.clone()).unwrap();
    let turn = "u".repeat(128);
    control.native_started(REQUEST, turn.clone()).unwrap();
    let mut observed = output();
    observed.thread_id = assigned.thread_id;
    observed.model_provider = assigned.model_provider;
    observed.model = requested.model;
    observed.turn_id = turn;
    observed.output = big_text();
    observed.owner_authority = NativeOwnerAuthority::Lost {
        reason: "é".repeat(2048),
    };
    control.settle_native(REQUEST, observed.clone()).unwrap();
    observed.observed_output_tokens = Some(u64::MAX);
    #[cfg(feature = "hia-native")]
    let trace = Trace::new();
    control.settle_native(REQUEST, observed).unwrap();
    #[cfg(feature = "hia-native")]
    assert_eq!(trace.finish(), [0, WINDOW_BYTES, 2 * WINDOW_BYTES]);
    let expected = snapshot(&control);
    drop(control);
    let reopened = DurableInferenceControl::open(&fixture.path, 8).unwrap();
    assert_eq!(snapshot(&reopened), expected);
}

#[cfg(feature = "hia-native")]
#[derive(Clone, Copy, Debug)]
enum Fault {
    Byte(usize),
    Written(u32),
    TerminalSuccess,
    Next(u64),
    State(u64),
    Status(u64),
}

#[cfg(feature = "hia-native")]
thread_local! {
    static ARMED_FAULT: std::cell::Cell<Option<(usize, Fault)>> = const { std::cell::Cell::new(None) };
    static CALL_OFFSETS: std::cell::RefCell<Option<Vec<usize>>> = const { std::cell::RefCell::new(None) };
}

#[cfg(feature = "hia-native")]
struct ReplyFault;

#[cfg(feature = "hia-native")]
impl ReplyFault {
    fn new(offset: usize, fault: Fault) -> Self {
        ARMED_FAULT.with(|value| assert!(value.replace(Some((offset, fault))).is_none()));
        Self
    }

    fn assert_consumed(&self) {
        ARMED_FAULT.with(|value| {
            assert!(
                value.get().is_none(),
                "the selected real HIA call did not occur"
            )
        });
    }
}

#[cfg(feature = "hia-native")]
impl Drop for ReplyFault {
    fn drop(&mut self) {
        ARMED_FAULT.with(|value| value.set(None));
    }
}

#[cfg(feature = "hia-native")]
struct Trace;

#[cfg(feature = "hia-native")]
impl Trace {
    fn new() -> Self {
        CALL_OFFSETS.with(|value| assert!(value.borrow_mut().replace(Vec::new()).is_none()));
        Self
    }

    fn finish(self) -> Vec<usize> {
        CALL_OFFSETS.with(|value| value.borrow_mut().take().expect("active HIA call trace"))
    }
}

#[cfg(feature = "hia-native")]
impl Drop for Trace {
    fn drop(&mut self) {
        CALL_OFFSETS.with(|value| {
            value.borrow_mut().take();
        });
    }
}

// Test seam runs only after the actual native bridge has returned. These
// mutations test the decoder and owner isolation, never emulate HIA decisions.
#[cfg(feature = "hia-native")]
pub(super) fn corrupt_reply(written: u32, offset: usize, reply: &mut [u8]) -> u32 {
    CALL_OFFSETS.with(|value| {
        if let Some(offsets) = value.borrow_mut().as_mut() {
            offsets.push(offset);
        }
    });
    ARMED_FAULT.with(|value| {
        let Some((selected, fault)) = value.get() else {
            return written;
        };
        if selected != offset {
            return written;
        }
        value.set(None);
        match fault {
            Fault::Byte(index) => {
                let index = if index == usize::MAX {
                    reply.len() - 1
                } else {
                    index
                };
                reply[index] ^= 0x80;
            }
            Fault::Written(changed) => return changed,
            Fault::TerminalSuccess => {
                super::put_word(reply, 8, 0);
                super::put_word(reply, 24, 2);
                super::put_word(reply, 32, 0);
            }
            Fault::Next(changed) => super::put_word(reply, 32, changed),
            Fault::State(changed) => super::put_word(reply, 24, changed),
            Fault::Status(changed) => super::put_word(reply, 8, changed),
        }
        written
    })
}

#[cfg(feature = "hia-native")]
#[test]
fn native_frame_faults_at_each_window_cannot_append_or_publish_normalization() {
    let fixture = Fixture::new();
    let mut control = fixture.owner(dispatch(), true);
    let mut first = output();
    first.output = big_text();
    control.settle_native(REQUEST, first.clone()).unwrap();
    let mut refined = first;
    refined.observed_output_tokens = Some(2);
    let committed = snapshot(&control);
    for offset in [0, WINDOW_BYTES, 2 * WINDOW_BYTES] {
        let mut faults = vec![
            Fault::Byte(0),
            Fault::Byte(48 + 9928),
            Fault::Byte(usize::MAX),
            Fault::Written(u32::MAX),
            Fault::State(3),
            Fault::Status(1280),
        ];
        if offset < 2 * WINDOW_BYTES {
            faults.extend([Fault::TerminalSuccess, Fault::Next(offset as u64)]);
        } else {
            faults.push(Fault::Next(1));
        }
        for fault in faults {
            let injection = ReplyFault::new(offset, fault);
            let trace = Trace::new();
            let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                control.settle_native(REQUEST, refined.clone())
            }));
            assert!(result.is_err(), "fault at {offset}: {fault:?}");
            injection.assert_consumed();
            assert_eq!(
                trace.finish(),
                (0..=offset / WINDOW_BYTES)
                    .map(|i| i * WINDOW_BYTES)
                    .collect::<Vec<_>>()
            );
            assert_eq!(snapshot(&control), committed);
        }
    }
    drop(control);
    let reopened = DurableInferenceControl::open(&fixture.path, 8).unwrap();
    assert_eq!(snapshot(&reopened), committed);

    // The last window can carry a normalization decision for a first terminal
    // observation. A bad reply must not expose either that decision or a record.
    for historical in [false, true] {
        let fixture = Fixture::new();
        let mut control = fixture.owner(
            if historical {
                historical_dispatch()
            } else {
                dispatch()
            },
            true,
        );
        control.cancel_native(REQUEST).unwrap();
        let mut observed = output();
        observed.output = big_text();
        let before = snapshot(&control);
        let injection = ReplyFault::new(2 * WINDOW_BYTES, Fault::Byte(48 + FIXED_BYTES));
        let trace = Trace::new();
        let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            control.settle_native(REQUEST, observed)
        }));
        assert!(result.is_err());
        injection.assert_consumed();
        assert_eq!(trace.finish(), [0, WINDOW_BYTES, 2 * WINDOW_BYTES]);
        assert_eq!(snapshot(&control), before);
        drop(injection);
        drop(control);
        let reopened = DurableInferenceControl::open(&fixture.path, 8).unwrap();
        assert_eq!(snapshot(&reopened), before);
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_frame_fault_during_replay_preserves_the_closed_journal() {
    let fixture = Fixture::new();
    let mut control = fixture.owner(dispatch(), true);
    let mut observed = output();
    observed.output = big_text();
    control.settle_native(REQUEST, observed).unwrap();
    let expected = snapshot(&control);
    drop(control);
    let injection = ReplyFault::new(2 * WINDOW_BYTES, Fault::Byte(48 + FIXED_BYTES));
    let trace = Trace::new();
    let result = std::panic::catch_unwind(|| DurableInferenceControl::open(&fixture.path, 8));
    assert!(result.is_err());
    injection.assert_consumed();
    assert_eq!(trace.finish(), [0, WINDOW_BYTES, 2 * WINDOW_BYTES]);
    assert_eq!(std::fs::read(&fixture.path).unwrap(), expected.bytes);
    drop(injection);
    let reopened = DurableInferenceControl::open(&fixture.path, 8).unwrap();
    assert_eq!(snapshot(&reopened), expected);
}
