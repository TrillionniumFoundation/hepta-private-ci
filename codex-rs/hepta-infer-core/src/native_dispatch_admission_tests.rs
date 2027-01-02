use super::super::DurableInferenceControl;
use super::super::Event;
use super::super::NativeRequest;
use super::super::NativeReservationState;
use super::*;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::path::PathBuf;

const REQUEST_ID: &str = "dispatch-request";

mod original {
    use super::Error;
    use super::NativeDispatch;
    include!("../../../hia/tests/fixtures/native_dispatch_admission/original_validator.rs.txt");
    include!("../../../hia/tests/fixtures/native_dispatch_admission/original_helpers.rs.txt");
}

fn dispatch() -> NativeDispatch {
    NativeDispatch {
        thread_id: "thread._:-AZ09".into(),
        model_provider: "provider._:-az09".into(),
        context_digest: "a".repeat(64),
        owner_context_digest: Some("b".repeat(64)),
        codex_payload_digest: Some("c".repeat(64)),
        codex_request_digest: Some("d".repeat(64)),
        app_server_version: Some("version 1.0+build".into()),
        protocol_id: Some("codex.app-server.v2".into()),
        codex_source_admission_digest: Some("e".repeat(64)),
        codex_home_digest: Some("f".repeat(64)),
        codex_connection_id: Some(u64::MAX),
        codex_session_id: Some("session".into()),
        codex_deadline_ms: Some(u64::MAX),
        codex_authority_epoch: Some(u64::MAX),
        codex_revocation_revision: Some(u64::MAX),
        codex_revocation_head_sha256: Some("1".repeat(64)),
        codex_authority_witness_sha256: Some("2".repeat(64)),
    }
}

fn request() -> NativeRequest {
    NativeRequest {
        request_id: REQUEST_ID.into(),
        principal_id: "principal".into(),
        worker_generation: 1,
        model: "model".into(),
        payload_digest: "a".repeat(64),
    }
}

fn text_mut(value: &mut NativeDispatch, field: usize) -> &mut String {
    match field {
        0 => &mut value.thread_id,
        1 => &mut value.model_provider,
        2 => &mut value.context_digest,
        3 => value.owner_context_digest.as_mut().unwrap(),
        4 => value.codex_payload_digest.as_mut().unwrap(),
        5 => value.codex_request_digest.as_mut().unwrap(),
        6 => value.app_server_version.as_mut().unwrap(),
        7 => value.protocol_id.as_mut().unwrap(),
        8 => value.codex_source_admission_digest.as_mut().unwrap(),
        9 => value.codex_home_digest.as_mut().unwrap(),
        10 => value.codex_session_id.as_mut().unwrap(),
        11 => value.codex_revocation_head_sha256.as_mut().unwrap(),
        12 => value.codex_authority_witness_sha256.as_mut().unwrap(),
        _ => unreachable!(),
    }
}

fn expected(kind: usize) -> Error {
    let field = [
        "native thread",
        "native provider",
        "native context",
        "native owner context",
        "native codex dispatch binding",
        "native codex extended dispatch binding",
        "native codex authority frontier binding",
        "native codex payload",
        "native codex request",
        "native app server version",
        "native app server protocol",
        "native codex source admission",
        "native codex home",
        "native codex connection",
        "native codex session",
        "native codex deadline",
        "native codex authority epoch",
        "native codex revocation revision",
        "native codex revocation head",
        "native codex authority witness",
    ][kind];
    if matches!(kind, 2 | 3 | 7 | 8 | 11 | 12 | 18 | 19) {
        Error::InvalidDigest(field)
    } else {
        Error::InvalidIdentity(field)
    }
}

fn reject(kind: usize, value: &mut NativeDispatch) {
    match kind {
        0 => value.thread_id.clear(),
        1 => value.model_provider.clear(),
        2 => value.context_digest = "0".repeat(64),
        3 => value.owner_context_digest = Some("0".repeat(64)),
        4 => value.protocol_id = None,
        5 => value.codex_home_digest = None,
        6 => value.codex_revocation_head_sha256 = None,
        7 => value.codex_payload_digest = Some("0".repeat(64)),
        8 => value.codex_request_digest = Some("0".repeat(64)),
        9 => value.app_server_version = Some(String::new()),
        10 => value.protocol_id = Some(String::new()),
        11 => value.codex_source_admission_digest = Some("0".repeat(64)),
        12 => value.codex_home_digest = Some("0".repeat(64)),
        13 => value.codex_connection_id = Some(0),
        14 => value.codex_session_id = Some(String::new()),
        15 => value.codex_deadline_ms = Some(0),
        16 => value.codex_authority_epoch = Some(0),
        17 => value.codex_revocation_revision = Some(0),
        18 => value.codex_revocation_head_sha256 = Some("0".repeat(64)),
        19 => value.codex_authority_witness_sha256 = Some("0".repeat(64)),
        _ => unreachable!(),
    }
}

fn compare(value: &NativeDispatch) -> Result<(), Error> {
    let actual = validate(value);
    assert_eq!(actual, original::validate(value), "{value:?}");
    actual
}

#[test]
fn all_fourteen_optional_presence_bits_match_the_original_validator() {
    let mut accepted = 0;
    for mask in 0_u16..(1 << 14) {
        let mut value = dispatch();
        for (bit, field) in [
            &mut value.owner_context_digest,
            &mut value.codex_payload_digest,
            &mut value.codex_request_digest,
            &mut value.app_server_version,
            &mut value.protocol_id,
            &mut value.codex_source_admission_digest,
            &mut value.codex_home_digest,
            &mut value.codex_session_id,
            &mut value.codex_revocation_head_sha256,
            &mut value.codex_authority_witness_sha256,
        ]
        .into_iter()
        .enumerate()
        {
            if mask & (1 << bit) == 0 {
                *field = None;
            }
        }
        for (bit, field) in [
            &mut value.codex_connection_id,
            &mut value.codex_deadline_ms,
            &mut value.codex_authority_epoch,
            &mut value.codex_revocation_revision,
        ]
        .into_iter()
        .enumerate()
        {
            if mask & (1 << (bit + 10)) == 0 {
                *field = None;
            }
        }
        accepted += usize::from(compare(&value).is_ok());
    }
    assert_eq!(accepted, 8);
}

#[test]
fn twenty_errors_and_each_ordered_pair_keep_the_original_first_error() {
    for first in 0..20 {
        for second in first..20 {
            let mut value = dispatch();
            reject(second, &mut value);
            reject(first, &mut value);
            // Keep both faults present when the earlier binding needs a missing field.
            match (first, second) {
                (4, 10) => {
                    value.protocol_id = Some(String::new());
                    value.codex_payload_digest = None;
                }
                (5, 12) => {
                    value.codex_home_digest = Some("0".repeat(64));
                    value.codex_source_admission_digest = None;
                }
                (6, 18) => {
                    value.codex_revocation_head_sha256 = Some("0".repeat(64));
                    value.codex_authority_epoch = None;
                }
                _ => {}
            }
            assert_eq!(
                original::validate(&value),
                Err(expected(first)),
                "{first}/{second}"
            );
            assert_eq!(validate(&value), Err(expected(first)), "{first}/{second}");
        }
    }
}

#[test]
fn identity_digest_and_version_byte_boundaries_match_original() {
    for field in [0, 1, 6, 7, 10] {
        for text in [
            String::new(),
            "x".into(),
            "x".repeat(127),
            "x".repeat(128),
            "x".repeat(129),
            "x".repeat(4096),
            "._:-AZaz09".into(),
            "é".repeat(64),
            "é".repeat(64) + "x",
            "x".repeat(127) + "é",
            "😀".repeat(32),
            "中".into(),
            "\u{85}".into(),
            "\u{2028}".into(),
        ]
        .into_iter()
        .chain((0_u8..=127).map(|byte| char::from(byte).to_string()))
        {
            let mut value = dispatch();
            *text_mut(&mut value, field) = text;
            let _ = compare(&value);
        }
    }
    for field in [2, 3, 4, 5, 8, 9, 11, 12] {
        for text in [
            String::new(),
            "a".repeat(63),
            "a".repeat(64),
            "a".repeat(65),
            "a".repeat(4096),
            "0".repeat(64),
            "0".repeat(63) + "1",
            "0123456789abcdef".repeat(4),
            "A".repeat(64),
            "g".repeat(64),
            "a".repeat(63) + "\0",
            "a".repeat(62) + "é",
        ] {
            let mut value = dispatch();
            *text_mut(&mut value, field) = text;
            let _ = compare(&value);
        }
    }
    let mut value = dispatch();
    value.app_server_version = Some("é".repeat(64));
    assert_eq!(compare(&value), Ok(()));
}

fn word(bytes: &[u8]) -> u64 {
    u64::from_le_bytes(bytes.try_into().unwrap())
}

#[test]
fn bounded_encoding_keeps_true_lengths_padding_and_optional_unsigned_values() {
    let mut value = dispatch();
    for field in 0..13 {
        *text_mut(&mut value, field) = "x".repeat(4096 + field);
    }
    let source = encode(&value);
    assert_eq!(
        &source[..16],
        &[1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    );
    for (field, record) in source[16..1888].chunks_exact(144).enumerate() {
        assert_eq!(word(&record[..8]), 1);
        assert_eq!(word(&record[8..16]), (4096 + field) as u64);
        assert_eq!(&record[16..], &[b'x'; 128]);
    }
    let source = encode(&dispatch());
    let mut value = dispatch();
    for (field, record) in source[16..1888].chunks_exact(144).enumerate() {
        let text = text_mut(&mut value, field).as_bytes();
        assert_eq!(&record[16..16 + text.len()], text);
        assert!(record[16 + text.len()..].iter().all(|byte| *byte == 0));
    }
    value.owner_context_digest = None;
    assert_eq!(&encode(&value)[448..592], &[0; 144]);
    for field in 0..4 {
        for number in [None, Some(0), Some(1), Some(u64::MAX)] {
            let mut value = dispatch();
            *[
                &mut value.codex_connection_id,
                &mut value.codex_deadline_ms,
                &mut value.codex_authority_epoch,
                &mut value.codex_revocation_revision,
            ][field] = number;
            let source = encode(&value);
            let record = &source[1888 + field * 16..1904 + field * 16];
            assert_eq!(word(&record[..8]), u64::from(number.is_some()));
            assert_eq!(word(&record[8..]), number.unwrap_or(0));
            let _ = compare(&value);
        }
    }
}

fn reply(source: &[u8; SOURCE_BYTES], status: u64) -> [u8; REPLY_BYTES] {
    let mut reply = [0; REPLY_BYTES];
    reply[..8].copy_from_slice(&1_u64.to_le_bytes());
    reply[8..16].copy_from_slice(&status.to_le_bytes());
    reply[16..16 + SOURCE_BYTES].copy_from_slice(source);
    reply
}

#[cfg(feature = "hia-native")]
const BAD_WRITTEN: [u32; 5] = [
    0,
    (REPLY_BYTES - 1) as u32,
    (REPLY_BYTES + 1) as u32,
    u32::MAX - 1,
    u32::MAX,
];

#[test]
fn every_reply_byte_unknown_status_and_written_length_is_strictly_admitted() {
    let source = encode(&dispatch());
    for status in 0..=20 {
        let expected = if status == 0 {
            Ok(())
        } else {
            Err(expected(status as usize - 1))
        };
        assert_eq!(
            decode(&source, REPLY_BYTES as u32, &reply(&source, status)),
            expected
        );
    }
    let valid = reply(&source, /*status*/ 0);
    for index in 0..REPLY_BYTES {
        let mut corrupt = valid;
        corrupt[index] ^= 0x80;
        assert!(
            std::panic::catch_unwind(|| decode(&source, REPLY_BYTES as u32, &corrupt)).is_err(),
            "byte {index}"
        );
    }
    for status in [21, 127, 128, u32::MAX as u64, 1_u64 << 63, u64::MAX] {
        assert!(
            std::panic::catch_unwind(|| {
                decode(&source, REPLY_BYTES as u32, &reply(&source, status))
            })
            .is_err()
        );
    }
    for written in (0..REPLY_BYTES as u32).chain([REPLY_BYTES as u32 + 1, u32::MAX - 1, u32::MAX]) {
        assert!(std::panic::catch_unwind(|| decode(&source, written, &valid)).is_err());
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
            "native-dispatch-{}-{nonce}-{sequence}",
            std::process::id()
        ));
        std::fs::create_dir(&directory).unwrap();
        let path = directory.join("control.journal");
        Self { directory, path }
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.directory);
    }
}

fn snapshot(control: &DurableInferenceControl) -> Vec<u8> {
    // Read through the owner handle, preserving the shared cursor and exclusive lock.
    let mut file = control.file.try_clone().unwrap();
    let position = file.stream_position().unwrap();
    file.seek(SeekFrom::Start(0)).unwrap();
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes).unwrap();
    file.seek(SeekFrom::Start(position)).unwrap();
    bytes
}

#[test]
fn each_pure_failure_preserves_records_and_bytes_and_invalid_replay_never_rewrites() {
    for kind in 0..20 {
        let fixture = Fixture::new();
        let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap();
        control
            .reserve_native(request(), /*maximum_in_flight*/ 2)
            .unwrap();
        let before = snapshot(&control);
        let records = control.native.records.clone();
        let mut value = dispatch();
        reject(kind, &mut value);
        assert_eq!(
            control.dispatch_native(REQUEST_ID, value.clone()),
            Err(expected(kind))
        );
        assert_eq!(control.native.records, records);
        assert_eq!(control.native.maximum_in_flight, Some(2));
        assert_eq!(control.journal_bytes, before.len() as u64);
        assert!(!control.poisoned);
        assert_eq!(snapshot(&control), before);
        drop(control);
        let json = serde_json::to_string(&Event::Dispatch {
            request_id: REQUEST_ID.into(),
            dispatch: value,
        })
        .unwrap();
        let mut invalid = before;
        invalid.extend_from_slice(format!("{}{json}\n", super::super::JOURNAL_PREFIX).as_bytes());
        std::fs::write(&fixture.path, &invalid).unwrap();
        assert_eq!(
            DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap_err(),
            expected(kind)
        );
        assert_eq!(std::fs::read(&fixture.path).unwrap(), invalid);
    }
}

#[test]
fn missing_record_reserved_state_and_capacity_keep_their_original_priority() {
    let fixture = Fixture::new();
    let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request(), /*maximum_in_flight*/ 2)
        .unwrap();
    let mut invalid = dispatch();
    reject(/*kind*/ 0, &mut invalid);
    let before = snapshot(&control);
    let records = control.native.records.clone();
    let reserved = control.all_reserved_bytes().unwrap();
    let funded_limit = super::super::super::MAX_JOURNAL_BYTES - reserved;
    let unreserved_limit = funded_limit - super::super::COMPACTION_HEADROOM_BYTES;
    // Above the fully funded boundary, neither a missing identity nor an
    // existing reservation can use another responsibility's bytes.
    control.journal_bytes = funded_limit + 1;
    for id in ["missing", REQUEST_ID] {
        assert_eq!(
            control.dispatch_native(id, invalid.clone()),
            Err(Error::CapacityExceeded)
        );
    }
    control.journal_bytes = unreserved_limit;
    assert_eq!(
        control.dispatch_native("missing", invalid.clone()),
        Err(Error::RequestNotFound)
    );
    assert_eq!(
        control.dispatch_native(REQUEST_ID, invalid.clone()),
        Err(expected(/*kind*/ 0))
    );
    // A missing record still needs the original dispatch allowance. An
    // accepted Reserved record already owns that allowance, so pure validation
    // remains reachable all the way to its exact funded boundary.
    control.journal_bytes = unreserved_limit + 1;
    assert_eq!(
        control.dispatch_native("missing", invalid.clone()),
        Err(Error::CapacityExceeded)
    );
    for journal_bytes in [unreserved_limit + 1, funded_limit] {
        control.journal_bytes = journal_bytes;
        assert_eq!(
            control.dispatch_native(REQUEST_ID, invalid.clone()),
            Err(expected(/*kind*/ 0))
        );
        assert_eq!(control.native.records, records);
        assert_eq!(control.all_reserved_bytes().unwrap(), reserved);
        assert_eq!(control.journal_bytes, journal_bytes);
        assert_eq!(snapshot(&control), before);
        assert!(!control.poisoned);
    }
    control.journal_bytes = u64::MAX;
    assert_eq!(
        control.dispatch_native(REQUEST_ID, invalid.clone()),
        Err(Error::ArithmeticOverflow)
    );
    assert_eq!(control.native.records, records);
    assert_eq!(snapshot(&control), before);
    control.journal_bytes = before.len() as u64;
    assert_eq!(control.native.records, records);
    assert_eq!(snapshot(&control), before);
    let revision = control.native.records[REQUEST_ID].revision;
    control.native.records.get_mut(REQUEST_ID).unwrap().revision = u64::MAX;
    let exhausted = control.native.records.clone();
    assert_eq!(
        control.dispatch_native(REQUEST_ID, invalid.clone()),
        Err(expected(/*kind*/ 0))
    );
    assert_eq!(control.native.records, exhausted);
    assert_eq!(control.journal_bytes, before.len() as u64);
    assert_eq!(snapshot(&control), before);
    assert_eq!(
        control.dispatch_native(REQUEST_ID, dispatch()),
        Err(Error::ArithmeticOverflow)
    );
    assert_eq!(control.native.records, exhausted);
    assert_eq!(control.journal_bytes, before.len() as u64);
    assert!(!control.poisoned);
    assert_eq!(snapshot(&control), before);
    control.native.records.get_mut(REQUEST_ID).unwrap().revision = revision;
    control.dispatch_native(REQUEST_ID, dispatch()).unwrap();
    let committed = snapshot(&control);
    let records = control.native.records.clone();
    assert_eq!(
        control.dispatch_native(REQUEST_ID, invalid.clone()),
        Err(Error::InvalidTransition)
    );
    let unreserved_limit = super::super::super::MAX_JOURNAL_BYTES
        - super::super::COMPACTION_HEADROOM_BYTES
        - control.all_reserved_bytes().unwrap();
    control.journal_bytes = unreserved_limit + 1;
    assert_eq!(
        control.dispatch_native(REQUEST_ID, invalid),
        Err(Error::CapacityExceeded)
    );
    control.journal_bytes = committed.len() as u64;
    assert_eq!(control.native.records, records);
    assert_eq!(snapshot(&control), committed);
}

#[test]
fn successful_dispatch_reopens_with_full_unsigned_fields_and_identical_journal() {
    let fixture = Fixture::new();
    let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap();
    let reserved = control
        .reserve_native(request(), /*maximum_in_flight*/ 2)
        .unwrap();
    let value = dispatch();
    let committed = control.dispatch_native(REQUEST_ID, value.clone()).unwrap();
    assert_eq!(committed.state, NativeReservationState::Dispatching);
    assert_eq!(committed.revision, reserved.revision + 1);
    assert_eq!(committed.dispatch, Some(value));
    let bytes = snapshot(&control);
    drop(control);
    let reopened = DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record(REQUEST_ID), Some(&committed));
    assert_eq!(snapshot(&reopened), bytes);
    assert!(!reopened.poisoned);
}

#[cfg(feature = "hia-native")]
thread_local! {
    static REPLY_FAULT: std::cell::Cell<Option<usize>> = const { std::cell::Cell::new(None) };
}

#[cfg(feature = "hia-native")]
pub(super) fn corrupt_reply(written: u32, reply: &mut [u8; REPLY_BYTES]) -> u32 {
    match REPLY_FAULT.take() {
        Some(index) if index < REPLY_BYTES => {
            reply[index] ^= 0x80;
            written
        }
        Some(index) => BAD_WRITTEN[index - REPLY_BYTES],
        None => written,
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn corrupt_native_reply_panics_before_append_and_cannot_rewrite_on_reopen() {
    use std::panic::AssertUnwindSafe;
    let fixture = Fixture::new();
    let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request(), /*maximum_in_flight*/ 2)
        .unwrap();
    let before = snapshot(&control);
    let records = control.native.records.clone();
    for fault in 0..REPLY_BYTES + BAD_WRITTEN.len() {
        REPLY_FAULT.set(Some(fault));
        assert!(
            std::panic::catch_unwind(AssertUnwindSafe(|| {
                control.dispatch_native(REQUEST_ID, dispatch())
            }))
            .is_err(),
            "fault {fault}"
        );
        assert_eq!(control.native.records, records);
        assert_eq!(control.native.maximum_in_flight, Some(2));
        assert_eq!(control.journal_bytes, before.len() as u64);
        assert!(!control.poisoned);
        assert_eq!(snapshot(&control), before);
    }
    let committed = control.dispatch_native(REQUEST_ID, dispatch()).unwrap();
    let bytes = snapshot(&control);
    drop(control);
    REPLY_FAULT.set(Some(0));
    assert!(
        std::panic::catch_unwind(|| DurableInferenceControl::open(
            &fixture.path,
            /*capacity*/ 8
        ))
        .is_err()
    );
    assert_eq!(std::fs::read(&fixture.path).unwrap(), bytes);
    let reopened = DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record(REQUEST_ID), Some(&committed));
    assert_eq!(snapshot(&reopened), bytes);
    assert!(!reopened.poisoned);
}
