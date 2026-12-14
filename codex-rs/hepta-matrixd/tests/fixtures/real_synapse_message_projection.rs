use anyhow::Context;
use anyhow::Result;
use anyhow::bail;
use anyhow::ensure;
use codex_hepta_contracts::Sha256Digest;
use matrix_sdk::ruma::events::room::message::MessageType;
use matrix_sdk::ruma::events::room::message::OriginalSyncRoomMessageEvent;
use matrix_sdk::ruma::events::room::message::Relation;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct DecryptedMatrixMessage {
    pub(super) event_id: String,
    pub(super) sender: String,
    pub(super) body: String,
}

/// Display observations for one human client's selected encrypted room.
///
/// The SDK already decrypted these events. Keep every decoded physical event
/// as evidence, while applying only an explicit, same-sender replacement to an
/// observed root. This does not change the agent's inbound admission policy.
#[derive(Clone, Default)]
pub(super) struct DecryptedMatrixTimeline {
    seen: Vec<DecryptedMatrixMessage>,
    raw: Vec<OriginalSyncRoomMessageEvent>,
}

impl DecryptedMatrixTimeline {
    /// Number of decrypted text events, including physical replacement events.
    pub(super) fn observed_text_event_count(&self) -> usize {
        self.raw.len()
    }

    pub(super) fn observe(
        &mut self,
        event: OriginalSyncRoomMessageEvent,
    ) -> Result<Option<DecryptedMatrixMessage>> {
        let MessageType::Text(text) = &event.content.msgtype else {
            return Ok(None);
        };
        let message = DecryptedMatrixMessage {
            event_id: event.event_id.to_string(),
            sender: event.sender.to_string(),
            body: text.body.clone(),
        };
        let duplicate = self
            .raw
            .iter()
            .any(|previous| previous.event_id == event.event_id);
        // Keep facts even when validation below rejects this observation. The
        // displayed messages are changed only after every edit check succeeds.
        self.raw.push(event.clone());
        let (target, new_content_digest) = match &event.content.relates_to {
            Some(Relation::Replacement(replacement)) => (
                Some(replacement.event_id.as_str()),
                Some(Sha256Digest::for_bytes(
                    serde_json::to_vec(&replacement.new_content)?.as_slice(),
                )),
            ),
            _ => (None, None),
        };
        eprintln!(
            "R4_DECRYPTED_MESSAGE event_id={} sender={} body_sha256={:?} replacement_target={target:?} new_content_sha256={new_content_digest:?}",
            event.event_id,
            event.sender,
            Sha256Digest::for_bytes(message.body.as_bytes()),
        );
        ensure!(
            !duplicate,
            "human Matrix SDK repeated a physical message event"
        );

        match &event.content.relates_to {
            Some(Relation::Replacement(replacement)) => {
                let MessageType::Text(new_content) = &replacement.new_content.msgtype else {
                    bail!("agent replacement did not contain text m.new_content");
                };
                ensure!(
                    new_content.body == message.body,
                    "agent replacement fallback differs from m.new_content"
                );
                let root = self
                    .seen
                    .iter_mut()
                    .find(|root| root.event_id == replacement.event_id.as_str())
                    .context("agent replacement did not target an observed root in this room")?;
                ensure!(
                    root.sender == message.sender,
                    "agent replacement sender differs from its observed root"
                );
                root.body = new_content.body.clone();
            }
            Some(relation)
                if relation
                    .rel_type()
                    .is_some_and(|kind| kind.to_string() == "m.replace") =>
            {
                bail!("human Matrix SDK received a malformed replacement relation");
            }
            _ => self.seen.push(message.clone()),
        }
        // Waiters still receive the physical event id of this observation,
        // including an edit. The display assertions use its logical root.
        Ok(Some(message))
    }

    pub(super) fn assert_body_count(&self, body: &str, expected: usize) -> Result<()> {
        let actual = self.seen.iter().filter(|event| event.body == body).count();
        ensure!(
            actual == expected,
            "decrypted body {body:?} appeared {actual} times"
        );
        Ok(())
    }

    pub(super) fn assert_response_not_token_fragmented(
        &self,
        sender: &str,
        final_body: &str,
    ) -> Result<()> {
        let fragments: Vec<_> = self
            .seen
            .iter()
            .filter(|event| {
                event.sender == sender
                    && !event.body.is_empty()
                    && final_body.starts_with(&event.body)
                    && event.body != final_body
            })
            .map(|event| format!("event_id={} body={:?}", event.event_id, event.body))
            .collect();
        if !fragments.is_empty() {
            eprintln!(
                "R4_TOKEN_FRAGMENT sender={sender} final={final_body:?} matches={fragments:?}"
            );
        }
        ensure!(
            fragments.is_empty(),
            "encrypted response {final_body:?} leaked {} token fragments",
            fragments.len()
        );
        Ok(())
    }
}

#[cfg(test)]
#[path = "real_synapse_message_projection_tests.rs"]
mod tests;
