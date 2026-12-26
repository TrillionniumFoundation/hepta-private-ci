//! Bounded assembly of streamed and completed agent messages. A completion is
//! authoritative for its item; receiving it without deltas is a valid stream.

use codex_app_server_protocol::ServerNotification;
use codex_app_server_protocol::ThreadItem;

#[cfg(test)]
use super::MAX_OUTPUT_BYTES;
use super::NativeRunOutput;
use super::native_output::AgentMessageOutput;

#[cfg(test)]
use super::native_output::MAX_OUTPUT_ID_BYTES;
#[cfg(test)]
use super::native_output::MAX_OUTPUT_ITEMS;

#[derive(Default)]
pub(super) struct AgentOutput {
    messages: AgentMessageOutput,
}

impl AgentOutput {
    pub(super) fn observe(
        &mut self,
        output: &mut NativeRunOutput,
        notification: &ServerNotification,
    ) -> Result<(), String> {
        self.messages
            .observe(notification, output)
            .map_err(Self::current_error)
    }

    pub(super) fn complete_turn(
        &mut self,
        items: &[ThreadItem],
        output: &mut NativeRunOutput,
    ) -> Result<(), String> {
        self.messages
            .complete_turn(items, output)
            .map_err(Self::current_error)
    }

    fn current_error(error: String) -> String {
        match error.as_str() {
            "completed agent message changed its text" => {
                "completed agent message changed".to_string()
            }
            "agent message delta followed its completed item" => {
                "agent message delta followed completion".to_string()
            }
            "output message metadata limit exceeded" => {
                "output item metadata limit exceeded".to_string()
            }
            _ => error,
        }
    }
}

#[cfg(test)]
#[path = "native_agent_output_tests.rs"]
mod tests;
