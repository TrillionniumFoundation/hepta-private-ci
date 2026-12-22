//! Bounded assembly of streamed and completed agent messages. A completion is
//! authoritative for its item; receiving it without deltas is a valid stream.

use codex_app_server_protocol::ServerNotification;
use codex_app_server_protocol::ThreadItem;

use super::MAX_OUTPUT_BYTES;
use super::NativeRunOutput;

const MAX_OUTPUT_ITEMS: usize = 1024;
const MAX_OUTPUT_ID_BYTES: usize = 64 * 1024;

#[derive(Clone, Default)]
pub(super) struct AgentOutput {
    items: Vec<OutputItem>,
    id_bytes: usize,
}

#[derive(Clone)]
struct OutputItem {
    id: String,
    bytes: usize,
    completed: bool,
}

enum Update {
    Started,
    Delta,
    Completed,
}

impl AgentOutput {
    pub(super) fn observe(
        &mut self,
        output: &mut NativeRunOutput,
        notification: &ServerNotification,
    ) -> Result<(), String> {
        let (id, text, update) = match notification {
            ServerNotification::ItemStarted(started)
                if started.thread_id == output.thread_id && started.turn_id == output.turn_id =>
            {
                let ThreadItem::AgentMessage { id, text, .. } = &started.item else {
                    return Ok(());
                };
                (id, text, Update::Started)
            }
            ServerNotification::AgentMessageDelta(delta)
                if delta.thread_id == output.thread_id && delta.turn_id == output.turn_id =>
            {
                (&delta.item_id, &delta.delta, Update::Delta)
            }
            ServerNotification::ItemCompleted(completed)
                if completed.thread_id == output.thread_id
                    && completed.turn_id == output.turn_id =>
            {
                let ThreadItem::AgentMessage { id, text, .. } = &completed.item else {
                    return Ok(());
                };
                (id, text, Update::Completed)
            }
            _ => return Ok(()),
        };
        self.apply_message(output, id, text, update)
    }

    /// Merge a summary only after its exact terminal witness has been verified.
    /// A partial summary keeps earlier messages; a rejected item changes neither
    /// the retained message state nor visible output.
    pub(super) fn complete_turn(
        &mut self,
        items: &[ThreadItem],
        output: &mut NativeRunOutput,
    ) -> Result<(), String> {
        let mut next = self.clone();
        let mut next_output = output.clone();
        for item in items {
            if let ThreadItem::AgentMessage { id, text, .. } = item {
                next.apply_message(&mut next_output, id, text, Update::Completed)?;
            }
        }
        *self = next;
        output.output = next_output.output;
        Ok(())
    }

    fn apply_message(
        &mut self,
        output: &mut NativeRunOutput,
        id: &str,
        text: &str,
        update: Update,
    ) -> Result<(), String> {
        let index = self.items.iter().position(|item| item.id == id);
        let start: usize = self.items[..index.unwrap_or(self.items.len())]
            .iter()
            .map(|item| item.bytes)
            .sum();
        let previous = index.map(|index| &self.items[index]);
        let old_bytes = previous.map_or(/*default*/ 0, |item| item.bytes);
        let end = start + old_bytes;
        if previous.is_some_and(|item| item.completed) {
            return match update {
                Update::Started => Ok(()),
                Update::Completed if output.output.get(start..end) == Some(text) => Ok(()),
                Update::Completed => Err("completed agent message changed".to_string()),
                Update::Delta => Err("agent message delta followed completion".to_string()),
            };
        }
        if previous.is_some() && matches!(update, Update::Started) {
            return Ok(());
        }
        let new_bytes = match update {
            Update::Started => Some(text.len()),
            Update::Delta => old_bytes.checked_add(text.len()),
            Update::Completed => Some(text.len()),
        }
        .ok_or_else(|| "output byte limit exceeded".to_string())?;
        if new_bytes > MAX_OUTPUT_BYTES.saturating_sub(output.output.len() - old_bytes) {
            return Err("output byte limit exceeded".to_string());
        }
        if index.is_none()
            && (self.items.len() >= MAX_OUTPUT_ITEMS
                || id.len() > MAX_OUTPUT_ID_BYTES.saturating_sub(self.id_bytes))
        {
            return Err("output item metadata limit exceeded".to_string());
        }
        match update {
            Update::Delta => output.output.insert_str(end, text),
            Update::Started | Update::Completed => output.output.replace_range(start..end, text),
        }
        let completed = matches!(update, Update::Completed);
        if let Some(index) = index {
            self.items[index].bytes = new_bytes;
            self.items[index].completed = completed;
        } else {
            self.items.push(OutputItem {
                id: id.to_string(),
                bytes: new_bytes,
                completed,
            });
            self.id_bytes += id.len();
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "native_agent_output_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "native_complete_output_tests.rs"]
mod original_complete_output_tests;
