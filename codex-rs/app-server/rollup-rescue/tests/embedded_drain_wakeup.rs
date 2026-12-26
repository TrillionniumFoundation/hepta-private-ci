#![cfg(unix)]

use anyhow::Context;
use anyhow::Result;
use anyhow::bail;
use anyhow::ensure;
use app_test_support::create_final_assistant_message_sse_response;
use codex_app_server::AppServerDrainHandle;
use codex_app_server::AppServerRuntimeOptions;
use codex_app_server::AppServerTransport;
use codex_app_server::AppServerWebsocketAuthSettings;
use codex_app_server::PluginStartupTasks;
use codex_app_server::RemoteControlStartupMode;
use codex_app_server::run_main_with_transport_options;
use codex_app_server_protocol::ThreadStartParams;
use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::UserInput;
use codex_arg0::Arg0DispatchPaths;
use codex_config::LoaderOverrides;
use codex_protocol::protocol::SessionSource;
use codex_utils_absolute_path::AbsolutePathBuf;
use codex_utils_cli::CliConfigOverrides;
use core_test_support::streaming_sse::StreamingSseChunk;
use core_test_support::streaming_sse::start_streaming_sse_server;
use futures::SinkExt;
use futures::StreamExt;
use serde_json::Value;
use serde_json::json;
use std::fs;
use std::io;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Stdio;
use std::time::Duration;
use tokio::net::UnixStream;
use tokio::process::Command;
use tokio::sync::oneshot;
use tokio::time::sleep;
use tokio::time::timeout;
use tokio_tungstenite::WebSocketStream;
use tokio_tungstenite::client_async;
use tokio_tungstenite::tungstenite::Message;

const CHILD: &str = "embedded_drain_wakeup_child";
const FIXTURE_ENV: &str = "HEPTA_EMBEDDED_DRAIN_WAKEUP_FIXTURE";
const MARKER: &str = "original isolated embedded-drain fixture\n";
const COMPLETED: &str = "embedded drain real turn completed without wakeup messages";
const RPC_TIMEOUT: Duration = Duration::from_secs(10);
const HOST_TIMEOUT: Duration = Duration::from_secs(25);
const CHILD_TIMEOUT: Duration = Duration::from_secs(40);
const OUTPUT_LIMIT: u64 = 1024 * 1024;
const FINAL_TEXT: &str = "The original controlled turn completed.";

#[tokio::test]
async fn public_embedded_drain_wakes_on_final_turn_without_os_signals() -> Result<()> {
    // Only the child changes its AppServer home. The shared test runner's
    // environment and signal subscriptions remain untouched.
    let fixture = tempfile::tempdir()?;
    let fixture_home = fixture.path().join("codex");
    fs::create_dir(&fixture_home)?;
    fs::set_permissions(&fixture_home, fs::Permissions::from_mode(0o700))?;
    let fixture_home = fs::canonicalize(fixture_home)?;
    fs::write(fixture_home.join("embedded-drain.marker"), MARKER)?;
    let stdout_path = fixture.path().join("child.stdout");
    let stderr_path = fixture.path().join("child.stderr");
    let mut child = Command::new(std::env::current_exe()?)
        .args([
            "--exact",
            CHILD,
            "--ignored",
            "--nocapture",
            "--test-threads=1",
        ])
        .env(FIXTURE_ENV, &fixture_home)
        .env("CODEX_HOME", &fixture_home)
        .env(codex_state::SQLITE_HOME_ENV, &fixture_home)
        .env_remove("CODEX_APP_SERVER_TEST_USER_CONFIG_FILE")
        .env_remove("CODEX_EXEC_SERVER_URL")
        .env_remove("CODEX_EXEC_SERVER_NOISE_REGISTRY_URL")
        .env_remove("CODEX_EXEC_SERVER_NOISE_ENVIRONMENT_ID")
        .env_remove("CODEX_EXEC_SERVER_NOISE_AUTH_TOKEN")
        .env_remove("CODEX_EXEC_SERVER_NOISE_CHATGPT_ACCOUNT_ID")
        .current_dir(&fixture_home)
        .stdin(Stdio::null())
        .stdout(fs::File::create(&stdout_path)?)
        .stderr(fs::File::create(&stderr_path)?)
        .kill_on_drop(true)
        .spawn()?;
    let status = timeout(CHILD_TIMEOUT, async {
        loop {
            ensure!(
                fs::metadata(&stdout_path)?.len() + fs::metadata(&stderr_path)?.len()
                    <= OUTPUT_LIMIT,
                "isolated drain child exceeded its output bound"
            );
            if let Some(status) = child.try_wait()? {
                return Ok::<_, anyhow::Error>(status);
            }
            sleep(Duration::from_millis(10)).await;
        }
    })
    .await;
    let status = match status {
        Ok(Ok(status)) => status,
        outcome => {
            let _ = child.start_kill();
            let _ = timeout(Duration::from_secs(5), child.wait()).await;
            bail!("isolated drain child did not complete: {outcome:?}");
        }
    };
    let stdout = fs::read_to_string(stdout_path)?;
    let stderr = fs::read_to_string(stderr_path)?;
    ensure!(
        status.success(),
        "isolated drain child failed: {status}\n{stdout}\n{stderr}"
    );
    ensure!(
        stdout.contains(COMPLETED),
        "the real host workflow did not finish"
    );
    Ok(())
}

struct RpcClient {
    socket: WebSocketStream<UnixStream>,
    pending: Vec<Value>,
    received: usize,
    next_id: i64,
}

impl RpcClient {
    async fn connect(path: &Path) -> Result<Self> {
        let stream = timeout(RPC_TIMEOUT, async {
            loop {
                match UnixStream::connect(path).await {
                    Ok(stream) => return Ok::<_, io::Error>(stream),
                    Err(error)
                        if matches!(
                            error.kind(),
                            io::ErrorKind::NotFound | io::ErrorKind::ConnectionRefused
                        ) =>
                    {
                        sleep(Duration::from_millis(10)).await;
                    }
                    Err(error) => return Err(error),
                }
            }
        })
        .await??;
        let (socket, _) = timeout(RPC_TIMEOUT, client_async("ws://localhost/", stream)).await??;
        Ok(Self {
            socket,
            pending: Vec::new(),
            received: 0,
            next_id: 1,
        })
    }

    async fn receive(&mut self, predicate: impl Fn(&Value) -> bool) -> Result<Value> {
        timeout(RPC_TIMEOUT, async {
            loop {
                if let Some(index) = self.pending.iter().position(&predicate) {
                    return Ok(self.pending.remove(index));
                }
                let frame = self
                    .socket
                    .next()
                    .await
                    .context("RPC closed before final notification")??;
                match frame {
                    Message::Text(text) => {
                        self.received += 1;
                        ensure!(self.received <= 256, "unexpected RPC notification flood");
                        self.pending.push(serde_json::from_str(&text)?);
                    }
                    Message::Close(_) => bail!("peer closed before the required notification"),
                    Message::Ping(_) => bail!("fixture must not use heartbeat traffic as a wakeup"),
                    _ => {}
                }
            }
        })
        .await?
    }

    async fn request(&mut self, method: &str, params: Value) -> Result<Value> {
        let id = self.next_id;
        self.next_id += 1;
        self.socket
            .send(Message::Text(
                json!({ "id": id, "method": method, "params": params })
                    .to_string()
                    .into(),
            ))
            .await?;
        let response = self
            .receive(|value| value.get("id") == Some(&json!(id)))
            .await?;
        ensure!(
            response.get("error").is_none(),
            "RPC request failed: {response}"
        );
        Ok(response["result"].clone())
    }

    async fn initialize(&mut self) -> Result<()> {
        self.request(
            "initialize",
            json!({
                "clientInfo": { "name": "embedded-drain-wakeup", "version": "0.0.0" },
                "capabilities": { "experimentalApi": true },
            }),
        )
        .await?;
        self.socket
            .send(Message::Text(
                json!({ "method": "initialized" }).to_string().into(),
            ))
            .await?;
        Ok(())
    }

    async fn expect_disconnect_after_final_notification(&mut self) -> Result<()> {
        timeout(RPC_TIMEOUT, async {
            loop {
                match self.socket.next().await {
                    None | Some(Ok(Message::Close(_))) | Some(Err(_)) => {
                        return Ok::<_, anyhow::Error>(());
                    }
                    Some(Ok(Message::Text(_))) => {
                        self.received += 1;
                        ensure!(
                            self.received <= 256,
                            "unexpected shutdown notification flood"
                        );
                    }
                    Some(Ok(Message::Ping(_))) => {
                        bail!("fixture must not send post-drain heartbeat replies")
                    }
                    Some(Ok(_)) => {}
                }
            }
        })
        .await?
    }
}

// Selected only by the public parent. It cannot run against an ambient home.
#[tokio::test(flavor = "current_thread")]
#[ignore = "started only by the isolated public embedded-drain regression"]
async fn embedded_drain_wakeup_child() -> Result<()> {
    let fixture_home =
        PathBuf::from(std::env::var_os(FIXTURE_ENV).context("isolated fixture identity")?);
    ensure!(
        fixture_home.is_absolute(),
        "fixture identity must be absolute"
    );
    ensure!(
        std::env::var_os("CODEX_HOME").as_deref() == Some(fixture_home.as_os_str()),
        "the child AppServer home must be the exact parent-owned fixture"
    );
    ensure!(
        fs::read_to_string(fixture_home.join("embedded-drain.marker"))? == MARKER,
        "only the parent-created private fixture may run the child"
    );

    let (release, gate) = oneshot::channel();
    let (provider, mut completions) = start_streaming_sse_server(vec![vec![StreamingSseChunk {
        gate: Some(gate),
        body: create_final_assistant_message_sse_response(FINAL_TEXT)?,
    }]])
    .await;
    let provider_completion = completions.pop().context("one physical SSE completion")?;
    ensure!(completions.is_empty(), "one original model response");
    fs::write(
        fixture_home.join("config.toml"),
        format!(
            r#"model = "mock-model"
approval_policy = "never"
sandbox_mode = "read-only"
model_provider = "mock_provider"

[model_providers.mock_provider]
name = "Original gated drain provider"
base_url = "{}/v1"
wire_api = "responses"
request_max_retries = 0
stream_max_retries = 0

[analytics]
enabled = false
"#,
            provider.uri(),
        ),
    )?;
    let socket_path = fixture_home.join("drain.sock");
    let drain = AppServerDrainHandle::new();
    let options = AppServerRuntimeOptions {
        codex_home: Some(AbsolutePathBuf::from_absolute_path(&fixture_home)?),
        plugin_startup_tasks: PluginStartupTasks::Skip,
        remote_control_startup_mode: RemoteControlStartupMode::DisabledEphemeral,
        install_shutdown_signal_handler: false,
        graceful_drain: Some(drain.clone()),
        ..Default::default()
    };
    let server = run_main_with_transport_options(
        Arg0DispatchPaths {
            codex_self_exe: Some(std::env::current_exe()?),
            codex_linux_sandbox_exe: None,
            main_execve_wrapper_exe: None,
        },
        CliConfigOverrides::default(),
        LoaderOverrides {
            ignore_project_config: true,
            ..LoaderOverrides::with_managed_config_path_for_tests(
                fixture_home.join("managed_config.toml"),
            )
        },
        /*strict_config*/ false,
        /*default_analytics_enabled*/ false,
        AppServerTransport::from_listen_url(&format!("unix://{}", socket_path.display()))?,
        SessionSource::VSCode,
        AppServerWebsocketAuthSettings::default(),
        options,
    );

    let workflow = async {
        let mut rpc = RpcClient::connect(&socket_path).await?;
        rpc.initialize().await?;
        let thread = rpc
            .request(
                "thread/start",
                serde_json::to_value(ThreadStartParams {
                    model: Some("mock-model".to_string()),
                    ..Default::default()
                })?,
            )
            .await?;
        let thread_id = thread["thread"]["id"]
            .as_str()
            .context("real thread ID")?
            .to_string();
        let started = rpc
            .request(
                "turn/start",
                serde_json::to_value(TurnStartParams {
                    thread_id: thread_id.clone(),
                    client_user_message_id: None,
                    input: vec![UserInput::Text {
                        text: "Complete this original controlled turn.".to_string(),
                        text_elements: Vec::new(),
                    }],
                    ..Default::default()
                })?,
            )
            .await?;
        let turn_id = started["turn"]["id"]
            .as_str()
            .context("real turn ID")?
            .to_string();
        rpc.receive(|value| {
            value["method"] == "turn/started"
                && value["params"]["threadId"] == thread_id
                && value["params"]["turn"]["id"] == turn_id
        })
        .await?;
        timeout(RPC_TIMEOUT, provider.wait_for_request_count(1)).await?;
        let original_requests = provider.requests().await;
        ensure!(original_requests.len() == 1, "one actual provider POST");
        let request: Value = serde_json::from_slice(&original_requests[0])?;
        ensure!(
            request["input"]
                .to_string()
                .contains("Complete this original controlled turn."),
            "the original user turn must reach the actual model transport"
        );
        timeout(RPC_TIMEOUT, async {
            while drain.running_turns() != 1 {
                sleep(Duration::from_millis(5)).await;
            }
        })
        .await?;
        ensure!(
            !drain.drained() && !drain.completed(),
            "the gated real turn is still running"
        );

        drain.request_drain();
        // The ordinary listener owns this pathname. Its removal is the physical
        // acknowledgement that the embedded branch closed admission. Checking
        // it sends no transport event, request, signal or connection close.
        timeout(RPC_TIMEOUT, async {
            while socket_path.try_exists()? {
                sleep(Duration::from_millis(5)).await;
            }
            Ok::<_, io::Error>(())
        })
        .await??;
        ensure!(
            drain.running_turns() == 1 && !drain.drained() && !drain.completed(),
            "listener shutdown must retain the original unfinished turn"
        );
        release
            .send(())
            .map_err(|_| anyhow::anyhow!("original SSE gate was abandoned"))?;
        timeout(RPC_TIMEOUT, provider_completion).await??;

        // After this release there are no client writes, new connections,
        // shutdown signals or early socket drops to wake the processor.
        let completed = rpc
            .receive(|value| {
                value["method"] == "turn/completed"
                    && value["params"]["threadId"] == thread_id
                    && value["params"]["turn"]["id"] == turn_id
            })
            .await?;
        ensure!(
            completed["params"]["turn"]["status"] == "completed",
            "the real turn must finish successfully: {completed}"
        );
        let final_item = rpc
            .receive(|value| {
                value["method"] == "item/completed"
                    && value["params"]["threadId"] == thread_id
                    && value["params"]["turnId"] == turn_id
                    && value["params"]["item"]["type"] == "agentMessage"
            })
            .await?;
        ensure!(
            final_item["params"]["item"]["text"] == FINAL_TEXT,
            "the original final assistant reply must arrive before peer close"
        );
        timeout(RPC_TIMEOUT, async {
            while !drain.completed() {
                sleep(Duration::from_millis(5)).await;
            }
        })
        .await?;
        ensure!(drain.drained() && drain.running_turns() == 0);
        ensure!(
            provider.requests().await == original_requests,
            "drain must not resubmit the turn"
        );

        // Keep the original live client owned by the join result. Dropping it
        // earlier could manufacture ConnectionClosed and hide a missing wakeup.
        Ok::<_, anyhow::Error>(rpc)
    };
    let ((), mut rpc) = timeout(HOST_TIMEOUT, async {
        tokio::try_join!(
            async { server.await.context("public embedded AppServer failed") },
            workflow,
        )
    })
    .await
    .context("public embedded drain must finish without an unrelated wakeup")??;
    ensure!(drain.completed() && drain.drained() && drain.running_turns() == 0);
    rpc.expect_disconnect_after_final_notification().await?;
    provider.shutdown().await;
    println!("{COMPLETED}");
    Ok(())
}
