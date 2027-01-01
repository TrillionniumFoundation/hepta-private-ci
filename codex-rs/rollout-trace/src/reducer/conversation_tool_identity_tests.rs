use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use tempfile::TempDir;

use crate::model::ToolCallKind;
use crate::payload::RawPayloadKind;
use crate::raw_event::RawToolCallRequester;
use crate::raw_event::RawTraceEventPayload;
use crate::reducer::test_support::ROOT_THREAD_ID;
use crate::reducer::test_support::append_inference_request;
use crate::reducer::test_support::create_started_writer;
use crate::reducer::test_support::expect_replay_error;
use crate::reducer::test_support::generic_summary;
use crate::reducer::test_support::start_turn;
use crate::reducer::test_support::trace_context;
use crate::replay_bundle;

fn call_item(item_type: &str, name: &str, namespace: Option<&str>) -> Value {
    let mut item = json!({
        "type": item_type,
        "name": name,
        "call_id": "call-1",
    });
    match item_type {
        "function_call" => item["arguments"] = json!(r#"{"value":1}"#),
        "custom_tool_call" => item["input"] = json!("unchanged input"),
        _ => panic!("unsupported test item type"),
    }
    if let Some(namespace) = namespace {
        item["namespace"] = json!(namespace);
    }
    item
}

#[test]
fn function_callee_change_is_rejected_after_tool_graph_linking() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let writer = create_started_writer(&temp)?;
    start_turn(&writer, "turn-1")?;
    append_inference_request(
        &writer,
        ROOT_THREAD_ID,
        "turn-1",
        "inference-1",
        vec![call_item("function_call", "first_tool", None)],
    )?;
    let invocation = writer.write_json_payload(
        RawPayloadKind::ToolInvocation,
        &json!({
            "tool_name": "first_tool",
            "tool_namespace": "functions",
            "payload": {"type": "function", "arguments": r#"{"value":1}"#},
        }),
    )?;
    writer.append_with_context(
        trace_context("turn-1"),
        RawTraceEventPayload::ToolCallStarted {
            tool_call_id: "tool-1".to_string(),
            model_visible_call_id: Some("call-1".to_string()),
            code_mode_runtime_tool_id: None,
            requester: RawToolCallRequester::Model,
            kind: ToolCallKind::Other {
                name: "first_tool".to_string(),
            },
            summary: generic_summary("first_tool"),
            invocation_payload: Some(invocation),
        },
    )?;
    let linked = replay_bundle(temp.path())?;
    assert_eq!(
        linked.tool_calls["tool-1"].model_visible_call_item_ids,
        linked.inference_calls["inference-1"].request_item_ids,
    );
    start_turn(&writer, "turn-2")?;
    append_inference_request(
        &writer,
        ROOT_THREAD_ID,
        "turn-2",
        "inference-2",
        vec![call_item("function_call", "second_tool", None)],
    )?;
    expect_replay_error(
        &temp,
        "model-visible call id call-1 was reused with different content",
    )
}

#[test]
fn custom_callee_change_is_rejected_with_equal_text_body() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let writer = create_started_writer(&temp)?;
    for (turn, inference, name) in [
        ("turn-1", "inference-1", "first_custom"),
        ("turn-2", "inference-2", "second_custom"),
    ] {
        start_turn(&writer, turn)?;
        append_inference_request(
            &writer,
            ROOT_THREAD_ID,
            turn,
            inference,
            vec![call_item("custom_tool_call", name, None)],
        )?;
    }
    expect_replay_error(
        &temp,
        "model-visible call id call-1 was reused with different content",
    )
}

#[test]
fn explicit_callee_namespace_change_is_rejected() -> anyhow::Result<()> {
    for item_type in ["function_call", "custom_tool_call"] {
        let temp = TempDir::new()?;
        let writer = create_started_writer(&temp)?;
        for (turn, inference, namespace) in [
            ("turn-1", "inference-1", "namespace_a"),
            ("turn-2", "inference-2", "namespace_b"),
        ] {
            start_turn(&writer, turn)?;
            append_inference_request(
                &writer,
                ROOT_THREAD_ID,
                turn,
                inference,
                vec![call_item(item_type, "same_tool", Some(namespace))],
            )?;
        }
        expect_replay_error(
            &temp,
            "model-visible call id call-1 was reused with different content",
        )?;
    }
    Ok(())
}

#[test]
fn router_default_namespace_aliases_keep_one_item_identity() -> anyhow::Result<()> {
    for item_type in ["function_call", "custom_tool_call"] {
        let temp = TempDir::new()?;
        let writer = create_started_writer(&temp)?;
        for (turn, inference, namespace) in [
            ("turn-1", "inference-1", None),
            ("turn-2", "inference-2", Some("")),
            ("turn-3", "inference-3", Some("functions")),
        ] {
            start_turn(&writer, turn)?;
            append_inference_request(
                &writer,
                ROOT_THREAD_ID,
                turn,
                inference,
                vec![call_item(item_type, "same_tool", namespace)],
            )?;
        }
        let rollout = replay_bundle(temp.path())?;
        assert_eq!(rollout.conversation_items.len(), 1);
        let expected = &rollout.inference_calls["inference-1"].request_item_ids;
        assert_eq!(
            *expected,
            rollout.inference_calls["inference-2"].request_item_ids,
        );
        assert_eq!(
            *expected,
            rollout.inference_calls["inference-3"].request_item_ids,
        );
    }
    Ok(())
}
