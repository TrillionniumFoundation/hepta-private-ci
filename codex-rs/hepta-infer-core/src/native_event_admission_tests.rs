use super::super::DurableInferenceControl;
use super::super::Event;
use super::super::JOURNAL_PREFIX;
use super::super::NativeBoundaryStatus;
use super::super::NativeDispatch;
use super::super::NativeOwnerAuthority;
use super::super::NativePreEffectAbortToken;
use super::super::NativeRequest;
use super::super::NativeRunOutput;
use super::super::NativeRunStatus;
use super::AdmissionEvent;
use super::Error;
use super::NativeDispatchRejection;
use super::NativeDispatchRejectionStatus;
use super::NativeReservationState;
use super::NativeRunRecord;
use super::REPLY_BYTES;
use super::SOURCE_BYTES;
use std::collections::BTreeMap;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::path::PathBuf;

// Keep the frozen reference text, including its original expression borrow.
#[allow(clippy::needless_borrow)]
mod original {
    use super::Error;
    use super::NativeDispatchRejection;
    use super::NativeDispatchRejectionStatus;
    use super::NativeReservationState;
    use super::NativeRunRecord;

    include!("../../../hia/tests/fixtures/native_event_admission/original_helpers.rs.txt");
    include!("../../../hia/tests/fixtures/native_event_admission/original_validators.rs.txt");
}

const REQUEST: &str = "event-request._:-AZ09";

fn request() -> NativeRequest {
    NativeRequest {
        request_id: REQUEST.into(),
        principal_id: "event-principal".into(),
        worker_generation: 1,
        model: "event-model".into(),
        payload_digest: "a".repeat(64),
    }
}

fn dispatch() -> NativeDispatch {
    NativeDispatch {
        thread_id: "thread:1".into(),
        model_provider: "provider".into(),
        context_digest: "b".repeat(64),
        owner_context_digest: None,
        codex_payload_digest: None,
        codex_request_digest: None,
        app_server_version: None,
        protocol_id: None,
        codex_source_admission_digest: None,
        codex_home_digest: None,
        codex_connection_id: None,
        codex_session_id: None,
        codex_deadline_ms: None,
        codex_authority_epoch: None,
        codex_revocation_revision: None,
        codex_revocation_head_sha256: None,
        codex_authority_witness_sha256: None,
    }
}

fn rejection(status: NativeDispatchRejectionStatus, retry: bool) -> NativeDispatchRejection {
    NativeDispatchRejection {
        status,
        reason: "not admitted".into(),
        response_digest: "c".repeat(64),
        retry_safe_before_admission: retry,
    }
}

fn observation() -> NativeRunOutput {
    NativeRunOutput {
        thread_id: "thread:1".into(),
        turn_id: String::new(),
        model: request().model,
        model_provider: "provider".into(),
        status: NativeRunStatus::Indeterminate,
        boundary_status: NativeBoundaryStatus::Indeterminate,
        output: String::new(),
        observed_output_tokens: None,
        terminal_observed: false,
        stop_reason: None,
        owner_authority: NativeOwnerAuthority::Unverified,
        codex_terminal_correlation_digest: None,
    }
}

fn record(state: NativeReservationState, flags: u8) -> NativeRunRecord {
    NativeRunRecord {
        request: request(),
        revision: 2,
        state,
        dispatch: Some(dispatch()),
        dispatch_rejection: (flags & 1 != 0)
            .then(|| rejection(NativeDispatchRejectionStatus::Overloaded, true)),
        turn_id: (flags & 2 != 0).then(|| "previous-turn".into()),
        observation: (flags & 4 != 0).then(observation),
        cancel_requested: flags & 8 != 0,
        pre_dispatch_stop: None,
        prepared_input_v2: None,
        prepared_input_v3: None,
        execution_binding: None,
        protected_output: None,
        reconciliation: None,
        retirement: None,
    }
}

#[test]
fn all_state_and_presence_combinations_match_the_exact_original_prefixes() {
    for state in [
        NativeReservationState::Reserved,
        NativeReservationState::Dispatching,
        NativeReservationState::Running,
        NativeReservationState::Cancelling,
        NativeReservationState::Indeterminate,
        NativeReservationState::Released,
    ] {
        for flags in 0..16 {
            let value = record(state, flags);
            for turn in ["turn._:-AZ09", "bad turn"] {
                assert_eq!(
                    super::started(&value, turn),
                    original::started(&value, turn),
                    "{state:?}, flags={flags}, turn={turn:?}"
                );
            }
            for status in [
                NativeDispatchRejectionStatus::Rejected,
                NativeDispatchRejectionStatus::Overloaded,
                NativeDispatchRejectionStatus::Unavailable,
            ] {
                for retry in [false, true] {
                    let rejected = rejection(status, retry);
                    assert_eq!(
                        super::reject_before_start(&value, &rejected),
                        original::reject_before_start(&value, &rejected),
                        "{state:?}, flags={flags}, {rejected:?}"
                    );
                }
            }
            assert_eq!(super::cancel(&value), original::cancel(&value));
            for reason in ["", "\0é"] {
                assert_eq!(super::stop(&value, reason), original::stop(&value, reason));
                assert_eq!(
                    super::abort_before_effect(&value, reason),
                    original::abort_before_effect(&value, reason)
                );
            }
        }
    }
}

#[test]
fn true_utf8_lengths_and_original_error_precedence_are_preserved() {
    let value = record(NativeReservationState::Dispatching, 0);
    for turn in [
        String::new(),
        "x".repeat(128),
        "x".repeat(129),
        "é".repeat(64),
        "é".repeat(64) + "x",
        "x\0y".into(),
    ] {
        assert_eq!(
            super::started(&value, &turn),
            original::started(&value, &turn)
        );
    }
    for octet in 0_u8..=127 {
        let turn = char::from(octet).to_string();
        assert_eq!(
            super::started(&value, &turn),
            original::started(&value, &turn)
        );
    }
    for digest in [
        String::new(),
        "a".repeat(63),
        "a".repeat(64),
        "a".repeat(65),
        "0".repeat(64),
        "0".repeat(63) + "1",
        "A".repeat(64),
        "g".repeat(64),
        "a".repeat(62) + "é",
        "a".repeat(63) + "\0",
    ] {
        let mut rejected = rejection(NativeDispatchRejectionStatus::Rejected, true);
        rejected.response_digest = digest;
        assert_eq!(
            super::reject_before_start(&value, &rejected),
            original::reject_before_start(&value, &rejected)
        );
    }
    for reason in [
        String::new(),
        "\0".into(),
        "x".repeat(4096),
        "x".repeat(4097),
        "é".repeat(2048),
        "é".repeat(2048) + "x",
    ] {
        let reserved = record(NativeReservationState::Reserved, 0);
        let mut rejected = rejection(NativeDispatchRejectionStatus::Rejected, true);
        rejected.reason = reason.clone();
        rejected.response_digest.clear();
        assert_eq!(
            super::reject_before_start(&value, &rejected),
            original::reject_before_start(&value, &rejected)
        );
        assert_eq!(
            super::stop(&reserved, &reason),
            original::stop(&reserved, &reason)
        );
        assert_eq!(
            super::abort_before_effect(&value, &reason),
            original::abort_before_effect(&value, &reason)
        );
    }
    let mut rejected = rejection(NativeDispatchRejectionStatus::Rejected, true);
    rejected.response_digest.clear();
    assert_eq!(
        super::reject_before_start(&value, &rejected),
        Err(Error::InvalidDigest("native dispatch rejection"))
    );
    rejected.reason.clear();
    assert_eq!(
        super::reject_before_start(&value, &rejected),
        Err(Error::InvalidTransition)
    );
}

#[test]
fn bounded_encoding_retains_full_lengths_presence_and_every_echo_byte() {
    let value = record(NativeReservationState::Indeterminate, 15);
    let mut rejected = rejection(NativeDispatchRejectionStatus::Unavailable, true);
    rejected.reason = "é".repeat(2048) + "x";
    rejected.response_digest = "a".repeat(65);
    let turn = "t".repeat(129);
    let source = super::encode(
        &value,
        AdmissionEvent::RejectBeforeStart,
        Some(&rejected),
        &turn,
        &rejected.reason,
    );
    let words: Vec<_> = source[..96]
        .chunks_exact(8)
        .map(|word| u64::from_le_bytes(word.try_into().unwrap()))
        .collect();
    assert_eq!(words, [1, 0, 1, 4, 1, 1, 1, 1, 1, 2, 4097, 129]);
    assert_eq!(&source[96..224], &[b't'; 128]);
    assert_eq!(&source[224..232], &65_u64.to_le_bytes());
    assert_eq!(&source[232..], &[b'a'; 64]);

    for (tag, event) in [
        AdmissionEvent::Started,
        AdmissionEvent::RejectBeforeStart,
        AdmissionEvent::Cancel,
        AdmissionEvent::Stop,
        AdmissionEvent::AbortBeforeEffect,
    ]
    .into_iter()
    .enumerate()
    {
        let short = super::encode(
            &record(NativeReservationState::Dispatching, 0),
            event,
            None,
            "x",
            "\0é",
        );
        assert_eq!(&short[16..24], &(tag as u64).to_le_bytes());
        assert_eq!(&short[80..88], &3_u64.to_le_bytes());
        assert_eq!(&short[88..96], &1_u64.to_le_bytes());
        assert_eq!(short[96], b'x');
        assert!(short[97..224].iter().all(|byte| *byte == 0));
        assert!(short[224..].iter().all(|byte| *byte == 0));
    }
}

fn reply(source: &[u8; SOURCE_BYTES], status: u64) -> [u8; REPLY_BYTES] {
    let mut reply = [0; REPLY_BYTES];
    reply[..8].copy_from_slice(&1_u64.to_le_bytes());
    reply[8..16].copy_from_slice(&status.to_le_bytes());
    reply[16..312].copy_from_slice(source);
    reply
}

#[test]
fn reply_admission_rejects_each_changed_byte_and_wrong_written_length() {
    let source = super::encode(
        &record(NativeReservationState::Dispatching, 0),
        AdmissionEvent::Started,
        None,
        "turn:1",
        "",
    );
    for (status, expected) in [
        Ok(()),
        Err(Error::InvalidTransition),
        Err(Error::InvalidIdentity("native turn")),
        Err(Error::InvalidDigest("native dispatch rejection")),
    ]
    .into_iter()
    .enumerate()
    {
        assert_eq!(
            super::decode(&source, REPLY_BYTES as u32, &reply(&source, status as u64)),
            expected
        );
    }
    let valid = reply(&source, 0);
    for index in 0..REPLY_BYTES {
        let mut corrupt = valid;
        corrupt[index] ^= 0x80;
        assert!(
            std::panic::catch_unwind(|| super::decode(&source, REPLY_BYTES as u32, &corrupt))
                .is_err(),
            "reply byte {index}"
        );
    }
    for written in [0, 327, 329, u32::MAX - 1, u32::MAX] {
        assert!(std::panic::catch_unwind(|| super::decode(&source, written, &valid)).is_err());
    }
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
            "hepta-native-event-{}-{nonce}-{sequence}",
            std::process::id()
        ));
        std::fs::create_dir(&directory).unwrap();
        let path = directory.join("control.journal");
        Self { directory, path }
    }

    fn owner(
        &self,
        dispatch_first: bool,
    ) -> (DurableInferenceControl, Option<NativePreEffectAbortToken>) {
        let mut control = DurableInferenceControl::open(&self.path, 8).unwrap();
        control.reserve_native(request(), 8).unwrap();
        let token = if dispatch_first {
            Some(
                control
                    .dispatch_native_with_pre_effect_abort(REQUEST, dispatch())
                    .unwrap()
                    .1,
            )
        } else {
            None
        };
        (control, token)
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

#[derive(Clone, Debug)]
enum Call {
    Started(String),
    Rejected(NativeDispatchRejection),
    Cancel,
    Stop(String),
    Abort(String),
}

impl Call {
    fn event(&self) -> Event {
        let request_id = REQUEST.to_string();
        match self {
            Self::Started(turn_id) => Event::Started {
                request_id,
                turn_id: turn_id.clone(),
            },
            Self::Rejected(rejection) => Event::RejectBeforeStart {
                request_id,
                rejection: rejection.clone(),
            },
            Self::Cancel => Event::Cancel { request_id },
            Self::Stop(reason) => Event::Stop {
                request_id,
                reason: reason.clone(),
            },
            Self::Abort(reason) => Event::AbortBeforeEffect {
                request_id,
                reason: reason.clone(),
            },
        }
    }

    fn invoke(
        self,
        control: &mut DurableInferenceControl,
        token: Option<NativePreEffectAbortToken>,
    ) -> Result<NativeRunRecord, Error> {
        match self {
            Self::Started(turn) => control.native_started(REQUEST, turn),
            Self::Rejected(rejection) => control.reject_native_before_start(REQUEST, rejection),
            Self::Cancel => control.cancel_native(REQUEST),
            Self::Stop(reason) => control.stop_native_before_dispatch(REQUEST, reason),
            Self::Abort(reason) => control.abort_native_before_effect(token.unwrap(), reason),
        }
    }

    fn original_admission(&self, record: &NativeRunRecord) -> Result<(), Error> {
        match self {
            Self::Started(turn) => original::started(record, turn),
            Self::Rejected(rejection) => original::reject_before_start(record, rejection),
            Self::Cancel => original::cancel(record),
            Self::Stop(reason) => original::stop(record, reason),
            Self::Abort(reason) => original::abort_before_effect(record, reason),
        }
    }
}

fn valid_calls() -> [Call; 5] {
    // Exactly 4,096 UTF-8 bytes, including NUL. Reasons are not identities.
    let reason = "\0é".repeat(1365) + "x";
    assert_eq!(reason.len(), 4096);
    [
        Call::Started("turn._:-AZ09".into()),
        Call::Rejected(rejection(NativeDispatchRejectionStatus::Overloaded, true)),
        Call::Cancel,
        Call::Stop(reason.clone()),
        Call::Abort(reason),
    ]
}

fn encoded_line(event: &Event) -> Vec<u8> {
    format!(
        "{JOURNAL_PREFIX}{}\n",
        serde_json::to_string(event).unwrap()
    )
    .into_bytes()
}

#[test]
fn real_writer_commits_each_event_once_and_reopens_the_exact_record() {
    for call in valid_calls() {
        let fixture = Fixture::new();
        let (mut control, token) = fixture.owner(!matches!(&call, Call::Stop(_)));
        let before = snapshot(&control);
        let previous = control.native_record(REQUEST).unwrap().clone();
        assert_eq!(call.original_admission(&previous), Ok(()));
        let event = call.event();
        let mut expected = previous;
        expected.revision += 1;
        match &call {
            Call::Started(turn) => {
                expected.turn_id = Some(turn.clone());
                expected.state = NativeReservationState::Running;
            }
            Call::Rejected(rejection) => {
                expected.dispatch_rejection = Some(rejection.clone());
                expected.state = NativeReservationState::Released;
            }
            Call::Cancel => {
                expected.cancel_requested = true;
                expected.state = NativeReservationState::Cancelling;
            }
            Call::Stop(reason) | Call::Abort(reason) => {
                expected.pre_dispatch_stop = Some(reason.clone());
                expected.state = NativeReservationState::Released;
            }
        }
        let actual = call.invoke(&mut control, token).unwrap();
        assert_eq!(actual, expected);
        assert_eq!(control.native_record(REQUEST), Some(&expected));
        let mut expected_bytes = before.bytes;
        expected_bytes.extend_from_slice(&encoded_line(&event));
        assert_eq!(owned_bytes(&control), expected_bytes);
        assert_eq!(control.journal_bytes, expected_bytes.len() as u64);
        assert!(!control.poisoned);
        let committed = snapshot(&control);
        drop(control);
        let reopened = DurableInferenceControl::open(&fixture.path, 8).unwrap();
        assert_eq!(snapshot(&reopened), committed);
    }
}

#[test]
fn rejection_status_and_retry_semantics_and_abort_alias_survive_replay() {
    for status in [
        NativeDispatchRejectionStatus::Rejected,
        NativeDispatchRejectionStatus::Overloaded,
        NativeDispatchRejectionStatus::Unavailable,
    ] {
        for retry in [false, true] {
            if retry && status == NativeDispatchRejectionStatus::Rejected {
                continue;
            }
            let fixture = Fixture::new();
            let (mut control, _) = fixture.owner(true);
            let value = rejection(status, retry);
            let committed = control
                .reject_native_before_start(REQUEST, value.clone())
                .unwrap();
            assert_eq!(committed.revision, 3);
            assert_eq!(committed.dispatch_rejection, Some(value));
            assert_eq!(
                committed.state,
                if retry {
                    NativeReservationState::Released
                } else {
                    NativeReservationState::Indeterminate
                }
            );
            assert!(committed.turn_id.is_none());
            assert!(committed.observation.is_none());
            assert!(!committed.cancel_requested);
            let before = snapshot(&control);
            drop(control);
            let reopened = DurableInferenceControl::open(&fixture.path, 8).unwrap();
            assert_eq!(snapshot(&reopened), before);
        }
    }
    let fixture = Fixture::new();
    let (mut control, token) = fixture.owner(true);
    let committed = control
        .stop_native_before_turn_start(token.unwrap(), "local pre-effect refusal".into())
        .unwrap();
    assert_eq!(committed.revision, 3);
    assert_eq!(committed.state, NativeReservationState::Released);
    assert_eq!(
        committed.pre_dispatch_stop.as_deref(),
        Some("local pre-effect refusal")
    );
    let before = snapshot(&control);
    drop(control);
    let reopened = DurableInferenceControl::open(&fixture.path, 8).unwrap();
    assert_eq!(snapshot(&reopened), before);
}

fn invalid_calls() -> Vec<(bool, Call, Error)> {
    let mut both_invalid = rejection(NativeDispatchRejectionStatus::Rejected, true);
    both_invalid.response_digest.clear();
    let mut reason_first = both_invalid.clone();
    reason_first.reason.clear();
    let mut oversized_reason = both_invalid.clone();
    oversized_reason.reason = "é".repeat(2048) + "x";
    vec![
        (
            false,
            Call::Started("bad turn".into()),
            Error::InvalidTransition,
        ),
        (
            true,
            Call::Started("bad turn".into()),
            Error::InvalidIdentity("native turn"),
        ),
        (
            true,
            Call::Started("x".repeat(129)),
            Error::InvalidIdentity("native turn"),
        ),
        (true, Call::Rejected(reason_first), Error::InvalidTransition),
        (
            true,
            Call::Rejected(oversized_reason),
            Error::InvalidTransition,
        ),
        (
            true,
            Call::Rejected(both_invalid),
            Error::InvalidDigest("native dispatch rejection"),
        ),
        (
            true,
            Call::Rejected(rejection(NativeDispatchRejectionStatus::Rejected, true)),
            Error::InvalidTransition,
        ),
        (false, Call::Cancel, Error::InvalidTransition),
        (false, Call::Stop(String::new()), Error::InvalidTransition),
        (
            true,
            Call::Stop("valid reason".into()),
            Error::InvalidTransition,
        ),
        (
            false,
            Call::Stop("é".repeat(2048) + "x"),
            Error::InvalidTransition,
        ),
        (true, Call::Abort(String::new()), Error::InvalidTransition),
        (
            true,
            Call::Abort("é".repeat(2048) + "x"),
            Error::InvalidTransition,
        ),
    ]
}

#[test]
fn rejected_live_events_do_not_append_and_invalid_replay_never_rewrites() {
    for (dispatch_first, call, expected) in invalid_calls() {
        let fixture = Fixture::new();
        let (mut control, token) = fixture.owner(dispatch_first);
        assert_eq!(
            call.original_admission(control.native_record(REQUEST).unwrap()),
            Err(expected.clone())
        );
        let event = call.event();
        refused(&mut control, expected.clone(), |owner| {
            call.invoke(owner, token)
        });
        let mut bytes = owned_bytes(&control);
        drop(control);
        bytes.extend_from_slice(&encoded_line(&event));
        std::fs::write(&fixture.path, &bytes).unwrap();
        assert_eq!(
            DurableInferenceControl::open(&fixture.path, 8).unwrap_err(),
            expected
        );
        // Failed open has dropped its owner handle; this is not a held-lock read.
        assert_eq!(std::fs::read(&fixture.path).unwrap(), bytes);
    }
}

#[test]
fn lookup_pure_admission_token_and_idempotent_cancel_keep_their_old_order() {
    let fixture = Fixture::new();
    let (mut control, token) = fixture.owner(true);
    control.poisoned = true;
    refused(&mut control, Error::RequestNotFound, |owner| {
        owner.native_started("missing", "bad turn".into())
    });
    refused(&mut control, Error::RequestNotFound, |owner| {
        owner.cancel_native("missing")
    });
    refused(
        &mut control,
        Error::InvalidIdentity("native turn"),
        |owner| owner.native_started(REQUEST, "bad turn".into()),
    );
    refused(&mut control, Error::WriterUnavailable, |owner| {
        owner.native_started(REQUEST, "turn:1".into())
    });
    control.poisoned = false;
    control.native_started(REQUEST, "turn:1".into()).unwrap();
    {
        #[cfg(feature = "hia-native")]
        let _fault = ReplyFault::new(0);
        refused(&mut control, Error::InvalidTransition, |owner| {
            owner.abort_native_before_effect(token.unwrap(), "valid reason".into())
        });
        #[cfg(feature = "hia-native")]
        assert_eq!(
            REPLY_FAULT.get(),
            Some(0),
            "stale token must precede native admission"
        );
    }
    let cancelled = control.cancel_native(REQUEST).unwrap();
    control.poisoned = true;
    {
        #[cfg(feature = "hia-native")]
        let _fault = ReplyFault::new(0);
        let before = snapshot(&control);
        assert_eq!(control.cancel_native(REQUEST), Ok(cancelled));
        assert_eq!(snapshot(&control), before);
        #[cfg(feature = "hia-native")]
        assert_eq!(
            REPLY_FAULT.get(),
            Some(0),
            "idempotent cancel must bypass native admission"
        );
    }
    control.poisoned = false;
    let committed = snapshot(&control);
    drop(control);
    let reopened = DurableInferenceControl::open(&fixture.path, 8).unwrap();
    assert_eq!(snapshot(&reopened), committed);
}

#[test]
fn revision_maximum_is_checked_before_append_without_publishing_the_cloned_mutation() {
    for call in valid_calls() {
        let fixture = Fixture::new();
        let (mut control, mut token) = fixture.owner(!matches!(&call, Call::Stop(_)));
        assert_eq!(
            call.original_admission(control.native_record(REQUEST).unwrap()),
            Ok(())
        );
        // Arithmetic boundary injection only: keep the record/token revision pair
        // coherent. The normal finite journal prefix is never rewritten.
        control.native.records.get_mut(REQUEST).unwrap().revision = u64::MAX;
        if let Some(token) = &mut token {
            token.dispatch_revision = u64::MAX;
        }
        control.poisoned = true;
        refused(&mut control, Error::ArithmeticOverflow, |owner| {
            call.invoke(owner, token)
        });
    }
    let fixture = Fixture::new();
    let (mut control, _) = fixture.owner(true);
    control.native.records.get_mut(REQUEST).unwrap().revision = u64::MAX;
    control.poisoned = true;
    refused(
        &mut control,
        Error::InvalidIdentity("native turn"),
        |owner| owner.native_started(REQUEST, "bad turn".into()),
    );
}

#[cfg(feature = "hia-native")]
thread_local! {
    static REPLY_FAULT: std::cell::Cell<Option<usize>> = const { std::cell::Cell::new(None) };
}

#[cfg(feature = "hia-native")]
struct ReplyFault;

#[cfg(feature = "hia-native")]
impl ReplyFault {
    fn new(index: usize) -> Self {
        assert!(REPLY_FAULT.replace(Some(index)).is_none());
        Self
    }
}

#[cfg(feature = "hia-native")]
impl Drop for ReplyFault {
    fn drop(&mut self) {
        REPLY_FAULT.set(None);
    }
}

// Called only by the production adapter's cfg(test) seam after its real HIA call.
// No status is fabricated into an acceptance; malformed replies must panic.
#[cfg(feature = "hia-native")]
pub(super) fn corrupt_reply(written: u32, reply: &mut [u8; REPLY_BYTES]) -> u32 {
    match REPLY_FAULT.take() {
        Some(index) if index < REPLY_BYTES => {
            reply[index] ^= 0x80;
            written
        }
        Some(index) => [0, 327, 329, u32::MAX - 1, u32::MAX][index - REPLY_BYTES],
        None => written,
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_frame_faults_reach_each_public_writer_and_cannot_append_or_poison() {
    use std::panic::AssertUnwindSafe;

    // Schema, status, first/last echoed bytes, both ends of reserved storage,
    // short/oversized written lengths and both raw ABI failure sentinels.
    let faults = [
        0,
        8,
        16,
        311,
        312,
        327,
        REPLY_BYTES,
        REPLY_BYTES + 1,
        REPLY_BYTES + 2,
        REPLY_BYTES + 3,
        REPLY_BYTES + 4,
    ];
    for call in valid_calls() {
        for index in faults {
            let fixture = Fixture::new();
            let (mut control, token) = fixture.owner(!matches!(&call, Call::Stop(_)));
            let before = snapshot(&control);
            {
                let _fault = ReplyFault::new(index);
                let result = std::panic::catch_unwind(AssertUnwindSafe(|| {
                    call.clone().invoke(&mut control, token)
                }));
                assert!(result.is_err(), "{call:?}, fault={index}");
                assert_eq!(
                    REPLY_FAULT.get(),
                    None,
                    "the actual native reply seam was not reached"
                );
                assert_eq!(snapshot(&control), before);
            }
            drop(control);
            let reopened = DurableInferenceControl::open(&fixture.path, 8).unwrap();
            assert_eq!(snapshot(&reopened), before);
        }
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn a_native_frame_fault_during_each_event_replay_leaves_the_closed_journal_unchanged() {
    for call in valid_calls() {
        let fixture = Fixture::new();
        let (mut control, token) = fixture.owner(!matches!(&call, Call::Stop(_)));
        call.invoke(&mut control, token).unwrap();
        let committed = snapshot(&control);
        drop(control);
        {
            let _fault = ReplyFault::new(16);
            assert!(
                std::panic::catch_unwind(|| DurableInferenceControl::open(&fixture.path, 8))
                    .is_err()
            );
            assert_eq!(
                REPLY_FAULT.get(),
                None,
                "replay did not reach the event native reply seam"
            );
            // The failing open has dropped its owned handle before this read.
            assert_eq!(std::fs::read(&fixture.path).unwrap(), committed.bytes);
        }
        let reopened = DurableInferenceControl::open(&fixture.path, 8).unwrap();
        assert_eq!(snapshot(&reopened), committed);
    }
}
