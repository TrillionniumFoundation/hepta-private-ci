//! Schema/parser controls only. Synthetic JSON is DENY_ALL and cannot create
//! an observed external exchange, Memory Replay, feature batch or learning grant.
use serde_json::{Value, json};
use codex_hepta_types::{AuthorityPosture, Digest32, StableId};
use crate::{ExternalMcpSingleCallLabelV1, TrajectoryHeadErrorV1, TrajectorySourceV1,
    canonical_shared_encoder_input_digest_v1, external_mcp_single_call_schema_v1};

fn fixture() -> (TrajectorySourceV1, Value) {
    let source = TrajectorySourceV1 {
        namespace_digest: Digest32::of_bytes(b"fixture:external"), schema_digest: external_mcp_single_call_schema_v1(),
        host_version_digest: Digest32::of_bytes(b"fixture-server-version"),
        teacher_id: StableId::new("00000000-0000-4000-8000-000000000032").expect("fixture owner"),
        teacher_provider: StableId::new("fixture-provider").expect("fixture provider"),
        teacher_model: StableId::new("fixture-model").expect("fixture model"),
        teacher_version_digest: Digest32::of_bytes(b"fixture-declared-version"),
        episode_id: StableId::new("fixture-thread").expect("fixture thread"),
        occurrence_id: StableId::new("fixture-request").expect("fixture request"),
    };
    let request = json!({"threadId":"fixture-thread","clientUserMessageId":"fixture-request",
        "input":[{"type":"text","text":"public original input","text_elements":[]}]}).to_string();
    let lifecycle = json!({
        "schema":"hepta.external.public-single-mcp-lifecycle.v1",
        "started":{"id":"fixture-call","server":"fixture-server","tool":"add","status":"inProgress",
            "arguments":{"left":3,"right":4},"result":null},
        "completed":{"id":"fixture-call","server":"fixture-server","tool":"add","status":"completed",
            "arguments":{"left":3,"right":4},"result":{"content":[{"type":"text","text":"seven"}],"structuredContent":{"sum":7}}},
        "progress_events":0,
    }).to_string();
    // Parser-only minimal projection of the fields checked here. This is not a
    // valid authenticated governance owner record and cannot enter the host.
    let action = json!({"thread_id":"fixture-thread","turn_id":"fixture-turn","call_id":"fixture-call"});
    let receipt = json!([1, {"host_accepted":true,
        "outcome":{"outcome":"handler_completed","reported_success":true},
        "admission":{"phase":"admission","action":action.clone()},
        "authorization":{"phase":"authorization","action":action},
    }]).to_string();
    let document = json!({
        "schema":"hepta.external.public-mcp-replay-document.v1",
        "observation_digest":Digest32::of_bytes(b"fixture-not-a-capture").to_string(),
        "namespace":source.namespace_digest.to_string(),"owner":source.teacher_id.as_str(),
        "request_id":source.occurrence_id.as_str(),"thread_id":source.episode_id.as_str(),
        "turn_id":"fixture-turn","server_version":"fixture-server-version",
        "model":source.teacher_model.as_str(),"provider":source.teacher_provider.as_str(),
        "server":"fixture-server","tool":"add","request_params_json":request,
        "public_lifecycle_json":lifecycle,"original_effect_receipt_json":receipt,
    });
    (source, document)
}
fn bytes(document: &Value) -> Vec<u8> { serde_json::to_vec(document).expect("fixture JSON") }
fn mutate_inner(document: &mut Value, key: &str, mutate: impl FnOnce(&mut Value)) {
    let mut value: Value = serde_json::from_str(document[key].as_str().expect("fixture string")).expect("fixture object");
    mutate(&mut value);
    document[key] = Value::String(value.to_string());
}

#[test]
fn exact_external_document_keeps_complete_input_and_original_public_bytes() {
    let (source, document) = fixture();
    let payload = bytes(&document);
    let parsed = ExternalMcpSingleCallLabelV1::parse(&source, &payload).expect("valid parser-only fixture");
    let expected = document["request_params_json"].as_str().expect("original request").bytes()
        .map(|byte| i64::from(byte) << 16).collect::<Vec<_>>();
    pretty_assertions::assert_eq!(parsed.label(), r#"["fixture-server","add"]"#);
    pretty_assertions::assert_eq!(parsed.input_digest(), canonical_shared_encoder_input_digest_v1(&expected));
    pretty_assertions::assert_eq!(parsed.authority(), AuthorityPosture::DENY_ALL);
    pretty_assertions::assert_eq!((parsed.attempt().payload_bytes, parsed.attempt().decode_attempts,
        parsed.attempt().lifecycle_records_checked), (payload.len() as u64, 4, 2));
    let mut changed = document.clone();
    mutate_inner(&mut changed, "public_lifecycle_json", |v| v["completed"]["result"]["structuredContent"]["sum"] = json!(8));
    let other = ExternalMcpSingleCallLabelV1::parse(&source, &bytes(&changed)).expect("different public result");
    pretty_assertions::assert_eq!(other.input_digest(), parsed.input_digest());
    pretty_assertions::assert_eq!(other.label(), parsed.label());
    assert_ne!(other.source_record_digest(), parsed.source_record_digest());
}

#[test]
fn external_source_request_and_effect_identity_mismatches_are_refused() {
    let (source, document) = fixture();
    let mut wrong = source.clone();
    wrong.namespace_digest = Digest32::of_bytes(b"other namespace");
    let error = ExternalMcpSingleCallLabelV1::parse(&wrong, &bytes(&document)).expect_err("namespace mismatch");
    pretty_assertions::assert_eq!((error.failure, error.attempt.decode_attempts),
        (TrajectoryHeadErrorV1::SourceBindingMismatch, 1));
    for field in ["observation_digest", "namespace"] {
        let mut zero = document.clone();
        zero[field] = json!(Digest32::ZERO.to_string());
        let error = ExternalMcpSingleCallLabelV1::parse(&source, &bytes(&zero)).expect_err("zero source identity");
        pretty_assertions::assert_eq!((error.failure, error.attempt.decode_attempts),
            (TrajectoryHeadErrorV1::SourceBindingMismatch, 1));
    }
    let mut changed = document.clone();
    mutate_inner(&mut changed, "request_params_json", |v| v["clientUserMessageId"] = json!("different-request"));
    let error = ExternalMcpSingleCallLabelV1::parse(&source, &bytes(&changed)).expect_err("original request mismatch");
    pretty_assertions::assert_eq!((error.failure, error.attempt.decode_attempts),
        (TrajectoryHeadErrorV1::SourceBindingMismatch, 2));
    let mut changed = document;
    mutate_inner(&mut changed, "original_effect_receipt_json", |v| v[1]["authorization"]["action"]["call_id"] = json!("different-call"));
    let error = ExternalMcpSingleCallLabelV1::parse(&source, &bytes(&changed)).expect_err("effect call mismatch");
    pretty_assertions::assert_eq!((error.failure, error.attempt.decode_attempts),
        (TrajectoryHeadErrorV1::SourceBindingMismatch, 4));
}

#[test]
fn external_parser_refuses_failed_changed_or_extra_lifecycle_records() {
    let (source, document) = fixture();
    for mutation in 0..3 {
        let mut changed = document.clone();
        mutate_inner(&mut changed, "public_lifecycle_json", |v| match mutation {
            0 => v["completed"]["status"] = json!("failed"),
            1 => v["completed"]["arguments"]["left"] = json!(99),
            _ => v["extra_completed"] = v["completed"].clone(),
        });
        let error = ExternalMcpSingleCallLabelV1::parse(&source, &bytes(&changed)).expect_err("invalid lifecycle");
        pretty_assertions::assert_eq!(error.failure, TrajectoryHeadErrorV1::InvalidWire);
        pretty_assertions::assert_eq!(error.attempt.decode_attempts, 3);
    }
}

#[test]
fn external_parser_capacity_and_json_failures_keep_attempt_cost() {
    let (source, document) = fixture();
    // Neither a JSON type coercion nor a noncanonical digest spelling may pass.
    // The same original Display/FromStr contract governs the real Store writer.
    let invalid = [
        Value::Null, json!(0), json!(false), json!([]), json!({}),
        json!("a".repeat(/*n*/ 63)), json!("a".repeat(/*n*/ 65)),
        json!("A".repeat(/*n*/ 64)), json!("g".repeat(/*n*/ 64)),
    ];
    for field in ["observation_digest", "namespace"] {
        for value in &invalid {
            let mut changed = document.clone();
            changed[field] = value.clone();
            let payload = bytes(&changed);
            let error = ExternalMcpSingleCallLabelV1::parse(&source, &payload).expect_err("invalid digest wire form");
            pretty_assertions::assert_eq!((error.failure, error.attempt.payload_bytes,
                error.attempt.decode_attempts, error.attempt.lifecycle_records_checked),
                (TrajectoryHeadErrorV1::InvalidWire, payload.len() as u64, 1, 0));
        }
    }
    let large = vec![b' '; 64 * 1024 + 1];
    let error = ExternalMcpSingleCallLabelV1::parse(&source, &large).expect_err("capacity");
    pretty_assertions::assert_eq!((error.failure, error.attempt.payload_bytes, error.attempt.decode_attempts),
        (TrajectoryHeadErrorV1::Capacity, large.len() as u64, 0));
    let error = ExternalMcpSingleCallLabelV1::parse(&source, b"{").expect_err("malformed JSON");
    pretty_assertions::assert_eq!((error.failure, error.attempt.payload_bytes, error.attempt.decode_attempts,
        error.attempt.lifecycle_records_checked), (TrajectoryHeadErrorV1::InvalidWire, 1, 1, 0));
}
