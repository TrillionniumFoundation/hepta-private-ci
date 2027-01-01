use std::sync::Arc;

use tokio::sync::OwnedSemaphorePermit;
use tokio::sync::Semaphore;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio::sync::watch;
use tokio_tungstenite::tungstenite::Error as WsError;
use tokio_tungstenite::tungstenite::Message;

pub(super) use crate::endpoint::websocket_receive_limits::MESSAGE_LIMIT;
pub(super) use crate::endpoint::websocket_receive_limits::OVERFLOW;
pub(super) use crate::endpoint::websocket_receive_limits::PAYLOAD_LIMIT;

pub(super) struct BufferedMessage {
    pub(super) message: Result<Message, WsError>,
    _payload: OwnedSemaphorePermit,
}

pub(super) struct ReceiveQueue {
    pub(super) messages: mpsc::Receiver<BufferedMessage>,
    pub(super) failure: watch::Receiver<Option<Arc<str>>>,
    pub(super) terminal: Option<oneshot::Receiver<WsError>>,
}

pub(super) struct ReceiveSender {
    messages: mpsc::Sender<BufferedMessage>,
    payload: Arc<Semaphore>,
    failure: watch::Sender<Option<Arc<str>>>,
    terminal: Option<oneshot::Sender<WsError>>,
}

/// Bounds decoded pending messages, including empty frames, independently of
/// downstream event consumption. One terminal error has a separate fixed slot.
pub(super) fn channel() -> (ReceiveSender, ReceiveQueue) {
    let (messages_tx, messages_rx) = mpsc::channel(MESSAGE_LIMIT);
    let (failure_tx, failure_rx) = watch::channel(None);
    let (terminal_tx, terminal_rx) = oneshot::channel();
    (
        ReceiveSender {
            messages: messages_tx,
            payload: Arc::new(Semaphore::new(PAYLOAD_LIMIT as usize)),
            failure: failure_tx,
            terminal: Some(terminal_tx),
        },
        ReceiveQueue {
            messages: messages_rx,
            failure: failure_rx,
            terminal: Some(terminal_rx),
        },
    )
}

impl ReceiveSender {
    pub(super) fn send(&mut self, message: Result<Message, WsError>) -> bool {
        if self.messages.is_closed() || self.terminal.is_none() {
            return false;
        }
        let length = message.as_ref().map(Message::len).unwrap_or(0);
        let payload = u32::try_from(length).ok().and_then(|length| {
            Arc::clone(&self.payload)
                .try_acquire_many_owned(length)
                .ok()
        });
        let Some(payload) = payload else {
            self.fail(WsError::Io(std::io::Error::other(OVERFLOW)));
            return false;
        };
        let buffered = BufferedMessage {
            message,
            _payload: payload,
        };
        match self.messages.try_send(buffered) {
            Ok(()) => true,
            Err(mpsc::error::TrySendError::Full(buffered)) => {
                let error = match buffered.message {
                    Err(error) => error,
                    Ok(_) => WsError::Io(std::io::Error::other(OVERFLOW)),
                };
                self.fail(error);
                false
            }
            Err(mpsc::error::TrySendError::Closed(_)) => false,
        }
    }

    pub(super) fn fail(&mut self, error: WsError) {
        let Some(terminal) = self.terminal.take() else {
            return;
        };
        let message: Arc<str> = error.to_string().into();
        // Publish the original error before waking either consumer. The watch
        // holds only its display text; the one-shot retains the owned error.
        let _ = terminal.send(error);
        let _ = self.failure.send(Some(message));
    }
}
