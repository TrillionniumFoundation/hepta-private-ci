use super::spawn_response_stream;
use crate::error::ApiError;
use bytes::Bytes;
use codex_client::StreamResponse;
use futures::stream;
use http::HeaderMap;
use http::StatusCode;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::time::Duration;

#[tokio::test]
async fn misalignment_stream_error_respects_diagnostic_redaction() {
    let fallback = "This request was blocked due to a misalignment policy violation.";
    for (message, visible_message) in [
        (
            Some("provider-controlled diagnostic"),
            "provider-controlled diagnostic",
        ),
        (None, fallback),
        (Some(""), fallback),
        (Some(" \t\n"), fallback),
    ] {
        for redact_provider_diagnostics in [false, true] {
            let failed = json!({
                "type": "response.failed",
                "response": {
                    "error": {
                        "code": "misalignment_policy_violation",
                        "message": message,
                    },
                },
            });
            let sse = format!("event: response.failed\ndata: {failed}\n\n");
            let stream_response = StreamResponse {
                status: StatusCode::OK,
                headers: HeaderMap::new(),
                bytes: Box::pin(stream::iter([Ok(Bytes::from(sse))])),
            };
            let mut response = spawn_response_stream(
                stream_response,
                Duration::from_secs(/*secs*/ 1),
                /*telemetry*/ None,
                /*turn_state*/ None,
                redact_provider_diagnostics,
            );

            let error = response
                .rx_event
                .recv()
                .await
                .expect("expected a typed policy error")
                .expect_err("response.failed must stay an error");
            let expected = if redact_provider_diagnostics {
                "provider request rejected by misalignment policy"
            } else {
                visible_message
            };
            match error {
                ApiError::MisalignmentPolicyViolation { message } => {
                    assert_eq!(message, expected);
                }
                other => panic!("expected misalignment policy error, got {other:?}"),
            }
            assert!(response.rx_event.recv().await.is_none());
        }
    }
}
