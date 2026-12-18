use super::process_sse;
use super::spawn_response_stream;
use crate::common::ResponseEvent;
use crate::error::ApiError;
use bytes::Bytes;
use codex_client::ByteStream;
use codex_client::StreamResponse;
use codex_client::TransportError;
use codex_protocol::protocol::RateLimitSnapshot;
use codex_protocol::protocol::TokenUsage;
use eventsource_stream::Eventsource;
use futures::StreamExt;
use futures::stream;
use http::HeaderMap;
use http::StatusCode;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::task::Poll;
use std::time::Duration;
use tokio::sync::mpsc;

#[derive(Clone, Copy)]
enum Tail {
    Eof,
    Pending,
    MustNotRead,
}

#[derive(Debug, PartialEq)]
enum Observed {
    Created,
    Text(String),
    Model(String),
    RateLimits(Box<RateLimitSnapshot>),
    Completed {
        id: String,
        usage: Option<TokenUsage>,
        end_turn: Option<bool>,
    },
    Error(String),
}

fn observe(value: Result<ResponseEvent, ApiError>) -> Observed {
    match value {
        Ok(ResponseEvent::Created) => Observed::Created,
        Ok(ResponseEvent::OutputTextDelta(text)) => Observed::Text(text),
        Ok(ResponseEvent::ServerModel(model)) => Observed::Model(model),
        Ok(ResponseEvent::RateLimits(snapshot)) => Observed::RateLimits(Box::new(snapshot)),
        Ok(ResponseEvent::Completed {
            response_id,
            token_usage,
            end_turn,
        }) => Observed::Completed {
            id: response_id,
            usage: token_usage,
            end_turn,
        },
        Err(error) => Observed::Error(error.to_string()),
        other => panic!("unexpected stream output: {other:?}"),
    }
}

fn frame(value: Value) -> Result<Bytes, TransportError> {
    Ok(Bytes::from(format!("data: {value}\n\n")))
}

fn failed(code: &str) -> Result<Bytes, TransportError> {
    frame(json!({
        "type": "response.failed",
        "response": {"error": {"code": code, "message": code}},
    }))
}

fn completed() -> Result<Bytes, TransportError> {
    frame(json!({
        "type": "response.completed",
        "response": {"id": "done", "end_turn": true},
    }))
}

fn completion() -> Observed {
    Observed::Completed {
        id: "done".into(),
        usage: None,
        end_turn: Some(true),
    }
}

// Every underlying poll is observable, including EOF and Pending. A terminal
// fixture panics on any subsequent poll, even if the extra poll yields no bytes.
fn input(chunks: Vec<Result<Bytes, TransportError>>, tail: Tail) -> (ByteStream, Arc<AtomicUsize>) {
    let mut chunks = chunks.into_iter();
    let polls = Arc::new(AtomicUsize::new(0));
    let observed_polls = Arc::clone(&polls);
    let stream = stream::poll_fn(move |_| {
        observed_polls.fetch_add(1, Ordering::SeqCst);
        if let Some(chunk) = chunks.next() {
            return Poll::Ready(Some(chunk));
        }
        match tail {
            Tail::Eof => Poll::Ready(None),
            Tail::Pending => Poll::Pending,
            Tail::MustNotRead => panic!("read after stream termination"),
        }
    });
    (Box::pin(stream), polls)
}

async fn drain(stream: ByteStream) -> Vec<Observed> {
    let (tx, mut rx) = mpsc::channel(/*buffer*/ 16);
    process_sse(
        stream,
        tx,
        Duration::from_millis(20),
        /*telemetry*/ None,
    )
    .await;
    let mut output = Vec::new();
    while let Some(value) = rx.recv().await {
        output.push(observe(value));
    }
    output
}

#[tokio::test]
async fn dispatch_boundary_failure_stops_before_a_queued_completion() {
    let (bytes, polls) = input(
        vec![
            frame(json!({"type": "response.created", "response": {}})),
            completed(),
        ],
        Tail::MustNotRead,
    );
    let (sender, mut receiver) = mpsc::channel(/*buffer*/ 16);
    let mut dispatches = 0;
    let result = super::stream_state::run(
        bytes,
        &sender,
        Duration::from_secs(1),
        /*telemetry*/ None,
        crate::common::SafetyBufferingTreatment::default(),
        /*redact_provider_diagnostics*/ false,
        |_, _| {
            dispatches += 1;
            Err(super::ResponsesEventError::Boundary(
                "rejected native reply",
            ))
        },
    )
    .await;
    assert_eq!(
        result
            .expect_err("boundary rejection must terminate the stream")
            .to_string(),
        "stream error: response dispatch boundary: rejected native reply",
    );
    assert_eq!(dispatches, 1);
    assert_eq!(polls.load(Ordering::SeqCst), 1);
    assert!(matches!(
        receiver.try_recv(),
        Err(mpsc::error::TryRecvError::Empty)
    ));
}

#[tokio::test]
async fn eof_without_saved_error_reports_missing_completion_after_ignored_frames() {
    let (bytes, polls) = input(
        vec![
            Ok(Bytes::from_static(b"data: {broken-json\n\n")),
            frame(json!({"type": "response.output_text.delta"})),
            frame(json!({"type": "future.event"})),
            frame(json!({"type": "response.created", "response": {}})),
        ],
        Tail::Eof,
    );
    assert_eq!(
        drain(bytes).await,
        vec![
            Observed::Created,
            Observed::Error("stream error: stream closed before response.completed".into()),
        ]
    );
    assert_eq!(polls.load(Ordering::SeqCst), 5);
}

#[tokio::test]
async fn eof_keeps_latest_error_across_bad_json_no_event_and_successful_event() {
    let (bytes, _) = input(
        vec![
            failed("context_length_exceeded"),
            frame(json!({"type": "response.output_text.delta", "delta": "still delivered"})),
            failed("insufficient_quota"),
            Ok(Bytes::from_static(b"data: not-json\n\n")),
            frame(json!({"type": "response.output_text.delta"})),
            frame(json!({"type": "future.event"})),
        ],
        Tail::Eof,
    );
    assert_eq!(
        drain(bytes).await,
        vec![
            Observed::Text("still delivered".into()),
            Observed::Error("quota exceeded".into()),
        ]
    );
}

#[tokio::test]
async fn malformed_completion_is_saved_and_can_be_replaced_by_later_error() {
    let (bytes, _) = input(
        vec![
            frame(json!({"type": "response.completed", "response": {}})),
            failed("usage_not_included"),
        ],
        Tail::Eof,
    );
    assert_eq!(
        drain(bytes).await,
        vec![Observed::Error("usage not included".into())]
    );
}

#[tokio::test]
async fn malformed_completion_replaces_an_older_error_at_eof() {
    let (bytes, _) = input(
        vec![
            failed("insufficient_quota"),
            frame(json!({"type": "response.completed", "response": {}})),
        ],
        Tail::Eof,
    );
    let output = drain(bytes).await;
    assert!(matches!(&output[..], [Observed::Error(message)]
            if message.starts_with("stream error: failed to parse ResponseCompleted: ")
                && message.contains("missing field")));
}

#[tokio::test]
async fn timeout_reports_current_error_instead_of_saved_business_error() {
    let (bytes, _) = input(vec![failed("insufficient_quota")], Tail::Pending);
    assert_eq!(
        drain(bytes).await,
        vec![Observed::Error(
            "stream error: idle timeout waiting for SSE".into()
        )]
    );
}

#[tokio::test]
async fn transport_reports_current_error_instead_of_saved_business_error() {
    let mut transport_only = stream::iter(vec![Err::<Bytes, _>(TransportError::Network(
        "current transport failure".into(),
    ))])
    .eventsource();
    let current_message = transport_only
        .next()
        .await
        .expect("transport error item")
        .expect_err("transport failure")
        .to_string();
    let (bytes, polls) = input(
        vec![
            failed("insufficient_quota"),
            Err(TransportError::Network("current transport failure".into())),
        ],
        Tail::MustNotRead,
    );
    assert_eq!(
        drain(bytes).await,
        vec![Observed::Error(format!("stream error: {current_message}"))]
    );
    assert_eq!(polls.load(Ordering::SeqCst), 2);
}

#[tokio::test]
async fn completed_discards_saved_errors_and_never_polls_the_stream_again() {
    let (bytes, polls) = input(
        vec![
            failed("context_length_exceeded"),
            frame(json!({"type": "response.completed", "response": {}})),
            completed(),
        ],
        Tail::MustNotRead,
    );
    assert_eq!(drain(bytes).await, vec![completion()]);
    assert_eq!(polls.load(Ordering::SeqCst), 3);
}

#[tokio::test]
async fn ordinary_event_send_failure_stops_before_polling_another_frame() {
    let (bytes, polls) = input(
        vec![
            failed("insufficient_quota"),
            frame(json!({"type": "response.output_text.delta", "delta": "undeliverable"})),
        ],
        Tail::MustNotRead,
    );
    let (tx, rx) = mpsc::channel(/*buffer*/ 1);
    drop(rx);
    process_sse(bytes, tx, Duration::from_secs(1), /*telemetry*/ None).await;
    assert_eq!(polls.load(Ordering::SeqCst), 2);
}

#[tokio::test]
async fn completed_send_failure_stops_before_polling_another_frame() {
    let (bytes, polls) = input(vec![completed()], Tail::MustNotRead);
    let (tx, rx) = mpsc::channel(/*buffer*/ 1);
    drop(rx);
    process_sse(bytes, tx, Duration::from_secs(1), /*telemetry*/ None).await;
    assert_eq!(polls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn metadata_success_resumes_the_same_frame_before_polling_again() {
    let (bytes, polls) = input(
        vec![
            failed("insufficient_quota"),
            frame(json!({
                "type": "response.output_text.delta",
                "delta": "after metadata",
                "headers": {"openai-model": "server-model"},
            })),
            completed(),
        ],
        Tail::MustNotRead,
    );
    assert_eq!(
        drain(bytes).await,
        vec![
            Observed::Model("server-model".into()),
            Observed::Text("after metadata".into()),
            completion(),
        ]
    );
    assert_eq!(polls.load(Ordering::SeqCst), 3);
}

#[tokio::test]
async fn metadata_send_failure_stops_before_processing_or_reading_more_frames() {
    let (bytes, polls) = input(
        vec![frame(json!({
            "type": "response.output_text.delta",
            "delta": "must not deliver",
            "headers": {"openai-model": "server-model"},
        }))],
        Tail::MustNotRead,
    );
    let (tx, rx) = mpsc::channel(/*buffer*/ 1);
    drop(rx);
    process_sse(bytes, tx, Duration::from_secs(1), /*telemetry*/ None).await;
    assert_eq!(polls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn public_spawn_entry_preserves_sequence_and_stops_at_completed() {
    let (bytes, polls) = input(
        vec![
            failed("context_length_exceeded"),
            Ok(Bytes::from_static(b"data: {bad-json\n\n")),
            frame(json!({"type": "response.output_text.delta", "delta": "public"})),
            failed("insufficient_quota"),
            completed(),
        ],
        Tail::MustNotRead,
    );
    let response = spawn_response_stream(
        StreamResponse {
            status: StatusCode::OK,
            headers: HeaderMap::new(),
            bytes,
        },
        Duration::from_secs(1),
        /*telemetry*/ None,
        /*turn_state*/ None,
        /*redact_provider_diagnostics*/ false,
    );
    assert_eq!(
        response.map(observe).collect::<Vec<_>>().await,
        vec![
            Observed::RateLimits(Box::new(RateLimitSnapshot {
                limit_id: Some("codex".into()),
                limit_name: None,
                primary: None,
                secondary: None,
                credits: None,
                individual_limit: None,
                spend_control_reached: None,
                plan_type: None,
                rate_limit_reached_type: None,
            })),
            Observed::Text("public".into()),
            completion(),
        ]
    );
    assert_eq!(polls.load(Ordering::SeqCst), 5);
}
