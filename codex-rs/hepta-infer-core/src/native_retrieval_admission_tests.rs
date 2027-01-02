use super::super::native::NativeDispatch;
use super::*;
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
        let sequence = NEXT.fetch_add(1, Ordering::Relaxed);
        let pid = std::process::id();
        let root =
            std::env::temp_dir().join(format!("hepta-retrieval-n1-{pid}-{nonce}-{sequence}"));
        fs::create_dir(&root).unwrap();
        Self(root)
    }
    fn journal(&self) -> PathBuf {
        self.0.join("control.journal")
    }
    fn open(&self) -> DurableInferenceControl {
        DurableInferenceControl::open(self.journal(), /*capacity*/ 256).unwrap()
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn request(id: &str) -> NativeRequest {
    NativeRequest {
        request_id: id.to_string(),
        principal_id: "agent.1".to_string(),
        worker_generation: 4,
        model: "original-model".to_string(),
        payload_digest: "a".repeat(64),
    }
}

fn input() -> NativeRetrievalInputV1 {
    NativeRetrievalInputV1 {
        query: "original memory query".to_string(),
        limit: 4,
        ledger_binding_digest: "b".repeat(64),
        run_id: "original-decision-run".to_string(),
        run_revision: 3,
        run_context_digest: "c".repeat(64),
        run_envelope_digest: "d".repeat(64),
    }
}

fn fresh(owner: &mut DurableInferenceControl, id: &str) -> NativeRetrievalFirstAttemptV1 {
    match owner
        .reserve_native_retrieval_v1(&request(id), &input(), /*maximum_in_flight*/ 8)
        .unwrap()
    {
        NativeRetrievalAdmissionV1::Fresh(token) => token,
        NativeRetrievalAdmissionV1::Existing(_) => panic!("expected first admission"),
    }
}

fn existing(owner: &mut DurableInferenceControl, id: &str) -> NativeRetrievalIntentV1 {
    match owner
        .reserve_native_retrieval_v1(&request(id), &input(), /*maximum_in_flight*/ 8)
        .unwrap()
    {
        NativeRetrievalAdmissionV1::Existing(intent) => intent,
        NativeRetrievalAdmissionV1::Fresh(_) => panic!("must not reissue a first-attempt token"),
    }
}

fn dispatch() -> NativeDispatch {
    NativeDispatch {
        thread_id: "thread.1".to_string(),
        model_provider: "provider".to_string(),
        context_digest: "e".repeat(64),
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

#[test]
fn one_fsynced_event_survives_lost_handoff_and_other_request_progress() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let first = fresh(&mut owner, "request.a");
    let expected = first.intent().clone();
    let native = owner.native_record("request.a").unwrap().clone();
    let first_bytes = fs::read(fixture.journal()).unwrap();
    assert_eq!(first_bytes.iter().filter(|byte| **byte == b'\n').count(), 1);
    drop(first); // Lost local handoff: the attempt is not proven absent.
    assert_eq!(existing(&mut owner, "request.a"), expected);
    assert_eq!(fs::read(fixture.journal()).unwrap(), first_bytes);
    let other = fresh(&mut owner, "request.b");
    let operation = other.intent().operation_id().to_string();
    let consumed = owner
        .consume_native_retrieval_attempt_v1(other, &request("request.b"), &operation)
        .unwrap();
    assert_eq!(consumed, existing(&mut owner, "request.b"));
    let after_other = fs::read(fixture.journal()).unwrap();
    assert_eq!(existing(&mut owner, "request.a"), expected);
    assert_eq!(owner.native_record("request.a"), Some(&native));
    drop(owner);
    let mut reopened = fixture.open();
    assert_eq!(
        reopened.native_retrieval_intent_v1("request.a").unwrap(),
        Some(&expected)
    );
    assert_eq!(existing(&mut reopened, "request.a"), expected);
    assert_eq!(reopened.native_record("request.a"), Some(&native));
    assert_eq!(fs::read(fixture.journal()).unwrap(), after_other);
}

#[test]
fn wrong_scope_other_owner_and_cold_owner_consume_without_reissuing() {
    let first_fixture = Fixture::new();
    let second_fixture = Fixture::new();
    let mut first = first_fixture.open();
    assert!(matches!(
        DurableInferenceControl::open(first_fixture.journal(), /*capacity*/ 256),
        Err(Error::WriterUnavailable)
    ));
    let token = fresh(&mut first, "request.a");
    let original = token.intent().clone();
    assert_eq!(
        first.consume_native_retrieval_attempt_v1(
            token,
            &request("request.b"),
            original.operation_id()
        ),
        Err(Error::Conflict)
    );
    assert_eq!(existing(&mut first, "request.a"), original);
    let wrong_operation = fresh(&mut first, "request.d");
    let expected_d = wrong_operation.intent().clone();
    assert_eq!(
        first.consume_native_retrieval_attempt_v1(
            wrong_operation,
            &request("request.d"),
            original.operation_id()
        ),
        Err(Error::Conflict)
    );
    assert_eq!(existing(&mut first, "request.d"), expected_d);

    let mut second = second_fixture.open();
    let other = fresh(&mut second, "request.a");
    assert_eq!(other.intent(), &original);
    assert_eq!(
        first.consume_native_retrieval_attempt_v1(
            other,
            &request("request.a"),
            original.operation_id()
        ),
        Err(Error::Conflict)
    );
    assert_eq!(existing(&mut second, "request.a"), original);
    let cold = fresh(&mut first, "request.c");
    let cold_intent = cold.intent().clone();
    drop(first); // The token retains no file lock or writer.
    let mut reopened = first_fixture.open();
    assert_eq!(
        reopened.consume_native_retrieval_attempt_v1(
            cold,
            &request("request.c"),
            cold_intent.operation_id()
        ),
        Err(Error::Conflict)
    );
    assert_eq!(existing(&mut reopened, "request.c"), cold_intent);
}

#[test]
fn changed_full_intent_and_legacy_transitions_leave_original_bytes_unchanged() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let token = fresh(&mut owner, "request.a");
    let expected = token.intent().clone();
    drop(token);
    let original = fs::read(fixture.journal()).unwrap();
    let mut variants = Vec::new();
    let mut value = input();
    value.query.push('!');
    variants.push(value);
    let mut value = input();
    value.limit = 3;
    variants.push(value);
    let mut value = input();
    value.ledger_binding_digest = "e".repeat(64);
    variants.push(value);
    let mut value = input();
    value.run_revision += 1;
    variants.push(value);
    let mut value = input();
    value.run_id.push_str(".other");
    variants.push(value);
    let mut value = input();
    value.run_context_digest = "f".repeat(64);
    variants.push(value);
    let mut value = input();
    value.run_envelope_digest = "1".repeat(64);
    variants.push(value);
    for changed in variants {
        assert!(matches!(
            owner.reserve_native_retrieval_v1(
                &request("request.a"),
                &changed,
                /*maximum_in_flight*/ 8
            ),
            Err(Error::Conflict)
        ));
    }
    let mut invalid = Vec::new();
    let mut value = input();
    value.query.clear();
    invalid.push(value);
    let mut value = input();
    value.query = "q".repeat(2049);
    invalid.push(value);
    let mut value = input();
    value.limit = 0;
    invalid.push(value);
    let mut value = input();
    value.limit = 5;
    invalid.push(value);
    let mut value = input();
    value.run_revision = 0;
    invalid.push(value);
    for invalid in invalid {
        assert!(matches!(
            owner.reserve_native_retrieval_v1(
                &request("request.a"),
                &invalid,
                /*maximum_in_flight*/ 8
            ),
            Err(Error::InvalidIdentity("native retrieval input"))
        ));
    }
    let mut changed = request("request.a");
    changed.worker_generation += 1;
    assert!(matches!(
        owner.reserve_native_retrieval_v1(&changed, &input(), /*maximum_in_flight*/ 8),
        Err(Error::Conflict)
    ));
    assert!(matches!(
        owner.reserve_native_retrieval_v1(
            &request("request.a"),
            &input(),
            /*maximum_in_flight*/ 9
        ),
        Err(Error::Conflict)
    ));
    assert!(matches!(
        owner.reserve_native(request("request.a"), /*maximum_in_flight*/ 8),
        Err(Error::Conflict)
    ));
    assert_eq!(
        owner.dispatch_native("request.a", dispatch()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        owner.stop_native_before_dispatch("request.a", "cancelled".into()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        owner.cancel_native("request.a"),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        owner.native_retrieval_intent_v1("request.a").unwrap(),
        Some(&expected)
    );
    assert_eq!(fs::read(fixture.journal()).unwrap(), original);

    owner
        .reserve_native(request("legacy"), /*maximum_in_flight*/ 8)
        .unwrap();
    let legacy_bytes = fs::read(fixture.journal()).unwrap();
    assert!(matches!(
        owner.reserve_native_retrieval_v1(
            &request("legacy"),
            &input(),
            /*maximum_in_flight*/ 8
        ),
        Err(Error::Conflict)
    ));
    assert_eq!(fs::read(fixture.journal()).unwrap(), legacy_bytes);
    owner
        .stop_native_before_dispatch("legacy", "original legacy path".into())
        .unwrap();
    drop(owner);
    let reopened = fixture.open();
    assert_eq!(
        reopened.native_retrieval_intent_v1("request.a").unwrap(),
        Some(&expected)
    );
    assert_eq!(reopened.native_retrieval_intent_v1("legacy").unwrap(), None);
}

#[test]
fn append_failure_returns_no_token_and_fences_the_original_owner() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    // Force a real write error while retaining the original locked descriptor.
    // This is not a simulated successful fsync or a Memory/provider invocation.
    let read_only = File::open(fixture.journal()).unwrap();
    let locked = std::mem::replace(&mut owner.file, read_only);
    assert!(matches!(
        owner.reserve_native_retrieval_v1(
            &request("request.a"),
            &input(),
            /*maximum_in_flight*/ 8
        ),
        Err(Error::Io(_))
    ));
    assert_eq!(owner.native_record("request.a"), None);
    assert_eq!(
        owner.native_retrieval_intent_v1("request.a"),
        Err(Error::WriterUnavailable)
    );
    assert!(matches!(
        owner.reserve_native_retrieval_v1(
            &request("request.a"),
            &input(),
            /*maximum_in_flight*/ 8
        ),
        Err(Error::WriterUnavailable)
    ));
    assert_eq!(fs::read(fixture.journal()).unwrap(), Vec::<u8>::new());
    owner.file = locked;
    drop(owner);
    let reopened = fixture.open();
    assert_eq!(
        reopened.native_retrieval_intent_v1("request.a").unwrap(),
        None
    );
    assert_eq!(reopened.native_record("request.a"), None);
}

#[test]
fn replay_recomputes_identity_and_rejects_legacy_advancement_or_truncation() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    drop(fresh(&mut owner, "request.a"));
    let original = fs::read_to_string(fixture.journal()).unwrap();
    drop(owner);
    let json = original.strip_prefix(JOURNAL_PREFIX).unwrap().trim_end();
    let value: serde_json::Value = serde_json::from_str(json).unwrap();
    let mut bad = Vec::new();
    let mut changed = value.clone();
    changed["operation_id"] = "other".into();
    bad.push(changed);
    let mut changed = value.clone();
    changed["input"]["query"] = "different".into();
    bad.push(changed);
    let mut changed = value;
    changed["extra"] = true.into();
    bad.push(changed);
    for changed in bad {
        let bytes = format!("{JOURNAL_PREFIX}{changed}\n");
        fs::write(fixture.journal(), &bytes).unwrap();
        assert!(DurableInferenceControl::open(fixture.journal(), /*capacity*/ 256).is_err());
        assert_eq!(fs::read_to_string(fixture.journal()).unwrap(), bytes);
    }
    let events = [
        serde_json::json!({"Stop": {"request_id": "request.a", "reason": "not a safe release"}}),
        serde_json::json!({"Dispatch": {"request_id": "request.a", "dispatch": dispatch()}}),
    ];
    for event in events {
        let bytes = format!("{original}native-v1|{event}\n");
        fs::write(fixture.journal(), &bytes).unwrap();
        assert!(matches!(
            DurableInferenceControl::open(fixture.journal(), /*capacity*/ 256),
            Err(Error::CorruptJournal("retrieval native reservation"))
        ));
        assert_eq!(fs::read_to_string(fixture.journal()).unwrap(), bytes);
    }
    fs::write(fixture.journal(), original.trim_end()).unwrap();
    assert!(matches!(
        DurableInferenceControl::open(fixture.journal(), /*capacity*/ 256),
        Err(Error::CorruptJournal("incomplete line"))
    ));
    fs::write(fixture.journal(), &original).unwrap();
    let reopened = fixture.open();
    assert!(
        reopened
            .native_retrieval_intent_v1("request.a")
            .unwrap()
            .is_some()
    );
}

#[test]
fn unresolved_recovery_space_limits_other_appends_and_survives_reopen() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let mut admitted = 0;
    for index in 0..256 {
        let before = fs::read(fixture.journal()).unwrap();
        let id = format!("request.{index}");
        match owner.reserve_native_retrieval_v1(
            &request(&id),
            &input(),
            /*maximum_in_flight*/ 256,
        ) {
            Ok(NativeRetrievalAdmissionV1::Fresh(token)) => {
                admitted += 1;
                drop(token);
            }
            Ok(NativeRetrievalAdmissionV1::Existing(_)) => panic!("distinct original requests"),
            Err(error) => {
                assert_eq!(error, Error::CapacityExceeded);
                assert_eq!(fs::read(fixture.journal()).unwrap(), before);
                assert_eq!(owner.native_record(&id), None);
                break;
            }
        }
    }
    assert!(admitted > 0 && admitted < 256);
    let expected = owner.native.records.clone();
    // All retained families, including native terminal headroom, own space.
    let remaining = owner.journal_capacity_status().admissible_bytes;
    let before = fs::read(fixture.journal()).unwrap();
    assert_eq!(
        owner.append(&"\n".repeat(remaining as usize + 1)),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(fs::read(fixture.journal()).unwrap(), before);
    owner.append(&"\n".repeat(remaining as usize)).unwrap();
    let complete = fs::read(fixture.journal()).unwrap();
    assert_eq!(owner.append("\n"), Err(Error::CapacityExceeded));
    drop(owner);
    let mut reopened = fixture.open();
    assert_eq!(reopened.native.records, expected);
    assert_eq!(reopened.append("\n"), Err(Error::CapacityExceeded));
    assert_eq!(fs::read(fixture.journal()).unwrap(), complete);
}

#[path = "native_retrieval_maintenance_tests.rs"]
mod maintenance;
