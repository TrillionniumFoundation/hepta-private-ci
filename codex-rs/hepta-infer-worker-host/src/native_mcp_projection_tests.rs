//! Synthetic opaque-event controls use the explicit app-server test feature.
//! The separate Agentd integration exercises real MCP transport and the driver.
use super::*;
use crate::native_app_server::mcp_projection::PendingMcpProjection;
use codex_app_server_protocol::{ItemCompletedNotification, ItemStartedNotification, McpToolCallProgressNotification,
    McpToolCallResult, McpToolCallStatus, ThreadItem};
use serde_json::json;

fn capacity() -> NativeMcpProjectionCapacityV1 {
    NativeMcpProjectionCapacityV1 { maximum_events: 12, maximum_calls: 4, maximum_payload_bytes: 16 * 1024 }
}
fn mcp_item(id: &str, status: McpToolCallStatus, left: i64) -> ThreadItem {
    let finished = status != McpToolCallStatus::InProgress;
    ThreadItem::McpToolCall {
        id: id.into(), server: "fixture".into(), tool: "visible_add".into(), status,
        arguments: json!({"left":left,"right":2,"_meta":{"public_business_argument":"kept"}}), app_context: None,
        mcp_app_resource_uri: None, plugin_id: None, read_only_hint: Some(true),
        result: finished.then(|| Box::new(McpToolCallResult {
            content: vec![json!({"type":"text","text":"fixture sum","_meta":{"content_block_fixture":"must-not-be-captured-block"}})],
            structured_content: Some(json!({"sum":left+2,"_meta":{"public_business_result":"kept"}})),
            meta: Some(json!({"excluded_fixture_meta":"must-not-be-captured"})),
        })),
        error: None, duration_ms: finished.then_some(2),
    }
}
fn start(id: &str, left: i64) -> RemoteAppServerObservedEvent {
    observed(ServerNotification::ItemStarted(ItemStartedNotification {
        item: mcp_item(id, McpToolCallStatus::InProgress, left), thread_id: "thread-a".into(),
        turn_id: "turn-a".into(), started_at_ms: 1,
    }))
}
fn end(id: &str, status: McpToolCallStatus, left: i64) -> RemoteAppServerObservedEvent {
    observed(ServerNotification::ItemCompleted(ItemCompletedNotification {
        item: mcp_item(id, status, left), thread_id: "thread-a".into(),
        turn_id: "turn-a".into(), completed_at_ms: 3,
    }))
}

#[test]
fn public_mcp_projection_preserves_interleaving_without_protocol_metadata_or_authority() {
    let binding = binding();
    let mut projection = PendingMcpProjection::new(capacity(), &binding);
    for event in [
        start("a", 1), start("b", -1),
        observed(ServerNotification::McpToolCallProgress(McpToolCallProgressNotification {
            thread_id: "thread-a".into(), turn_id: "turn-a".into(), item_id: "b".into(), message: "visible progress".into(),
        })),
        end("b", McpToolCallStatus::Failed, -1), end("a", McpToolCallStatus::Completed, 1),
    ] { projection.observe(&binding, &event); }
    let value = projection.finish(&binding).unwrap();
    assert_eq!((value.event_count(), value.call_count(), value.failed_call_count()), (5, 2, 1));
    let parsed: serde_json::Value = serde_json::from_slice(value.payload()).unwrap();
    let ids = parsed["events"].as_array().unwrap().iter().map(|event| {
        event["notification"]["item"]["id"].as_str()
            .or_else(|| event["notification"]["itemId"].as_str()).unwrap()
    }).collect::<Vec<_>>();
    assert_eq!(ids, vec!["a", "b", "b", "b", "a"]);
    for (i, event) in parsed["events"].as_array().unwrap().iter().enumerate() {
        assert_eq!(event["ordinal"], i);
        assert!(event["notification"]["item"]["result"].get("_meta").is_none());
        assert!(event["notification"]["item"]["result"]["content"][0].get("_meta").is_none());
    }
    assert_eq!(parsed["excluded_result_fields"], json!(["_meta"]));
    assert_eq!(parsed["excluded_content_block_fields"], json!(["_meta"]));
    assert!(parsed.get("excluded").is_none());
    assert_eq!(parsed["events"][0]["notification"]["item"]["arguments"]["_meta"]["public_business_argument"], "kept");
    assert_eq!(parsed["events"][4]["notification"]["item"]["result"]["structuredContent"]["_meta"]["public_business_result"], "kept");
    let text = std::str::from_utf8(value.payload()).unwrap();
    assert!(!text.contains("must-not-be-captured"));
    assert_eq!(value.authority(), codex_hepta_types::AuthorityPosture::DENY_ALL);
}

#[test]
fn public_mcp_projection_refuses_duplicate_reordered_changed_and_missing_call_lifecycles() {
    use NativeMcpProjectionErrorV1 as E;
    let binding = binding();
    let cases = [
        (vec![start("a", 1), start("a", 1)], E::DuplicateCallEvent),
        (vec![end("a", McpToolCallStatus::Completed, 1)], E::MissingStart),
        (vec![start("a", 1), end("a", McpToolCallStatus::Completed, 2)], E::ChangedCall),
        (vec![start("a", 1)], E::MissingCompletion),
        (vec![start("a", 1), end("a", McpToolCallStatus::Completed, 1),
            end("a", McpToolCallStatus::Completed, 1)], E::DuplicateCallEvent),
    ];
    for (events, expected) in cases {
        let mut projection = PendingMcpProjection::new(capacity(), &binding);
        for event in events { projection.observe(&binding, &event); }
        assert_eq!(projection.finish(&binding).unwrap_err(), expected);
    }
}

#[test]
fn public_mcp_projection_checks_real_transport_binding_and_all_capacity_axes() {
    let binding = binding();
    let foreign = RemoteAppServerObservedEvent::from_test_event(
        AppServerEvent::ServerNotification(Box::new(ServerNotification::ItemStarted(ItemStartedNotification {
            item: mcp_item("a", McpToolCallStatus::InProgress, 1), thread_id: "thread-a".into(),
            turn_id: "turn-a".into(), started_at_ms: 1,
        }))), 8, Some("test-app-server".into()), Some("/home/agent".into()),
    );
    let mut wrong = PendingMcpProjection::new(capacity(), &binding);
    wrong.observe(&binding, &foreign);
    assert_eq!(wrong.finish(&binding).unwrap_err(), NativeMcpProjectionErrorV1::TransportBinding);
    for limits in [
        NativeMcpProjectionCapacityV1 { maximum_events: 1, ..capacity() },
        NativeMcpProjectionCapacityV1 { maximum_calls: 1, ..capacity() },
        NativeMcpProjectionCapacityV1 { maximum_payload_bytes: 256, ..capacity() },
    ] {
        let mut projection = PendingMcpProjection::new(limits, &binding);
        for event in [start("a", 1), start("b", 2), end("a", McpToolCallStatus::Completed, 1),
            end("b", McpToolCallStatus::Completed, 2)] { projection.observe(&binding, &event); }
        assert_eq!(projection.finish(&binding).unwrap_err(), NativeMcpProjectionErrorV1::Capacity);
    }
    let mut projection = PendingMcpProjection::new(capacity(), &binding);
    for event in [start("a", 1), end("a", McpToolCallStatus::Completed, 1)] { projection.observe(&binding, &event); }
    let mut replaced = binding.clone();
    replaced.intent.operation_id = StableId::new("replacement").unwrap();
    assert_eq!(projection.finish(&replaced).unwrap_err(), NativeMcpProjectionErrorV1::TransportBinding);
}

#[test]
fn actual_capture_owner_refuses_partial_projection_and_cancelled_turn_without_changing_legacy() {
    let capture = owner(1024 * 1024).with_public_mcp_projection(capacity()).unwrap();
    let (mut incomplete, output) = pending();
    let mut projection = capture.begin_mcp_projection(&incomplete.binding).unwrap();
    projection.observe(&incomplete.binding, &start("a", 1));
    incomplete.mcp_projection = Some(projection);
    capture.publish(&config(), "message-a", incomplete, &output).unwrap();
    assert!(capture.get("message-a").unwrap().is_none());
    assert_eq!(capture.mcp_projection_refusals().unwrap(), 1);
    assert_eq!(capture.last_mcp_projection_refusal().unwrap(),
        Some(("message-a".to_string(), NativeMcpProjectionErrorV1::MissingCompletion)));

    let (mut cancelled, mut output) = pending();
    let mut projection = capture.begin_mcp_projection(&cancelled.binding).unwrap();
    for event in [start("a", 1), end("a", McpToolCallStatus::Completed, 1)] {
        projection.observe(&cancelled.binding, &event);
    }
    cancelled.mcp_projection = Some(projection);
    output.boundary_status = NativeBoundaryStatus::Cancelled;
    capture.publish(&config(), "message-a", cancelled, &output).unwrap();
    assert!(capture.get("message-a").unwrap().is_none());
    assert_eq!(capture.mcp_projection_refusals().unwrap(), 1);

    let old = owner(1024 * 1024);
    let (legacy, output) = pending();
    old.publish(&config(), "message-a", legacy, &output).unwrap();
    let legacy = old.get("message-a").unwrap().unwrap();
    assert!(legacy.mcp_projection().is_none());
    let (mut complete, output) = pending();
    let mut projection = capture.begin_mcp_projection(&complete.binding).unwrap();
    for event in [start("a", 1), end("a", McpToolCallStatus::Completed, 1)] {
        projection.observe(&complete.binding, &event);
    }
    complete.mcp_projection = Some(projection);
    capture.publish(&config(), "message-a", complete, &output).unwrap();
    let new = capture.get("message-a").unwrap().unwrap();
    assert_ne!(new.digest(), legacy.digest());
    assert_eq!(new.request_payload(), legacy.request_payload());
    assert_eq!(new.terminal_payload(), legacy.terminal_payload());
    assert_eq!(new.output_payload(), legacy.output_payload());
    assert_eq!(new.mcp_projection().unwrap().call_count(), 1);
}
