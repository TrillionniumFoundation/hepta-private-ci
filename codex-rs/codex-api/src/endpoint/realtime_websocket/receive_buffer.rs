use crate::endpoint::websocket_receive_limits::MESSAGE_LIMIT;
use crate::endpoint::websocket_receive_limits::OVERFLOW;
use crate::endpoint::websocket_receive_limits::PAYLOAD_LIMIT;
use std::sync::Arc;
use tokio::sync::OwnedSemaphorePermit;
use tokio::sync::Semaphore;
use tokio::sync::watch;
use tokio_tungstenite::tungstenite::Error as WsError;
use tokio_tungstenite::tungstenite::Message;

pub(super) struct BufferedMessage {
    message: Result<Message, WsError>,
    _payload: OwnedSemaphorePermit,
}

#[derive(Clone)]
pub(super) struct ReceiveQueue {
    pub(super) messages: async_channel::Receiver<BufferedMessage>,
    pub(super) failure: watch::Receiver<bool>,
    terminal: async_channel::Receiver<WsError>,
}

pub(super) struct ReceiveSender {
    pub(super) messages: async_channel::Sender<BufferedMessage>,
    payload: Arc<Semaphore>,
    failure: watch::Sender<bool>,
    terminal: Option<async_channel::Sender<WsError>>,
}

/// Realtime event clones share the same bounded FIFO and one owned terminal slot.
pub(super) fn channel() -> (ReceiveSender, ReceiveQueue) {
    let (messages_tx, messages_rx) = async_channel::bounded(MESSAGE_LIMIT);
    let (failure_tx, failure_rx) = watch::channel(/*init*/ false);
    let (terminal_tx, terminal_rx) = async_channel::bounded(/*cap*/ 1);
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
            terminal: terminal_rx,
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
            Err(async_channel::TrySendError::Full(buffered)) => {
                let error = match buffered.message {
                    Err(error) => error,
                    Ok(_) => WsError::Io(std::io::Error::other(OVERFLOW)),
                };
                self.fail(error);
                false
            }
            Err(async_channel::TrySendError::Closed(_)) => false,
        }
    }

    fn fail(&mut self, error: WsError) {
        let Some(terminal) = self.terminal.take() else {
            return;
        };
        // Publish the owned error before notifying any cloned receiver.
        let _ = terminal.try_send(error);
        let _ = self.failure.send(true);
        self.messages.close();
    }
}

impl ReceiveQueue {
    pub(super) async fn recv(&self) -> Result<Result<Message, WsError>, async_channel::RecvError> {
        let mut failure = self.failure.clone();
        let mut terminal_open = true;
        loop {
            let failed = *failure.borrow();
            if failed {
                return self
                    .terminal
                    .try_recv()
                    .map(Err)
                    .map_err(|_| async_channel::RecvError);
            }
            tokio::select! {
                biased;
                changed = failure.changed(), if terminal_open => {
                    if changed.is_err() {
                        terminal_open = false;
                    }
                }
                message = self.messages.recv() => {
                    return message.map(|buffered| buffered.message);
                }
            }
        }
    }
}
