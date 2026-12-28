//! Private source obtained only from the original UserInput record/emit caller.
//! JSON roles, classification metadata, and restored history cannot create it.
use codex_protocol::models::ContentItem;
use codex_protocol::models::ResponseItem;
use serde::Serialize;

use super::MAX_ID_BYTES;
use super::MAX_ITEMS;
use super::MAX_TEXT_BYTES;

#[derive(Serialize)]
pub(super) struct SubmittedUserInput {
    pub(super) thread_id: String,
    pub(super) turn_id: String,
    pub(super) request_item_id: String,
    pub(super) text: Vec<String>,
}

impl SubmittedUserInput {
    pub(super) fn from_submitted(
        thread_id: &str,
        turn_id: &str,
        item: &ResponseItem,
    ) -> Option<Self> {
        if [thread_id, turn_id]
            .iter()
            .any(|id| id.is_empty() || id.len() > MAX_ID_BYTES)
        {
            return None;
        }
        let ResponseItem::Message {
            id: Some(id),
            role,
            content,
            ..
        } = item
        else {
            return None;
        };
        if role != "user"
            || id.is_empty()
            || id.len() > MAX_ID_BYTES
            || content.is_empty()
            || content.len() > MAX_ITEMS
        {
            return None;
        }
        let mut bytes = 0usize;
        for part in content {
            let ContentItem::InputText { text } = part else {
                return None;
            };
            bytes = bytes.checked_add(text.len())?;
            if bytes > MAX_TEXT_BYTES {
                return None;
            }
        }
        Some(Self {
            thread_id: thread_id.to_owned(),
            turn_id: turn_id.to_owned(),
            request_item_id: id.as_str().to_owned(),
            text: content
                .iter()
                .filter_map(|part| match part {
                    ContentItem::InputText { text } => Some(text.clone()),
                    ContentItem::InputImage { .. }
                    | ContentItem::InputAudio { .. }
                    | ContentItem::OutputText { .. } => None,
                })
                .collect(),
        })
    }

    pub(super) fn matches_content(&self, item: &ResponseItem) -> bool {
        let ResponseItem::Message { role, content, .. } = item else {
            return false;
        };
        role == "user" && content.len() == self.text.len()
            && content.iter().zip(&self.text).all(|(part, expected)| {
                matches!(part, ContentItem::InputText { text } if text == expected)
            })
    }

    pub(super) fn matches_encoded_content(&self, item: &serde_json::Value) -> bool {
        item.get("type").and_then(serde_json::Value::as_str) == Some("message")
            && item.get("role").and_then(serde_json::Value::as_str) == Some("user")
            && item
                .get("content")
                .and_then(serde_json::Value::as_array)
                .is_some_and(|parts| {
                    parts.len() == self.text.len()
                        && parts.iter().zip(&self.text).all(|(part, text)| {
                            part.get("type").and_then(serde_json::Value::as_str)
                                == Some("input_text")
                                && part.get("text").and_then(serde_json::Value::as_str)
                                    == Some(text.as_str())
                        })
                })
    }
}
