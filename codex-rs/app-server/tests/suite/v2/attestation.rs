use anyhow::Result;
use anyhow::bail;
use app_test_support::ChatGptAuthFixture;
use app_test_support::TestAppServer;
use app_test_support::to_response;
use app_test_support::write_chatgpt_auth;
use app_test_support::write_models_cache;
use codex_app_server_protocol::AttestationGenerateResponse;
use codex_app_server_protocol::ClientInfo;
use codex_app_server_protocol::InitializeCapabilities;
use codex_app_server_protocol::JSONRPCMessage;
use codex_app_server_protocol::JSONRPCResponse;
use codex_app_server_protocol::RequestId;
use codex_app_server_protocol::ServerRequest;
use codex_app_server_protocol::ThreadStartParams;
use codex_app_server_protocol::ThreadStartResponse;
use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::TurnStartResponse;
use codex_app_server_protocol::UserInput as V2UserInput;
use codex_config::types::AuthCredentialsStoreMode;
use core_test_support::responses;
use core_test_support::responses::WebSocketConnectionConfig;
use core_test_support::responses::start_websocket_server_with_headers;
use core_test_support::skip_if_no_network;
use pretty_assertions::assert_eq;
use std::collections::VecDeque;
use std::path::Path;
use tempfile::TempDir;
use tokio::time::Duration;
use tokio::time::timeout;

const DEFAULT_READ_TIMEOUT: Duration = Duration::from_secs(60);
const ATTESTATION_HEADER: &str = "v1.integration-test";
const APP_SERVER_ATTESTATION_HEADER: &str = r#"{"v":1,"s":0,"t":"v1.integration-test"}"#;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn attestation_generate_round_trip_adds_header_to_responses_websocket_handshake() -> Result<()>
{
    skip_if_no_network!(Ok(()));

    // Prewarm and the user turn can have distinct connection contexts. The
    // scripted listener handles one connection at a time: release the
    // prewarm connection after its response so the turn can complete.
    let websocket_server = start_websocket_server_with_headers(vec![
        WebSocketConnectionConfig {
            requests: vec![vec![
                responses::ev_response_created("warm-1"),
                responses::ev_completed("warm-1"),
            ]],
            response_headers: Vec::new(),
            accept_delay: None,
            close_after_requests: true,
        },
        WebSocketConnectionConfig {
            requests: vec![vec![
                responses::ev_response_created("resp-1"),
                responses::ev_assistant_message("msg-1", "Done"),
                responses::ev_completed("resp-1"),
            ]],
            response_headers: Vec::new(),
            accept_delay: None,
            close_after_requests: true,
        },
    ])
    .await;

    let codex_home = TempDir::new()?;
    write_models_cache(codex_home.path())?;
    create_chatgpt_websocket_config(
        codex_home.path(),
        &websocket_server.uri().replacen("ws://", "http://", 1),
    )?;
    write_chatgpt_auth(
        codex_home.path(),
        ChatGptAuthFixture::new("access-chatgpt").plan_type("pro"),
        AuthCredentialsStoreMode::File,
    )?;

    let mut mcp = TestAppServer::builder()
        .with_codex_home(codex_home.path())
        .with_env_overrides(&[("OPENAI_API_KEY", None)])
        .build()
        .await?;
    let initialized = timeout(
        DEFAULT_READ_TIMEOUT,
        mcp.initialize_with_capabilities(
            ClientInfo {
                name: "codex_desktop".to_string(),
                title: Some("Codex Desktop".to_string()),
                version: "0.1.0".to_string(),
            },
            Some(InitializeCapabilities {
                process_indeterminate: false,
                experimental_api: true,
                request_attestation: true,
                opt_out_notification_methods: None,
                mcp_server_openai_form_elicitation: false,
                extensions: None,
            }),
        ),
    )
    .await??;
    let JSONRPCMessage::Response(_) = initialized else {
        bail!("expected initialize response, got {initialized:?}");
    };

    let mut attestation_requests = 0;
    let mut pending_messages = VecDeque::new();
    let thread_request_id = mcp
        .send_thread_start_request_with_auto_env(ThreadStartParams::default())
        .await?;
    let thread_response: JSONRPCResponse = timeout(
        DEFAULT_READ_TIMEOUT,
        read_response_while_answering_attestation(
            &mut mcp,
            RequestId::Integer(thread_request_id),
            &mut attestation_requests,
            &mut pending_messages,
        ),
    )
    .await??;
    let ThreadStartResponse { thread, .. } = to_response(thread_response)?;

    // Service the startup attestation before sending protocol traffic for a
    // normal turn. Both connections still need a real successful attestation.
    timeout(DEFAULT_READ_TIMEOUT, async {
        while attestation_requests == 0 {
            match mcp.read_next_message().await? {
                JSONRPCMessage::Request(request) => {
                    answer_attestation_generate(
                        &mut mcp,
                        ServerRequest::try_from(request)?,
                        &mut attestation_requests,
                    )
                    .await?;
                }
                message => pending_messages.push_back(message),
            }
        }
        Ok::<(), anyhow::Error>(())
    })
    .await??;
    timeout(
        DEFAULT_READ_TIMEOUT,
        websocket_server.wait_for_request(/*connection_index*/ 0, /*request_index*/ 0),
    )
    .await?;

    let turn_request_id = mcp
        .send_turn_start_request(TurnStartParams {
            thread_id: thread.id,
            client_user_message_id: None,
            input: vec![V2UserInput::Text {
                text: "Hello".to_string(),
                text_elements: Vec::new(),
            }],
            ..Default::default()
        })
        .await?;
    let turn_response: JSONRPCResponse = timeout(
        DEFAULT_READ_TIMEOUT,
        read_response_while_answering_attestation(
            &mut mcp,
            RequestId::Integer(turn_request_id),
            &mut attestation_requests,
            &mut pending_messages,
        ),
    )
    .await??;
    let _: TurnStartResponse = to_response(turn_response)?;

    timeout(DEFAULT_READ_TIMEOUT, async {
        loop {
            let message = match pending_messages.pop_front() {
                Some(message) => message,
                None => mcp.read_next_message().await?,
            };
            match message {
                JSONRPCMessage::Request(request) => {
                    answer_attestation_generate(
                        &mut mcp,
                        ServerRequest::try_from(request)?,
                        &mut attestation_requests,
                    )
                    .await?;
                }
                JSONRPCMessage::Notification(notification)
                    if notification.method == "turn/completed" =>
                {
                    break Ok::<(), anyhow::Error>(());
                }
                _ => {}
            }
        }
    })
    .await??;
    assert!(attestation_requests >= 2);

    let handshakes = websocket_server.handshakes();
    assert_eq!(handshakes.len(), 2);
    for handshake in handshakes {
        assert_eq!(
            handshake.header("x-oai-attestation").as_deref(),
            Some(APP_SERVER_ATTESTATION_HEADER)
        );
    }

    websocket_server.shutdown().await;
    Ok(())
}

// Attestation is a server-to-client request and may precede the response
// being awaited. Handle it inside the caller's existing single deadline.
async fn read_response_while_answering_attestation(
    mcp: &mut TestAppServer,
    expected_id: RequestId,
    attestation_requests: &mut usize,
    pending_messages: &mut VecDeque<JSONRPCMessage>,
) -> Result<JSONRPCResponse> {
    loop {
        let message = if let Some(index) = pending_messages.iter().position(|message| {
            matches!(message, JSONRPCMessage::Response(response) if response.id == expected_id)
                || matches!(message, JSONRPCMessage::Error(error) if error.id == expected_id)
        }) {
            let Some(message) = pending_messages.remove(index) else {
                bail!("buffered response disappeared");
            };
            message
        } else {
            mcp.read_next_message().await?
        };
        match message {
            JSONRPCMessage::Request(request) => {
                answer_attestation_generate(
                    mcp,
                    ServerRequest::try_from(request)?,
                    attestation_requests,
                )
                .await?;
            }
            JSONRPCMessage::Response(response) if response.id == expected_id => {
                return Ok(response);
            }
            JSONRPCMessage::Error(error) if error.id == expected_id => {
                bail!("request failed while answering attestation: {error:?}");
            }
            message => pending_messages.push_back(message),
        }
    }
}

async fn answer_attestation_generate(
    mcp: &mut TestAppServer,
    request: ServerRequest,
    attestation_requests: &mut usize,
) -> Result<()> {
    let ServerRequest::AttestationGenerate { request_id, .. } = request else {
        bail!("expected attestation/generate request, got {request:?}");
    };
    *attestation_requests += 1;
    mcp.send_response(
        request_id,
        serde_json::to_value(AttestationGenerateResponse {
            token: ATTESTATION_HEADER.into(),
        })?,
    )
    .await?;
    Ok(())
}

fn create_chatgpt_websocket_config(codex_home: &Path, server_uri: &str) -> std::io::Result<()> {
    std::fs::write(
        codex_home.join("config.toml"),
        format!(
            r#"
model = "mock-model"
approval_policy = "never"
sandbox_mode = "read-only"

model_provider = "mock_provider"

[model_providers.mock_provider]
name = "Mock ChatGPT provider for test"
base_url = "{server_uri}/v1"
wire_api = "responses"
request_max_retries = 0
stream_max_retries = 0
requires_openai_auth = true
supports_websockets = true
"#
        ),
    )
}
