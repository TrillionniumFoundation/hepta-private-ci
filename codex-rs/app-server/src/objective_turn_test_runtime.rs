//! Actual MessageProcessor, original installers, typed initialization/thread
//! creation and SQLite provider evidence. Only the model endpoint is mocked.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::time::Duration;

use anyhow::Result;
use codex_app_server_protocol::ClientInfo;
use codex_app_server_protocol::ClientNotification;
use codex_app_server_protocol::ClientRequest;
use codex_app_server_protocol::InitializeParams;
use codex_app_server_protocol::RequestId;
use codex_app_server_protocol::ServerNotification;
use codex_app_server_protocol::ThreadStartParams;
use codex_app_server_protocol::ThreadStartResponse;
use codex_arg0::Arg0DispatchPaths;
use codex_config::CloudConfigBundleLoader;
use codex_config::LoaderOverrides;
use codex_core::config::ConfigBuilder;
use codex_exec_server::EnvironmentManager;
use codex_exec_server::ExecServerRuntimePaths;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_login::AuthManager;
use codex_protocol::ThreadId;
use codex_protocol::protocol::SessionSource;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::sync::mpsc;
use tokio::time::timeout;
use wiremock::MockServer;

use super::policy;
use crate::analytics_utils::analytics_events_client_from_config;
use crate::config_manager::ConfigManager;
use crate::extensions::HeptaExtensionBindings;
use crate::message_processor::ConnectionSessionState;
use crate::message_processor::MessageProcessor;
use crate::message_processor::MessageProcessorArgs;
use crate::outgoing_message::ConnectionId;
use crate::outgoing_message::OutgoingEnvelope;
use crate::outgoing_message::OutgoingMessage;
use crate::outgoing_message::OutgoingMessageSender;

pub(super) struct Runtime {
    pub(super) _home: TempDir,
    pub(super) cwd: TempDir,
    pub(super) processor: Arc<MessageProcessor>,
    pub(super) memory: Arc<ObjectiveMemoryInputOwnerV1>,
    pub(super) evidence: Arc<HeptaEvidenceStore>,
    outgoing: mpsc::Receiver<OutgoingEnvelope>,
    session: Arc<ConnectionSessionState>,
    initialized: Arc<AtomicBool>,
}

impl Runtime {
    pub(super) async fn new(server: &MockServer, objective: bool) -> Result<Self> {
        let home = TempDir::new()?;
        let cwd = TempDir::new()?;
        std::fs::write(
            home.path().join("config.toml"),
            format!(
                r#"
model = "gpt-5.5"
model_provider = "objective_qualification"
approval_policy = "never"
[model_providers.objective_qualification]
name = "Objective qualification"
base_url = "{}/v1"
wire_api = "responses"
requires_openai_auth = false
request_max_retries = 0
stream_max_retries = 0
[features]
hepta_governance = true
hepta_memory = true
hepta_memory_read_only = true
hepta_cognitive_write = false
"#,
                server.uri()
            ),
        )?;
        let config = Arc::new(
            ConfigBuilder::default()
                .codex_home(home.path().to_path_buf())
                .build()
                .await?,
        );
        let state_db = codex_rollout::state_db::try_init(config.as_ref())
            .await
            .expect("actual local SQLite state must be available");
        let evidence = Arc::new(HeptaEvidenceStore::open(state_db.sqlite()).await?);
        let auth_manager = AuthManager::shared_from_config(
            config.as_ref(),
            /*enable_codex_api_key_env*/ false,
        )
        .await?;
        let analytics = analytics_events_client_from_config(auth_manager.clone(), config.as_ref());
        #[cfg(target_os = "linux")]
        let sandbox = Some(core_test_support::find_codex_linux_sandbox_exe()?);
        #[cfg(not(target_os = "linux"))]
        let sandbox = None;
        let arg0_paths = Arg0DispatchPaths {
            codex_self_exe: Some(std::env::current_exe()?),
            codex_linux_sandbox_exe: sandbox,
            ..Arg0DispatchPaths::default()
        };
        let runtime_paths = ExecServerRuntimePaths::from_optional_paths(
            arg0_paths.codex_self_exe.clone(),
            arg0_paths.codex_linux_sandbox_exe.clone(),
        )?;
        let environments =
            Arc::new(EnvironmentManager::create_for_tests(None, Some(runtime_paths)).await);
        let config_manager = ConfigManager::new(
            home.path().to_path_buf(),
            Vec::new(),
            LoaderOverrides::default(),
            false,
            CloudConfigBundleLoader::default(),
            arg0_paths.clone(),
            Arc::new(codex_config::NoopThreadConfigLoader),
        );
        let memory = Arc::new(policy(ObjectiveMemoryInputOwnerV1::new(2))?);
        let mut hepta = HeptaExtensionBindings::absent();
        hepta.objective_memory_input_host = Some(memory.host());
        hepta.objective_turn_required = objective;
        let (outgoing_tx, outgoing) = mpsc::channel(1024);
        let processor = Arc::new(MessageProcessor::new(MessageProcessorArgs {
            outgoing: Arc::new(OutgoingMessageSender::new(outgoing_tx, analytics.clone())),
            analytics_events_client: analytics,
            arg0_paths,
            config: config.clone(),
            config_manager,
            environment_manager: environments,
            feedback: codex_feedback::CodexFeedback::new(),
            log_db: None,
            state_db: Some(state_db),
            config_warnings: Vec::new(),
            session_source: SessionSource::Cli,
            auth_manager,
            installation_id: codex_core::resolve_installation_id(&config.codex_home).await?,
            code_mode_session_provider: None,
            rpc_transport: codex_analytics::AppServerRpcTransport::InProcess,
            remote_control_handle: None,
            plugin_startup_tasks: crate::PluginStartupTasks::Skip,
            turn_queue_capacity: None,
            external_session_observation: None,
            hepta,
        }));
        let mut result = Self {
            _home: home,
            cwd,
            processor,
            memory,
            evidence,
            outgoing,
            session: Arc::new(ConnectionSessionState::new()),
            initialized: Arc::new(AtomicBool::new(false)),
        };
        result
            .request(ClientRequest::Initialize {
                request_id: RequestId::Integer(1),
                params: InitializeParams {
                    client_info: ClientInfo {
                        name: "objective-bridge-qualification".to_owned(),
                        title: None,
                        version: "0.0.0".to_owned(),
                    },
                    capabilities: None,
                },
            })
            .await?;
        result
            .processor
            .process_client_notification(ClientNotification::Initialized)
            .await;
        Ok(result)
    }

    async fn message(&mut self) -> Result<OutgoingMessage> {
        match timeout(Duration::from_secs(15), self.outgoing.recv())
            .await?
            .ok_or_else(|| anyhow::anyhow!("actual MessageProcessor closed"))?
        {
            OutgoingEnvelope::ToConnection {
                connection_id,
                message,
                write_complete_tx,
            } => {
                assert_eq!(connection_id, ConnectionId(0));
                if let Some(written) = write_complete_tx {
                    let _ = written.send(());
                }
                Ok(message)
            }
            OutgoingEnvelope::Broadcast { message } => Ok(message),
        }
    }

    async fn request(&mut self, request: ClientRequest) -> Result<serde_json::Value> {
        let id = request.id().clone();
        let processor = self.processor.clone();
        let session = self.session.clone();
        let initialized = self.initialized.clone();
        let dispatch =
            processor.process_client_request(ConnectionId(0), request, session, &initialized);
        let receive = async {
            loop {
                match self.message().await? {
                    OutgoingMessage::Response(response) if response.id == id => {
                        return Ok(serde_json::to_value(response.result)?);
                    }
                    OutgoingMessage::Error(error) if error.id == id => {
                        return Err(anyhow::anyhow!(
                            "actual App Server request failed: {}",
                            error.error.message
                        ));
                    }
                    _ => {}
                }
            }
        };
        let ((), result) = timeout(Duration::from_secs(20), async {
            tokio::join!(dispatch, receive)
        })
        .await?;
        result
    }

    pub(super) async fn thread(&mut self) -> Result<ThreadId> {
        let cwd = self.cwd.path().to_string_lossy().into_owned();
        let response = self
            .request(ClientRequest::ThreadStart {
                request_id: RequestId::Integer(2),
                params: ThreadStartParams {
                    cwd: Some(cwd),
                    ..ThreadStartParams::default()
                },
            })
            .await?;
        let response: ThreadStartResponse = serde_json::from_value(response)?;
        let thread = ThreadId::from_string(&response.thread.id)?;
        // Explicit thread/start attaches the original listener before replying
        // and then emits ThreadStarted. The ThreadManager creation broadcast is
        // for agent-created threads and is not emitted by this request path.
        let started = timeout(Duration::from_secs(10), async {
            loop {
                if let OutgoingMessage::AppServerNotification(envelope) = self.message().await?
                    && let ServerNotification::ThreadStarted(started) = envelope.notification
                {
                    return Ok::<_, anyhow::Error>(started.thread.id);
                }
            }
        })
        .await??;
        assert_eq!(started, response.thread.id);
        Ok(thread)
    }

    pub(super) async fn completed(&mut self, thread: ThreadId, turn: &str) -> Result<()> {
        loop {
            if let OutgoingMessage::AppServerNotification(envelope) = self.message().await?
                && let ServerNotification::TurnCompleted(completed) = envelope.notification
                && completed.thread_id == thread.to_string()
                && completed.turn.id == turn
            {
                return Ok(());
            }
        }
    }

    pub(super) async fn shutdown(self) {
        self.processor.clear_runtime_references();
        self.processor.cancel_active_login().await;
        self.processor
            .connection_closed(ConnectionId(0), &self.session)
            .await;
        let listener_result = self.processor.clear_all_thread_listeners().await;
        self.processor.drain_background_tasks().await;
        self.processor.shutdown_threads().await;
        listener_result.expect("thread listener shutdown drain completed");
    }
}
