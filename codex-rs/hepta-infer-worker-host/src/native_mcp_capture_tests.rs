use super::*;
use codex_app_server_protocol::ItemCompletedNotification;
use codex_app_server_protocol::ItemStartedNotification;
use codex_app_server_protocol::McpToolCallResult;
use codex_app_server_protocol::McpToolCallStatus;
use codex_app_server_protocol::ThreadItem;
use serde_json::json;

fn scoped_owner() -> NativeTurnObservationOwnerV1 {
    owner(1024 * 1024)
        .with_mcp_scope(NativeMcpCaptureScopeV1 {
            maximum_calls_per_turn: 4,
            maximum_pending_payload_bytes: 64 * 1024,
        })
        .unwrap()
}

fn item(status: McpToolCallStatus) -> ThreadItem {
    ThreadItem::McpToolCall {
        id: "call-a".into(),
        server: "files".into(),
        tool: "read".into(),
        status,
        arguments: json!({"path": "README.md"}),
        app_context: None,
        mcp_app_resource_uri: Some("excluded-app-uri".into()),
        plugin_id: Some("excluded-plugin".into()),
        read_only_hint: Some(true),
        result: Some(Box::new(McpToolCallResult {
            content: vec![
                json!({"type": "text", "text": "visible"}),
                json!({"type": "image", "data": "excluded-image"}),
            ],
            structured_content: Some(json!({"excluded-structured": true})),
            meta: Some(json!({"excluded-meta": true})),
        })),
        error: None,
        duration_ms: Some(10),
    }
}

fn start() -> ServerNotification {
    ServerNotification::ItemStarted(ItemStartedNotification {
        item: item(McpToolCallStatus::InProgress),
        thread_id: "thread-a".into(),
        turn_id: "turn-a".into(),
        started_at_ms: 10,
    })
}

fn complete() -> ServerNotification {
    ServerNotification::ItemCompleted(ItemCompletedNotification {
        item: item(McpToolCallStatus::Completed),
        thread_id: "thread-a".into(),
        turn_id: "turn-a".into(),
        completed_at_ms: 20,
    })
}

fn capture_events(
    owner: &NativeTurnObservationOwnerV1,
    pending: &mut PendingNativeTurn,
    events: Vec<ServerNotification>,
) {
    let mut capture = owner
        .begin_mcp_capture(&pending.binding.intent, &pending.payload)
        .unwrap();
    for event in events {
        capture.observe(&pending.binding, &observed(event));
    }
    pending.mcp = Some(capture);
}

#[test]
fn mcp_scope_is_separate_from_terminal_capture_and_validates_capacity() {
    let original = owner(1024 * 1024);
    let (pending, output) = pending();
    assert!(
        original
            .begin_mcp_capture(&pending.binding.intent, &pending.payload)
            .is_none()
    );
    original
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    assert!(
        original
            .get("message-a")
            .unwrap()
            .unwrap()
            .mcp_observation()
            .is_none()
    );
    for (calls, bytes) in [(0, 1), (65, 1), (1, 0), (1, 2 * 1024 * 1024 + 1)] {
        assert!(
            owner(1024)
                .with_mcp_scope(NativeMcpCaptureScopeV1 {
                    maximum_calls_per_turn: calls,
                    maximum_pending_payload_bytes: bytes,
                })
                .is_err()
        );
    }
}

#[test]
fn paired_visible_fields_publish_only_with_settled_parent_and_own_digest() {
    let owner = scoped_owner();
    let (mut pending, output) = pending();
    let context = Digest32::of_bytes(&pending.payload);
    let expected_request = codex_hepta_codex_adapter::request_digest(&pending.binding.intent);
    capture_events(
        &owner,
        &mut pending,
        vec![start(), start(), complete(), complete()],
    );
    assert!(owner.get("message-a").unwrap().is_none());
    owner
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    let captured = owner.get("message-a").unwrap().unwrap();
    let mcp = captured.mcp_observation().unwrap();
    assert_eq!(
        (
            mcp.parent_turn_digest(),
            mcp.request_context_digest(),
            mcp.call_count()
        ),
        (captured.digest(), context, 1)
    );
    assert_eq!(
        mcp.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let payload: serde_json::Value = serde_json::from_slice(mcp.payload()).unwrap();
    assert_eq!(payload["contextProfile"], "turn_start_request.v1");
    assert_eq!(
        payload["calls"][0]["preAction"]["requestDigest"],
        expected_request.to_string()
    );
    assert_eq!(
        payload["calls"][0]["action"],
        json!({"server": "files", "tool": "read", "argumentsJson": "{\"path\":\"README.md\"}"})
    );
    assert_eq!(
        payload["calls"][0]["outcome"]["resultText"],
        json!(["visible"])
    );
    assert_eq!(payload["calls"][0]["outcome"]["resultFieldsOmitted"], true);
    assert!(!String::from_utf8_lossy(mcp.payload()).contains("excluded-"));
    assert_eq!(owner.mcp_capture_refusals().unwrap(), 0);
}

#[test]
fn different_selected_actions_never_replace_the_original_request_context() {
    let mut values = Vec::new();
    for tool_name in ["read", "search"] {
        let owner = scoped_owner();
        let (mut pending, output) = pending();
        let mut events = vec![start(), complete()];
        for event in &mut events {
            let item = match event {
                ServerNotification::ItemStarted(value) => &mut value.item,
                ServerNotification::ItemCompleted(value) => &mut value.item,
                _ => unreachable!(),
            };
            if let ThreadItem::McpToolCall { tool, .. } = item {
                *tool = tool_name.into();
            }
        }
        capture_events(&owner, &mut pending, events);
        owner
            .publish(&config(), "message-a", pending, &output)
            .unwrap();
        values.push(owner.take("message-a").unwrap().unwrap());
    }
    assert_eq!(values[0].digest(), values[1].digest());
    assert_eq!(values[0].request_payload(), values[1].request_payload());
    let first = values[0].mcp_observation().unwrap();
    let second = values[1].mcp_observation().unwrap();
    assert_eq!(
        first.request_context_digest(),
        second.request_context_digest()
    );
    assert_ne!(first.digest(), second.digest());
}

#[test]
fn missing_changed_and_nonterminal_tool_sequences_refuse_only_the_sidecar() {
    for change in 0..7 {
        let owner = scoped_owner();
        let (mut pending, output) = pending();
        let mut events = vec![start(), complete()];
        match change {
            0 => {
                events.remove(0);
            }
            1 => {
                events.pop();
            }
            2 => {
                let mut changed = start();
                if let ServerNotification::ItemStarted(value) = &mut changed {
                    value.started_at_ms += 1;
                }
                events.insert(1, changed);
            }
            3 => {
                if let ServerNotification::ItemCompleted(value) = &mut events[1]
                    && let ThreadItem::McpToolCall { tool, .. } = &mut value.item
                {
                    *tool = "other".into();
                }
            }
            4 => {
                let mut changed = complete();
                if let ServerNotification::ItemCompleted(value) = &mut changed {
                    value.completed_at_ms += 1;
                }
                events.push(changed);
            }
            5 => {
                if let ServerNotification::ItemCompleted(value) = &mut events[1]
                    && let ThreadItem::McpToolCall { status, .. } = &mut value.item
                {
                    *status = McpToolCallStatus::InProgress;
                }
            }
            _ => {
                if let ServerNotification::ItemCompleted(value) = &mut events[1] {
                    value.completed_at_ms = 9;
                }
            }
        }
        capture_events(&owner, &mut pending, events);
        owner
            .publish(&config(), "message-a", pending, &output)
            .unwrap();
        assert!(
            owner
                .get("message-a")
                .unwrap()
                .unwrap()
                .mcp_observation()
                .is_none()
        );
        assert_eq!(owner.mcp_capture_refusals().unwrap(), 1, "change {change}");
        assert!(output.succeeded());
    }
}

#[test]
fn foreign_turns_are_ignored_but_current_transport_or_request_changes_refuse() {
    for change in 0..5 {
        let owner = scoped_owner();
        let (mut pending, output) = pending();
        let mut capture = owner
            .begin_mcp_capture(&pending.binding.intent, &pending.payload)
            .unwrap();
        let mut foreign = complete();
        if let ServerNotification::ItemCompleted(value) = &mut foreign {
            value.turn_id = "another-turn".into();
        }
        capture.observe(&pending.binding, &observed(foreign));
        let mut binding = pending.binding.clone();
        if change == 4 {
            binding.intent.deadline_ms += 1;
        }
        let event = RemoteAppServerObservedEvent::from_test_event(
            AppServerEvent::ServerNotification(Box::new(start())),
            if change == 1 { 8 } else { 7 },
            Some(
                if change == 2 {
                    "other-version"
                } else {
                    "test-app-server"
                }
                .into(),
            ),
            Some(
                if change == 3 {
                    "/other/home"
                } else {
                    "/home/agent"
                }
                .into(),
            ),
        );
        capture.observe(&binding, &event);
        capture.observe(&pending.binding, &observed(complete()));
        pending.mcp = Some(capture);
        owner
            .publish(&config(), "message-a", pending, &output)
            .unwrap();
        let captured = owner.get("message-a").unwrap().unwrap();
        assert_eq!(captured.mcp_observation().is_some(), change == 0);
    }
}

#[test]
fn pending_call_and_payload_bounds_keep_the_original_turn_result() {
    for change in 0..3 {
        let owner = owner(1024 * 1024)
            .with_mcp_scope(NativeMcpCaptureScopeV1 {
                maximum_calls_per_turn: 1,
                maximum_pending_payload_bytes: if change == 1 { 1 } else { 64 * 1024 },
            })
            .unwrap();
        let (mut pending, output) = pending();
        let mut events = vec![start(), complete()];
        if change == 0 {
            let mut second = start();
            if let ServerNotification::ItemStarted(value) = &mut second
                && let ThreadItem::McpToolCall { id, .. } = &mut value.item
            {
                *id = "call-b".into();
            }
            events.push(second);
        } else if change == 2
            && let ServerNotification::ItemStarted(value) = &mut events[0]
            && let ThreadItem::McpToolCall { arguments, .. } = &mut value.item
        {
            *arguments = json!({"oversize": "x".repeat(18 * 1024)});
        }
        capture_events(&owner, &mut pending, events);
        owner
            .publish(&config(), "message-a", pending, &output)
            .unwrap();
        assert!(
            owner
                .get("message-a")
                .unwrap()
                .unwrap()
                .mcp_observation()
                .is_none()
        );
        assert_eq!(owner.mcp_capture_refusals().unwrap(), 1);
    }
}

#[test]
fn stream_loss_cannot_be_repaired_by_later_matching_completion() {
    let owner = scoped_owner();
    let (mut pending, output) = pending();
    let mut capture = owner
        .begin_mcp_capture(&pending.binding.intent, &pending.payload)
        .unwrap();
    capture.observe(&pending.binding, &observed(start()));
    let lost = RemoteAppServerObservedEvent::from_test_event(
        AppServerEvent::Disconnected {
            message: "lost observation".into(),
        },
        7,
        Some("test-app-server".into()),
        Some("/home/agent".into()),
    );
    capture.observe(&pending.binding, &lost);
    capture.observe(&pending.binding, &observed(complete()));
    pending.mcp = Some(capture);
    owner
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    assert!(
        owner
            .get("message-a")
            .unwrap()
            .unwrap()
            .mcp_observation()
            .is_none()
    );
    assert_eq!(owner.mcp_capture_refusals().unwrap(), 1);
}

#[test]
fn unsuccessful_settlement_never_publishes_paired_mcp_and_take_releases_budget() {
    for change in 0..4 {
        let owner = scoped_owner();
        let (mut pending, mut output) = pending();
        capture_events(&owner, &mut pending, vec![start(), complete()]);
        match change {
            0 => output.status = NativeRunStatus::Failed,
            1 => output.boundary_status = NativeBoundaryStatus::Cancelled,
            2 => {
                output.owner_authority = NativeOwnerAuthority::Lost {
                    reason: "revoked".into(),
                }
            }
            _ => output.stop_reason = Some("settlement rejected".into()),
        }
        owner
            .publish(&config(), "message-a", pending, &output)
            .unwrap();
        assert!(owner.get("message-a").unwrap().is_none());
    }
    let owner = scoped_owner();
    for _ in 0..2 {
        let (mut pending, output) = pending();
        capture_events(&owner, &mut pending, vec![start(), complete()]);
        owner
            .publish(&config(), "message-a", pending, &output)
            .unwrap();
        assert!(
            owner
                .take("message-a")
                .unwrap()
                .unwrap()
                .mcp_observation()
                .is_some()
        );
    }
    assert_eq!(owner.capacity_refusals().unwrap(), 0);
}

#[test]
fn final_owner_budget_can_refuse_mcp_without_refusing_the_terminal_record() {
    let original = owner(1024 * 1024);
    let (pending, output) = pending();
    original
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    let baseline = original.take("message-a").unwrap().unwrap();
    let bytes = baseline.request_payload().len()
        + baseline.terminal_payload().len()
        + baseline.output_payload().len();
    let bounded = owner(bytes)
        .with_mcp_scope(NativeMcpCaptureScopeV1 {
            maximum_calls_per_turn: 1,
            maximum_pending_payload_bytes: 64 * 1024,
        })
        .unwrap();
    let (mut pending, output) = self::pending();
    capture_events(&bounded, &mut pending, vec![start(), complete()]);
    bounded
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    let captured = bounded.take("message-a").unwrap().unwrap();
    assert_eq!(captured.digest(), baseline.digest());
    assert!(captured.mcp_observation().is_none());
    assert_eq!(bounded.capacity_refusals().unwrap(), 0);
    assert_eq!(bounded.mcp_capture_refusals().unwrap(), 1);
}

#[test]
fn shared_pairing_preserves_frozen_native_v1_sidecar_bytes_and_digest() {
    let owner = scoped_owner();
    let (mut pending, output) = pending();
    let source = pending.binding.intent.app_server_binding.clone().unwrap();
    let context_digest = Digest32::of_bytes(&pending.payload);
    let request_digest = codex_hepta_codex_adapter::request_digest(&pending.binding.intent);
    // Frozen V3 wire contract, independent of the newly shared pairing code.
    let selected = json!({
        "source": {
            "sourceAdmissionDigest": source.source_admission_digest.to_string(),
            "agentGeneration": source.agent_generation.get(),
            "sessionId": source.session_id.as_str(),
            "clientUserMessageId": source.client_user_message_id.as_str(),
            "userInputDigest": source.user_input_digest.to_string(),
            "protocolId": source.protocol_id.as_str(),
            "appServerVersion": source.app_server_version,
            "codexHomeDigest": source.codex_home_digest.to_string(),
            "connectionId": source.connection_id,
        },
        "preAction": {
            "requestDigest": request_digest.to_string(), "contextDigest": context_digest.to_string(),
            "threadId": "thread-a", "turnId": "turn-a", "callId": "call-a",
        },
        "startedAtMs": 10,
        "action": {"server":"files","tool":"read","argumentsJson":"{\"path\":\"README.md\"}"},
        "outcome": {"status":"completed","resultPresent":true,"resultText":["visible"],
            "resultFieldsOmitted":true,"error":null,"completedAtMs":20,"durationMs":10},
    });
    let expected = format!("{{\"schemaVersion\":1,\"contextProfile\":\"turn_start_request.v1\",\"calls\":[{selected}]}}").into_bytes();
    capture_events(&owner, &mut pending, vec![start(), complete()]);
    assert!(owner.get("message-a").unwrap().is_none());
    owner
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    let native = owner.get("message-a").unwrap().unwrap();
    let sidecar = native.mcp_observation().unwrap();
    assert_eq!(sidecar.payload(), expected);
    assert_eq!(
        sidecar.digest(),
        Digest32::of_parts(&[
            b"hepta.native.observed-mcp.v1",
            native.digest().as_array(),
            context_digest.as_array(),
            Digest32::of_bytes(&expected).as_array(),
        ])
    );
}
