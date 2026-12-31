//! Bounded observation of an actual remote turn/start request and response.
//! This records serialized owned params, not raw JSON-RPC wire bytes, terminal
//! completion, effect admission, source permission or training authority.
use std::error::Error as StdError;
use std::fmt;
use std::io::{self, Write};

use codex_app_server_protocol::{ClientRequest, RequestId, TurnStartParams, TurnStartResponse};
use crate::{RemoteAppServerClient, RemoteAppServerObservedResponse, RemoteObservedTypedRequestError};

pub const MAX_OBSERVED_TURN_START_PARAMS_BYTES_V1: usize = 64 * 1024;

/// Only the actual client request path can construct this process-local value.
/// The caller must independently bind the observed thread and terminal events.
pub struct RemoteAppServerObservedTurnStartV1 {
    params_payload: Vec<u8>,
    response: RemoteAppServerObservedResponse<TurnStartResponse>,
}

impl RemoteAppServerObservedTurnStartV1 {
    pub fn params_payload(&self) -> &[u8] { &self.params_payload }
    pub fn response(&self) -> &RemoteAppServerObservedResponse<TurnStartResponse> { &self.response }
}

impl fmt::Debug for RemoteAppServerObservedTurnStartV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("RemoteAppServerObservedTurnStartV1")
            .field("params_bytes", &self.params_payload.len())
            .field("request_id", self.response.request_id())
            .field("connection_id", &self.response.connection_id())
            .finish_non_exhaustive()
    }
}

#[derive(Debug)]
pub enum RemoteObservedTurnStartErrorV1 {
    ParamsTooLarge,
    Serialize(serde_json::Error),
    Request(RemoteObservedTypedRequestError),
}

impl fmt::Display for RemoteObservedTurnStartErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::ParamsTooLarge => write!(f, "turn/start params exceed {MAX_OBSERVED_TURN_START_PARAMS_BYTES_V1} bytes"),
            Self::Serialize(source) => write!(f, "turn/start params serialization failed: {source}"),
            Self::Request(source) => fmt::Display::fmt(source, f),
        }
    }
}

impl StdError for RemoteObservedTurnStartErrorV1 {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::ParamsTooLarge => None,
            Self::Serialize(source) => Some(source),
            Self::Request(source) => Some(source),
        }
    }
}

struct BoundedParams {
    bytes: Vec<u8>,
    exceeded: bool,
}

impl Write for BoundedParams {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if bytes.len() > MAX_OBSERVED_TURN_START_PARAMS_BYTES_V1.saturating_sub(self.bytes.len()) {
            self.exceeded = true;
            return Err(io::Error::new(io::ErrorKind::InvalidInput, "turn/start params observation limit"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }
    fn flush(&mut self) -> io::Result<()> { Ok(()) }
}

fn serialize_params(params: &TurnStartParams) -> Result<Vec<u8>, RemoteObservedTurnStartErrorV1> {
    let mut writer = BoundedParams { bytes: Vec::new(), exceeded: false };
    match serde_json::to_writer(&mut writer, params) {
        Ok(()) => Ok(writer.bytes),
        Err(_) if writer.exceeded => Err(RemoteObservedTurnStartErrorV1::ParamsTooLarge),
        Err(source) => Err(RemoteObservedTurnStartErrorV1::Serialize(source)),
    }
}

impl RemoteAppServerClient {
    /// Serialize completely within the byte bound before dispatch, then send
    /// the same owned params through the existing initialized connection.
    /// Errors/cancellation do not yield a successful observation. This method
    /// does not change client identity, approval or tool routing policies.
    pub async fn start_turn_observed_v1(
        &self,
        request_id: RequestId,
        params: TurnStartParams,
    ) -> Result<RemoteAppServerObservedTurnStartV1, RemoteObservedTurnStartErrorV1> {
        let params_payload = serialize_params(&params)?;
        let response = self.request_typed_observed_response(ClientRequest::TurnStart {
            request_id, params,
        }).await.map_err(RemoteObservedTurnStartErrorV1::Request)?;
        Ok(RemoteAppServerObservedTurnStartV1 { params_payload, response })
    }
}

#[cfg(test)]
#[path = "observed_turn_start_tests.rs"]
mod tests;
