#![allow(clippy::expect_used)]
use std::sync::Arc;
use std::time::Duration;

use anyhow::Result;
use bytes::Bytes;
use codex_api::ApiError;
use codex_api::AuthProvider;
use codex_api::Compression;
use codex_api::Provider;
use codex_api::ResponseEvent;
use codex_api::ResponseStream;
use codex_api::ResponsesClient;
use codex_client::HttpTransport;
use codex_client::Request;
use codex_client::Response;
use codex_client::StreamResponse;
use codex_client::TransportError;
use codex_protocol::models::ResponseItem;
use futures::StreamExt;
use http::HeaderMap;
use http::StatusCode;
use pretty_assertions::assert_eq;
use serde_json::Value;

#[derive(Clone)]
struct FixtureSseTransport {
    body: String,
}

impl FixtureSseTransport {
    fn new(body: String) -> Self {
        Self { body }
    }
}

impl HttpTransport for FixtureSseTransport {
    async fn execute(&self, _req: Request) -> Result<Response, TransportError> {
        Err(TransportError::Build("execute should not run".to_string()))
    }

    async fn stream(&self, _req: Request) -> Result<StreamResponse, TransportError> {
        let stream = futures::stream::iter(vec![Ok::<Bytes, TransportError>(Bytes::from(
            self.body.clone(),
        ))]);
        Ok(StreamResponse {
            status: StatusCode::OK,
            headers: HeaderMap::new(),
            bytes: Box::pin(stream),
        })
    }
}

#[derive(Clone, Default)]
struct NoAuth;

impl AuthProvider for NoAuth {
    fn add_auth_headers(&self, _headers: &mut HeaderMap) {}
}

fn provider(name: &str) -> Provider {
    Provider {
        name: name.to_string(),
        base_url: "https://example.com/v1".to_string(),
        query_params: None,
        headers: HeaderMap::new(),
        retry: codex_api::RetryConfig {
            max_attempts: 1,
            base_delay: Duration::from_millis(1),
            retry_429: false,
            retry_5xx: false,
            retry_transport: true,
        },
        stream_idle_timeout: Duration::from_millis(50),
    }
}

fn build_responses_body(events: Vec<Value>) -> String {
    let mut body = String::new();
    for e in events {
        let kind = e
            .get("type")
            .and_then(|v| v.as_str())
            .expect("SSE fixture event should have a type");
        if e.as_object().map(|o| o.len() == 1).unwrap_or(false) {
            body.push_str(&format!("event: {kind}\n\n"));
        } else {
            body.push_str(&format!("event: {kind}\ndata: {e}\n\n"));
        }
    }
    body
}

async fn stream_fixture(events: Vec<Value>) -> Result<ResponseStream> {
    let transport = FixtureSseTransport::new(build_responses_body(events));
    let client = ResponsesClient::new(transport, provider("openai"), Arc::new(NoAuth));
    Ok(client
        .stream(
            serde_json::json!({"echo": true}),
            HeaderMap::new(),
            Compression::None,
            /*turn_state*/ None,
        )
        .await?)
}

#[tokio::test]
async fn responses_dispatch_preserves_payloads_and_missing_fields() -> Result<()> {
    use serde_json::json;

    let mut stream = stream_fixture(vec![
        json!({"type": "response.custom_tool_call_input.delta", "item_id": "", "call_id": "call", "delta": ""}),
        json!({"type": "response.custom_tool_call_input.delta", "call_id": "fallback", "delta": "β"}),
        json!({"type": "response.reasoning_summary_text.delta", "summary_index": -1, "delta": "γ"}),
        json!({"type": "response.reasoning_text.delta", "content_index": -2, "delta": "δ"}),
        json!({"type": "response.output_text.delta", "item_id": "missing-delta"}),
        json!({"type": format!("{}.delta", "β".repeat(1024 * 1024)), "delta": "unknown"}),
        json!({"type": "response.output_text.delta\u{0}", "delta": "not-a-known-event"}),
        json!({"type": "response.completed", "response": {"id": "done", "end_turn": false}}),
    ])
    .await?;
    let mut observed = Vec::new();
    while let Some(event) = stream.next().await {
        observed.push(match event? {
            ResponseEvent::ToolCallInputDelta {
                item_id,
                call_id,
                delta,
            } => {
                json!(["tool", item_id, call_id, delta])
            }
            ResponseEvent::ReasoningSummaryDelta {
                delta,
                summary_index,
            } => {
                json!(["summary", delta, summary_index])
            }
            ResponseEvent::ReasoningContentDelta {
                delta,
                content_index,
            } => {
                json!(["reasoning", delta, content_index])
            }
            ResponseEvent::Completed {
                response_id,
                token_usage,
                end_turn,
            } => {
                assert!(token_usage.is_none());
                json!(["completed", response_id, end_turn])
            }
            ResponseEvent::RateLimits(_) => continue,
            other => panic!("unexpected dispatched event: {other:?}"),
        });
    }
    assert_eq!(
        observed,
        vec![
            json!(["tool", "", "call", ""]),
            json!(["tool", "fallback", "fallback", "β"]),
            json!(["summary", "γ", -1]),
            json!(["reasoning", "δ", -2]),
            json!(["completed", "done", false]),
        ]
    );
    Ok(())
}

#[tokio::test]
async fn responses_rate_limit_delay_overflow_keeps_the_stream_error() -> Result<()> {
    for (delay_text, expected) in [
        (format!("{}s", "9".repeat(400)), None),
        ("18446744073709551616s".to_string(), None),
        ("1.898s".to_string(), Some(Duration::from_secs_f64(1.898))),
        ("1.898ms".to_string(), Some(Duration::from_millis(1))),
        ("35 seconds".to_string(), Some(Duration::from_secs(35))),
    ] {
        let message = format!("Please try again in {delay_text}.");
        let mut stream = stream_fixture(vec![serde_json::json!({
            "type": "response.failed",
            "response": {"error": {"code": "rate_limit_exceeded", "message": message}},
        })])
        .await?;
        let mut failures = Vec::new();
        while let Some(event) = stream.next().await {
            match event {
                Err(ApiError::Retryable { message, delay }) => failures.push((message, delay)),
                Ok(ResponseEvent::RateLimits(_)) => {}
                other => panic!("expected original retryable stream error, got {other:?}"),
            }
        }
        assert_eq!(failures, vec![(message, expected)]);
    }
    Ok(())
}

#[tokio::test]
async fn responses_stream_parses_items_and_completed_end_to_end() -> Result<()> {
    let item1 = serde_json::json!({
        "type": "response.output_item.done",
        "item": {
            "type": "message",
            "role": "assistant",
            "content": [{"type": "output_text", "text": "Hello"}]
        }
    });

    let item2 = serde_json::json!({
        "type": "response.output_item.done",
        "item": {
            "type": "message",
            "role": "assistant",
            "content": [{"type": "output_text", "text": "World"}]
        }
    });

    let completed = serde_json::json!({
        "type": "response.completed",
        "response": {
            "id": "resp1",
            "usage": {
                "input_tokens": 10,
                "output_tokens": 5,
                "total_tokens": 15,
                "codex_rollout_budget_units": 2.5
            }
        }
    });

    let body = build_responses_body(vec![item1, item2, completed]);
    let transport = FixtureSseTransport::new(body);
    let client = ResponsesClient::new(transport, provider("openai"), Arc::new(NoAuth));

    let mut stream = client
        .stream(
            serde_json::json!({"echo": true}),
            HeaderMap::new(),
            Compression::None,
            /*turn_state*/ None,
        )
        .await?;

    let mut events = Vec::new();
    while let Some(ev) = stream.next().await {
        events.push(ev?);
    }

    let events: Vec<ResponseEvent> = events
        .into_iter()
        .filter(|ev| !matches!(ev, ResponseEvent::RateLimits(_)))
        .collect();

    assert_eq!(events.len(), 3);

    match &events[0] {
        ResponseEvent::OutputItemDone(ResponseItem::Message { role, .. }) => {
            assert_eq!(role, "assistant");
        }
        other => panic!("unexpected first event: {other:?}"),
    }

    match &events[1] {
        ResponseEvent::OutputItemDone(ResponseItem::Message { role, .. }) => {
            assert_eq!(role, "assistant");
        }
        other => panic!("unexpected second event: {other:?}"),
    }

    match &events[2] {
        ResponseEvent::Completed {
            response_id,
            token_usage,
            end_turn,
        } => {
            assert_eq!(response_id, "resp1");
            assert_eq!(
                token_usage.as_ref().map(|usage| usage.total_tokens),
                Some(15)
            );
            assert_eq!(
                token_usage
                    .as_ref()
                    .and_then(|usage| usage.codex_rollout_budget_units.as_ref())
                    .and_then(serde_json::Number::as_f64),
                Some(2.5)
            );
            assert!(end_turn.is_none());
        }
        other => panic!("unexpected third event: {other:?}"),
    }

    Ok(())
}
