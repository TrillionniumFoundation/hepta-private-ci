//! Bounded assembly of streamed and completed agent messages. A completion is
//! authoritative for its item; receiving it without deltas is a valid stream.

use codex_app_server_protocol::ServerNotification;
use codex_app_server_protocol::ThreadItem;
use codex_app_server_protocol::TurnItemsView;

use super::MAX_OUTPUT_BYTES;
use super::NativeRunOutput;

pub(super) const MAX_OUTPUT_ITEMS: usize = 1024;
pub(super) const MAX_OUTPUT_ID_BYTES: usize = 64 * 1024;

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
                (id.as_str(), text.as_str(), Update::Started)
            }
            ServerNotification::AgentMessageDelta(delta)
                if delta.thread_id == output.thread_id && delta.turn_id == output.turn_id =>
            {
                (delta.item_id.as_str(), delta.delta.as_str(), Update::Delta)
            }
            ServerNotification::ItemCompleted(completed)
                if completed.thread_id == output.thread_id
                    && completed.turn_id == output.turn_id =>
            {
                let ThreadItem::AgentMessage { id, text, .. } = &completed.item else {
                    return Ok(());
                };
                (id.as_str(), text.as_str(), Update::Completed)
            }
            _ => return Ok(()),
        };
        self.update(output, id, text, update)
    }

    fn update(
        &mut self,
        output: &mut NativeRunOutput,
        id: &str,
        text: &str,
        update: Update,
    ) -> Result<(), String> {
        if id.is_empty() {
            return Err("invalid provider output item identity".to_string());
        }
        let index = self.items.iter().position(|item| item.id == id);
        let start: usize = self.items[..index.unwrap_or(self.items.len())]
            .iter()
            .map(|item| item.bytes)
            .sum();
        let previous = index.map(|index| &self.items[index]);
        if matches!(update, Update::Started) && previous.is_some() {
            return Ok(());
        }
        let old_bytes = previous.map_or(0, |item| item.bytes);
        let end = start + old_bytes;
        if previous.is_some_and(|item| item.completed) {
            return match update {
                Update::Started => Ok(()),
                Update::Completed if output.output.get(start..end) == Some(text) => Ok(()),
                Update::Completed => Err("completed agent message changed".to_string()),
                Update::Delta => Err("agent message delta followed completion".to_string()),
            };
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
            Update::Started => output.output.insert_str(end, text),
            Update::Delta => output.output.insert_str(end, text),
            Update::Completed => output.output.replace_range(start..end, text),
        }
        let completed = matches!(update, Update::Completed);
        if let Some(index) = index {
            self.items[index].bytes = new_bytes;
            self.items[index].completed = completed;
        } else {
            self.items.push(OutputItem {
                id: id.to_owned(),
                bytes: new_bytes,
                completed,
            });
            self.id_bytes += id.len();
        }
        Ok(())
    }

    pub(super) fn reconcile(
        &mut self,
        output: &mut NativeRunOutput,
        items: &[ThreadItem],
        view: TurnItemsView,
    ) -> Result<(), String> {
        // Older valid terminal notifications omit items. They cannot erase text.
        if items.is_empty() {
            return Ok(());
        }
        if view == TurnItemsView::NotLoaded {
            return Err("unloaded terminal view contained output items".to_string());
        }
        let mut checked = self.clone();
        let mut checked_output = output.clone();
        if checked.items.is_empty() {
            // A first snapshot supplies item-bound text, not another delta to
            // an untracked compatibility string.
            checked_output.output.clear();
        }
        let mut ordered = Self::default();
        let mut ordered_output = output.clone();
        ordered_output.output.clear();
        for item in items {
            if let ThreadItem::AgentMessage { id, text, .. } = item {
                if ordered.items.iter().any(|item| item.id == *id) {
                    return Err("duplicate terminal output item identity".to_string());
                }
                checked.update(&mut checked_output, id, text, Update::Completed)?;
                ordered.update(&mut ordered_output, id, text, Update::Completed)?;
            }
        }
        if view == TurnItemsView::Full {
            if self.items.iter().any(|item| {
                item.completed
                    && !ordered
                        .items
                        .iter()
                        .any(|candidate| candidate.id == item.id)
            }) {
                return Err("full terminal view omitted completed output item".to_string());
            }
            *self = ordered;
            output.output = ordered_output.output;
        } else {
            *self = checked;
            output.output = checked_output.output;
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "native_agent_output_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "native_agent_output_history_tests.rs"]
mod historical_tests;

#[cfg(test)]
#[path = "native_output_stream_tests.rs"]
mod retained_stream_tests;
