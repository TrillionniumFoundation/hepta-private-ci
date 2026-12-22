//! In-process event delivery. Completion belongs to the emitting owner, never to a turn-ID lookup.

use std::future::Future;
use std::sync::Arc;

use async_channel::SendError;
use codex_protocol::error::CodexErr;
use codex_protocol::error::Result as CodexResult;
use codex_protocol::protocol::Event;

use crate::session::terminal_events::TerminalPublications;
use crate::state::StartTransitionCompletion;

/// Read-only completion of the exact owner that emitted a terminal event.
///
/// An unresolved failed-closed owner does not authorize a completed notification. This handle
/// neither clears its admission fence nor waits for any subsequent turn, even if IDs are reused.
#[derive(Clone, Default)]
pub struct TerminalEventCompletion(Option<Arc<StartTransitionCompletion>>);

impl TerminalEventCompletion {
    pub(crate) fn owned(completion: Arc<StartTransitionCompletion>) -> Self {
        Self(Some(completion))
    }

    pub async fn wait(&self) {
        if let Some(completion) = &self.0 {
            completion.wait().await;
        }
    }

    /// Observe this owner, retaining the existing failure when its loop stops
    /// without completing. Neither branch releases or completes the owner.
    pub async fn wait_or_terminated(&self, stopped: impl Future<Output = ()>) -> CodexResult<()> {
        let Some(completion) = &self.0 else {
            return Ok(());
        };
        if !completion.is_complete() {
            tokio::select! {
                () = completion.wait() => {},
                () = stopped => {
                    if !completion.is_complete() {
                        return Err(CodexErr::InternalAgentDied);
                    }
                },
            }
        }
        Ok(())
    }
}

impl std::fmt::Debug for TerminalEventCompletion {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("TerminalEventCompletion")
            .field("owner_bound", &self.0.is_some())
            .finish_non_exhaustive()
    }
}

/// An event and its exact in-process terminalization witness, taken together
/// from the current FIFO publication registry. Nothing is added to the wire event.
#[derive(Clone, Debug)]
pub struct EventDelivery {
    pub event: Event,
    pub terminalization: TerminalEventCompletion,
}

impl From<Event> for EventDelivery {
    fn from(event: Event) -> Self {
        Self {
            event,
            terminalization: TerminalEventCompletion::default(),
        }
    }
}

/// Sends ordinary protocol events to the same queue used by owner-bound terminal events.
#[derive(Clone)]
pub struct EventSender {
    sender: async_channel::Sender<Event>,
    publications: TerminalPublications,
}

impl EventSender {
    pub(crate) fn new(
        sender: async_channel::Sender<Event>,
        publications: TerminalPublications,
    ) -> Self {
        Self {
            sender,
            publications,
        }
    }

    pub async fn send(&self, event: Event) -> Result<(), SendError<Event>> {
        self.publications
            .deliver(&self.sender, event, /*completion*/ None)
            .await
    }

    pub(crate) async fn send_delivery(
        &self,
        delivery: EventDelivery,
    ) -> Result<(), SendError<EventDelivery>> {
        let EventDelivery {
            event,
            terminalization,
        } = delivery;
        self.publications
            .deliver(&self.sender, event, terminalization.0.clone())
            .await
            .map_err(|error| {
                SendError(EventDelivery {
                    event: error.0,
                    terminalization,
                })
            })
    }
}

#[cfg(test)]
#[path = "event_delivery_tests.rs"]
mod tests;
