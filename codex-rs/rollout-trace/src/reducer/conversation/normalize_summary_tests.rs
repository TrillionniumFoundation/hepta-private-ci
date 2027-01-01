use pretty_assertions::assert_eq;
use serde_json::json;
use tempfile::TempDir;

use crate::model::ConversationBody;
use crate::model::ConversationPart;
use crate::payload::RawPayloadKind;
use crate::reducer::test_support::append_inference_start;
use crate::reducer::test_support::create_started_writer;
use crate::reducer::test_support::start_turn;
use crate::replay_bundle;

#[test]
fn json_summary_replay_truncates_at_utf8_boundaries() -> anyhow::Result<()> {
    let cases = [
        (
            format!("a{}", "é".repeat(130)),
            format!("{{\"x\":\"a{}...", "é".repeat(116)),
        ),
        (
            format!("a{}", "界".repeat(100)),
            format!("{{\"x\":\"a{}...", "界".repeat(77)),
        ),
        (
            format!("a{}", "😀".repeat(70)),
            format!("{{\"x\":\"a{}...", "😀".repeat(58)),
        ),
    ];
    for (input, expected_summary) in cases {
        let temp = TempDir::new()?;
        let writer = create_started_writer(&temp)?;
        start_turn(&writer, "turn-1")?;
        let request = writer.write_json_payload(
            RawPayloadKind::InferenceRequest,
            &json!({
                "input": [{
                    "type": "function_call",
                    "name": "tool",
                    "call_id": "call-1",
                    "arguments": {"x": input},
                }]
            }),
        )?;
        let raw_payload_id = request.raw_payload_id.clone();
        append_inference_start(&writer, "inference-1", "turn-1", request)?;

        let rollout = replay_bundle(temp.path())?;
        let ids = &rollout.inference_calls["inference-1"].request_item_ids;
        assert_eq!(ids.len(), 1);
        assert_eq!(
            rollout.conversation_items[&ids[0]].body,
            ConversationBody {
                parts: vec![ConversationPart::Json {
                    summary: expected_summary,
                    raw_payload_id,
                }],
            },
        );
    }
    Ok(())
}

#[test]
fn json_summary_replay_preserves_ascii_limit_and_short_values() -> anyhow::Result<()> {
    let cases = [
        ("short".to_string(), "{\"x\":\"short\"}".to_string()),
        ("a".repeat(232), format!("{{\"x\":\"{}\"}}", "a".repeat(232))),
        ("a".repeat(233), format!("{{\"x\":\"{}\"...", "a".repeat(233))),
    ];
    for (input, expected_summary) in cases {
        let temp = TempDir::new()?;
        let writer = create_started_writer(&temp)?;
        start_turn(&writer, "turn-1")?;
        let request = writer.write_json_payload(
            RawPayloadKind::InferenceRequest,
            &json!({
                "input": [{
                    "type": "function_call",
                    "name": "tool",
                    "call_id": "call-1",
                    "arguments": {"x": input},
                }]
            }),
        )?;
        let raw_payload_id = request.raw_payload_id.clone();
        append_inference_start(&writer, "inference-1", "turn-1", request)?;

        let rollout = replay_bundle(temp.path())?;
        let ids = &rollout.inference_calls["inference-1"].request_item_ids;
        assert_eq!(ids.len(), 1);
        assert_eq!(
            rollout.conversation_items[&ids[0]].body,
            ConversationBody {
                parts: vec![ConversationPart::Json {
                    summary: expected_summary,
                    raw_payload_id,
                }],
            },
        );
    }
    Ok(())
}
