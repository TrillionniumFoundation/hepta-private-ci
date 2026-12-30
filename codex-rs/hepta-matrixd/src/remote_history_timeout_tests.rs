use std::sync::Arc;
use std::sync::atomic::AtomicI64;
use std::time::Duration;

use anyhow::Context;
use anyhow::Result;
use codex_app_server_client::RemoteAppServerClient;
use codex_app_server_client::RemoteAppServerConnectArgs;
use codex_app_server_client::RemoteAppServerEndpoint;
use codex_app_server_protocol::JSONRPCMessage;
use codex_app_server_protocol::JSONRPCRequest;
use codex_app_server_protocol::JSONRPCResponse;
use codex_app_server_protocol::SortDirection;
use codex_app_server_protocol::ThreadItemsListParams;
use codex_app_server_protocol::ThreadTurnsListParams;
use codex_app_server_protocol::TurnItemsView;
use futures::SinkExt;
use futures::StreamExt;
use pretty_assertions::assert_eq;
use tokio::net::TcpListener;
use tokio::net::TcpStream;
use tokio::sync::oneshot;
use tokio::time::Instant;
use tokio::time::timeout;
use tokio_tungstenite::WebSocketStream;
use tokio_tungstenite::accept_async;
use tokio_tungstenite::tungstenite::Message;

use super::MatrixAppServerTransport;
use super::MatrixBridgeError;
use super::RemoteMatrixAppServerTransport;

async fn receive_message(stream: &mut WebSocketStream<TcpStream>) -> Result<JSONRPCMessage> {
    loop {
        match stream
            .next()
            .await
            .context("peer closed before JSON-RPC message")??
        {
            Message::Text(text) => return Ok(serde_json::from_str(&text)?),
            Message::Ping(payload) => stream.send(Message::Pong(payload)).await?,
            Message::Pong(_) => {}
            other => anyhow::bail!("unexpected WebSocket message: {other:?}"),
        }
    }
}

async fn receive_request(stream: &mut WebSocketStream<TcpStream>) -> Result<JSONRPCRequest> {
    match receive_message(stream).await? {
        JSONRPCMessage::Request(request) => Ok(request),
        other => anyhow::bail!("expected a request, got {other:?}"),
    }
}

async fn send_response(
    stream: &mut WebSocketStream<TcpStream>,
    request: JSONRPCRequest,
    result: serde_json::Value,
) -> Result<()> {
    let response = JSONRPCMessage::Response(JSONRPCResponse {
        id: request.id,
        result,
    });
    stream
        .send(Message::Text(serde_json::to_string(&response)?.into()))
        .await?;
    Ok(())
}

fn turns_request() -> ThreadTurnsListParams {
    ThreadTurnsListParams {
        thread_id: "history-thread".to_string(),
        cursor: None,
        limit: Some(100),
        sort_direction: Some(SortDirection::Desc),
        items_view: Some(TurnItemsView::NotLoaded),
    }
}

#[tokio::test]
async fn history_timeouts_preserve_connection_and_ignore_late_page_responses() -> Result<()> {
    let listener = TcpListener::bind("127.0.0.1:0").await?;
    let address = listener.local_addr()?;
    let (observed_tx, observed_rx) = oneshot::channel();
    let peer = tokio::spawn(async move {
        let (socket, _) = listener.accept().await?;
        let mut stream = accept_async(socket).await?;
        let initialize = receive_request(&mut stream).await?;
        assert_eq!(initialize.method, "initialize");
        send_response(
            &mut stream,
            initialize,
            serde_json::json!({"userAgent": "matrix-history-test/1"}),
        )
        .await?;
        let initialized = receive_message(&mut stream).await?;
        assert!(matches!(
            initialized,
            JSONRPCMessage::Notification(notification) if notification.method == "initialized"
        ));

        let mut held = Vec::new();
        for _ in 0..3 {
            held.push(receive_request(&mut stream).await?);
        }
        let mut methods = held
            .iter()
            .map(|request| request.method.clone())
            .collect::<Vec<_>>();
        methods.sort();
        observed_tx
            .send(methods)
            .map_err(|_| anyhow::anyhow!("history observer dropped"))?;

        // Keep the connection alive while all three reads reach their deadline.
        // Old responses arrive only after the caller has requested a fresh page.
        let next_page = receive_request(&mut stream).await?;
        assert_eq!(next_page.method, "thread/turns/list");
        for request in held {
            assert_ne!(request.id, next_page.id);
            send_response(
                &mut stream,
                request,
                serde_json::json!({
                    "data": [],
                    "nextCursor": "stale-page",
                    "backwardsCursor": null
                }),
            )
            .await?;
        }
        send_response(
            &mut stream,
            next_page,
            serde_json::json!({"data": [], "nextCursor": null, "backwardsCursor": null}),
        )
        .await?;

        while let Some(message) = stream.next().await {
            if matches!(message?, Message::Close(_)) {
                break;
            }
        }
        Ok::<(), anyhow::Error>(())
    });

    let client = RemoteAppServerClient::connect(RemoteAppServerConnectArgs {
        endpoint: RemoteAppServerEndpoint::WebSocket {
            websocket_url: format!("ws://{address}"),
            auth_token: None,
        },
        client_name: "matrix-history-test".to_string(),
        client_version: "1".to_string(),
        experimental_api: true,
        mcp_server_openai_form_elicitation: false,
        opt_out_notification_methods: Vec::new(),
        channel_capacity: 8,
    })
    .await?;
    let transport = RemoteMatrixAppServerTransport {
        request_handle: client.request_handle(),
        next_request_id: Arc::new(AtomicI64::new(/*v*/ 1)),
    };

    let started = Instant::now();
    let (thread, turns, items) = timeout(Duration::from_secs(/*secs*/ 10), async {
        tokio::join!(
            transport.read_thread("history-thread".to_string()),
            transport.list_turns(turns_request()),
            transport.list_items(ThreadItemsListParams {
                thread_id: "history-thread".to_string(),
                turn_id: Some("history-turn".to_string()),
                cursor: None,
                limit: Some(100),
                sort_direction: Some(SortDirection::Asc),
            }),
        )
    })
    .await
    .context("history reads failed to reach their deadlines")?;
    assert!(started.elapsed() >= Duration::from_secs(/*secs*/ 5));
    assert_eq!(
        timeout(Duration::from_secs(/*secs*/ 1), observed_rx).await??,
        vec!["thread/items/list", "thread/read", "thread/turns/list"]
    );
    for result in [thread.map(|_| ()), turns.map(|_| ()), items.map(|_| ())] {
        match result {
            Err(MatrixBridgeError::AppServer(message)) => {
                assert_eq!(message, "persisted Matrix turn observation timed out");
            }
            other => anyhow::bail!("expected a history timeout, got {other:?}"),
        }
    }

    let page = timeout(
        Duration::from_secs(/*secs*/ 2),
        transport.list_turns(turns_request()),
    )
    .await??;
    assert!(page.data.is_empty());
    assert_eq!(page.next_cursor, None);
    assert_eq!(page.backwards_cursor, None);
    client.shutdown().await?;
    timeout(Duration::from_secs(/*secs*/ 2), peer).await???;
    Ok(())
}
