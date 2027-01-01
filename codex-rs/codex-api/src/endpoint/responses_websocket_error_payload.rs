//! Constructs opaque errors only after the lifecycle command is checked.

use super::WrappedWebsocketErrorEvent;
use super::hia_websocket_state::Action;
use super::json_headers_to_http_headers;
use super::stream_state::RunFailure;
use crate::error::ApiError;
use codex_client::TransportError;
use http::StatusCode;

pub(super) fn mapped_error(
    action: Action,
    event: WrappedWebsocketErrorEvent,
    original_payload: &str,
) -> Result<Option<ApiError>, RunFailure> {
    match action {
        Action::DecodeResponse => Ok(None),
        Action::WrappedRetryConnectionLimit | Action::WrappedRetryPreviousNotFound => {
            let error = event
                .error
                .ok_or(RunFailure::Boundary("retry command has no wrapped error"))?;
            let fallback_message = if action == Action::WrappedRetryConnectionLimit {
                super::WEBSOCKET_CONNECTION_LIMIT_REACHED_MESSAGE
            } else {
                super::PREVIOUS_RESPONSE_NOT_FOUND_MESSAGE
            };
            Ok(Some(ApiError::Retryable {
                message: error
                    .message
                    .unwrap_or_else(|| fallback_message.to_string()),
                delay: None,
            }))
        }
        Action::WrappedHttp => {
            let status = event
                .status
                .and_then(|status| StatusCode::from_u16(status).ok())
                .ok_or(RunFailure::Boundary("HTTP command has no valid status"))?;
            Ok(Some(ApiError::Transport(TransportError::Http {
                status,
                url: None,
                headers: event.headers.as_ref().map(json_headers_to_http_headers),
                body: Some(original_payload.to_string()),
            })))
        }
        _ => Err(RunFailure::Boundary(
            "wrapped error returned an invalid effect",
        )),
    }
}
