use std::fmt;

use codex_app_server_protocol::ClientResponsePayload;
use codex_app_server_protocol::JSONRPCErrorError;
use codex_app_server_protocol::RequestId;
use codex_app_server_protocol::ServerNotificationEnvelope;
use codex_app_server_protocol::ServerRequest;
use serde::Serialize;
use tokio::sync::oneshot;

/// Stable identifier for a transport connection.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub struct ConnectionId(pub u64);

impl fmt::Display for ConnectionId {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}", self.0)
    }
}

/// Outgoing message from the server to the client.
#[derive(Debug, Clone, Serialize)]
#[serde(untagged)]
#[allow(clippy::large_enum_variant)]
pub enum OutgoingMessage {
    Request(ServerRequest),
    /// AppServerNotification is specific to the case where this is run as an
    /// "app server" as opposed to an MCP server.
    AppServerNotification(ServerNotificationEnvelope),
    Response(OutgoingResponse),
    Error(OutgoingError),
}

#[derive(Debug, Clone, Serialize)]
pub struct OutgoingResponse {
    pub id: RequestId,
    pub result: Box<ClientResponsePayload>,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct OutgoingError {
    pub error: JSONRPCErrorError,
    pub id: RequestId,
}

/// Writer-owned completion that synchronously acknowledges the caller and drain observer.
/// Removing routing state cannot cancel an acknowledgement for a completed write.
#[derive(Debug)]
pub struct WriteCompletionSender {
    requested: Option<oneshot::Sender<()>>,
    observed: Option<oneshot::Sender<()>>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct WriteCompletionClosed;

impl fmt::Display for WriteCompletionClosed {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("write completion receiver has closed")
    }
}

impl std::error::Error for WriteCompletionClosed {}

impl WriteCompletionSender {
    pub fn with_observer(requested: Option<oneshot::Sender<()>>) -> (Self, oneshot::Receiver<()>) {
        let (observed, receiver) = oneshot::channel();
        (
            Self {
                requested,
                observed: Some(observed),
            },
            receiver,
        )
    }

    pub fn send(self, value: ()) -> Result<(), WriteCompletionClosed> {
        // Both sends happen at the actual writer boundary, even when one receiver
        // has already gone away. The existing caller keeps its original result.
        let requested = self.requested.map(|sender| sender.send(value));
        let observed = self.observed.map(|sender| sender.send(value));
        requested
            .or(observed)
            .unwrap_or(Ok(()))
            .map_err(|()| WriteCompletionClosed)
    }
}

impl From<oneshot::Sender<()>> for WriteCompletionSender {
    fn from(requested: oneshot::Sender<()>) -> Self {
        Self {
            requested: Some(requested),
            observed: None,
        }
    }
}

#[derive(Debug)]
pub struct QueuedOutgoingMessage {
    pub message: OutgoingMessage,
    pub write_complete_tx: Option<WriteCompletionSender>,
}

impl QueuedOutgoingMessage {
    pub fn new(message: OutgoingMessage) -> Self {
        Self {
            message,
            write_complete_tx: None,
        }
    }
}
