use codex_app_server_protocol::ItemCompletedNotification;
use codex_app_server_protocol::McpToolCallError;
use codex_app_server_protocol::McpToolCallResult;
use serde_json::json;

use super::*;
use crate::tests::product_intent;

fn context(intent: &CodexOperationIntent) -> McpPreActionContextRefV1 {
    McpPreActionContextRefV1 {
        request_digest: request_digest(intent),
        thread_id: intent.thread_id.clone(),
        turn_id: StableId::new("turn:test").unwrap(),
        call_id: StableId::new("call:test").unwrap(),
        context_digest: Digest32::of_bytes(b"owner-retained-pre-action-context"),
    }
}

fn completion() -> ItemCompletedNotification {
    ItemCompletedNotification {
        item: ThreadItem::McpToolCall {
            id: "call:test".into(),
            server: "files".into(),
            tool: "read".into(),
            status: McpToolCallStatus::Completed,
            arguments: json!({"path": "README.md"}),
            app_context: None,
            mcp_app_resource_uri: Some("excluded-app-uri".into()),
            plugin_id: Some("excluded-plugin".into()),
            read_only_hint: Some(true),
            result: Some(Box::new(McpToolCallResult {
                content: vec![
                    json!({"type": "text", "text": "visible", "annotations": {}}),
                    json!({"type": "image", "data": "excluded-image"}),
                ],
                structured_content: Some(json!({"excluded-structured": true})),
                meta: Some(json!({"excluded-meta": true})),
            })),
            error: None,
            duration_ms: Some(5),
        },
        thread_id: "thread:test".into(),
        turn_id: "turn:test".into(),
        completed_at_ms: 100,
    }
}

fn observed(completion: ItemCompletedNotification) -> RemoteAppServerObservedEvent {
    RemoteAppServerObservedEvent::from_test_event(
        AppServerEvent::ServerNotification(Box::new(ServerNotification::ItemCompleted(completion))),
        17,
        Some("1.2.3".into()),
        Some("/tmp/hepta-agent-home".into()),
    )
}

#[test]
fn projection_keeps_only_visible_fields_and_retains_exact_source_and_context() {
    let intent = product_intent();
    let pre_action = context(&intent);
    let expected = ObservedMcpCompletionV1 {
        source: intent.app_server_binding.clone().unwrap(),
        pre_action: pre_action.clone(),
        action: VisibleMcpActionV1 {
            server: "files".into(),
            tool: "read".into(),
            arguments_json: "{\"path\":\"README.md\"}".into(),
        },
        outcome: VisibleMcpOutcomeV1 {
            status: McpToolCallStatus::Completed,
            result_present: true,
            result_text: vec!["visible".into()],
            result_fields_omitted: true,
            error: None,
            completed_at_ms: 100,
            duration_ms: Some(5),
        },
    };
    let actual = project_observed_mcp_completion_v1(&intent, &pre_action, &observed(completion()))
        .unwrap()
        .unwrap();
    assert_eq!(actual, expected);
    assert_eq!(actual.authority(), AuthorityPosture::DENY_ALL);
}

#[test]
fn action_and_result_changes_never_change_the_pre_action_reference() {
    let intent = product_intent();
    let pre_action = context(&intent);
    let mut event = completion();
    if let ThreadItem::McpToolCall {
        tool,
        arguments,
        result,
        ..
    } = &mut event.item
    {
        *tool = "other-action".into();
        *arguments = json!({"different": "observed arguments"});
        result.as_mut().unwrap().content =
            vec![json!({"type": "text", "text": "different result"})];
    }
    let actual = project_observed_mcp_completion_v1(&intent, &pre_action, &observed(event))
        .unwrap()
        .unwrap();
    assert_eq!(actual.pre_action(), &pre_action);
    assert_eq!(actual.action().tool, "other-action");
    assert_eq!(actual.outcome().result_text, vec!["different result"]);
}

#[test]
fn mismatched_transport_is_rejected_before_projection() {
    let intent = product_intent();
    let event = observed(completion());
    for (connection, version, home, field) in [
        (
            18,
            Some("1.2.3"),
            Some("/tmp/hepta-agent-home"),
            "connection",
        ),
        (
            17,
            Some("other"),
            Some("/tmp/hepta-agent-home"),
            "app server version",
        ),
        (
            17,
            None,
            Some("/tmp/hepta-agent-home"),
            "app server version",
        ),
        (17, Some("1.2.3"), Some("/other-home"), "codex home"),
        (17, Some("1.2.3"), None, "codex home"),
    ] {
        let wrong = RemoteAppServerObservedEvent::from_test_event(
            event.event().clone(),
            connection,
            version.map(str::to_owned),
            home.map(str::to_owned),
        );
        assert_eq!(
            project_observed_mcp_completion_v1(&intent, &context(&intent), &wrong),
            Err(Error::CorrelationMismatch(field))
        );
    }
}

#[test]
fn context_reference_must_match_the_supplied_request_binding() {
    let intent = product_intent();
    let pre_action = context(&intent);
    let event = observed(completion());
    for changed_field in ["source", "generation"] {
        let mut changed = intent.clone();
        let binding = changed.app_server_binding.as_mut().unwrap();
        if changed_field == "source" {
            binding.source_admission_digest = Digest32::of_bytes(b"other admission");
        } else {
            binding.agent_generation = codex_hepta_types::Generation::new(8).unwrap();
        }
        assert_eq!(
            project_observed_mcp_completion_v1(&changed, &pre_action, &event),
            Err(Error::CorrelationMismatch("pre-action request"))
        );
    }
    let mut changed = intent;
    changed.app_server_binding.as_mut().unwrap().protocol_id =
        StableId::new("other.protocol").unwrap();
    assert_eq!(
        project_observed_mcp_completion_v1(&changed, &pre_action, &event),
        Err(Error::UnsupportedProtocol)
    );
    changed.app_server_binding = None;
    assert_eq!(
        project_observed_mcp_completion_v1(&changed, &pre_action, &event),
        Err(Error::ProductBindingRequired)
    );
}

#[test]
fn thread_turn_call_and_pre_action_reference_are_required() {
    let intent = product_intent();
    for field in ["thread", "turn", "mcp call"] {
        let mut event = completion();
        match field {
            "thread" => event.thread_id = "other".into(),
            "turn" => event.turn_id = "other".into(),
            _ => {
                if let ThreadItem::McpToolCall { id, .. } = &mut event.item {
                    *id = "other".into();
                }
            }
        }
        assert_eq!(
            project_observed_mcp_completion_v1(&intent, &context(&intent), &observed(event)),
            Err(Error::CorrelationMismatch(field))
        );
    }
    let mut missing = context(&intent);
    missing.context_digest = Digest32::from_array([0; 32]);
    assert_eq!(
        project_observed_mcp_completion_v1(&intent, &missing, &observed(completion())),
        Err(Error::EmptyDigest("pre-action context"))
    );
}

#[test]
fn unrelated_items_and_turn_terminality_do_not_become_tool_completions() {
    let intent = product_intent();
    let mut event = completion();
    event.item = ThreadItem::Reasoning {
        id: "ignored".into(),
        summary: Vec::new(),
        content: Vec::new(),
    };
    assert_eq!(
        project_observed_mcp_completion_v1(&intent, &context(&intent), &observed(event)),
        Ok(None)
    );
    let terminal = crate::tests::terminal(codex_app_server_protocol::TurnStatus::Completed);
    assert_eq!(
        project_observed_mcp_completion_v1(&intent, &context(&intent), &terminal),
        Ok(None)
    );
}

#[test]
fn nonterminal_status_is_rejected_and_failure_is_retained_without_a_reward() {
    let intent = product_intent();
    let mut event = completion();
    if let ThreadItem::McpToolCall { status, .. } = &mut event.item {
        *status = McpToolCallStatus::InProgress;
    }
    assert_eq!(
        project_observed_mcp_completion_v1(&intent, &context(&intent), &observed(event.clone())),
        Err(Error::NonTerminalObservation)
    );
    if let ThreadItem::McpToolCall {
        status,
        result,
        error,
        ..
    } = &mut event.item
    {
        *status = McpToolCallStatus::Failed;
        *result = None;
        *error = Some(McpToolCallError {
            message: "tool failed".into(),
        });
    }
    let actual = project_observed_mcp_completion_v1(&intent, &context(&intent), &observed(event))
        .unwrap()
        .unwrap();
    assert_eq!(
        actual.outcome(),
        &VisibleMcpOutcomeV1 {
            status: McpToolCallStatus::Failed,
            result_present: false,
            result_text: Vec::new(),
            result_fields_omitted: false,
            error: Some("tool failed".into()),
            completed_at_ms: 100,
            duration_ms: Some(5),
        }
    );
}

#[test]
fn selected_field_bounds_reject_oversize_and_malformed_payloads() {
    let intent = product_intent();
    for (case, field) in [
        ("name", "mcp name"),
        ("control", "mcp name"),
        ("arguments", "mcp arguments length"),
        ("text", "mcp result text length"),
        ("blocks", "mcp result block count"),
        ("malformed", "mcp text block"),
        ("error", "mcp error length"),
        ("time", "mcp time"),
    ] {
        let mut event = completion();
        if let ThreadItem::McpToolCall {
            server,
            tool,
            arguments,
            result,
            error,
            duration_ms,
            ..
        } = &mut event.item
        {
            match case {
                "name" => *server = "x".repeat(MAX_NAME_BYTES + 1),
                "control" => *tool = "bad\nname".into(),
                "arguments" => *arguments = json!("\n".repeat(MAX_ARGUMENT_BYTES / 2)),
                "text" => {
                    result.as_mut().unwrap().content = vec![
                        json!({"type": "text", "text": "a".repeat(MAX_RESULT_TEXT_BYTES)}),
                        json!({"type": "text", "text": "é"}),
                    ]
                }
                "blocks" => {
                    result.as_mut().unwrap().content =
                        vec![json!({"type": "image"}); MAX_RESULT_BLOCKS + 1]
                }
                "malformed" => {
                    result.as_mut().unwrap().content = vec![json!({"type": "text", "text": 42})]
                }
                "error" => {
                    *error = Some(McpToolCallError {
                        message: "x".repeat(MAX_ERROR_BYTES + 1),
                    })
                }
                "time" => *duration_ms = Some(-1),
                _ => unreachable!(),
            }
        }
        assert_eq!(
            project_observed_mcp_completion_v1(&intent, &context(&intent), &observed(event)),
            Err(Error::InvalidObservationIdentity(field)),
            "{case}"
        );
    }
}

#[test]
fn exact_encoded_argument_and_utf8_text_limits_are_accepted_without_truncation() {
    let intent = product_intent();
    let mut event = completion();
    let text = "é".repeat(MAX_RESULT_TEXT_BYTES / 2);
    if let ThreadItem::McpToolCall {
        arguments, result, ..
    } = &mut event.item
    {
        *arguments = json!("x".repeat(MAX_ARGUMENT_BYTES - 2));
        *result = Some(Box::new(McpToolCallResult {
            content: vec![json!({"type": "text", "text": text})],
            structured_content: None,
            meta: None,
        }));
    }
    let actual = project_observed_mcp_completion_v1(&intent, &context(&intent), &observed(event))
        .unwrap()
        .unwrap();
    assert_eq!(actual.action().arguments_json.len(), MAX_ARGUMENT_BYTES);
    assert_eq!(actual.outcome().result_text, vec![text]);
    assert!(!actual.outcome().result_fields_omitted);
}
