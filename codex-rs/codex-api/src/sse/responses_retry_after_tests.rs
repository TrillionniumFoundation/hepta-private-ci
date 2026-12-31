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
async fn overflowing_retry_after_preserves_typed_stream_error() {
    for seconds in ["20000000000000000000".to_string(), "9".repeat(/*n*/ 400)] {
        let message = format!("Rate limit exceeded. Try again in {seconds}s.");
        let failed = json!({
            "type": "response.failed",
            "response": {
                "error": {
                    "code": "rate_limit_exceeded",
                    "message": &message,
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
            /*redact_provider_diagnostics*/ false,
        );

        let error = response
            .rx_event
            .recv()
            .await
            .expect("overflowing retry delay must not drop the stream error")
            .expect_err("response.failed must stay an error");
        match error {
            ApiError::Retryable {
                message: actual,
                delay,
            } => assert_eq!((actual, delay), (message, None)),
            other => panic!("expected retryable error, got {other:?}"),
        }
        assert!(response.rx_event.recv().await.is_none());
    }
}
