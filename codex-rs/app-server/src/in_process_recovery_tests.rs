//! Cross-component recovery tests through the production in-process RPC transport.
//! The store delays actual persistence/read completions; Core publishes every event and epoch.
use super::*;
use anyhow::Context;
use codex_app_server_protocol::ClientInfo;
use codex_app_server_protocol::InitializeCapabilities;
use codex_app_server_protocol::ThreadHistoryMode;
use codex_app_server_protocol::ThreadReadParams;
use codex_app_server_protocol::ThreadReadResponse;
use codex_app_server_protocol::ThreadStartParams;
use codex_app_server_protocol::ThreadStartResponse;
use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnEnvironmentParams;
use codex_app_server_protocol::TurnInterruptParams;
use codex_app_server_protocol::TurnInterruptResponse;
use codex_app_server_protocol::TurnRecoverParams;
use codex_app_server_protocol::TurnRecoverResponse;
use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::TurnStartResponse;
use codex_app_server_protocol::TurnStatus;
use codex_app_server_protocol::UserInput as ApiUserInput;
use codex_core::StartIfIdleSubmission;
use codex_core::ThreadManager;
use codex_core::TurnInputRequest;
use codex_core::config::ConfigBuilder;
use codex_exec_server::ExecServerRuntimePaths;
use codex_features::Feature;
use codex_protocol::ThreadId;
use codex_protocol::user_input::UserInput as CoreUserInput;
use codex_thread_store::ThreadStore;
use core_test_support::responses as test_responses;
use core_test_support::test_codex::TestEnv;
use core_test_support::test_codex::test_env;
use pretty_assertions::assert_eq;
use serde::de::DeserializeOwned;
use std::sync::atomic::AtomicUsize;
use tokio::sync::Notify;
use wiremock::Mock;
use wiremock::MockServer;
use wiremock::matchers::method;
use wiremock::matchers::path_regex;

#[path = "in_process_recovery_store_tests.rs"]
mod blocked_store;
use blocked_store::BlockingThreadStore;
use blocked_store::ReleaseStoreGates;

type TestResult<T = ()> = anyhow::Result<T>;
const WAIT: Duration = Duration::from_secs(10);
const ORIGINAL_TEXT: &str = "recover the exact original interrupted user input";

struct RecoveryFixture {
    client: InProcessClientHandle,
    store: Arc<BlockingThreadStore>,
    manager: Arc<ThreadManager>,
    server: MockServer,
    model_calls: Arc<AtomicUsize>,
    model_received: Arc<Notify>,
    environment: TestEnv,
    _codex_home: tempfile::TempDir,
    _release_gates: ReleaseStoreGates,
}

impl RecoveryFixture {
    async fn start() -> TestResult<Self> {
        let server = test_responses::start_mock_server().await;
        let model_calls = Arc::new(AtomicUsize::new(0));
        let model_received = Arc::new(Notify::new());
        let calls = Arc::clone(&model_calls);
        let received = Arc::clone(&model_received);
        let first = app_test_support::create_final_assistant_message_sse_response(
            "interrupted first response must not arrive",
        )?;
        let later = app_test_support::create_final_assistant_message_sse_response(
            "the admitted later sampling completed",
        )?;
        Mock::given(method("POST"))
            .and(path_regex(".*/responses$"))
            .respond_with(move |_request: &wiremock::Request| {
                let index = calls.fetch_add(1, Ordering::SeqCst);
                received.notify_one();
                if index == 0 {
                    test_responses::sse_response(first.clone()).set_delay(Duration::from_secs(30))
                } else {
                    test_responses::sse_response(later.clone())
                }
            })
            .mount(&server)
            .await;
        let codex_home = app_test_support::create_codex_home()?;
        app_test_support::MockResponsesConfig::new(&server.uri())
            .enable_feature(Feature::HeptaTurnRecovery)
            .with_root_config(r#"approvals_reviewer = "user""#)
            .write(codex_home.path())?;
        let config = match ConfigBuilder::default()
            .codex_home(codex_home.path().to_path_buf())
            .build()
            .await
        {
            Ok(config) => config,
            Err(_) => {
                Config::load_default_with_cli_overrides_for_codex_home(
                    codex_home.path().to_path_buf(),
                    Vec::new(),
                )
                .await?
            }
        };
        assert!(config.features.enabled(Feature::HeptaTurnRecovery));
        let config = Arc::new(config);
        let state_db = codex_rollout::state_db::try_init(config.as_ref())
            .await
            .context("recovery fixture requires the real local state database")?;
        let store = Arc::new(BlockingThreadStore::new(
            codex_core::thread_store_from_config(config.as_ref(), Some(state_db.clone())),
        ));
        let environment = test_env().await?;
        #[cfg(target_os = "linux")]
        let codex_linux_sandbox_exe = Some(core_test_support::find_codex_linux_sandbox_exe()?);
        #[cfg(not(target_os = "linux"))]
        let codex_linux_sandbox_exe = None;
        let arg0_paths = Arg0DispatchPaths {
            codex_self_exe: Some(std::env::current_exe()?),
            codex_linux_sandbox_exe,
            ..Arg0DispatchPaths::default()
        };
        let runtime_paths = ExecServerRuntimePaths::from_optional_paths(
            arg0_paths.codex_self_exe.clone(),
            arg0_paths.codex_linux_sandbox_exe.clone(),
        )?;
        let environment_manager = Arc::new(
            EnvironmentManager::create_for_tests(
                environment.exec_server_url().map(str::to_string),
                Some(runtime_paths),
            )
            .await,
        );
        let initialize = InitializeParams {
            client_info: ClientInfo {
                name: "codex-interruption-fence-rpc-test".to_string(),
                title: None,
                version: "0.0.0".to_string(),
            },
            capabilities: Some(InitializeCapabilities {
                experimental_api: true,
                ..Default::default()
            }),
        };
        let args = InProcessStartArgs {
            arg0_paths,
            config,
            cli_overrides: Vec::new(),
            loader_overrides: LoaderOverrides::default(),
            strict_config: false,
            cloud_config_bundle: CloudConfigBundleLoader::default(),
            thread_config_loader: Arc::new(codex_config::NoopThreadConfigLoader),
            feedback: CodexFeedback::new(),
            log_db: None,
            state_db: Some(state_db),
            environment_manager,
            config_warnings: Vec::new(),
            session_source: SessionSource::Cli,
            enable_codex_api_key_env: false,
            initialize: initialize.clone(),
            channel_capacity: DEFAULT_IN_PROCESS_CHANNEL_CAPACITY,
        };
        let (manager_tx, manager_rx) = oneshot::channel();
        let wrapped: Arc<dyn ThreadStore> = store.clone();
        let client = start_uninitialized_with_processor(args, move |args| {
            let processor = MessageProcessor::with_thread_store(args, wrapped);
            assert!(
                manager_tx
                    .send(Arc::clone(&processor.thread_manager))
                    .is_ok()
            );
            processor
        })
        .await?;
        let _: serde_json::Value = rpc(
            &client,
            ClientRequest::Initialize {
                request_id: RequestId::Integer(0),
                params: initialize,
            },
        )
        .await?;
        client.notify(ClientNotification::Initialized)?;
        let manager = timeout(WAIT, manager_rx).await??;
        Ok(Self {
            client,
            _release_gates: ReleaseStoreGates(Arc::clone(&store)),
            store,
            manager,
            server,
            model_calls,
            model_received,
            environment,
            _codex_home: codex_home,
        })
    }

    async fn interrupt_with_terminal_flush_held(
        &mut self,
        pause_history: bool,
    ) -> TestResult<(String, String)> {
        let selection = self.environment.selection();
        let started: ThreadStartResponse = rpc(
            &self.client,
            ClientRequest::ThreadStart {
                request_id: RequestId::Integer(1),
                params: ThreadStartParams {
                    model: Some("mock-model".to_string()),
                    history_mode: Some(ThreadHistoryMode::Legacy),
                    environments: Some(vec![TurnEnvironmentParams {
                        environment_id: selection.environment_id.clone(),
                        cwd: selection.cwd.clone().into(),
                        runtime_workspace_roots: None,
                    }]),
                    ..Default::default()
                },
            },
        )
        .await?;
        let thread_id = started.thread.id;
        let turn: TurnStartResponse = rpc(
            &self.client,
            ClientRequest::TurnStart {
                request_id: RequestId::Integer(2),
                params: TurnStartParams {
                    thread_id: thread_id.clone(),
                    input: vec![ApiUserInput::Text {
                        text: ORIGINAL_TEXT.to_string(),
                        text_elements: Vec::new(),
                    }],
                    client_user_message_id: Some("stable-interrupted-rpc-input".to_string()),
                    ..Default::default()
                },
            },
        )
        .await?;
        timeout(WAIT, async {
            while self.model_calls.load(Ordering::SeqCst) < 1 {
                self.model_received.notified().await;
            }
        })
        .await?;
        self.store
            .arm(ThreadId::from_string(&thread_id)?, pause_history);
        let _: TurnInterruptResponse = rpc(
            &self.client,
            ClientRequest::TurnInterrupt {
                request_id: RequestId::Integer(3),
                params: TurnInterruptParams {
                    thread_id: thread_id.clone(),
                    turn_id: turn.turn.id.clone(),
                },
            },
        )
        .await?;
        let interrupted = wait_completed(&mut self.client, &turn.turn.id).await?;
        assert_eq!(interrupted.turn.status, TurnStatus::Interrupted);
        timeout(WAIT, self.store.wait_for_terminal_flush()).await?;
        assert_eq!(self.model_calls.load(Ordering::SeqCst), 1);
        Ok((thread_id, turn.turn.id))
    }

    fn request_recovery(
        &self,
        thread_id: &str,
        turn_id: &str,
    ) -> tokio::task::JoinHandle<IoResult<PendingClientRequestResponse>> {
        let sender = self.client.sender();
        let params = TurnRecoverParams {
            thread_id: thread_id.to_string(),
            turn_id: turn_id.to_string(),
        };
        tokio::spawn(async move {
            sender
                .request(ClientRequest::TurnRecover {
                    request_id: RequestId::Integer(4),
                    params,
                })
                .await
        })
    }
}

async fn rpc<T: DeserializeOwned>(
    client: &InProcessClientHandle,
    request: ClientRequest,
) -> TestResult<T> {
    let value = timeout(WAIT, client.request(request))
        .await??
        .map_err(|error| anyhow::anyhow!("RPC error: {error:?}"))?;
    Ok(serde_json::from_value(value)?)
}

async fn wait_completed(
    client: &mut InProcessClientHandle,
    turn_id: &str,
) -> TestResult<TurnCompletedNotification> {
    timeout(WAIT, async {
        loop {
            match client
                .next_event()
                .await
                .context("RPC event stream ended")?
            {
                InProcessServerEvent::ServerNotification(notification) => {
                    if let ServerNotification::TurnCompleted(completed) = *notification
                        && completed.turn.id == turn_id
                    {
                        return Ok(completed);
                    }
                }
                InProcessServerEvent::Lagged { skipped } => {
                    anyhow::bail!("RPC test lost {skipped} notifications");
                }
                InProcessServerEvent::ServerRequest(request) => {
                    anyhow::bail!("unexpected server request: {request:?}");
                }
            }
        }
    })
    .await?
}

fn count_exact_strings(value: &serde_json::Value, expected: &str) -> usize {
    match value {
        serde_json::Value::String(value) => usize::from(value == expected),
        serde_json::Value::Array(values) => values
            .iter()
            .map(|value| count_exact_strings(value, expected))
            .sum(),
        serde_json::Value::Object(values) => values
            .values()
            .map(|value| count_exact_strings(value, expected))
            .sum(),
        _ => 0,
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn turn_recover_rpc_waits_for_published_interruption_durability() -> TestResult {
    let mut fixture = RecoveryFixture::start().await?;
    let (thread_id, turn_id) = fixture.interrupt_with_terminal_flush_held(false).await?;
    let mut recovering = fixture.request_recovery(&thread_id, &turn_id);
    assert!(
        timeout(Duration::from_millis(200), &mut recovering)
            .await
            .is_err(),
        "recovery returned before the published interruption became durable"
    );
    assert_eq!(fixture.model_calls.load(Ordering::SeqCst), 1);
    fixture.store.release_terminal_flush();
    let response = timeout(WAIT, recovering)
        .await???
        .map_err(|error| anyhow::anyhow!("recovery RPC refused: {error:?}"))?;
    let recovered: TurnRecoverResponse = serde_json::from_value(response)?;
    assert_eq!(recovered.turn.id, turn_id);
    assert_eq!(recovered.turn.status, TurnStatus::InProgress);
    let completed = wait_completed(&mut fixture.client, &turn_id).await?;
    assert_eq!(completed.turn.status, TurnStatus::Completed);
    let core = fixture
        .manager
        .get_thread(ThreadId::from_string(&thread_id)?)
        .await?;
    if let Some(fence) = core.pending_normal_turn_finish_completion(&turn_id) {
        timeout(WAIT, fence).await?;
    }
    let history: ThreadReadResponse = rpc(
        &fixture.client,
        ClientRequest::ThreadRead {
            request_id: RequestId::Integer(5),
            params: ThreadReadParams {
                thread_id,
                include_turns: true,
            },
        },
    )
    .await?;
    assert_eq!(
        history
            .thread
            .turns
            .iter()
            .filter(|turn| turn.id == turn_id)
            .count(),
        1
    );
    let requests = fixture
        .server
        .received_requests()
        .await
        .context("model requests")?;
    let model_requests: Vec<_> = requests
        .iter()
        .filter(|request| request.url.path().ends_with("/responses"))
        .collect();
    assert_eq!(model_requests.len(), 2);
    assert_eq!(
        count_exact_strings(
            &model_requests[1].body_json::<serde_json::Value>()?,
            ORIGINAL_TEXT
        ),
        1,
        "recovery must reuse, rather than resubmit, the original user input"
    );
    fixture.client.shutdown().await?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn turn_recover_rpc_rejects_epoch_changed_during_history_read() -> TestResult {
    let mut fixture = RecoveryFixture::start().await?;
    let (thread_id, turn_id) = fixture.interrupt_with_terminal_flush_held(true).await?;
    let mut recovering = fixture.request_recovery(&thread_id, &turn_id);
    assert!(
        timeout(Duration::from_millis(200), &mut recovering)
            .await
            .is_err()
    );
    fixture.store.release_terminal_flush();
    timeout(WAIT, fixture.store.wait_for_history_snapshot()).await?;

    // Recovery has captured its real epoch and an actual persisted history snapshot.
    // Use the same Core owner to complete another real turn while that read is pending.
    let core = fixture
        .manager
        .get_thread(ThreadId::from_string(&thread_id)?)
        .await?;
    assert!(core.recovery_epoch_if_idle(&turn_id).await.is_some());
    let started = core
        .start_turn_if_idle(TurnInputRequest::user_input(vec![CoreUserInput::Text {
            text: "an intervening real turn consumes the old recovery epoch".to_string(),
            text_elements: Vec::new(),
        }]))
        .await?;
    let StartIfIdleSubmission::Started {
        turn_id: intervening_id,
    } = started
    else {
        anyhow::bail!("intervening real turn was not admitted: {started:?}");
    };
    assert_ne!(intervening_id, turn_id);
    let completed = wait_completed(&mut fixture.client, &intervening_id).await?;
    assert_eq!(completed.turn.status, TurnStatus::Completed);
    if let Some(fence) = core.pending_normal_turn_finish_completion(&intervening_id) {
        timeout(WAIT, fence).await?;
    }
    assert!(core.recovery_epoch_if_idle(&turn_id).await.is_none());
    assert_eq!(fixture.model_calls.load(Ordering::SeqCst), 2);
    fixture.store.release_history_snapshot();

    let error = timeout(WAIT, recovering)
        .await???
        .expect_err("a stale captured recovery epoch must be rejected");
    assert_eq!(error.code, -32600);
    assert!(
        error
            .message
            .contains("recovery candidate is no longer valid"),
        "expected the epoch fence, not a busy-turn shortcut: {error:?}"
    );
    assert_eq!(fixture.model_calls.load(Ordering::SeqCst), 2);
    let history: ThreadReadResponse = rpc(
        &fixture.client,
        ClientRequest::ThreadRead {
            request_id: RequestId::Integer(5),
            params: ThreadReadParams {
                thread_id,
                include_turns: true,
            },
        },
    )
    .await?;
    assert_eq!(
        history.thread.turns.last().context("new tail")?.id,
        intervening_id
    );
    assert_eq!(
        history
            .thread
            .turns
            .iter()
            .filter(|turn| turn.id == turn_id)
            .count(),
        1
    );
    fixture.client.shutdown().await?;
    Ok(())
}
