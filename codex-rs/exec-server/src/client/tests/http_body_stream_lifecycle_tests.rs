use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::task::Context;
use std::task::Poll;
use std::time::Duration;

use codex_exec_server_protocol::JSONRPCMessage;
use codex_exec_server_protocol::JSONRPCNotification;
use codex_exec_server_protocol::JSONRPCResponse;
use futures::task::noop_waker_ref;
use pretty_assertions::assert_eq;
use tokio::io::AsyncBufReadExt;
use tokio::io::BufReader;
use tokio::io::duplex;
use tokio::sync::oneshot;
use tokio::time::timeout;
use tokio_util::task::AbortOnDropHandle;

use super::read_jsonrpc_line;
use super::write_jsonrpc_line;
use crate::client::ExecServerClient;
use crate::client::ExecServerClientConnectOptions;
use crate::client::ExecServerError;
use crate::client::handle_server_notification;
use crate::client::http_client::HttpResponseBodyStream;
use crate::client::http_client::response_body_stream::MAX_QUEUED_HTTP_BODY_BYTES;
use crate::connection::JsonRpcConnection;
use crate::protocol::HTTP_REQUEST_BODY_DELTA_METHOD;
use crate::protocol::HTTP_REQUEST_METHOD;
use crate::protocol::HttpRequestBodyDeltaNotification;
use crate::protocol::HttpRequestParams;
use crate::protocol::HttpRequestResponse;
use crate::protocol::INITIALIZE_METHOD;
use crate::protocol::INITIALIZED_METHOD;
use crate::protocol::InitializeResponse;

struct Fixture {
    client: ExecServerClient,
    body: HttpResponseBodyStream,
    request_id: String,
    _server: AbortOnDropHandle<()>,
}

async fn fixture() -> Fixture {
    let (client_stdin, server_reader) = duplex(/*max_buf_size*/ 1 << 16);
    let (mut server_writer, client_stdout) = duplex(/*max_buf_size*/ 1 << 16);
    let (request_id_tx, request_id_rx) = oneshot::channel();
    let server = AbortOnDropHandle::new(tokio::spawn(async move {
        let mut lines = BufReader::new(server_reader).lines();
        let initialize = match read_jsonrpc_line(&mut lines).await {
            JSONRPCMessage::Request(request) if request.method == INITIALIZE_METHOD => request,
            other => panic!("expected initialize request, got {other:?}"),
        };
        write_jsonrpc_line(
            &mut server_writer,
            JSONRPCMessage::Response(JSONRPCResponse {
                id: initialize.id,
                result: serde_json::to_value(InitializeResponse {
                    session_id: "http-lifecycle-test".to_string(),
                    environment_info: None,
                })
                .expect("initialize response should serialize"),
            }),
        )
        .await;
        match read_jsonrpc_line(&mut lines).await {
            JSONRPCMessage::Notification(notification)
                if notification.method == INITIALIZED_METHOD => {}
            other => panic!("expected initialized notification, got {other:?}"),
        }
        let request = match read_jsonrpc_line(&mut lines).await {
            JSONRPCMessage::Request(request) if request.method == HTTP_REQUEST_METHOD => request,
            other => panic!("expected HTTP request, got {other:?}"),
        };
        let params: HttpRequestParams =
            serde_json::from_value(request.params.expect("HTTP request params"))
                .expect("HTTP request should deserialize");
        assert!(params.stream_response);
        request_id_tx
            .send(params.request_id)
            .expect("request id receiver");
        write_jsonrpc_line(
            &mut server_writer,
            JSONRPCMessage::Response(JSONRPCResponse {
                id: request.id,
                result: serde_json::to_value(HttpRequestResponse {
                    status: 200,
                    headers: Vec::new(),
                    body: Vec::new().into(),
                })
                .expect("HTTP response should serialize"),
            }),
        )
        .await;
        // Keep the real connection open so disconnect cleanup cannot mask the assertion.
        std::future::pending::<()>().await;
    }));
    let client = ExecServerClient::connect(
        JsonRpcConnection::from_stdio(client_stdout, client_stdin, "http-lifecycle".to_string()),
        ExecServerClientConnectOptions::default(),
    )
    .await
    .expect("client should connect");
    let (_, body) = timeout(
        Duration::from_secs(/*secs*/ 5),
        client.http_request_stream(HttpRequestParams {
            method: "GET".to_string(),
            url: "http://example.invalid/body".to_string(),
            headers: Vec::new(),
            body: None,
            timeout_ms: None,
            redirect_policy: Default::default(),
            request_id: "caller-id-is-replaced".to_string(),
            stream_response: false,
        }),
    )
    .await
    .expect("headers should arrive")
    .expect("request should succeed");
    Fixture {
        client,
        body,
        request_id: request_id_rx.await.expect("actual request id"),
        _server: server,
    }
}

fn body_delta(request_id: &str, seq: u64, bytes: Vec<u8>) -> JSONRPCNotification {
    JSONRPCNotification {
        method: HTTP_REQUEST_BODY_DELTA_METHOD.to_string(),
        params: Some(
            serde_json::to_value(HttpRequestBodyDeltaNotification {
                request_id: request_id.to_string(),
                seq,
                delta: bytes.into(),
                done: false,
                error: None,
            })
            .expect("body delta should serialize"),
        ),
    }
}

fn poll_once<F: Future + ?Sized>(future: Pin<&mut F>) -> Poll<F::Output> {
    future.poll(&mut Context::from_waker(noop_waker_ref()))
}

async fn assert_retired(client: &ExecServerClient, request_id: &str) {
    timeout(Duration::from_secs(/*secs*/ 5), async {
        loop {
            let retired = {
                let _guard = client.inner.http_body_streams_write_lock.lock().await;
                !client.inner.http_body_streams.load().contains_key(request_id)
                    && !client
                        .inner
                        .http_body_stream_failures
                        .load()
                        .contains_key(request_id)
            };
            if retired {
                break;
            }
            tokio::time::sleep(Duration::from_millis(/*millis*/ 1)).await;
        }
    })
    .await
    .expect("consumer abandonment should retire both maps");
}

#[tokio::test(flavor = "current_thread")]
async fn dropped_consumer_retires_queued_byte_failure() {
    let Fixture {
        client,
        body,
        request_id,
        _server,
    } = fixture().await;
    let budget = Arc::clone(&client.inner.http_body_stream_byte_budget)
        .try_acquire_many_owned(MAX_QUEUED_HTTP_BODY_BYTES as u32)
        .expect("reserve the existing shared budget");
    handle_server_notification(
        &client.inner,
        body_delta(&request_id, /*seq*/ 1, vec![1]),
    )
        .await
        .expect("notification should record bounded failure");
    assert!(!client.inner.http_body_streams.load().contains_key(&request_id));
    assert!(
        client
            .inner
            .http_body_stream_failures
            .load()
            .contains_key(&request_id)
    );
    drop(body);
    drop(budget);
    assert_retired(&client, &request_id).await;
    assert_eq!(
        client.inner.http_body_stream_byte_budget.available_permits(),
        MAX_QUEUED_HTTP_BODY_BYTES
    );
}

#[tokio::test(flavor = "current_thread")]
async fn bounded_channel_keeps_fifo_and_original_failure() {
    let Fixture {
        client,
        mut body,
        request_id,
        _server,
    } = fixture().await;
    for seq in 1..=257 {
        handle_server_notification(
            &client.inner,
            body_delta(&request_id, seq, vec![(seq % 256) as u8]),
        )
        .await
        .expect("bounded notification handling");
    }
    for seq in 1..=256 {
        assert_eq!(
            body.recv().await.expect("queued frame"),
            Some(vec![(seq % 256) as u8])
        );
    }
    let error = body
        .recv()
        .await
        .expect_err("queue overflow should remain visible");
    assert!(matches!(error, ExecServerError::Protocol(message)
        if message == format!("http response stream `{request_id}` failed: body delta channel filled before delivery")));
    assert_eq!(body.recv().await.expect("terminal EOF"), None);
    assert_retired(&client, &request_id).await;
    assert_eq!(
        client.inner.http_body_stream_byte_budget.available_permits(),
        MAX_QUEUED_HTTP_BODY_BYTES
    );
}

#[tokio::test(flavor = "current_thread")]
async fn cancelled_sequence_error_recv_keeps_drop_cleanup_armed() {
    let Fixture {
        client,
        mut body,
        request_id,
        _server,
    } = fixture().await;
    handle_server_notification(
        &client.inner,
        body_delta(&request_id, /*seq*/ 2, Vec::new()),
    )
        .await
        .expect("out-of-order frame should enter the real receiver");
    {
        let guard = client.inner.http_body_streams_write_lock.lock().await;
        let mut receive = Box::pin(body.recv());
        assert!(poll_once(receive.as_mut()).is_pending());
        drop(receive);
        drop(body);
        drop(guard);
    }
    assert_retired(&client, &request_id).await;
}

#[tokio::test(flavor = "current_thread")]
async fn eof_retires_route_and_takes_failure_in_one_lock() {
    let Fixture {
        client,
        mut body,
        request_id,
        _server,
    } = fixture().await;
    let budget = Arc::clone(&client.inner.http_body_stream_byte_budget)
        .try_acquire_many_owned(MAX_QUEUED_HTTP_BODY_BYTES as u32)
        .expect("reserve the existing shared budget");
    handle_server_notification(
        &client.inner,
        body_delta(&request_id, /*seq*/ 1, vec![1]),
    )
        .await
        .expect("notification should close the empty queue with a side failure");
    {
        let guard = client.inner.http_body_streams_write_lock.lock().await;
        let mut receive = Box::pin(body.recv());
        assert!(poll_once(receive.as_mut()).is_pending());
        // Tokio's FIFO mutex grants this contender the next turn after one retirement.
        let mut contender = Box::pin(client.inner.http_body_streams_write_lock.lock());
        assert!(poll_once(contender.as_mut()).is_pending());
        drop(guard);
        let Poll::Ready(Err(ExecServerError::Protocol(message))) = poll_once(receive.as_mut()) else {
            panic!("EOF must return its failure without a second lock acquisition");
        };
        assert_eq!(message, format!("http response stream `{request_id}` failed: queued body deltas exceed {MAX_QUEUED_HTTP_BODY_BYTES} bytes"));
        drop(contender);
        drop(receive);
    }
    drop(budget);
    assert_retired(&client, &request_id).await;
}

#[tokio::test(flavor = "current_thread")]
async fn stale_notification_cannot_recreate_a_retired_failure() {
    let Fixture {
        client,
        mut body,
        request_id,
        _server,
    } = fixture().await;
    handle_server_notification(
        &client.inner,
        body_delta(&request_id, /*seq*/ 2, Vec::new()),
    )
        .await
        .expect("out-of-order frame should enter the real receiver");
    let budget = Arc::clone(&client.inner.http_body_stream_byte_budget)
        .try_acquire_many_owned(MAX_QUEUED_HTTP_BODY_BYTES as u32)
        .expect("reserve the existing shared budget");
    let (receive, stale) = {
        let guard = client.inner.http_body_streams_write_lock.lock().await;
        let mut receive = Box::pin(body.recv());
        assert!(poll_once(receive.as_mut()).is_pending());
        let mut stale = Box::pin(handle_server_notification(
            &client.inner,
            body_delta(&request_id, /*seq*/ 3, vec![1]),
        ));
        // This real notification has captured the old sender and now waits behind retirement.
        assert!(poll_once(stale.as_mut()).is_pending());
        drop(guard);
        (receive, stale)
    };
    let (received, notified) = tokio::join!(receive, stale);
    notified.expect("stale notification stays non-fatal for the connection");
    assert!(matches!(received, Err(ExecServerError::Protocol(message))
        if message == format!("http response stream `{request_id}` received seq 2, expected 1")));
    drop(budget);
    assert_retired(&client, &request_id).await;
}
