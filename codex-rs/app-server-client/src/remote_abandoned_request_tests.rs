use std::error::Error;
use std::io::Error as IoError;
use std::io::ErrorKind;
use std::time::Duration;

use codex_app_server_protocol::ClientRequest;
use codex_app_server_protocol::JSONRPCMessage;
use codex_app_server_protocol::JSONRPCRequest;
use codex_app_server_protocol::JSONRPCResponse;
use codex_app_server_protocol::RequestId;
use codex_app_server_protocol::ThreadReadParams;
use futures::SinkExt;
use futures::StreamExt;
use pretty_assertions::assert_eq;
use tokio::net::TcpListener;
use tokio::net::TcpStream;
use tokio::sync::oneshot;
use tokio::task::JoinHandle;
use tokio::time::timeout;
use tokio_tungstenite::WebSocketStream;
use tokio_tungstenite::accept_async;
use tokio_tungstenite::tungstenite::Message;

use super::RemoteAppServerClient;
use super::RemoteAppServerConnectArgs;
use super::RemoteAppServerEndpoint;
use crate::AppServerEvent;
use crate::RequestResult;

type TestResult<T = ()> = Result<T, Box<dyn Error + Send + Sync>>;

async fn receive_message(stream: &mut WebSocketStream<TcpStream>) -> TestResult<JSONRPCMessage> {
    loop {
        let message = stream.next().await.ok_or_else(|| {
            IoError::new(ErrorKind::UnexpectedEof, "peer closed before request")
        })??;
        match message {
            Message::Text(text) => return Ok(serde_json::from_str(&text)?),
            Message::Ping(payload) => stream.send(Message::Pong(payload)).await?,
            Message::Pong(_) => {}
            other => return Err(IoError::other(format!("unexpected message: {other:?}")).into()),
        }
    }
}

async fn receive_request(stream: &mut WebSocketStream<TcpStream>) -> TestResult<JSONRPCRequest> {
    match receive_message(stream).await? {
        JSONRPCMessage::Request(request) => Ok(request),
        other => Err(IoError::other(format!("expected request, got {other:?}")).into()),
    }
}

fn read_request(id: &str) -> ClientRequest {
    ClientRequest::ThreadRead {
        request_id: RequestId::String(id.to_string()),
        params: ThreadReadParams {
            thread_id: "abandoned-history-thread".to_string(),
            include_turns: false,
        },
    }
}

async fn cancel_sent_request(
    task: JoinHandle<std::io::Result<RequestResult>>,
    received: oneshot::Receiver<()>,
) -> TestResult {
    timeout(Duration::from_secs(/*secs*/ 2), received).await??;
    task.abort();
    match timeout(Duration::from_secs(/*secs*/ 2), task).await? {
        Err(error) => assert!(error.is_cancelled()),
        Ok(_) => return Err(IoError::other("held request completed before cancellation").into()),
    }
    Ok(())
}

#[tokio::test]
async fn abandoned_requests_preserve_ids_then_close_at_connection_capacity() -> TestResult {
    let listener = TcpListener::bind("127.0.0.1:0").await?;
    let address = listener.local_addr()?;
    let (active_tx, active_rx) = oneshot::channel();
    let (first_tx, first_rx) = oneshot::channel();
    let (second_tx, second_rx) = oneshot::channel();
    let peer = tokio::spawn(async move {
        let (socket, _) = listener.accept().await?;
        let mut stream = accept_async(socket).await?;
        let initialize = receive_request(&mut stream).await?;
        assert_eq!(initialize.method, "initialize");
        let response = JSONRPCMessage::Response(JSONRPCResponse {
            id: initialize.id,
            result: serde_json::json!({"userAgent": "abandoned-request-test/1"}),
        });
        stream
            .send(Message::Text(serde_json::to_string(&response)?.into()))
            .await?;
        assert!(matches!(
            receive_message(&mut stream).await?,
            JSONRPCMessage::Notification(notification) if notification.method == "initialized"
        ));

        let active = receive_request(&mut stream).await?;
        assert_eq!(active.method, "thread/read");
        assert_eq!(active.id, RequestId::String("active".to_string()));
        active_tx
            .send(())
            .map_err(|_| IoError::other("active observer dropped"))?;

        let first = receive_request(&mut stream).await?;
        assert_eq!(first.method, "thread/read");
        assert_eq!(first.id, RequestId::String("first".to_string()));
        first_tx
            .send(())
            .map_err(|_| IoError::other("first observer dropped"))?;

        // The duplicate request must be refused locally while the original
        // response is still outstanding, so the next wire request is second.
        let second = receive_request(&mut stream).await?;
        assert_eq!(second.method, "thread/read");
        assert_eq!(second.id, RequestId::String("second".to_string()));
        second_tx
            .send(())
            .map_err(|_| IoError::other("second observer dropped"))?;

        // No held request receives a response. The active receiver does not
        // count toward the abandoned limit; the third canceled-path request
        // must not reach the socket once the other two receivers are canceled.
        loop {
            match stream.next().await {
                None | Some(Err(_)) | Some(Ok(Message::Close(_))) => break,
                Some(Ok(Message::Ping(payload))) => {
                    stream.send(Message::Pong(payload)).await?;
                }
                Some(Ok(Message::Pong(_))) => {}
                Some(Ok(other)) => {
                    return Err(IoError::other(format!(
                        "request exceeded retention bound: {other:?}"
                    ))
                    .into());
                }
            }
        }
        Ok::<(), Box<dyn Error + Send + Sync>>(())
    });

    let mut client = RemoteAppServerClient::connect(RemoteAppServerConnectArgs {
        endpoint: RemoteAppServerEndpoint::WebSocket {
            websocket_url: format!("ws://{address}"),
            auth_token: None,
        },
        client_name: "abandoned-request-test".to_string(),
        client_version: "1".to_string(),
        experimental_api: false,
        mcp_server_openai_form_elicitation: false,
        opt_out_notification_methods: Vec::new(),
        channel_capacity: 2,
    })
    .await?;

    let active_handle = client.request_handle();
    let active = tokio::spawn(async move { active_handle.request(read_request("active")).await });
    timeout(Duration::from_secs(/*secs*/ 2), active_rx).await??;

    let first_handle = client.request_handle();
    let first = tokio::spawn(async move { first_handle.request(read_request("first")).await });
    cancel_sent_request(first, first_rx).await?;

    let duplicate = timeout(
        Duration::from_secs(/*secs*/ 2),
        client.request(read_request("first")),
    )
    .await?
    .err()
    .ok_or_else(|| IoError::other("abandoned request ID was incorrectly released"))?;
    assert_eq!(duplicate.kind(), ErrorKind::InvalidInput);
    assert_eq!(
        duplicate.to_string(),
        "duplicate remote app-server request id `first`"
    );

    let second_handle = client.request_handle();
    let second = tokio::spawn(async move { second_handle.request(read_request("second")).await });
    cancel_sent_request(second, second_rx).await?;

    let exhausted = timeout(
        Duration::from_secs(/*secs*/ 2),
        client.request(read_request("third")),
    )
    .await?
    .err()
    .ok_or_else(|| IoError::other("abandoned requests exceeded connection capacity"))?;
    assert_eq!(exhausted.kind(), ErrorKind::ConnectionAborted);
    assert_eq!(
        exhausted.to_string(),
        "remote app-server abandoned request capacity reached; reconnect"
    );
    let active_error = timeout(Duration::from_secs(/*secs*/ 2), active)
        .await??
        .err()
        .ok_or_else(|| IoError::other("active request survived connection termination"))?;
    assert_eq!(active_error.kind(), ErrorKind::ConnectionAborted);
    assert_eq!(
        active_error.to_string(),
        "remote app-server abandoned request capacity reached; reconnect"
    );
    assert!(matches!(
        timeout(Duration::from_secs(/*secs*/ 2), client.next_event()).await?,
        Some(AppServerEvent::Disconnected { message })
            if message == "remote app-server abandoned request capacity reached; reconnect"
    ));

    // Observe the worker dropping the live socket before explicit client
    // shutdown, rather than making test cleanup stand in for reclamation.
    timeout(Duration::from_secs(/*secs*/ 2), peer).await???;
    client.shutdown().await?;
    Ok(())
}
