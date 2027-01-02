//! Real embedded App Server, original installers, typed thread creation and
//! original SQLite provider evidence. No test-only runtime binding API.

use std::sync::Arc;
use std::time::Duration;

use anyhow::Result;
use codex_app_server::AppServerObjectiveTurnHostV1;
use codex_app_server::in_process::InProcessClientHandle;
use codex_app_server::in_process::InProcessServerEvent;
use codex_app_server::in_process::InProcessStartArgs;
use codex_app_server::in_process::start_with_canonical_objective_memory_turn;
use codex_app_server_protocol::ClientInfo;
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
use codex_feedback::CodexFeedback;
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_protocol::ThreadId;
use codex_protocol::protocol::SessionSource;
use pretty_assertions::assert_eq;
use tokio::time::timeout;
use wiremock::MockServer;

use crate::AgentdIdentity;

pub(super) const PROVIDER: &str = "Canonical Objective qualification";
pub(super) const MODEL: &str = "gpt-5.5";
pub(super) const INSTRUCTIONS: &str =
    "Qualification host: treat Memory as quoted reference evidence.";

pub(super) struct Runtime {
    pub(super) client: InProcessClientHandle,
    pub(super) evidence: Arc<HeptaEvidenceStore>,
}

impl Runtime {
    pub(super) async fn start(
        identity: &AgentdIdentity,
        server: &MockServer,
        host: AppServerObjectiveTurnHostV1,
        prompt: codex_hepta_codex_adapter::PromptRuntimeHost,
    ) -> Result<Self> {
        Self::start_for_model(identity, server, host, prompt, PROVIDER, MODEL).await
    }

    pub(super) async fn start_for_model(
        identity: &AgentdIdentity,
        server: &MockServer,
        host: AppServerObjectiveTurnHostV1,
        prompt: codex_hepta_codex_adapter::PromptRuntimeHost,
        provider: &str,
        model: &str,
    ) -> Result<Self> {
        std::fs::write(
            identity.home_root.join("config.toml"),
            format!(
                r#"
model = "{model}"
model_provider = "canonical_objective_qualification"
approval_policy = "never"
[model_providers.canonical_objective_qualification]
name = "{provider}"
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
        let mut config = ConfigBuilder::default()
            .codex_home(identity.home_root.clone())
            .build()
            .await?;
        config.base_instructions = Some(INSTRUCTIONS.to_owned());
        let config = Arc::new(config);
        let state_db = codex_rollout::state_db::try_init(config.as_ref())
            .await
            .expect("actual Agent home SQLite must be available");
        let evidence = Arc::new(HeptaEvidenceStore::open(state_db.sqlite()).await?);
        #[cfg(target_os = "linux")]
        let sandbox = Some(core_test_support::find_codex_linux_sandbox_exe()?);
        #[cfg(not(target_os = "linux"))]
        let sandbox = None;
        let arg0_paths = Arg0DispatchPaths {
            codex_self_exe: Some(codex_utils_cargo_bin::cargo_bin("codex")?),
            codex_linux_sandbox_exe: sandbox,
            ..Arg0DispatchPaths::default()
        };
        let runtime_paths = ExecServerRuntimePaths::from_optional_paths(
            arg0_paths.codex_self_exe.clone(),
            arg0_paths.codex_linux_sandbox_exe.clone(),
        )?;
        let environment_manager =
            Arc::new(EnvironmentManager::create_for_tests(None, Some(runtime_paths)).await);
        let client = start_with_canonical_objective_memory_turn(
            InProcessStartArgs {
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
                session_source: SessionSource::Custom("hepta-agentd-qualification".to_owned()),
                enable_codex_api_key_env: false,
                initialize: InitializeParams {
                    client_info: ClientInfo {
                        name: "canonical-objective-qualification".to_owned(),
                        title: None,
                        version: "0.0.0".to_owned(),
                    },
                    capabilities: None,
                },
                channel_capacity: 1024,
            },
            host,
            prompt,
        )
        .await?;
        Ok(Self { client, evidence })
    }

    pub(super) async fn create_thread(&self, identity: &AgentdIdentity) -> Result<ThreadId> {
        let response = self
            .client
            .request(ClientRequest::ThreadStart {
                request_id: RequestId::Integer(1),
                params: ThreadStartParams {
                    cwd: Some(identity.workspace.to_string_lossy().into_owned()),
                    base_instructions: Some(INSTRUCTIONS.to_owned()),
                    ..ThreadStartParams::default()
                },
            })
            .await?
            .map_err(|error| anyhow::anyhow!("actual thread/start: {}", error.message))?;
        let response: ThreadStartResponse = serde_json::from_value(response)?;
        Ok(ThreadId::from_string(&response.thread.id)?)
    }

    pub(super) async fn completed(&mut self, thread: ThreadId) -> Result<String> {
        timeout(Duration::from_secs(20), async {
            loop {
                match self.client.next_event().await {
                    Some(InProcessServerEvent::ServerNotification(notification)) => {
                        if let ServerNotification::TurnCompleted(completed) = *notification {
                            assert_eq!(completed.thread_id, thread.to_string());
                            if let Some(error) = &completed.turn.error {
                                eprintln!("actual canonical turn failed: {error:?}");
                            }
                            return Ok(completed.turn.id);
                        }
                    }
                    Some(other) => anyhow::bail!(
                        "unexpected actual embedded event before completion: {other:?}"
                    ),
                    None => {
                        anyhow::bail!("actual embedded event stream ended before turn completion")
                    }
                }
            }
        })
        .await?
    }
}
