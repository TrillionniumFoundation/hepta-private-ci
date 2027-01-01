use pretty_assertions::assert_eq;
use serde_json::json;
use tempfile::TempDir;

use crate::model::ConversationPart;
use crate::payload::RawPayloadKind;
use crate::raw_event::RawTraceEventPayload;
use crate::reducer::test_support::ROOT_THREAD_ID;
use crate::reducer::test_support::append_completed_inference;
use crate::reducer::test_support::append_inference_request;
use crate::reducer::test_support::append_inference_start;
use crate::reducer::test_support::create_started_writer;
use crate::reducer::test_support::expect_replay_error;
use crate::reducer::test_support::start_turn;
use crate::reducer::test_support::trace_context;
use crate::replay_bundle;

fn json_call(call_id: &str, arguments: String) -> serde_json::Value {
    json!({
        "type": "function_call",
        "name": "tool",
        "call_id": call_id,
        "arguments": arguments,
    })
}

#[test]
fn same_call_id_rejects_json_difference_beyond_display_summary() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let writer = create_started_writer(&temp)?;
    let prefix = "a".repeat(/*n*/ 300);
    start_turn(&writer, "turn-1")?;
    append_inference_request(
        &writer,
        ROOT_THREAD_ID,
        "turn-1",
        "inference-1",
        vec![json_call("call-1", format!(r#"{{"a":"{prefix}","z":0}}"#))],
    )?;
    start_turn(&writer, "turn-2")?;
    append_inference_request(
        &writer,
        ROOT_THREAD_ID,
        "turn-2",
        "inference-2",
        vec![json_call("call-1", format!(r#"{{"a":"{prefix}","z":1}}"#))],
    )?;
    expect_replay_error(
        &temp,
        "model-visible call id call-1 was reused with different content",
    )
}

#[test]
fn full_snapshot_replaces_json_with_equal_summary_but_different_tail() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let writer = create_started_writer(&temp)?;
    let prefix = "a".repeat(/*n*/ 300);
    for (turn, inference, tail) in [
        ("turn-1", "inference-1", 0),
        ("turn-2", "inference-2", 1),
    ] {
        start_turn(&writer, turn)?;
        append_inference_request(
            &writer,
            ROOT_THREAD_ID,
            turn,
            inference,
            vec![json!({"type": "web_search_call", "a": prefix, "z": tail})],
        )?;
    }
    let rollout = replay_bundle(temp.path())?;
    let first = &rollout.inference_calls["inference-1"].request_item_ids;
    let second = &rollout.inference_calls["inference-2"].request_item_ids;
    assert_ne!(first, second);
    assert_eq!(rollout.conversation_items.len(), 2);
    let (
        ConversationPart::Json {
            summary: first_summary,
            ..
        },
        ConversationPart::Json {
            summary: second_summary,
            ..
        },
    ) = (
        &rollout.conversation_items[&first[0]].body.parts[0],
        &rollout.conversation_items[&second[0]].body.parts[0],
    ) else {
        panic!("expected JSON previews");
    };
    assert_eq!(first_summary, second_summary);
    assert_eq!(
        rollout.threads[ROOT_THREAD_ID].conversation_item_ids,
        vec![first[0].clone(), second[0].clone()],
    );
    Ok(())
}

#[test]
fn json_identity_ignores_payload_ids_formatting_and_skipped_items() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let writer = create_started_writer(&temp)?;
    let prefix = "a".repeat(/*n*/ 300);
    let mut first_item = json_call("call-1", format!(r#"{{"a":"{prefix}","z":0}}"#));
    first_item["internal_chat_message_metadata_passthrough"] = json!({"observer": 1});
    let mut second_item = json_call("call-1", format!(r#"{{ "z": 0, "a": "{prefix}" }}"#));
    second_item["internal_chat_message_metadata_passthrough"] = json!({"observer": 2});
    start_turn(&writer, "turn-1")?;
    let first_payload = writer.write_json_payload(
        RawPayloadKind::InferenceRequest,
        &json!({"input": [{"type": "additional_tools", "tools": []}, first_item]}),
    )?;
    let first_payload_id = first_payload.raw_payload_id.clone();
    append_inference_start(&writer, "inference-1", "turn-1", first_payload)?;
    start_turn(&writer, "turn-2")?;
    let second_payload = writer.write_json_payload(
        RawPayloadKind::InferenceRequest,
        &json!({"input": [second_item]}),
    )?;
    assert_ne!(first_payload_id, second_payload.raw_payload_id);
    append_inference_start(&writer, "inference-2", "turn-2", second_payload)?;
    let rollout = replay_bundle(temp.path())?;
    assert_eq!(
        rollout.inference_calls["inference-1"].request_item_ids,
        rollout.inference_calls["inference-2"].request_item_ids,
    );
    assert_eq!(rollout.conversation_items.len(), 1);
    Ok(())
}

#[test]
fn response_and_compaction_json_sources_reconcile_full_values() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let writer = create_started_writer(&temp)?;
    let output_item = json_call("output-call", r#"{"n":1}"#.to_string());
    let history_item = json_call("history-call", r#"{"n":2}"#.to_string());
    start_turn(&writer, "turn-1")?;
    append_completed_inference(
        &writer,
        ROOT_THREAD_ID,
        "turn-1",
        "inference-1",
        Vec::new(),
        vec![output_item.clone()],
    )?;
    start_turn(&writer, "turn-2")?;
    append_inference_request(
        &writer,
        ROOT_THREAD_ID,
        "turn-2",
        "inference-2",
        vec![output_item.clone()],
    )?;
    let checkpoint = writer.write_json_payload(
        RawPayloadKind::CompactionCheckpoint,
        &json!({
            "input_history": [output_item, history_item],
            "replacement_history": [history_item],
        }),
    )?;
    writer.append_with_context(
        trace_context("turn-2"),
        RawTraceEventPayload::CompactionInstalled {
            compaction_id: "compaction-1".to_string(),
            checkpoint_payload: checkpoint,
        },
    )?;
    start_turn(&writer, "turn-3")?;
    append_inference_request(
        &writer,
        ROOT_THREAD_ID,
        "turn-3",
        "inference-3",
        vec![history_item],
    )?;
    let rollout = replay_bundle(temp.path())?;
    let response = &rollout.inference_calls["inference-1"].response_item_ids;
    assert_eq!(
        *response,
        rollout.inference_calls["inference-2"].request_item_ids,
    );
    let compaction = &rollout.compactions["compaction-1"];
    assert_eq!(compaction.input_item_ids[0], response[0]);
    assert_ne!(
        compaction.input_item_ids[1],
        compaction.replacement_item_ids[0],
    );
    assert_eq!(
        rollout.inference_calls["inference-3"].request_item_ids,
        compaction.replacement_item_ids,
    );
    Ok(())
}
