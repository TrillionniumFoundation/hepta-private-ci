use std::time::Duration;

use codex_app_server_client::RemoteAppServerConnectArgs;
use codex_app_server_client::RemoteAppServerEndpoint;
use codex_app_server_protocol::ThreadQueueReconcileMode;
use codex_hepta_codex_adapter::hmi::HmiBindingV1;
use codex_hepta_codex_adapter::hmi::HmiConnectionV1;
use codex_hepta_codex_adapter::hmi::HmiEventKindV1;
use codex_hepta_codex_adapter::hmi::HmiObservedTextTurnV1;
use futures::SinkExt;
use futures::StreamExt;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use tokio::net::TcpListener;
use tokio::net::TcpStream;
use tokio_tungstenite::WebSocketStream;
use tokio_tungstenite::accept_async;
use tokio_tungstenite::tungstenite::Message;

type Socket = WebSocketStream<TcpStream>;
const PEER_DEADLINE: Duration = Duration::from_secs(10);
const REQUEST: &str = "observed-source:one";

pub(super) fn binding() -> HmiBindingV1 {
    HmiBindingV1 {
        principal_id: "user:observed-source-test".into(),
        device_id: "device:observed-source-test".into(),
        device_generation: 2,
        organ_id: "hmi:observed-source-test".into(),
        logical_session_id: "logical:observed-source-test".into(),
        organ_generation: 7,
        thread_id: "thread:observed-source-test".into(),
        app_server_session_id: "session:observed-source-test".into(),
        codex_home: "/fixture/.codex".into(),
        app_server_version: "9.8.7-test".into(),
    }
}

async fn read(socket: &mut Socket) -> Value {
    loop {
        match tokio::time::timeout(PEER_DEADLINE, socket.next())
            .await
            .expect("bounded peer read")
            .expect("socket frame")
            .expect("valid socket")
        {
            Message::Text(text) => return serde_json::from_str(text.as_str()).expect("JSON RPC"),
            Message::Ping(bytes) => socket.send(Message::Pong(bytes)).await.expect("pong"),
            other => panic!("unexpected peer frame: {other:?}"),
        }
    }
}

async fn send(socket: &mut Socket, value: Value) {
    tokio::time::timeout(
        PEER_DEADLINE,
        socket.send(Message::Text(value.to_string().into())),
    )
    .await
    .expect("bounded peer send")
    .expect("JSON RPC send");
}

async fn reply(socket: &mut Socket, request: &Value, value: Value) {
    send(
        socket,
        json!({"jsonrpc":"2.0","id":request["id"],"result":value}),
    )
    .await;
}

async fn notify(socket: &mut Socket, method: &str, params: Value) {
    send(
        socket,
        json!({"jsonrpc":"2.0","method":method,"params":params}),
    )
    .await;
}

/// The only capture factory in these controls uses the public transport owner.
pub(super) async fn capture(input: &str, output: &str) -> HmiObservedTextTurnV1 {
    let listener = TcpListener::bind("127.0.0.1:0")
        .await
        .expect("loopback bind");
    let endpoint = format!("ws://{}", listener.local_addr().expect("loopback address"));
    let output = output.to_owned();
    let (release, released) = tokio::sync::oneshot::channel();
    let mut peer = tokio::spawn(async move {
        let connection = tokio::time::timeout(PEER_DEADLINE, listener.accept())
            .await
            .expect("bounded peer accept")
            .expect("peer accept")
            .0;
        let mut socket = tokio::time::timeout(PEER_DEADLINE, accept_async(connection))
            .await
            .expect("bounded handshake")
            .expect("websocket handshake");
        let initialize = read(&mut socket).await;
        assert_eq!(initialize["method"], "initialize");
        reply(
            &mut socket,
            &initialize,
            json!({"userAgent":"codex_cli_rs/9.8.7-test (fixture)","codexHome":"/fixture/.codex"}),
        )
        .await;
        assert_eq!(read(&mut socket).await["method"], "initialized");
        let resume = read(&mut socket).await;
        assert_eq!(resume["method"], "thread/resume");
        assert_eq!(resume["params"]["threadId"], binding().thread_id);
        assert_eq!(resume["params"]["excludeTurns"], true);
        let cwd = std::env::current_dir().expect("fixture cwd");
        reply(&mut socket, &resume, json!({
            "thread":{"id":binding().thread_id,"sessionId":binding().app_server_session_id,
                "preview":"","ephemeral":false,"modelProvider":"fixture","createdAt":1,"updatedAt":2,
                "status":{"type":"idle"},"cwd":cwd,"cliVersion":"test","source":"appServer","turns":[]},
            "model":"fixture","modelProvider":"fixture","cwd":cwd,"approvalPolicy":"never",
            "approvalsReviewer":"user","sandbox":{"type":"readOnly","networkAccess":false},
            "reasoningEffort":null
        })).await;
        let request = read(&mut socket).await;
        assert_eq!(request["method"], "thread/queue/reconcile");
        assert_eq!(request["params"]["threadId"], binding().thread_id);
        let params = &request["params"];
        reply(&mut socket, &request, json!({
            "clientUserMessageId":params["clientUserMessageId"],"payloadSha256":params["expectedPayloadSha256"],
            "outcome":{"type":"queued","created":true,"queuedSubmission":{"id":"queue:observed-source-test",
                "input":params["input"],"clientUserMessageId":params["clientUserMessageId"]}}
        })).await;
        notify(
            &mut socket,
            "item/started",
            json!({
                "threadId":binding().thread_id,"turnId":"turn:observed-source-test","startedAtMs":1,
                "item":{"type":"userMessage","id":"user:one","content":params["input"],
                    "clientId":params["clientUserMessageId"]}
            }),
        )
        .await;
        notify(&mut socket, "item/completed", json!({
            "threadId":binding().thread_id,"turnId":"turn:observed-source-test","completedAtMs":2,
            "item":{"type":"agentMessage","id":"answer:one","text":output}
        })).await;
        notify(
            &mut socket,
            "turn/completed",
            json!({
                "threadId":binding().thread_id,"turn":{"id":"turn:observed-source-test",
                    "items":[],"status":"completed","error":null}
            }),
        )
        .await;
        let _ = released.await;
        let _ = socket.close(None).await;
    });
    let mut connection = HmiConnectionV1::connect(
        RemoteAppServerConnectArgs {
            endpoint: RemoteAppServerEndpoint::WebSocket {
                websocket_url: endpoint,
                auth_token: None,
            },
            client_name: "observed-source-control".into(),
            client_version: "test".into(),
            experimental_api: true,
            mcp_server_openai_form_elicitation: false,
            opt_out_notification_methods: Vec::new(),
            channel_capacity: 8,
        },
        binding(),
        /*event_capacity*/ 32,
        Duration::from_secs(15),
    )
    .await
    .expect("actual HMI connection");
    connection
        .requests
        .submit_text(
            /*current_generation*/ 7,
            /*sequence*/ 1,
            REQUEST,
            input,
            ThreadQueueReconcileMode::AllowIfAbsent,
        )
        .await
        .expect("actual HMI admission");
    let terminal = tokio::time::timeout(PEER_DEADLINE, async {
        for _ in 0..16 {
            let event = connection
                .events
                .next()
                .await
                .expect("actual event")
                .expect("live HMI");
            if matches!(event.kind, HmiEventKindV1::Terminal { .. }) {
                return event;
            }
        }
        panic!("bounded actual HMI terminal not observed");
    })
    .await
    .expect("bounded terminal observation");
    let captured = connection
        .requests
        .capture_observed_text_turn(&terminal.scope, REQUEST, input);
    let _ = release.send(());
    connection.events.shutdown().await.expect("HMI shutdown");
    match tokio::time::timeout(PEER_DEADLINE, &mut peer).await {
        Ok(result) => result.expect("peer completion"),
        Err(_) => {
            peer.abort();
            let _ = peer.await;
            panic!("peer did not terminate after HMI shutdown");
        }
    }
    captured.expect("owner-minted complete observed text")
}
