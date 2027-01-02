//! Doc-hidden in-process Agentd host for cross-crate product qualification.
//!
//! The helper is compiled under the same dependency/features as the Agentd
//! library so qualification cannot select a stronger product feature set. It
//! starts the real Agentd control socket and App Server over a real fleet layout
//! and the canonical SQLite cognitive owner. External test consumers receive
//! only the public control client and bounded mutation fixtures; no AgentdState
//! handle, runtime authority, deployment authority, or control-protocol bypass
//! is exported.

use std::error::Error as StdError;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_arg0::Arg0DispatchPaths;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveRuntime;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::ForgetMemoryDraft;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use codex_hepta_memory::SourceRevisionId;
use codex_hepta_memory::StableMemoryId;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use codex_utils_absolute_path::AbsolutePathBuf;
use tokio::task::JoinHandle;
use tokio_util::sync::CancellationToken;

use crate::AgentdClient;
use crate::AgentdControlServer;
use crate::AgentdIdentity;
use crate::AgentdState;
use crate::app_runtime::run_app_server;

pub type TestResult<T> = Result<T, Box<dyn StdError + Send + Sync>>;

const READY_TIMEOUT: Duration = Duration::from_secs(10);
const EVENT_CAPACITY: usize = 32;

const STARTUP_CLEANUP_TIMEOUT: Duration = Duration::from_secs(/*secs*/ 1);

#[derive(Debug)]
enum StartupTaskOutcome {
    NoHandle,
    Finished,
    WorkerError(String),
    Cancelled,
    JoinFailed(String),
    TimedOut,
}

impl std::fmt::Display for StartupTaskOutcome {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::NoHandle => formatter.write_str("no retained handle"),
            Self::Finished => formatter.write_str("finished"),
            Self::WorkerError(error) => write!(formatter, "worker returned error: {error}"),
            Self::Cancelled => formatter.write_str("cancellation observed"),
            Self::JoinFailed(error) => write!(formatter, "join failed: {error}"),
            Self::TimedOut => formatter.write_str("termination unobserved at cleanup deadline"),
        }
    }
}

#[derive(Debug)]
struct StartupFailure {
    cause: Box<dyn StdError + Send + Sync>,
    control: StartupTaskOutcome,
    app_server: StartupTaskOutcome,
}

impl std::fmt::Display for StartupFailure {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(
            formatter,
            "{}; startup cleanup: control={}, app_server={}",
            self.cause, self.control, self.app_server,
        )
    }
}

impl StdError for StartupFailure {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        Some(self.cause.as_ref())
    }
}

async fn observe_startup_task<E: std::fmt::Display>(
    task: &mut Option<JoinHandle<Result<(), E>>>,
    deadline: tokio::time::Instant,
) -> StartupTaskOutcome {
    let Some(handle) = task.as_mut() else {
        return StartupTaskOutcome::NoHandle;
    };
    let result = match tokio::time::timeout_at(deadline, handle).await {
        Ok(result) => result,
        // Keep the handle in its owner for the Drop fallback. An elapsed
        // deadline is not evidence that the task has reached a terminal state.
        Err(_) => return StartupTaskOutcome::TimedOut,
    };
    drop(task.take());
    match result {
        Ok(Ok(())) => StartupTaskOutcome::Finished,
        Ok(Err(error)) => StartupTaskOutcome::WorkerError(error.to_string()),
        Err(error) if error.is_cancelled() => StartupTaskOutcome::Cancelled,
        Err(error) => StartupTaskOutcome::JoinFailed(error.to_string()),
    }
}

#[derive(Clone, Debug)]
pub struct SeededMemory {
    memory_id: StableMemoryId,
    citation: SourceRevisionId,
    expected_revision: u64,
}

impl SeededMemory {
    pub fn memory_id(&self) -> &StableMemoryId {
        &self.memory_id
    }

    pub fn revision(&self) -> u64 {
        self.expected_revision
    }
}

pub struct CognitiveTestHost {
    _root: PathBuf,
    agent_id: AgentId,
    layout: HeptaAgentLayout,
    store: Arc<CognitiveStore>,
    state: Arc<AgentdState>,
    cancellation: CancellationToken,
    control_task: Option<JoinHandle<Result<(), crate::AgentdError>>>,
    app_server_task: Option<JoinHandle<std::io::Result<()>>>,
}

impl CognitiveTestHost {
    pub async fn start(
        root: PathBuf,
        agent_id: AgentId,
        model: &str,
        provider_base_url: &str,
        codex_executable: &Path,
    ) -> TestResult<Self> {
        validate_config_scalar(model, "model")?;
        validate_config_scalar(provider_base_url, "provider base URL")?;
        // Resolve a real CLI fixture explicitly; neither PATH nor the test
        // harness process is a valid executable identity for re-entry helpers.
        if !codex_executable.is_absolute() {
            return Err("test Codex executable must be an absolute path".into());
        }
        let executable = codex_executable.canonicalize()?;
        if !executable.is_file() {
            return Err("test Codex executable must be a regular file".into());
        }
        std::fs::create_dir_all(&root)?;
        let root = root.canonicalize()?;
        let fleet_path = root.join("fleet");
        let fleet_root = HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = FleetRegistry::initialize(fleet_root.clone())?;
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace)?;
        let workspace = workspace.canonicalize()?;
        let binding = WorkspaceBinding::new(&workspace, &fleet_root)?;
        let manifest =
            AgentManifest::new(agent_id.clone(), binding, ResourceBudget::local_default())?;
        let record = registry.register(manifest)?;
        registry.compare_and_transition(
            &agent_id,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )?;
        std::fs::create_dir_all(record.layout.home_root())?;
        std::fs::create_dir_all(record.layout.run_root())?;
        write_model_config(record.layout.home_root(), model, provider_base_url)?;

        let identity = AgentdIdentity {
            agent_id: agent_id.clone(),
            layout: record.layout.clone(),
            spawn_generation: 1,
            fleet_root: fleet_path,
            workspace,
            resources: record.manifest.resources,
            home_root: record.layout.home_root().to_path_buf(),
            run_root: record.layout.run_root().to_path_buf(),
            control_socket: record.layout.agentd_control_socket().to_path_buf(),
            app_server_socket: record.layout.app_server_socket().to_path_buf(),
        };
        let state = Arc::new(AgentdState::new(
            identity.clone(),
            registry.clone(),
            EVENT_CAPACITY,
        )?);
        let store = Arc::new(CognitiveStore::open(&identity.layout).await?);
        state.attach_cognitive_store(Arc::clone(&store))?;
        registry.compare_and_transition(
            &agent_id,
            /*expected_generation*/ 1,
            AgentLifecycle::Running,
        )?;
        state.refresh_generation()?;
        // Match the production runtime startup contract: the control server
        // must not open admission before the cognitive owner is attached and
        // the zero-authority revocation baseline is frozen for this generation.
        // A live App Server socket alone is not sufficient for Agentd readiness.
        state.mark_runtime_prerequisites_ready()?;

        codex_utils_home_dir::set_process_codex_home_override(
            AbsolutePathBuf::from_absolute_path(identity.home_root.clone())?,
        )?;

        // Establish ownership before the first task is spawned. Every early
        // error and cancellation of this future then has the same Drop fallback.
        let mut host = Self {
            _root: root,
            agent_id: agent_id.clone(),
            layout: identity.layout.clone(),
            store,
            state: Arc::clone(&state),
            cancellation: CancellationToken::new(),
            control_task: None,
            app_server_task: None,
        };
        let startup: TestResult<()> = async {
            let control = AgentdControlServer::bind(
                identity.control_socket.clone(),
                Arc::clone(&state),
                host.cancellation.clone(),
            )
            .await?;
            host.control_task = Some(tokio::spawn(control.run()));
            host.app_server_task = Some(tokio::spawn(run_app_server(
                identity.clone(),
                Arg0DispatchPaths {
                    codex_self_exe: Some(executable),
                    ..Arg0DispatchPaths::default()
                },
                CognitiveRuntime::Available(Arc::clone(&host.store)),
                Arc::clone(&state),
                /*production_writer_host*/ None,
                crate::app_runtime::AppServerSocket::Bind,
                /*model_tools*/ crate::app_runtime::AppServerModelToolProfile::Standard,
            )));

            let deadline = Instant::now() + READY_TIMEOUT;
            while !identity.app_server_socket.exists() {
                if host
                    .app_server_task
                    .as_ref()
                    .is_some_and(tokio::task::JoinHandle::is_finished)
                {
                    let outcome = host
                        .app_server_task
                        .take()
                        .ok_or("registered App Server task is missing")?
                        .await?;
                    return Err(format!(
                        "Agentd test App Server exited before readiness: {outcome:?}"
                    )
                    .into());
                }
                if Instant::now() >= deadline {
                    return Err("timed out waiting for Agentd test App Server socket".into());
                }
                tokio::time::sleep(Duration::from_millis(/*millis*/ 10)).await;
            }
            state.mark_app_server_ready()?;

            let client = AgentdClient::new(
                identity.control_socket.clone(),
                agent_id.clone(),
                /*spawn_generation*/ 1,
            )?;
            let deadline = Instant::now() + READY_TIMEOUT;
            loop {
                match client.health().await {
                    Ok(health) if health.ready => break,
                    _ if Instant::now() >= deadline => {
                        return Err("timed out waiting for Agentd test control readiness".into());
                    }
                    _ => tokio::time::sleep(Duration::from_millis(/*millis*/ 10)).await,
                }
            }
            Ok(())
        }
        .await;
        host.finish_startup(startup).await?;
        Ok(host)
    }

    pub fn agent_id(&self) -> &AgentId {
        &self.agent_id
    }

    pub fn control_socket(&self) -> &Path {
        self.layout.agentd_control_socket()
    }

    /// Read this fixture's real owner cut for a generation-bound retrieval profile.
    pub async fn retrieval_owner_snapshot(
        &self,
    ) -> TestResult<codex_hepta_memory::DurableCognitiveSnapshot> {
        Ok(self
            .store
            .lane_c_snapshot(
                &CognitiveAccess::agent_private(self.agent_id.clone()),
                &CognitiveScope::AgentPrivate,
                now_seconds()?,
            )
            .await?)
    }

    /// Enroll one explicit current profile and durable learning owner in this
    /// temporary test host. Requests still use the ordinary control socket.
    pub fn attach_retrieval_learning(
        &mut self,
        current: Arc<dyn crate::CurrentMemoryRetrievalContext>,
        sink: Arc<crate::CognitiveRetrievalLearningSink>,
    ) -> TestResult<()> {
        if self.state.cognitive_retrieval_context.get().is_some()
            || self.state.cognitive_retrieval_learning.get().is_some()
        {
            return Err("retrieval learning fixture already enrolled".into());
        }
        current
            .current(&self.agent_id, /*body_generation*/ 1)?
            .validate()?;
        self.state
            .cognitive_retrieval_context
            .set(current)
            .map_err(|_| "retrieval context already enrolled")?;
        self.state
            .cognitive_retrieval_learning
            .set(sink)
            .map_err(|_| "retrieval learning writer already enrolled")?;
        Ok(())
    }

    pub async fn seed_verified_memory(
        &self,
        stable_key: &str,
        content: &str,
    ) -> TestResult<SeededMemory> {
        let access = CognitiveAccess::agent_private(self.agent_id.clone());
        let scope = CognitiveScope::AgentPrivate;
        let now = now_seconds()?;
        let citation = self
            .store
            .append_source(
                &access,
                &SourceDraft {
                    scope: scope.clone(),
                    kind: LedgerSourceKind::ExplicitMemoryDirective,
                    event_key: format!("cognitive-worker-race:{stable_key}:{now}"),
                    content: content.as_bytes().to_vec(),
                    observed_at_unix_seconds: now,
                },
            )
            .await?;
        let memory = self
            .store
            .remember_memory(
                &access,
                &MemoryDraft {
                    stable_key: stable_key.to_string(),
                    revision: MemoryRevisionDraft {
                        scope,
                        content: content.to_string(),
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: now,
                        valid_to_unix_seconds: None,
                        citations: vec![citation.clone()],
                    },
                },
            )
            .await?;
        Ok(SeededMemory {
            memory_id: memory.id.memory_id,
            citation,
            expected_revision: memory.id.revision,
        })
    }

    pub async fn tombstone(&self, memory: &SeededMemory, reason: &str) -> TestResult<()> {
        let access = CognitiveAccess::agent_private(self.agent_id.clone());
        self.store
            .forget_memory(
                &access,
                &memory.memory_id,
                memory.expected_revision,
                &ForgetMemoryDraft {
                    scope: CognitiveScope::AgentPrivate,
                    reason: reason.to_string(),
                    valid_from_unix_seconds: now_seconds()?,
                    citations: vec![memory.citation.clone()],
                },
            )
            .await?;
        Ok(())
    }

    pub async fn correct(&self, memory: &SeededMemory, content: &str) -> TestResult<()> {
        let access = CognitiveAccess::agent_private(self.agent_id.clone());
        self.store
            .correct_memory(
                &access,
                &memory.memory_id,
                memory.expected_revision,
                &MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: content.to_string(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: now_seconds()?,
                    valid_to_unix_seconds: None,
                    citations: vec![memory.citation.clone()],
                },
            )
            .await?;
        Ok(())
    }

    async fn finish_startup(&mut self, startup: TestResult<()>) -> TestResult<()> {
        let Err(cause) = startup else {
            return Ok(());
        };
        self.request_stop();
        // One shared observation budget; two tasks do not each get a new wait.
        // Resource fields remain owned by self throughout this explicit cleanup.
        let deadline = tokio::time::Instant::now() + STARTUP_CLEANUP_TIMEOUT;
        let control = observe_startup_task(&mut self.control_task, deadline).await;
        let app_server = observe_startup_task(&mut self.app_server_task, deadline).await;
        Err(Box::new(StartupFailure {
            cause,
            control,
            app_server,
        }))
    }

    fn request_stop(&self) {
        self.cancellation.cancel();
        if let Some(task) = self.control_task.as_ref() {
            task.abort();
        }
        if let Some(task) = self.app_server_task.as_ref() {
            task.abort();
        }
    }

    pub async fn shutdown(mut self) {
        self.cancellation.cancel();
        if let Some(task) = self.control_task.take() {
            // Let admitted connections settle under their existing envelopes.
            let _ = task.await;
        }
        if let Some(task) = self.app_server_task.take() {
            task.abort();
            let _ = task.await;
        }
    }
}

impl Drop for CognitiveTestHost {
    fn drop(&mut self) {
        self.request_stop();
    }
}

fn validate_config_scalar(value: &str, label: &str) -> TestResult<()> {
    if value.is_empty()
        || value
            .chars()
            .any(|character| matches!(character, '"' | '\n' | '\r'))
    {
        return Err(format!("invalid {label}").into());
    }
    Ok(())
}

fn write_model_config(home: &Path, model: &str, provider_base_url: &str) -> std::io::Result<()> {
    std::fs::write(
        home.join("config.toml"),
        format!(
            r#"
model = "{model}"
approval_policy = "never"
sandbox_mode = "read-only"
model_provider = "cognitive_worker_race"

[model_providers.cognitive_worker_race]
name = "Cognitive worker race qualification"
base_url = "{provider_base_url}"
wire_api = "responses"
request_max_retries = 0
stream_max_retries = 0
"#
        ),
    )
}

fn now_seconds() -> TestResult<i64> {
    let seconds = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
    Ok(i64::try_from(seconds)?)
}

/// Observe an idle test owner's original file without reopening its locked path.
#[cfg(test)]
pub(crate) fn read_file_bytes(file: &std::fs::File) -> std::io::Result<Vec<u8>> {
    use std::io::Read;
    use std::io::Seek;
    use std::io::SeekFrom;

    let mut observer = file.try_clone()?;
    let position = observer.stream_position()?;
    let mut bytes = Vec::new();
    let read = observer
        .seek(SeekFrom::Start(0))
        .and_then(|_| observer.read_to_end(&mut bytes));
    let restore = observer.seek(SeekFrom::Start(position));
    read?;
    restore?;
    Ok(bytes)
}

#[cfg(test)]
#[path = "test_support_startup_tests.rs"]
mod startup_tests;
