#![cfg(unix)]

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use codex_app_server::AppServerDrainHandle;
use codex_app_server::AppServerRuntimeOptions;
use codex_app_server::AppServerTransport;
use codex_app_server::AppServerWebsocketAuthSettings;
use codex_app_server::ExternalSessionObservationBinding;
use codex_app_server::ExternalSessionObservationDisposition;
use codex_app_server::ExternalSessionObservationHost;
use codex_app_server::ExternalSessionObservationOwner;
use codex_app_server::ExternalSessionObservationRequest;
use codex_app_server::ExternalSessionObservationRevision;
use codex_app_server::PluginStartupTasks;
use codex_app_server::run_main_with_transport_options;
use codex_app_server_protocol::RequestId;
use codex_arg0::Arg0DispatchPaths;
use codex_config::LoaderOverrides;
use codex_external_agent_migration::sessions::ExternalSessionObservation;
use codex_external_agent_migration::sessions::SessionMetadataMode;
use codex_protocol::protocol::SessionSource;
use codex_utils_cli::CliConfigOverrides;
use futures::SinkExt;
use futures::StreamExt;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use sha2::Digest;
use sha2::Sha256;
use std::collections::BTreeMap;
use std::fs;
use std::io;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
use std::time::Instant;
use tempfile::TempDir;
use tokio::net::UnixStream;
use tokio::time::timeout;
use tokio_tungstenite::WebSocketStream;
use tokio_tungstenite::client_async;
use tokio_tungstenite::tungstenite::Message;

const MARKER: &str = "process-isolated observation RPC fixture\n";
const RPC_TIMEOUT: Duration = Duration::from_secs(10);

// HOME is needed by the real migration service's source discovery. Both homes
// are changed only in dedicated child processes, before their runtimes start.
// There is no environment or wire option that installs or authorizes an owner.
#[test]
fn public_rpc_import_uses_explicit_observation_owner() -> Result<()> {
    for child_test in ["configured_owner_child", "default_owner_child"] {
        let fixture = TempDir::new()?;
        let codex_home = fixture.path().join("codex");
        let user_home = fixture.path().join("user");
        fs::create_dir_all(&codex_home)?;
        fs::create_dir_all(&user_home)?;
        fs::write(codex_home.join("rpc-fixture.marker"), MARKER)?;
        fs::write(
            codex_home.join("config.toml"),
            "model = \"gpt-4.1\"\nmodel_provider = \"rpc-fixture\"\n\
             [model_providers.rpc-fixture]\nname = \"RPC fixture\"\n\
             base_url = \"http://127.0.0.1:9/v1\"\nwire_api = \"responses\"\n\
             [analytics]\nenabled = false\n",
        )?;
        let stdout_path = fixture.path().join("child.stdout");
        let stderr_path = fixture.path().join("child.stderr");
        let mut child = Command::new(std::env::current_exe()?)
            .args([
                "--exact",
                child_test,
                "--ignored",
                "--nocapture",
                "--test-threads=1",
            ])
            .env("CODEX_HOME", fs::canonicalize(&codex_home)?)
            .env("HOME", fs::canonicalize(&user_home)?)
            .current_dir(&user_home)
            .stdout(fs::File::create(&stdout_path)?)
            .stderr(fs::File::create(&stderr_path)?)
            .spawn()?;
        let started = Instant::now();
        let status = loop {
            if let Some(status) = child.try_wait()? {
                break status;
            }
            if started.elapsed() > Duration::from_secs(25)
                || fs::metadata(&stdout_path)?.len() + fs::metadata(&stderr_path)?.len()
                    > 1024 * 1024
            {
                child.kill()?;
                child.wait()?;
                anyhow::bail!("RPC fixture child exceeded its time or output bound");
            }
            std::thread::sleep(Duration::from_millis(20));
        };
        let stdout = fs::read_to_string(&stdout_path)?;
        let stderr = fs::read_to_string(&stderr_path)?;
        ensure!(status.success(), "{child_test} failed:\n{stdout}\n{stderr}");
        println!("{stdout}");
    }
    Ok(())
}

#[derive(Clone, Copy)]
enum Decision {
    Capture,
    Decline,
    WrongRevision,
    PanicAfterCapture,
}

#[derive(Clone)]
struct FixtureGrant {
    decision: Decision,
    raw: String,
    revision: ExternalSessionObservationRevision,
}

#[derive(Default)]
struct OwnerState {
    grants: BTreeMap<PathBuf, FixtureGrant>,
    requests: Vec<ExternalSessionObservationRequest>,
    captured: Vec<PathBuf>,
}

struct FixtureOwner {
    codex_home: PathBuf,
    state: Mutex<OwnerState>,
}

impl ExternalSessionObservationOwner for FixtureOwner {
    fn with_authorized_observation(
        &self,
        request: &ExternalSessionObservationRequest,
        capture: &mut dyn FnMut(
            &ExternalSessionObservationBinding,
        ) -> io::Result<ExternalSessionObservation>,
    ) -> io::Result<ExternalSessionObservationDisposition> {
        // This mutex protects explicit test-fixture grants through capture. These
        // fixtures do not claim real user consent or any training authority.
        let mut state = self
            .state
            .lock()
            .unwrap_or_else(|error| panic!("fixture authorization boundary: {error:?}"));
        assert_eq!(request.codex_home(), self.codex_home);
        assert_eq!(request.metadata_mode(), SessionMetadataMode::Embedded);
        let grant = state.grants[request.canonical_source_path()].clone();
        state.requests.push(request.clone());
        if matches!(grant.decision, Decision::Decline) {
            return Ok(ExternalSessionObservationDisposition::DisplayOnly);
        }
        let mut revision = grant.revision;
        if matches!(grant.decision, Decision::WrongRevision) {
            revision.content_sha256[0] ^= 1;
        }
        let observed = capture(&request.bind_revision(revision))?;
        assert!(observed.source_text() == grant.raw, "original source bytes");
        state
            .captured
            .push(request.canonical_source_path().to_path_buf());
        if matches!(grant.decision, Decision::PanicAfterCapture) {
            panic!("private RPC fixture panic payload");
        }
        // A later display reread would lose the prepared original transcript.
        fs::write(
            request.canonical_source_path(),
            json!({
                "type": "user", "cwd": &request.selected_session().cwd,
                "timestamp": "2024-01-02T03:04:05Z",
                "message": { "content": "replaced after original capture" },
            })
            .to_string(),
        )?;
        Ok(ExternalSessionObservationDisposition::Captured)
    }
}

struct RpcClient {
    socket: WebSocketStream<UnixStream>,
    pending: Vec<Value>,
    transcript: Vec<Value>,
    next_id: i64,
}

impl RpcClient {
    async fn connect(path: &Path) -> Result<Self> {
        let stream = timeout(RPC_TIMEOUT, async {
            loop {
                match UnixStream::connect(path).await {
                    Ok(stream) => break Ok::<_, io::Error>(stream),
                    Err(error)
                        if matches!(
                            error.kind(),
                            io::ErrorKind::NotFound | io::ErrorKind::ConnectionRefused
                        ) =>
                    {
                        tokio::time::sleep(Duration::from_millis(10)).await;
                    }
                    Err(error) => break Err(error),
                }
            }
        })
        .await??;
        let (socket, _) = timeout(RPC_TIMEOUT, client_async("ws://localhost/", stream)).await??;
        Ok(Self {
            socket,
            pending: Vec::new(),
            transcript: Vec::new(),
            next_id: 1,
        })
    }

    async fn receive(&mut self, predicate: impl Fn(&Value) -> bool) -> Result<Value> {
        timeout(RPC_TIMEOUT, async {
            loop {
                if let Some(index) = self.pending.iter().position(&predicate) {
                    return Ok(self.pending.remove(index));
                }
                let message = self.socket.next().await.context("RPC socket closed")??;
                if let Message::Text(text) = message {
                    let value: Value = serde_json::from_str(&text)?;
                    self.transcript.push(value.clone());
                    ensure!(
                        self.transcript.len() <= 128,
                        "unexpected notification flood"
                    );
                    self.pending.push(value);
                }
            }
        })
        .await?
    }

    async fn request(&mut self, method: &str, params: Value) -> Result<(i64, Value)> {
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
        Ok((id, response["result"].clone()))
    }

    async fn initialize(&mut self) -> Result<()> {
        self.request(
            "initialize",
            json!({
                "clientInfo": { "name": "observation-rpc-fixture", "version": "0.0.0" },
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

    async fn import_session(&mut self, path: &Path) -> Result<(i64, String, Value)> {
        let (_, detected) = self
            .request("externalAgentConfig/detect", json!({ "includeHome": true }))
            .await?;
        let mut item = detected["items"]
            .as_array()
            .context("detected items")?
            .iter()
            .find(|item| item["itemType"] == "SESSIONS")
            .context("detected session item")?
            .clone();
        let sessions = item["details"]["sessions"]
            .as_array_mut()
            .context("detected sessions")?;
        sessions.retain(|session| session["path"] == json!(path));
        ensure!(
            sessions.len() == 1,
            "selected fixture must be actually detected"
        );
        let (id, imported) = self
            .request(
                "externalAgentConfig/import",
                json!({ "migrationItems": [item] }),
            )
            .await?;
        let import_id = imported["importId"]
            .as_str()
            .context("real generated import ID")?
            .to_string();
        let completed = self
            .receive(|message| {
                message["method"] == "externalAgentConfig/import/completed"
                    && message["params"]["importId"] == import_id
            })
            .await?;
        Ok((
            id,
            import_id,
            completed["params"]["itemTypeResults"][0].clone(),
        ))
    }

    async fn assert_display(&mut self, result: &Value, expected: &str) -> Result<()> {
        ensure!(
            result["failures"]
                .as_array()
                .context("failures")?
                .is_empty(),
            "import failed: {result}"
        );
        let successes = result["successes"].as_array().context("successes")?;
        ensure!(successes.len() == 1, "one real imported thread");
        let thread_id = successes[0]["target"]
            .as_str()
            .context("persisted thread ID")?;
        let (_, read) = self
            .request(
                "thread/read",
                json!({ "threadId": thread_id, "includeTurns": true }),
            )
            .await?;
        let turns = read["thread"]["turns"].to_string();
        ensure!(
            turns.contains(expected),
            "original display text must persist"
        );
        ensure!(
            !turns.contains("replaced after original capture"),
            "display must use captured bytes"
        );
        Ok(())
    }
}

fn source_fixture(home: &Path, name: &str, text: &str) -> Result<(PathBuf, String)> {
    let project = home.join("repo");
    let directory = home.join(".claude/projects/rpc-observation");
    fs::create_dir_all(&project)?;
    fs::create_dir_all(&directory)?;
    let path = directory.join(format!("{name}.jsonl"));
    let raw = format!(
        "{}\n{}\n",
        json!({ "type": "user", "cwd": project, "timestamp": "2024-01-02T03:04:05Z", "uuid": format!("{name}-original-user"), "message": { "content": text } }),
        json!({ "type": "assistant", "timestamp": "2024-01-03T03:04:05Z", "message": { "content": "original assistant display" }, "unprojected": { "original": true } }),
    );
    fs::write(&path, &raw)?;
    Ok((fs::canonicalize(path)?, raw))
}

#[derive(Clone, Copy)]
enum Installation {
    Configured,
    Default,
}

async fn exercise_rpc(installation: Installation) -> Result<()> {
    let codex_home = PathBuf::from(std::env::var_os("CODEX_HOME").context("child fixture home")?);
    let user_home = PathBuf::from(std::env::var_os("HOME").context("child source home")?);
    ensure!(
        fs::read_to_string(codex_home.join("rpc-fixture.marker"))? == MARKER,
        "only isolated fixtures may start this child"
    );
    ensure!(
        codex_home.parent() == user_home.parent(),
        "fixture homes must share their isolated root"
    );
    let owner = Arc::new(FixtureOwner {
        codex_home: codex_home.clone(),
        state: Mutex::new(OwnerState::default()),
    });
    let socket_path = codex_home.join("rpc.sock");
    let drain = AppServerDrainHandle::new();
    let runtime_options = AppServerRuntimeOptions {
        plugin_startup_tasks: PluginStartupTasks::Skip,
        install_shutdown_signal_handler: false,
        graceful_drain: Some(drain.clone()),
        external_session_observation: match installation {
            Installation::Configured => Some(ExternalSessionObservationHost::new(owner.clone())),
            Installation::Default => None,
        },
        ..Default::default()
    };
    let server = run_main_with_transport_options(
        Arg0DispatchPaths {
            codex_self_exe: Some(std::env::current_exe()?),
            codex_linux_sandbox_exe: None,
            main_execve_wrapper_exe: None,
        },
        CliConfigOverrides::default(),
        LoaderOverrides::with_managed_config_path_for_tests(codex_home.join("managed_config.toml")),
        /*strict_config*/ false,
        /*default_analytics_enabled*/ false,
        AppServerTransport::from_listen_url(&format!("unix://{}", socket_path.display()))?,
        SessionSource::VSCode,
        AppServerWebsocketAuthSettings::default(),
        runtime_options,
    );
    tokio::pin!(server);
    let client_flow = async {
        let mut rpc = RpcClient::connect(&socket_path).await?;
        rpc.initialize().await?;
        let cases = match installation {
            Installation::Configured => vec![
                ("authorized", Decision::Capture),
                ("declined", Decision::Decline),
                ("wrong-revision", Decision::WrongRevision),
                ("panicked", Decision::PanicAfterCapture),
            ],
            Installation::Default => vec![("default", Decision::Decline)],
        };
        for (name, decision) in cases {
            let body = if matches!(decision, Decision::Decline) {
                format!("{name} display {}", "x".repeat(1_048_577))
            } else {
                format!("{name} original display")
            };
            let (path, raw) = source_fixture(&user_home, name, &body)?;
            owner
                .state
                .lock()
                .unwrap_or_else(|error| panic!("fixture grants: {error:?}"))
                .grants
                .insert(
                    path.clone(),
                    FixtureGrant {
                        decision,
                        revision: ExternalSessionObservationRevision {
                            content_sha256: Sha256::digest(raw.as_bytes()).into(),
                            source_bytes: raw.len() as u64,
                            display_timestamp_fallback: None,
                        },
                        raw,
                    },
                );
            let (request_id, import_id, result) = rpc.import_session(&path).await?;
            // The final panic poisons the fixture's mutex. Only diagnostic reads
            // follow it; no further grant or capture is admitted after that panic.
            {
                let state = owner
                    .state
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner);
                if matches!(installation, Installation::Configured) {
                    let request = state
                        .requests
                        .last()
                        .context("actual production caller reached owner")?;
                    ensure!(request.request_id() == &RequestId::Integer(request_id));
                    ensure!(request.import_id() == import_id);
                    ensure!(request.canonical_source_path() == path);
                } else {
                    ensure!(
                        state.requests.is_empty(),
                        "default runtime must not call owner"
                    );
                }
            }
            if matches!(decision, Decision::Capture | Decision::Decline) {
                rpc.assert_display(&result, &body).await?;
            } else {
                ensure!(
                    result["successes"]
                        .as_array()
                        .context("successes")?
                        .is_empty()
                );
                ensure!(result["failures"].as_array().context("failures")?.len() == 1);
            }
        }
        let state = owner
            .state
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        match installation {
            Installation::Configured => {
                ensure!(state.requests.len() == 4 && state.captured.len() == 2);
                ensure!(state.requests.iter().all(|request| request.connection_id() == state.requests[0].connection_id()));
                ensure!(
                    !serde_json::to_string(&rpc.transcript)?
                        .contains("private RPC fixture panic payload"),
                    "panic payload must not reach the RPC progress path"
                );
                println!(
                    "configured RPC: capture, declined display, revision rejection, post-capture panic rejection passed"
                );
            }
            Installation::Default => {
                ensure!(state.requests.is_empty() && state.captured.is_empty());
                println!("default RPC: original display persisted without owner capture");
            }
        }
        Ok::<_, anyhow::Error>(())
    };
    let outcome = tokio::select! {
        result = &mut server => anyhow::bail!("AppServer exited before the RPC workflow: {result:?}"),
        outcome = client_flow => outcome,
    };
    drain.request_drain();
    timeout(RPC_TIMEOUT, &mut server).await??;
    ensure!(
        drain.drained() && drain.running_turns() == 0,
        "actual graceful drain completed"
    );
    outcome
}

// These are subprocess entry points, selected by the one public integration test.
// Ordinary Cargo/nextest discovery must not run them against ambient user homes.
#[tokio::test(flavor = "current_thread")]
#[ignore = "started only by the process-isolated RPC integration test"]
async fn configured_owner_child() -> Result<()> {
    exercise_rpc(Installation::Configured).await
}

#[tokio::test(flavor = "current_thread")]
#[ignore = "started only by the process-isolated RPC integration test"]
async fn default_owner_child() -> Result<()> {
    exercise_rpc(Installation::Default).await
}
