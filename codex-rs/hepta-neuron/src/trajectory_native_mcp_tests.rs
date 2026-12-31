//! Decoder controls use the existing synthetic Native-record/Encoder fixture;
//! physical capture, source permission and Q24 execution are separate host tests.
use serde_json::{Value, json};
use crate::trajectory_head::tests::{Fixture, Q, fixture, must};
use crate::{HeadLearningErrorV1, NativeMcpProjectionFailureV1 as Failure,
    NativeMcpSingleCallLabelV1, TrajectoryHeadBatchV1, TrajectoryHeadErrorV1,
    TrajectoryHeadSampleV1, native_mcp_single_call_label_v1, native_mcp_single_call_schema_v1};

fn prepared() -> (Fixture, Value) {
    let mut fixture = fixture("public-mcp", Q, "terminal text is deliberately not a tool label");
    fixture.source.schema_digest = native_mcp_single_call_schema_v1();
    fixture.map.source_schema_digest = fixture.source.schema_digest;
    fixture.map.label_to_action = std::collections::BTreeMap::from([(
        must(native_mcp_single_call_label_v1("server", "tool")), fixture.contract.action_ids[0].clone(),
    )]);
    let notification = |method: &str, status: &str, result: Value| json!({
        "method":method, "threadId":fixture.source.episode_id.as_str(), "turnId":"fixture:turn",
        "timestampMs":42, "item":{"id":"call", "server":"server", "tool":"tool",
            "status":status, "arguments":{"value":7}, "result":result, "error":null, "durationMs":null}
    });
    let projection = json!({
        "schema":"hepta.native.authorized-public-mcp-projection.v1",
        "coverage":"app-server-public-notification-projection",
        "excluded_result_fields":["_meta"], "excluded_content_block_fields":["_meta"],
        "excluded_item_fields":["appContext","mcpAppResourceUri","pluginId","readOnlyHint"],
        "selected_notification_kinds":["item/started","item/completed","item/mcpToolCall/progress"],
        "events":[
            {"ordinal":0,"notification":notification("item/started","inProgress",Value::Null)},
            {"ordinal":1,"notification":{"method":"item/mcpToolCall/progress",
                "threadId":fixture.source.episode_id.as_str(),"turnId":"fixture:turn",
                "itemId":"call","message":"still running"}},
            {"ordinal":2,"notification":notification("item/completed","completed",
                json!({"content":[{"type":"text","text":"business result"}],"structuredContent":{"value":7}}))}
        ]
    });
    (fixture, projection)
}

#[test]
fn single_public_mcp_label_reuses_actual_feature_contract_and_one_hot_rows() {
    let (mut fixture, document) = prepared();
    let bytes = must(serde_json::to_vec(&document));
    let parsed = must(NativeMcpSingleCallLabelV1::parse(&fixture.source, &fixture.record, &bytes));
    pretty_assertions::assert_eq!(parsed.label(), "[\"server\",\"tool\"]");
    pretty_assertions::assert_eq!(parsed.authority(), codex_hepta_types::AuthorityPosture::DENY_ALL);
    pretty_assertions::assert_eq!((parsed.attempt().payload_bytes(), parsed.attempt().decode_attempts(),
        parsed.attempt().events_decoded(), parsed.attempt().events_checked()),
        (bytes.len() as u64, 1, 3, 3));
    fixture.projection.source_record_digest = parsed.source_record_digest();
    let sample = must(TrajectoryHeadSampleV1::from_native_mcp_projection(&fixture.observed(), &parsed));
    pretty_assertions::assert_eq!(sample.provenance().action_id, fixture.contract.action_ids[0]);
    let batch = must(TrajectoryHeadBatchV1::from_samples(&fixture.contract, &[sample]));
    pretty_assertions::assert_eq!(batch.rows().len(), 1);
    pretty_assertions::assert_eq!(batch.rows()[0].targets_q24, vec![Q, 0]);
    fixture.contract.generation = must(codex_hepta_types::Generation::new(/*value*/ 8));
    assert!(TrajectoryHeadSampleV1::from_native_mcp_projection(&fixture.observed(), &parsed).is_err());
}

#[test]
fn source_digest_binds_original_bytes_and_record_without_creating_new_occurrences() {
    let (mut fixture, document) = prepared();
    let bytes = must(serde_json::to_vec(&document));
    let parsed = must(NativeMcpSingleCallLabelV1::parse(&fixture.source, &fixture.record, &bytes));
    let mut spaced = bytes.clone();
    spaced.push(b' ');
    let other = must(NativeMcpSingleCallLabelV1::parse(&fixture.source, &fixture.record, &spaced));
    assert_ne!(parsed.source_record_digest(), other.source_record_digest());
    fixture.projection.source_record_digest = parsed.source_record_digest();
    let first = must(TrajectoryHeadSampleV1::from_native_mcp_projection(&fixture.observed(), &parsed));
    fixture.projection.source_record_digest = other.source_record_digest();
    let second = must(TrajectoryHeadSampleV1::from_native_mcp_projection(&fixture.observed(), &other));
    pretty_assertions::assert_eq!(first.provenance().sample_id, second.provenance().sample_id);
    pretty_assertions::assert_eq!(TrajectoryHeadBatchV1::from_samples(&fixture.contract, &[first, second]),
        Err(TrajectoryHeadErrorV1::Statistics(HeadLearningErrorV1::DuplicateSample)));
    fixture.record.revision += 1;
    let revised = must(NativeMcpSingleCallLabelV1::parse(&fixture.source, &fixture.record, &bytes));
    assert_ne!(parsed.source_record_digest(), revised.source_record_digest());
    fixture.source.teacher_version_digest = codex_hepta_types::Digest32::of_bytes(b"different declaration");
    pretty_assertions::assert_eq!(
        TrajectoryHeadSampleV1::from_native_mcp_projection(&fixture.observed(), &parsed),
        Err(TrajectoryHeadErrorV1::SourceBindingMismatch));
}

#[test]
fn zero_multiple_failed_and_invalid_lifecycles_never_select_a_training_subset() {
    let (fixture, valid) = prepared();
    let mut cases = Vec::new();
    let mut zero = valid.clone(); zero["events"] = json!([]); cases.push((zero, Failure::CallCount));
    let mut multiple = valid.clone();
    let mut extra = multiple["events"][0].clone(); extra["ordinal"] = json!(3);
    multiple["events"].as_array_mut().expect("fixture array").push(extra);
    cases.push((multiple, Failure::CallCount));
    let mut failed = valid.clone(); failed["events"][2]["notification"]["item"]["status"] = json!("failed");
    cases.push((failed, Failure::UnsuccessfulCall));
    let mut wrong_turn = valid.clone(); wrong_turn["events"][1]["notification"]["turnId"] = json!("other");
    cases.push((wrong_turn, Failure::Lifecycle));
    let mut changed_arguments = valid.clone();
    changed_arguments["events"][2]["notification"]["item"]["arguments"] = json!({"value":8});
    cases.push((changed_arguments, Failure::Lifecycle));
    let mut ordinal = valid.clone(); ordinal["events"][2]["ordinal"] = json!(4);
    cases.push((ordinal, Failure::Lifecycle));
    let mut schema = valid.clone(); schema["schema"] = json!("other");
    cases.push((schema, Failure::Schema));
    let mut incomplete = valid;
    incomplete["events"].as_array_mut().expect("fixture array").pop();
    cases.push((incomplete, Failure::Lifecycle));
    for (document, failure) in cases {
        let error = NativeMcpSingleCallLabelV1::parse(&fixture.source, &fixture.record,
            &must(serde_json::to_vec(&document))).expect_err("refused projection");
        pretty_assertions::assert_eq!(error.failure(), failure);
        pretty_assertions::assert_eq!(error.attempt().decode_attempts(), 1);
    }
}

#[test]
fn parser_failures_report_bounded_actual_attempt_and_keep_native_cancellation_gate() {
    let (mut fixture, document) = prepared();
    let error = NativeMcpSingleCallLabelV1::parse(&fixture.source, &fixture.record, b"{")
        .expect_err("truncated JSON");
    pretty_assertions::assert_eq!(error.failure(), Failure::InvalidWire);
    pretty_assertions::assert_eq!((error.attempt().payload_bytes(), error.attempt().decode_attempts(),
        error.attempt().events_decoded(), error.attempt().events_checked()), (1, 1, 0, 0));
    let too_large = vec![b' '; 64 * 1024 + 1];
    let error = NativeMcpSingleCallLabelV1::parse(&fixture.source, &fixture.record, &too_large)
        .expect_err("bounded input");
    pretty_assertions::assert_eq!(error.failure(), Failure::Capacity);
    pretty_assertions::assert_eq!(error.attempt().decode_attempts(), 0);
    fixture.record.cancel_requested = true;
    let error = NativeMcpSingleCallLabelV1::parse(&fixture.source, &fixture.record,
        &must(serde_json::to_vec(&document))).expect_err("Native cancellation remains refused");
    pretty_assertions::assert_eq!(error.failure(), Failure::Native(TrajectoryHeadErrorV1::IncompleteNative));
    pretty_assertions::assert_eq!(error.attempt().decode_attempts(), 0);
}
