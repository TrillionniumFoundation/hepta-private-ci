use super::*;
use std::fs;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use crate::durable_control::NativeRetrievalAdmissionV1;
use crate::durable_control::NativeRetrievalInputV1;
use crate::durable_control::native::NativeDispatch;
use crate::durable_control::native::NativeRequest;

static NEXT: AtomicU64 = AtomicU64::new(0);

pub(super) struct Fixture(PathBuf);
impl Fixture {
    pub(super) fn new() -> Self {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!(
            "hepta-retrieval-delivery-{}-{nonce}-{serial}",
            std::process::id()
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
    pub(super) fn path(&self) -> PathBuf {
        self.0.join("control.journal")
    }
    pub(super) fn open(&self) -> DurableInferenceControl {
        DurableInferenceControl::open(self.path(), 256).unwrap()
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

pub(super) struct Custody {
    pub intent: NativeRetrievalIntentV1,
    pub request: Vec<u8>,
    pub reply: Vec<u8>,
    pub receipt: NativeRetrievalReplyReceiptV1,
}

pub(super) fn admitted(owner: &mut DurableInferenceControl, id: &str) -> Custody {
    let request = NativeRequest {
        request_id: id.into(),
        principal_id: "agent.1".into(),
        worker_generation: 4,
        model: "original".into(),
        payload_digest: "a".repeat(64),
    };
    let input = NativeRetrievalInputV1 {
        query: "original query".into(),
        limit: 4,
        ledger_binding_digest: "b".repeat(64),
        run_id: "decision.run".into(),
        run_revision: 3,
        run_context_digest: "c".repeat(64),
        run_envelope_digest: "d".repeat(64),
    };
    let NativeRetrievalAdmissionV1::Fresh(first) = owner
        .reserve_native_retrieval_v1(&request, &input, 8)
        .unwrap()
    else {
        panic!("fresh original admission");
    };
    let intent = first.intent().clone();
    let request = frame(&intent, false);
    let ticket = owner
        .begin_native_retrieval_exchange_v1(first, request.clone())
        .unwrap();
    // Original-file custody fixture; intentionally not an authenticated ACK.
    let reply = serde_json::to_vec(&serde_json::json!({
        "context":serde_json::from_slice::<serde_json::Value>(&context_bytes()).unwrap(),
        "learning":{"custody":"synthetic local bytes; not an authenticated ACK"},
        "failure":null
    }))
    .unwrap();
    let receipt = owner
        .record_native_retrieval_reply_with_receipt_v1(ticket, reply.clone())
        .unwrap();
    Custody {
        intent,
        request,
        reply,
        receipt,
    }
}

pub(super) fn frame(intent: &NativeRetrievalIntentV1, history: bool) -> Vec<u8> {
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
        "spawn_generation":if history { 9 } else { 4 }, "method":method}))
    .unwrap()
}

fn context_bytes() -> Vec<u8> {
    br#"{"items":[{"custody":"synthetic content; not a lease"}]}"#.to_vec()
}

pub(super) fn input(custody: &Custody) -> NativeRetrievalDispatchInputV1 {
    let context = context_bytes();
    let additional = serde_json::json!({"hepta-cognitive-owner":{
        "value":std::str::from_utf8(&context).unwrap(),"kind":"untrusted"}});
    let additional_context = serde_json::to_vec(&additional).unwrap();
    let turn_payload = serde_json::to_vec(&serde_json::json!({
        "threadId":"thread.original","clientUserMessageId":custody.intent.request().request_id,
        "input":[{"type":"text","text":"original prompt","textElements":[]}],
        "additionalContext":additional,"environments":[]
    }))
    .unwrap();
    let dispatch = NativeDispatch {
        thread_id: "thread.original".into(),
        model_provider: "native.provider".into(),
        context_digest: binding::hash(&additional_context),
        owner_context_digest: Some(binding::hash(&context)),
        codex_payload_digest: Some(binding::hash(&turn_payload)),
        codex_request_digest: Some("e".repeat(64)),
        app_server_version: Some("test.1".into()),
        protocol_id: Some("codex.app-server.v2".into()),
        codex_source_admission_digest: Some(custody.intent.request().payload_digest.clone()),
        codex_home_digest: Some("f".repeat(64)),
        codex_connection_id: Some(1),
        codex_session_id: Some("session.original".into()),
        codex_deadline_ms: Some(1000),
        codex_authority_epoch: Some(1),
        codex_revocation_revision: Some(1),
        codex_revocation_head_sha256: Some("1".repeat(64)),
        codex_authority_witness_sha256: Some("2".repeat(64)),
    };
    NativeRetrievalDispatchInputV1 {
        dispatch,
        context,
        additional_context,
        turn_payload,
    }
}

pub(super) fn prepare(
    owner: &mut DurableInferenceControl,
    custody: &Custody,
    input: &NativeRetrievalDispatchInputV1,
) -> Result<NativeRetrievalPreparedV1, Error> {
    owner.prepare_native_retrieval_dispatch_v1(
        &custody.receipt,
        &custody.intent,
        &custody.request,
        &custody.reply,
        input,
    )
}
