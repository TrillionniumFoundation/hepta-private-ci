use super::super::super::native::NativeRequest;
use super::super::NativeRetrievalAdmissionV1;
use super::super::NativeRetrievalInputV1;
use super::*;
use std::assert_eq;
use std::fs;
use std::fs::File;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

static NEXT: AtomicU64 = AtomicU64::new(0);

struct Fixture(PathBuf);
impl Fixture {
    fn new() -> Self {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let pid = std::process::id();
        let path = std::env::temp_dir().join(format!("hepta-retrieval-n2-{pid}-{nonce}-{serial}"));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
    fn path(&self) -> PathBuf {
        self.0.join("control.journal")
    }
    fn open(&self) -> DurableInferenceControl {
        DurableInferenceControl::open(self.path(), 256).unwrap()
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn request(id: &str) -> NativeRequest {
    NativeRequest {
        request_id: id.into(),
        principal_id: "agent.1".into(),
        worker_generation: 4,
        model: "original".into(),
        payload_digest: "a".repeat(64),
    }
}
fn input() -> NativeRetrievalInputV1 {
    NativeRetrievalInputV1 {
        query: "original query".into(),
        limit: 4,
        ledger_binding_digest: "b".repeat(64),
        run_id: "original-decision".into(),
        run_revision: 3,
        run_context_digest: "c".repeat(64),
        run_envelope_digest: "d".repeat(64),
    }
}
fn fresh(
    owner: &mut DurableInferenceControl,
    id: &str,
    value: &NativeRetrievalInputV1,
) -> NativeRetrievalFirstAttemptV1 {
    match owner
        .reserve_native_retrieval_v1(&request(id), value, 256)
        .unwrap()
    {
        NativeRetrievalAdmissionV1::Fresh(first) => first,
        NativeRetrievalAdmissionV1::Existing(_) => panic!("new original intent"),
    }
}
fn frame(intent: &NativeRetrievalIntentV1, history: bool) -> Vec<u8> {
    let method = if history {
        serde_json::json!({"type":"cognitive_retrieval_commit_status_v2","query":{
            "ledger_binding_digest":intent.input().ledger_binding_digest,
            "original_body_generation":intent.request().worker_generation,
            "operation_id":intent.operation_id(),"request_digest":intent.retrieval_request_digest()}})
    } else {
        serde_json::json!({"type":"cognitive_context_with_learning_v2",
            "operation_id":intent.operation_id(),"query":intent.input().query,
            "limit":intent.input().limit,"expected_ledger_binding_digest":intent.input().ledger_binding_digest})
    };
    serde_json::to_vec(&serde_json::json!({"schema_version":2,"request_id":1,
        "spawn_generation":if history { 9 } else { intent.request().worker_generation },
        "method":method}))
    .unwrap()
}

#[test]
fn exact_request_precedes_reply_and_cold_history_never_reissues_initial() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let first = fresh(&mut owner, "a", &input());
    let original = first.intent().clone();
    let bytes = frame(&original, false);
    let ticket = owner
        .begin_native_retrieval_exchange_v1(first, bytes.clone())
        .unwrap();
    let pending = owner
        .native_retrieval_exchange_v1("a", 1)
        .unwrap()
        .unwrap()
        .clone();
    assert_eq!(pending.request_bytes(), bytes.as_slice());
    assert_eq!(pending.reply_bytes(), None);
    drop(fresh(&mut owner, "b", &input()));
    owner
        .record_native_retrieval_reply_v1(ticket, br#"{"retained":"reply"}"#.to_vec())
        .unwrap();
    let original_exchange = owner
        .native_retrieval_exchange_v1("a", 1)
        .unwrap()
        .unwrap()
        .clone();
    let before = fs::read(fixture.path()).unwrap();
    drop(owner);
    let mut cold = fixture.open();
    assert_eq!(
        cold.native_retrieval_exchange_v1("a", 1).unwrap(),
        Some(&original_exchange)
    );
    assert!(matches!(
        cold.reserve_native_retrieval_v1(&request("a"), &input(), 256)
            .unwrap(),
        NativeRetrievalAdmissionV1::Existing(_)
    ));
    assert_eq!(fs::read(fixture.path()).unwrap(), before);
    let status = cold
        .begin_native_retrieval_history_v1("a", frame(&original, true))
        .unwrap();
    assert_eq!(status.sequence(), 2);
    cold.record_native_retrieval_reply_v1(status, br#"{"state":"not_observed"}"#.to_vec())
        .unwrap();
    assert_eq!(
        cold.native_retrieval_exchange_v1("a", 1).unwrap(),
        Some(&original_exchange)
    );
    assert_eq!(cold.native_record("a").unwrap().revision, 1);
    assert_eq!(
        cold.native_record("a").unwrap().state,
        super::super::super::native::NativeReservationState::Reserved
    );
}

#[test]
fn full_frame_scope_and_bounds_fail_before_append_and_consume_fresh() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    for index in 0..8 {
        let id = format!("request.{index}");
        let first = fresh(&mut owner, &id, &input());
        let mut value: serde_json::Value =
            serde_json::from_slice(&frame(first.intent(), false)).unwrap();
        match index {
            0 => value["method"]["query"] = "another".into(),
            1 => value["method"]["limit"] = 3.into(),
            2 => value["method"]["operation_id"] = "another".into(),
            3 => value["spawn_generation"] = 9.into(),
            4 => value["method"]["expected_ledger_binding_digest"] = "e".repeat(64).into(),
            5 => value["request_id"] = 0.into(),
            6 => value["extra"] = true.into(),
            7 => value["method"]["query"] = "x".repeat(MAX_REQUEST_BYTES).into(),
            _ => unreachable!(),
        }
        let before = fs::read(fixture.path()).unwrap();
        assert!(
            owner
                .begin_native_retrieval_exchange_v1(first, serde_json::to_vec(&value).unwrap())
                .is_err()
        );
        assert_eq!(owner.native_retrieval_exchange_v1(&id, 1).unwrap(), None);
        assert_eq!(fs::read(fixture.path()).unwrap(), before);
        assert!(matches!(
            owner
                .reserve_native_retrieval_v1(&request(&id), &input(), 256)
                .unwrap(),
            NativeRetrievalAdmissionV1::Existing(_)
        ));
    }
    let first = fresh(&mut owner, "history-first", &input());
    let original = first.intent().clone();
    let status = owner
        .begin_native_retrieval_history_v1("history-first", frame(&original, true))
        .unwrap();
    drop(status);
    let before = fs::read(fixture.path()).unwrap();
    assert!(matches!(
        owner.begin_native_retrieval_exchange_v1(first, frame(&original, false)),
        Err(Error::Conflict)
    ));
    assert_eq!(fs::read(fixture.path()).unwrap(), before);
}

#[test]
fn reply_ticket_rejects_another_owner_and_cold_owner_without_mutation() {
    let a = Fixture::new();
    let b = Fixture::new();
    let mut owner = a.open();
    let first = fresh(&mut owner, "a", &input());
    let bytes = frame(first.intent(), false);
    let ticket = owner
        .begin_native_retrieval_exchange_v1(first, bytes)
        .unwrap();
    let mut other = b.open();
    drop(fresh(&mut other, "a", &input()));
    let before = fs::read(b.path()).unwrap();
    assert_eq!(
        other.record_native_retrieval_reply_v1(ticket, b"{}".to_vec()),
        Err(Error::Conflict)
    );
    assert_eq!(fs::read(b.path()).unwrap(), before);
    let original = owner
        .native_retrieval_intent_v1("a")
        .unwrap()
        .unwrap()
        .clone();
    let ticket = owner
        .begin_native_retrieval_history_v1("a", frame(&original, true))
        .unwrap();
    let before = fs::read(a.path()).unwrap();
    drop(owner);
    let mut cold = a.open();
    assert_eq!(
        cold.record_native_retrieval_reply_v1(ticket, b"{}".to_vec()),
        Err(Error::Conflict)
    );
    assert_eq!(fs::read(a.path()).unwrap(), before);
    assert_eq!(
        cold.native_retrieval_exchange_v1("a", 1)
            .unwrap()
            .unwrap()
            .reply_bytes(),
        None
    );
    assert_eq!(
        cold.native_retrieval_exchange_v1("a", 2)
            .unwrap()
            .unwrap()
            .reply_bytes(),
        None
    );
}

#[test]
fn request_append_io_failure_issues_no_send_ticket_and_keeps_original_admission() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let first = fresh(&mut owner, "a", &input());
    let original = first.intent().clone();
    let request_bytes = frame(&original, false);
    let before = fs::read(fixture.path()).unwrap();
    let locked = std::mem::replace(&mut owner.file, File::open(fixture.path()).unwrap());
    assert!(matches!(
        owner.begin_native_retrieval_exchange_v1(first, request_bytes),
        Err(Error::Io(_))
    ));
    assert_eq!(
        owner.native_retrieval_intent_v1("a"),
        Err(Error::WriterUnavailable)
    );
    assert_eq!(fs::read(fixture.path()).unwrap(), before);
    owner.file = locked;
    drop(owner);
    let mut cold = fixture.open();
    assert_eq!(
        cold.native_retrieval_intent_v1("a").unwrap(),
        Some(&original)
    );
    assert_eq!(cold.native_retrieval_exchange_v1("a", 1).unwrap(), None);
    assert!(matches!(
        cold.reserve_native_retrieval_v1(&request("a"), &input(), 256)
            .unwrap(),
        NativeRetrievalAdmissionV1::Existing(_)
    ));
}

#[test]
fn reply_append_io_failure_preserves_pending_and_fences_original_owner() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let first = fresh(&mut owner, "a", &input());
    let bytes = frame(first.intent(), false);
    let ticket = owner
        .begin_native_retrieval_exchange_v1(first, bytes)
        .unwrap();
    let before = fs::read(fixture.path()).unwrap();
    let locked = std::mem::replace(&mut owner.file, File::open(fixture.path()).unwrap());
    assert!(matches!(
        owner.record_native_retrieval_reply_v1(ticket, b"{}".to_vec()),
        Err(Error::Io(_))
    ));
    assert_eq!(
        owner.native_retrieval_exchange_v1("a", 1),
        Err(Error::WriterUnavailable)
    );
    assert_eq!(fs::read(fixture.path()).unwrap(), before);
    owner.file = locked;
    drop(owner);
    let cold = fixture.open();
    assert_eq!(
        cold.native_retrieval_exchange_v1("a", 1)
            .unwrap()
            .unwrap()
            .reply_bytes(),
        None
    );
}

#[test]
fn reserved_budget_covers_maximal_byte_arrays_at_real_capacity_boundary() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let mut large = input();
    large.query = "\0".repeat(2048);
    let first = fresh(&mut owner, "large", &large);
    let mut request_bytes = frame(first.intent(), false);
    request_bytes.resize(MAX_REQUEST_BYTES, b' ');
    let mut admitted = 1;
    for index in 1..256 {
        match owner.reserve_native_retrieval_v1(&request(&format!("other.{index}")), &input(), 256)
        {
            Ok(NativeRetrievalAdmissionV1::Fresh(token)) => {
                drop(token);
                admitted += 1;
            }
            Ok(NativeRetrievalAdmissionV1::Existing(_)) => panic!("distinct admission"),
            Err(Error::CapacityExceeded) => break,
            Err(error) => panic!("unexpected original owner failure: {error}"),
        }
    }
    assert!(admitted > 1 && admitted < 256);
    let remaining = super::super::super::MAX_JOURNAL_BYTES
        - owner.journal_bytes
        - owner.native_retrieval.pending_response_bytes();
    assert!(remaining < super::super::super::MAX_JOURNAL_LINE_BYTES as u64);
    owner.append(&"\n".repeat(remaining as usize)).unwrap();
    assert_eq!(owner.append("\n"), Err(Error::CapacityExceeded));
    let ticket = owner
        .begin_native_retrieval_exchange_v1(first, request_bytes)
        .unwrap();
    let mut reply = serde_json::to_vec(&serde_json::json!({"raw":"ÿ".repeat(30_000)})).unwrap();
    reply.resize(MAX_REPLY_BYTES, b' ');
    owner
        .record_native_retrieval_reply_v1(ticket, reply.clone())
        .unwrap();
    assert_eq!(
        owner
            .native_retrieval_exchange_v1("large", 1)
            .unwrap()
            .unwrap()
            .reply_bytes(),
        Some(reply.as_slice())
    );
    let expected = owner.native.records.clone();
    drop(owner);
    let cold = fixture.open();
    assert_eq!(cold.native.records, expected);
    assert_eq!(
        cold.native_retrieval_exchange_v1("large", 1)
            .unwrap()
            .unwrap()
            .reply_bytes(),
        Some(reply.as_slice())
    );
}

#[test]
fn bounded_history_and_corrupt_replay_do_not_create_initial_authority() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let first = fresh(&mut owner, "a", &input());
    let original = first.intent().clone();
    drop(first);
    for index in 1..=MAX_EXCHANGES {
        let ticket = owner
            .begin_native_retrieval_history_v1("a", frame(&original, true))
            .unwrap();
        assert_eq!(usize::from(ticket.sequence()), index);
        owner
            .record_native_retrieval_reply_v1(ticket, b"{}".to_vec())
            .unwrap();
    }
    let before = fs::read_to_string(fixture.path()).unwrap();
    assert!(matches!(
        owner.begin_native_retrieval_history_v1("a", frame(&original, true)),
        Err(Error::CapacityExceeded)
    ));
    assert_eq!(fs::read_to_string(fixture.path()).unwrap(), before);
    drop(owner);
    let mut lines: Vec<_> = before.lines().map(str::to_string).collect();
    let event: serde_json::Value =
        serde_json::from_str(lines[2].strip_prefix(JOURNAL_PREFIX).unwrap()).unwrap();
    for field in ["intent_digest", "request_digest", "reply_digest"] {
        let mut changed = event.clone();
        changed[field] = "e".repeat(64).into();
        lines[2] = format!("{JOURNAL_PREFIX}{changed}");
        let bad = format!("{}\n", lines.join("\n"));
        fs::write(fixture.path(), &bad).unwrap();
        assert!(DurableInferenceControl::open(fixture.path(), 256).is_err());
        assert_eq!(fs::read_to_string(fixture.path()).unwrap(), bad);
    }
    fs::write(fixture.path(), &before).unwrap();
    let mut cold = fixture.open();
    assert!(matches!(
        cold.begin_native_retrieval_history_v1("a", frame(&original, true)),
        Err(Error::CapacityExceeded)
    ));
    assert_eq!(fs::read_to_string(fixture.path()).unwrap(), before);
}

#[path = "native_retrieval_reply_receipt_tests.rs"]
mod reply_receipt;
