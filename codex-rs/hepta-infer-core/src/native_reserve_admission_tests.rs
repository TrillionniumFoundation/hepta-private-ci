use super::super::DurableInferenceControl;
use super::super::Event;
use super::super::NativeJournal;
use super::*;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::path::PathBuf;

mod original {
    use super::Error;
    use super::NativeRequest;
    include!("../../../hia/tests/fixtures/native_reserve_admission/original_validator.rs.txt");
    include!("../../../hia/tests/fixtures/native_reserve_admission/original_helpers.rs.txt");
}

fn request() -> NativeRequest {
    NativeRequest {
        request_id: "request._:-AZ09".into(),
        principal_id: "principal._:-az09".into(),
        worker_generation: 1,
        model: "model".into(),
        payload_digest: "a".repeat(64),
    }
}

fn reject(kind: usize, value: &mut NativeRequest, limit: &mut usize) {
    match kind {
        0 => value.request_id.clear(),
        1 => value.principal_id.clear(),
        2 => value.payload_digest = "0".repeat(64),
        3 => value.worker_generation = 0,
        4 => *limit = 0,
        _ => unreachable!(),
    }
}

fn expected(kind: usize) -> Error {
    match kind {
        0 => Error::InvalidIdentity("native request"),
        1 => Error::InvalidIdentity("native principal"),
        2 => Error::InvalidDigest("native payload"),
        3 => Error::InvalidIdentity("native worker/model"),
        4 => Error::CapacityExceeded,
        _ => unreachable!(),
    }
}

fn compare(value: &NativeRequest, maximum_in_flight: usize) {
    assert_eq!(
        validate(value, maximum_in_flight),
        original::validate(value, maximum_in_flight),
        "{value:?}, limit={maximum_in_flight}"
    );
}

#[test]
fn identity_byte_boundaries_and_character_set_match_original() {
    for principal in [false, true] {
        for text in [
            String::new(),
            "x".into(),
            "x".repeat(127),
            "x".repeat(128),
            "x".repeat(129),
            "x".repeat(4096),
            "._:-".into(),
            "AZaz09".into(),
            "é".repeat(64),
            "é".repeat(64) + "x",
            "中".into(),
            "x\0y".into(),
        ] {
            let mut value = request();
            if principal {
                value.principal_id = text;
            } else {
                value.request_id = text;
            }
            compare(&value, /*maximum_in_flight*/ 1);
        }
        for byte in 0_u8..=127 {
            let mut value = request();
            let text = char::from(byte).to_string();
            if principal {
                value.principal_id = text;
            } else {
                value.request_id = text;
            }
            compare(&value, /*maximum_in_flight*/ 1);
        }
    }
}

#[test]
fn digest_model_and_unsigned_boundaries_match_original() {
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
        let mut value = request();
        value.payload_digest = text;
        compare(&value, /*maximum_in_flight*/ 1);
    }
    for generation in [0, 1, u64::MAX] {
        for model in [
            String::new(),
            "x".into(),
            "x".repeat(255),
            "x".repeat(256),
            "x".repeat(257),
            "é".repeat(128),
            "é".repeat(128) + "x",
            "\0".into(),
            "\0".repeat(256),
        ] {
            for limit in [0, 1, 256, 257, usize::MAX] {
                let mut value = request();
                value.worker_generation = generation;
                value.model = model.clone();
                compare(&value, limit);
            }
        }
    }
    let mut value = request();
    value.worker_generation = u64::MAX;
    value.model = "é".repeat(127) + "\0\0";
    assert_eq!(validate(&value, /*maximum_in_flight*/ 256), Ok(()));
}

#[test]
fn all_error_pairs_and_inner_conflict_priority_match_original() {
    for first in 0..5 {
        for second in first..5 {
            let mut value = request();
            let mut limit = 1;
            reject(first, &mut value, &mut limit);
            reject(second, &mut value, &mut limit);
            assert_eq!(original::validate(&value, limit), Err(expected(first)));
            assert_eq!(validate(&value, limit), Err(expected(first)));
        }
    }
    let mut journal = NativeJournal::default();
    journal
        .apply(Event::Reserve {
            request: request(),
            maximum_in_flight: 1,
        })
        .unwrap();
    let before = journal.records.clone();
    let mut invalid = request();
    invalid.principal_id.clear();
    assert_eq!(
        journal.apply(Event::Reserve {
            request: invalid,
            maximum_in_flight: 2
        }),
        Err(Error::InvalidIdentity("native principal"))
    );
    assert_eq!(journal.records, before);
    assert_eq!(journal.maximum_in_flight, Some(1));
}

#[test]
fn bounded_encoding_preserves_true_lengths_and_full_unsigned_values() {
    let mut value = request();
    value.request_id = "r".repeat(4096);
    value.principal_id = "p".repeat(129);
    value.payload_digest = "a".repeat(65);
    value.model = "é".repeat(128) + "\0";
    value.worker_generation = u64::MAX;
    let source = encode(&value, usize::MAX);
    let words: Vec<_> = source[..64]
        .chunks_exact(8)
        .map(|word| u64::from_le_bytes(word.try_into().unwrap()))
        .collect();
    assert_eq!(
        words,
        [1, 4096, 129, 65, 257, u64::MAX, usize::MAX as u64, 0]
    );
    assert_eq!(&source[64..192], &[b'r'; 128]);
    assert_eq!(&source[192..320], &[b'p'; 128]);
    assert_eq!(&source[320..], &[b'a'; 64]);
    let short = encode(&request(), /*maximum_in_flight*/ 1);
    assert!(
        short[64 + request().request_id.len()..192]
            .iter()
            .all(|byte| *byte == 0)
    );
    assert!(
        short[192 + request().principal_id.len()..320]
            .iter()
            .all(|byte| *byte == 0)
    );
    compare(&value, usize::MAX);
}

fn reply(source: &[u8; SOURCE_BYTES], status: u64) -> [u8; REPLY_BYTES] {
    let mut reply = [0; REPLY_BYTES];
    reply[..8].copy_from_slice(&1_u64.to_le_bytes());
    reply[8..16].copy_from_slice(&status.to_le_bytes());
    reply[16..400].copy_from_slice(source);
    reply
}

#[test]
fn every_reply_byte_and_written_length_is_admitted_strictly() {
    let source = encode(&request(), /*maximum_in_flight*/ 1);
    for status in 0..=5 {
        let decoded = decode(&source, REPLY_BYTES as u32, &reply(&source, status));
        assert_eq!(
            decoded,
            if status == 0 {
                Ok(())
            } else {
                Err(expected(status as usize - 1))
            }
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
    for written in [0, 415, 417, u32::MAX - 1, u32::MAX] {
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
            "hepta-native-reserve-{}-{nonce}-{sequence}",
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
fn pure_failures_never_append_and_invalid_replay_never_rewrites() {
    for kind in 0..5 {
        let fixture = Fixture::new();
        let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap();
        let mut value = request();
        let mut limit = 1;
        reject(kind, &mut value, &mut limit);
        assert_eq!(
            control.reserve_native(value.clone(), limit),
            Err(expected(kind))
        );
        assert!(control.native.records.is_empty());
        assert_eq!(control.native.maximum_in_flight, None);
        assert_eq!(control.journal_bytes, 0);
        assert!(!control.poisoned);
        assert_eq!(snapshot(&control), b"");
        drop(control);
        let json = serde_json::to_string(&Event::Reserve {
            request: value,
            maximum_in_flight: limit,
        })
        .unwrap();
        let bytes = format!("{}{json}\n", super::super::JOURNAL_PREFIX).into_bytes();
        std::fs::write(&fixture.path, &bytes).unwrap();
        assert_eq!(
            DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap_err(),
            expected(kind)
        );
        assert_eq!(std::fs::read(&fixture.path).unwrap(), bytes);
    }
    let fixture = Fixture::new();
    let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap();
    let mut value = request();
    value.worker_generation = u64::MAX;
    value.model = "é".repeat(127) + "\0\0";
    let committed = control
        .reserve_native(value.clone(), /*maximum_in_flight*/ 256)
        .unwrap();
    let bytes = snapshot(&control);
    drop(control);
    let mut reopened = DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap();
    assert_eq!(
        reopened
            .reserve_native(value, /*maximum_in_flight*/ 256)
            .unwrap(),
        committed
    );
    assert_eq!(snapshot(&reopened), bytes);
}

#[test]
fn existing_outer_errors_still_precede_the_pure_validator() {
    let fixture = Fixture::new();
    let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap();
    let mut invalid = request();
    invalid.request_id.clear();
    control.poisoned = true;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&fixture.path, std::fs::Permissions::from_mode(0o644)).unwrap();
    }
    assert_eq!(
        control.reserve_native(invalid.clone(), /*maximum_in_flight*/ 1),
        Err(Error::WriterUnavailable)
    );
    control.poisoned = false;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        assert_eq!(
            control.reserve_native(invalid.clone(), /*maximum_in_flight*/ 1),
            Err(Error::InvalidIdentity("native journal must be owner-only"))
        );
        std::fs::set_permissions(&fixture.path, std::fs::Permissions::from_mode(0o600)).unwrap();
    }
    // A new Native identity funds the precise terminal liability alongside
    // every retained family; it does not acquire an extra archival allowance.
    let limit = super::super::super::MAX_JOURNAL_BYTES
        - super::super::TERMINAL_HEADROOM_BYTES
        - control.all_reserved_bytes().unwrap();
    control.journal_bytes = limit + 1;
    assert_eq!(
        control.reserve_native(invalid.clone(), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    control.journal_bytes -= 1;
    assert_eq!(
        control.reserve_native(invalid.clone(), /*maximum_in_flight*/ 1),
        Err(Error::InvalidIdentity("native request"))
    );
    // Even at that pure-admission boundary the actual Reserve event must fit;
    // the temporary next state is never installed after an append rejection.
    assert_eq!(
        control.reserve_native(request(), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    assert!(control.native.records.is_empty());
    assert_eq!(control.native.active_reservations, 0);
    assert_eq!(control.native.maximum_in_flight, None);
    assert_eq!(control.journal_bytes, limit);
    assert_eq!(control.all_reserved_bytes().unwrap(), 0);
    assert_eq!(snapshot(&control), b"");
    assert!(!control.poisoned);
    control.journal_bytes = u64::MAX;
    assert_eq!(
        control.reserve_native(invalid.clone(), /*maximum_in_flight*/ 1),
        Err(Error::ArithmeticOverflow)
    );
    assert!(control.native.records.is_empty());
    assert_eq!(snapshot(&control), b"");
    control.journal_bytes = 0;
    control
        .reserve_native(request(), /*maximum_in_flight*/ 1)
        .unwrap();
    assert_eq!(
        control.reserve_native(invalid.clone(), /*maximum_in_flight*/ 2),
        Err(Error::Conflict)
    );
    let mut duplicate = request();
    duplicate.principal_id.clear();
    assert_eq!(
        control.reserve_native(duplicate, /*maximum_in_flight*/ 1),
        Err(Error::Conflict)
    );
    let before = snapshot(&control);
    control.capacity = 1;
    assert_eq!(
        control.reserve_native(invalid, /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(snapshot(&control), before);

    let legacy_fixture = Fixture::new();
    let mut legacy = DurableInferenceControl::open(&legacy_fixture.path, /*capacity*/ 8).unwrap();
    legacy
        .submit(
            /*now_ms*/ 1,
            crate::durable_control::InferenceRequest {
                request_id: request().request_id,
                principal_id: "legacy".into(),
                model_digest: "b".repeat(64),
                payload_digest: "c".repeat(64),
                maximum_tokens: 1,
                deadline_ms: 2,
                semantic_digest: "d".repeat(64),
            },
        )
        .unwrap();
    let mut collision = request();
    collision.principal_id.clear();
    assert_eq!(
        legacy.reserve_native(collision, /*maximum_in_flight*/ 1),
        Err(Error::Conflict)
    );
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
        Some(index) => [0, 415, 417, u32::MAX][index - REPLY_BYTES],
        None => written,
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn corrupt_native_reply_cannot_append_poison_or_rewrite_on_reopen() {
    use std::panic::AssertUnwindSafe;
    let fixture = Fixture::new();
    let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request(), /*maximum_in_flight*/ 2)
        .unwrap();
    let before = snapshot(&control);
    let records = control.native.records.clone();
    let mut next = request();
    next.request_id = "next".into();
    for index in 0..REPLY_BYTES + 4 {
        REPLY_FAULT.set(Some(index));
        assert!(
            std::panic::catch_unwind(AssertUnwindSafe(|| {
                control.reserve_native(next.clone(), /*maximum_in_flight*/ 2)
            }))
            .is_err(),
            "fault {index}"
        );
        assert_eq!(control.native.records, records);
        assert_eq!(control.native.maximum_in_flight, Some(2));
        assert_eq!(control.journal_bytes, before.len() as u64);
        assert!(!control.poisoned);
        assert_eq!(snapshot(&control), before);
    }
    control
        .reserve_native(next, /*maximum_in_flight*/ 2)
        .unwrap();
    let committed = snapshot(&control);
    drop(control);
    REPLY_FAULT.set(Some(0));
    assert!(
        std::panic::catch_unwind(|| DurableInferenceControl::open(
            &fixture.path,
            /*capacity*/ 8
        ))
        .is_err()
    );
    assert_eq!(std::fs::read(&fixture.path).unwrap(), committed);
    let reopened = DurableInferenceControl::open(&fixture.path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native.records.len(), 2);
    assert!(!reopened.poisoned);
    assert_eq!(snapshot(&reopened), committed);
}
