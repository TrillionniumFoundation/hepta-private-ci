use anyhow::Context;
use anyhow::Result;
use matrix_sdk::ruma::events::room::message::OriginalSyncRoomMessageEvent;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

use super::DecryptedMatrixMessage;
use super::DecryptedMatrixTimeline;

const AGENT: &str = "@hepta-agent-b:localhost";
const ROOT: &str = "$root:localhost";
const FINAL: &str = "agent-b-authority-probe";
const PREFIX: &str = "agent-b-authority-pr";

fn event(event_id: &str, sender: &str, content: Value) -> Result<OriginalSyncRoomMessageEvent> {
    Ok(serde_json::from_value(json!({
        "type": "m.room.message",
        "event_id": event_id,
        "sender": sender,
        "origin_server_ts": 1,
        "content": content,
    }))?)
}

fn plain(body: &str) -> Value {
    json!({"msgtype": "m.text", "body": body})
}

fn replacement(target: &str, body: &str) -> Value {
    json!({
        "msgtype": "m.text",
        "body": body,
        "m.new_content": {"msgtype": "m.text", "body": body},
        "m.relates_to": {"rel_type": "m.replace", "event_id": target},
    })
}

fn prefix_timeline() -> Result<DecryptedMatrixTimeline> {
    let mut timeline = DecryptedMatrixTimeline::default();
    timeline.observe(event(ROOT, AGENT, plain(PREFIX))?)?;
    Ok(timeline)
}

#[test]
fn same_sender_replacements_render_one_message_and_retain_physical_events() -> Result<()> {
    let mut timeline = prefix_timeline()?;
    assert!(
        timeline
            .assert_response_not_token_fragmented(AGENT, FINAL)
            .is_err()
    );
    timeline.observe(event(
        "$intermediate:localhost",
        AGENT,
        replacement(ROOT, "agent-b-authority-pro"),
    )?)?;
    assert!(
        timeline
            .assert_response_not_token_fragmented(AGENT, FINAL)
            .is_err()
    );

    let final_event = timeline
        .observe(event("$final:localhost", AGENT, replacement(ROOT, FINAL))?)?
        .context("expected physical final message")?;
    assert_eq!(final_event.event_id, "$final:localhost");
    assert_eq!(final_event.body, FINAL);
    assert_eq!(
        timeline.seen,
        vec![DecryptedMatrixMessage {
            event_id: ROOT.to_string(),
            sender: AGENT.to_string(),
            body: FINAL.to_string(),
        }]
    );
    timeline.assert_body_count(FINAL, /*expected*/ 1)?;
    timeline.assert_response_not_token_fragmented(AGENT, FINAL)?;
    assert_eq!(timeline.observed_text_event_count(), 3);
    assert_eq!(
        serde_json::to_value(&timeline.raw[0].content)?["body"],
        PREFIX
    );
    assert_eq!(
        serde_json::to_value(&timeline.raw[2].content)?["m.relates_to"]["event_id"],
        ROOT
    );
    assert_eq!(
        serde_json::to_value(&timeline.raw[2].content)?["m.new_content"]["body"],
        FINAL
    );

    let displayed = timeline.seen.clone();
    assert!(
        timeline
            .observe(event(
                "$edit-of-edit:localhost",
                AGENT,
                replacement("$final:localhost", FINAL),
            )?)
            .is_err()
    );
    assert_eq!(timeline.seen, displayed);
    assert_eq!(timeline.observed_text_event_count(), 4);
    Ok(())
}

#[test]
fn unrelated_full_messages_do_not_hide_fragments_or_duplicate_replies() -> Result<()> {
    let mut timeline = prefix_timeline()?;
    timeline.observe(event("$independent:localhost", AGENT, plain(FINAL))?)?;
    timeline.assert_body_count(FINAL, /*expected*/ 1)?;
    assert!(
        timeline
            .assert_response_not_token_fragmented(AGENT, FINAL)
            .is_err()
    );
    assert_eq!(timeline.seen[0].body, PREFIX);
    timeline.observe(event("$duplicate-body:localhost", AGENT, plain(FINAL))?)?;
    assert!(timeline.assert_body_count(FINAL, /*expected*/ 1).is_err());
    assert!(
        timeline
            .assert_response_not_token_fragmented(AGENT, FINAL)
            .is_err()
    );
    assert_eq!(timeline.seen.len(), 3);
    assert_eq!(timeline.raw.len(), 3);
    Ok(())
}

#[test]
fn foreign_sender_and_unknown_root_edits_never_mutate_displayed_messages() -> Result<()> {
    let baseline = prefix_timeline()?;
    for (sender, target) in [("@other:localhost", ROOT), (AGENT, "$missing:localhost")] {
        let mut timeline = baseline.clone();
        assert!(
            timeline
                .observe(event(
                    "$rejected:localhost",
                    sender,
                    replacement(target, FINAL)
                )?)
                .is_err()
        );
        assert_eq!(timeline.seen, baseline.seen);
        assert_eq!(timeline.raw.len(), 2);
        assert!(
            timeline
                .assert_response_not_token_fragmented(AGENT, FINAL)
                .is_err()
        );
    }
    Ok(())
}

#[test]
fn malformed_or_inconsistent_replacements_never_erase_the_original_fragment() -> Result<()> {
    let baseline = prefix_timeline()?;
    let mut missing_new_content = replacement(ROOT, FINAL);
    missing_new_content
        .as_object_mut()
        .context("content object")?
        .remove("m.new_content");
    let mut mismatched_body = replacement(ROOT, FINAL);
    mismatched_body["m.new_content"]["body"] = json!("different");
    let mut wrong_message_type = replacement(ROOT, FINAL);
    wrong_message_type["m.new_content"]["msgtype"] = json!("m.notice");
    let mut missing_target = replacement(ROOT, FINAL);
    missing_target["m.relates_to"]
        .as_object_mut()
        .context("relation object")?
        .remove("event_id");
    for content in [
        missing_new_content,
        mismatched_body,
        wrong_message_type,
        missing_target,
    ] {
        let mut timeline = baseline.clone();
        let result =
            event("$malformed:localhost", AGENT, content).and_then(|event| timeline.observe(event));
        assert!(result.is_err());
        assert_eq!(timeline.seen, baseline.seen);
        assert!(
            timeline
                .assert_response_not_token_fragmented(AGENT, FINAL)
                .is_err()
        );
    }
    Ok(())
}

#[test]
fn separate_room_observers_cannot_rewrite_each_others_roots() -> Result<()> {
    let first_room = prefix_timeline()?;
    let mut second_room = DecryptedMatrixTimeline::default();
    assert!(
        second_room
            .observe(event(
                "$other-room:localhost",
                AGENT,
                replacement(ROOT, FINAL)
            )?)
            .is_err()
    );
    assert_eq!(first_room.seen.len(), 1);
    assert_eq!(first_room.seen[0].body, PREFIX);
    assert!(second_room.seen.is_empty());
    assert_eq!(second_room.raw.len(), 1);
    assert!(
        second_room
            .assert_body_count(FINAL, /*expected*/ 1)
            .is_err()
    );
    Ok(())
}

#[test]
fn nonreplacement_relations_and_repeated_physical_ids_cannot_discard_fragments() -> Result<()> {
    let mut timeline = prefix_timeline()?;
    let mut reference = plain(FINAL);
    reference["m.relates_to"] = json!({"rel_type": "m.reference", "event_id": ROOT});
    timeline.observe(event("$reference:localhost", AGENT, reference)?)?;
    assert_eq!(timeline.seen.len(), 2);
    assert_eq!(timeline.seen[0].body, PREFIX);
    assert!(
        timeline
            .assert_response_not_token_fragmented(AGENT, FINAL)
            .is_err()
    );
    let displayed = timeline.seen.clone();
    assert!(timeline.observe(event(ROOT, AGENT, plain(FINAL))?).is_err());
    assert_eq!(timeline.seen, displayed);
    assert_eq!(timeline.raw.len(), 3);
    Ok(())
}
