use super::*;
use crate::{RemoteAppServerConnectArgs, RemoteAppServerEndpoint};
use codex_app_server_protocol::UserInput;
use futures::{SinkExt, StreamExt};
use serde_json::{Value, json};
use tokio::net::{TcpListener, TcpStream};
use tokio::time::{Duration, timeout};
use tokio_tungstenite::{WebSocketStream, accept_async};
use tokio_tungstenite::tungstenite::Message;

fn params(text: String) -> TurnStartParams {
    TurnStartParams {
        thread_id: "observed-thread".to_string(),
        client_user_message_id: Some("original-public-message".to_string()),
        input: vec![UserInput::Text { text, text_elements: Vec::new() }],
        model: Some("observed-model".to_string()),
        environments: Some(Vec::new()),
        ..Default::default()
    }
}

async fn read(ws: &mut WebSocketStream<TcpStream>) -> Value {
    let frame = timeout(Duration::from_secs(5), ws.next()).await
        .expect("bounded read").expect("frame").expect("valid frame");
    let Message::Text(text) = frame else { panic!("expected text frame") };
    serde_json::from_str(&text).expect("valid JSON")
}

async fn send(ws: &mut WebSocketStream<TcpStream>, value: Value) {
    ws.send(Message::Text(value.to_string().into())).await.expect("send");
}

#[derive(Clone, Copy)]
enum Reply { Success, Rejected, Malformed }

async fn server(reply: Reply) -> (RemoteAppServerClient, tokio::task::JoinHandle<Value>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("listen");
    let address = listener.local_addr().expect("address");
    let task = tokio::spawn(async move {
        let (stream, _) = listener.accept().await.expect("accept");
        let mut ws = accept_async(stream).await.expect("websocket");
        let initialize = read(&mut ws).await;
        assert_eq!(initialize["method"], "initialize");
        send(&mut ws, json!({"id": initialize["id"], "result": {
            "userAgent": "codex_cli_rs/9.8.7-test (Test OS; x86_64) rust",
            "codexHome": "/server/observed-home"
        }})).await;
        assert_eq!(read(&mut ws).await["method"], "initialized");
        let request = read(&mut ws).await;
        assert_eq!(request["method"], "turn/start");
        let response = match reply {
            Reply::Success => json!({"id": request["id"], "result": {"turn": {
                "id": "observed-turn", "items": [], "status": "inProgress", "error": null
            }}}),
            Reply::Rejected => json!({"id": request["id"], "error": {
                "code": -32602, "message": "actual test rejection", "data": null
            }}),
            Reply::Malformed => json!({"id": request["id"], "result": {"turn": {
                "id": 17, "items": [], "status": "inProgress", "error": null
            }}}),
        };
        send(&mut ws, response).await;
        let next = timeout(Duration::from_secs(5), ws.next()).await.expect("bounded close");
        assert!(matches!(next, None | Some(Ok(Message::Close(_)))));
        request
    });
    let client = RemoteAppServerClient::connect(RemoteAppServerConnectArgs {
        endpoint: RemoteAppServerEndpoint::WebSocket {
            websocket_url: format!("ws://{address}"), auth_token: None,
        },
        client_name: "app-server-observed-turn-test".to_string(),
        client_version: "0.0.0-test".to_string(),
        experimental_api: true,
        mcp_server_openai_form_elicitation: false,
        opt_out_notification_methods: Vec::new(),
        channel_capacity: 8,
    }).await.expect("initialized actual client");
    (client, task)
}

#[test]
fn full_serialization_accepts_exact_byte_limit_and_rejects_utf8_overflow() {
    let overhead = serialize_params(&params(String::new())).expect("base").len();
    let fitting = params("x".repeat(MAX_OBSERVED_TURN_START_PARAMS_BYTES_V1 - overhead));
    assert_eq!(serialize_params(&fitting).expect("exact limit").len(), MAX_OBSERVED_TURN_START_PARAMS_BYTES_V1);
    let overflow = params("x".repeat(MAX_OBSERVED_TURN_START_PARAMS_BYTES_V1 - overhead + 1));
    assert!(matches!(serialize_params(&overflow), Err(RemoteObservedTurnStartErrorV1::ParamsTooLarge)));
    let utf8_overflow = params("界".repeat(MAX_OBSERVED_TURN_START_PARAMS_BYTES_V1 / 2));
    assert!(matches!(serialize_params(&utf8_overflow), Err(RemoteObservedTurnStartErrorV1::ParamsTooLarge)));
}

#[tokio::test]
async fn actual_request_matches_complete_params_and_oversize_is_never_dispatched() {
    let (client, server) = server(Reply::Success).await;
    let oversized = client.start_turn_observed_v1(RequestId::Integer(20),
        params("x".repeat(MAX_OBSERVED_TURN_START_PARAMS_BYTES_V1))).await;
    assert!(matches!(oversized, Err(RemoteObservedTurnStartErrorV1::ParamsTooLarge)));
    let original = params("public text: 中文 and \"quoted\" content".to_string());
    let expected = serde_json::to_value(&original).expect("expected params");
    let observed = client.start_turn_observed_v1(RequestId::Integer(21), original).await.expect("actual response");
    assert_eq!(serde_json::from_slice::<Value>(observed.params_payload()).expect("recorded params"), expected);
    assert_eq!(observed.response().request_id(), &RequestId::Integer(21));
    assert_eq!(observed.response().method(), "turn/start");
    assert!(observed.response().connection_id() > 0);
    assert_eq!(observed.response().server_version(), Some("9.8.7-test"));
    assert_eq!(observed.response().codex_home(), Some("/server/observed-home"));
    assert_eq!(observed.response().response().turn.id, "observed-turn");
    assert!(!format!("{observed:?}").contains("public text"));
    client.shutdown().await.expect("shutdown");
    let actual = server.await.expect("server");
    assert_eq!(actual["id"], 21);
    assert_eq!(actual["params"], expected);
}

#[tokio::test]
async fn actual_server_rejection_retains_request_provenance_without_success() {
    let (client, server) = server(Reply::Rejected).await;
    let error = client.start_turn_observed_v1(RequestId::Integer(22), params("test".to_string()))
        .await.expect_err("server error cannot produce success");
    let RemoteObservedTurnStartErrorV1::Request(RemoteObservedTypedRequestError::Server { observed }) = error
        else { panic!("expected actual server error") };
    assert_eq!(observed.method(), "turn/start");
    assert_eq!(observed.request_id(), &RequestId::Integer(22));
    assert_eq!(observed.error().code, -32602);
    assert_eq!(observed.codex_home(), Some("/server/observed-home"));
    client.shutdown().await.expect("shutdown");
    assert_eq!(server.await.expect("server")["id"], 22);
}

#[tokio::test]
async fn malformed_actual_response_cannot_construct_observed_exchange() {
    let (client, server) = server(Reply::Malformed).await;
    let error = client.start_turn_observed_v1(RequestId::Integer(23), params("test".to_string()))
        .await.expect_err("wrong response type cannot produce success");
    assert!(matches!(error, RemoteObservedTurnStartErrorV1::Request(
        RemoteObservedTypedRequestError::Deserialize { .. })));
    client.shutdown().await.expect("shutdown");
    assert_eq!(server.await.expect("server")["id"], 23);
}
