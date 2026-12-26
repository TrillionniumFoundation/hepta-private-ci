//! In-process event delivery. Completion belongs to the emitting owner, never to a turn-ID lookup.

use std::future::Future;
use std::sync::Arc;

use async_channel::SendError;
use codex_protocol::error::CodexErr;
use codex_protocol::error::Result as CodexResult;
use codex_protocol::protocol::Event;

use crate::session::terminal_events::TerminalPublications;
use crate::state::StartTransitionCompletion;

/// Identity of one actual in-process terminal publication.
///
/// This is only a read-only observation marker. It grants no admission or cleanup
/// authority and retains neither the emitting owner nor the terminal event.
#[derive(Clone, Debug)]
pub struct TerminalEventObservation(pub(crate) Arc<()>);

/// Read-only completion of the exact owner that emitted a terminal event.
///
/// An unresolved failed-closed owner does not authorize a completed notification. This handle
/// neither clears its admission fence nor waits for any subsequent turn, even if IDs are reused.
#[derive(Clone, Default)]
pub struct TerminalEventCompletion {
    pub(crate) owner: Option<Arc<StartTransitionCompletion>>,
    pub(crate) observation: Option<TerminalEventObservation>,
}

impl TerminalEventCompletion {
    pub(crate) fn owned(completion: Arc<StartTransitionCompletion>) -> Self {
        Self {
            owner: Some(completion),
            observation: None,
        }
    }

    /// Retain the publication identity only after its exact owner has completed.
    /// The marker itself never keeps that owner alive or retires any fence.
    pub fn observation(&self) -> Option<TerminalEventObservation> {
        if self
            .owner
            .as_ref()
            .is_some_and(|owner| !owner.is_complete())
        {
            return None;
        }
        self.observation.clone()
    }

    pub async fn wait(&self) {
        if let Some(completion) = &self.owner {
            completion.wait().await;
        }
    }

    /// Observe this owner, retaining the existing failure when its loop stops
    /// without completing. Neither branch releases or completes the owner.
    pub async fn wait_or_terminated(&self, stopped: impl Future<Output = ()>) -> CodexResult<()> {
        let Some(completion) = &self.owner else {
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
            .field("owner_bound", &self.owner.is_some())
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
            .deliver(&self.sender, event, terminalization.owner.clone())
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
