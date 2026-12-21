#[cfg(not(windows))]
use std::io::ErrorKind;
#[cfg(not(windows))]
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

#[cfg(windows)]
use codex_uds::OwnerLocalListener;
#[cfg(windows)]
use codex_uds::OwnerLocalStream as ControlStream;
#[cfg(not(windows))]
use codex_uds::UnixListener;
#[cfg(not(windows))]
use codex_uds::UnixStream;
#[cfg(not(windows))]
use codex_uds::UnixStream as ControlStream;
#[cfg(not(windows))]
use tokio::io::AsyncWriteExt;
use tokio::sync::Semaphore;
#[cfg(not(windows))]
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

#[cfg(not(windows))]
use crate::AGENTD_CONTROL_OVERLOAD_FRAME;
use crate::AGENTD_CONTROL_SCHEMA_VERSION;
use crate::AgentdError;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::AgentdResponse;
use crate::AgentdState;
use crate::MAX_CONTROL_FRAME_BYTES;
use crate::error::io_context;

#[path = "control_frames.rs"]
mod frames;

#[path = "control_diagnostics.rs"]
mod diagnostics;
pub(crate) use diagnostics::ControlPhase;
pub(crate) use diagnostics::record_phase;

const CONNECTION_CAPACITY: usize = 32;
const IO_TIMEOUT: Duration = Duration::from_secs(2);
#[cfg(not(windows))]
const OVERLOAD_WRITE_TIMEOUT: Duration = Duration::from_millis(50);

/// Static host composition keeps finite Organ dispatch out of the full router.
/// Neither the request schema nor the peer chooses this profile.
trait ControlProfile {
    fn response(
        state: &AgentdState,
        request: crate::AgentdRequest,
        execution: &crate::NeuralCognitiveExecutionV1,
    ) -> impl std::future::Future<Output = Result<AgentdResponse, AgentdError>> + Send;
}

struct FullControlProfile;
#[cfg(target_os = "linux")]
struct NotesControlProfile;

impl ControlProfile for FullControlProfile {
    async fn response(
        state: &AgentdState,
        request: crate::AgentdRequest,
        execution: &crate::NeuralCognitiveExecutionV1,
    ) -> Result<AgentdResponse, AgentdError> {
        state
            .response_with_execution(
                request.request_id,
                request.spawn_generation,
                request.method,
                execution,
            )
            .await
    }
}

#[cfg(target_os = "linux")]
impl ControlProfile for NotesControlProfile {
    async fn response(
        state: &AgentdState,
        request: crate::AgentdRequest,
        _execution: &crate::NeuralCognitiveExecutionV1,
    ) -> Result<AgentdResponse, AgentdError> {
        state
            .notes_response(request.request_id, request.spawn_generation, request.method)
            .await
    }
}

pub(crate) struct AgentdControlServer {
    #[cfg(not(windows))]
    listener: UnixListener,
    #[cfg(windows)]
    listener: OwnerLocalListener,
    #[cfg(not(windows))]
    socket_path: PathBuf,
    #[cfg(unix)]
    socket_identity: (u64, u64),
    #[cfg(target_os = "linux")]
    root_path_custody: bool,
    state: Arc<AgentdState>,
    cancellation: CancellationToken,
    connections: Arc<Semaphore>,
}

impl AgentdControlServer {
    pub(crate) async fn bind(
        socket_path: PathBuf,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
    ) -> Result<Self, AgentdError> {
        #[cfg(not(windows))]
        prepare_socket(&socket_path).await?;
        #[cfg(not(windows))]
        let listener = UnixListener::bind(&socket_path)
            .await
            .map_err(|error| io_context("bind agentd control socket", &socket_path, error))?;
        #[cfg(windows)]
        let listener = OwnerLocalListener::bind(&socket_path)
            .await
            .map_err(|error| io_context("bind agentd control socket", &socket_path, error))?;
        #[cfg(unix)]
        let socket_identity = control_socket_identity(&socket_path)
            .map_err(|error| {
                io_context("identify bound agentd control socket", &socket_path, error)
            })?
            .ok_or_else(|| {
                AgentdError::Protocol("bound control path is not a socket".to_string())
            })?;
        let server = Self {
            listener,
            #[cfg(not(windows))]
            socket_path,
            #[cfg(unix)]
            socket_identity,
            #[cfg(target_os = "linux")]
            root_path_custody: false,
            state,
            cancellation,
            connections: Arc::new(Semaphore::new(CONNECTION_CAPACITY)),
        };
        #[cfg(not(windows))]
        set_owner_only(&server.socket_path).await?;
        #[cfg(unix)]
        if control_socket_identity(&server.socket_path).map_err(|error| {
            io_context(
                "recheck bound agentd control socket",
                &server.socket_path,
                error,
            )
        })? != Some(socket_identity)
        {
            return Err(AgentdError::Protocol(
                "bound control socket changed during permission setup".to_string(),
            ));
        }
        Ok(server)
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn from_root_bound(
        socket: std::os::fd::OwnedFd,
        socket_path: PathBuf,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
    ) -> Result<Self, AgentdError> {
        let socket_identity = control_socket_identity(&socket_path)?.ok_or_else(|| {
            AgentdError::Protocol("Root control rendezvous is not its original socket".into())
        })?;
        let socket = crate::listen_root_bound_socket(socket, &socket_path)?;
        let listener = UnixListener::from_inherited(socket, &socket_path)?;
        if control_socket_identity(&socket_path)? != Some(socket_identity) {
            return Err(AgentdError::Protocol(
                "Root control rendezvous changed during adoption".into(),
            ));
        }
        Ok(Self {
            listener,
            socket_path,
            socket_identity,
            root_path_custody: true,
            state,
            cancellation,
            connections: Arc::new(Semaphore::new(CONNECTION_CAPACITY)),
        })
    }

    pub(crate) async fn run(mut self) -> Result<(), AgentdError> {
        let mut connections = tokio::task::JoinSet::new();
        let mut failure = None;
        loop {
            let accepted = tokio::select! {
                biased;
                _ = self.cancellation.cancelled() => break,
                Some(completion) = connections.join_next(), if !connections.is_empty() => {
                    retain_control_connection_failure(&mut failure, completion);
                    continue;
                }
                accepted = self.listener.accept() => accepted,
            };
            let stream = match accepted {
                Ok(stream) => stream,
                Err(error) => {
                    failure.get_or_insert_with(|| error.into());
                    break;
                }
            };
            // Socket path permissions protect rendezvous, but same-UID peers
            // still need a kernel-authenticated identity check before they can
            // consume a connection slot or submit any control frame.
            #[cfg(unix)]
            if let Err(error) = ensure_control_peer(&stream) {
                eprintln!("rejecting unauthenticated Agentd control peer: {error}");
                continue;
            }
            let Ok(permit) = Arc::clone(&self.connections).try_acquire_owned() else {
                // Pending Windows connections have not authenticated yet.
                #[cfg(not(windows))]
                {
                    let mut stream = stream;
                    let _ = timeout(OVERLOAD_WRITE_TIMEOUT, async {
                        stream.write_all(AGENTD_CONTROL_OVERLOAD_FRAME).await?;
                        stream.shutdown().await
                    })
                    .await;
                }
                continue;
            };
            let state = Arc::clone(&self.state);
            let cancellation = self.cancellation.child_token();
            let execution = crate::NeuralCognitiveExecutionV1::with_deadline(
                std::time::Instant::now() + IO_TIMEOUT,
                cancellation.clone(),
            );
            connections.spawn(async move {
                let _permit = permit;
                let _cancel_on_exit = cancellation.drop_guard();
                let observation = Arc::new(diagnostics::ConnectionObservation::default());
                let result = tokio::time::timeout_at(
                    tokio::time::Instant::from_std(execution.deadline()),
                    diagnostics::observe(Arc::clone(&observation), async move {
                        #[cfg(windows)]
                        let stream = stream.authenticate().await?;
                        serve_connection(stream, state, &execution).await
                    }),
                )
                .await;
                observed_connection_result(result, &observation)
            });
        }
        // Stop admission, then join every accepted request. Dropping this
        // required control task aborts its owned children through the JoinSet.
        while let Some(completion) = connections.join_next().await {
            retain_control_connection_failure(&mut failure, completion);
        }
        if let Some(error) = failure {
            return Err(error);
        }
        Ok(())
    }
    #[cfg(target_os = "linux")]
    pub(crate) async fn run_notes(mut self) -> Result<(), AgentdError> {
        let mut connections = tokio::task::JoinSet::new();
        let mut failure = None;
        loop {
            let accepted = tokio::select! {
                biased;
                _ = self.cancellation.cancelled() => break,
                Some(completion) = connections.join_next(), if !connections.is_empty() => {
                    retain_control_connection_failure(&mut failure, completion);
                    continue;
                }
                accepted = self.listener.accept() => accepted,
            };
            let stream = match accepted {
                Ok(stream) => stream,
                Err(error) => {
                    failure.get_or_insert_with(|| error.into());
                    break;
                }
            };
            // Root keeps the inherited pathname and its supervisor access.
            // Ordinary Notes bindings keep the original owner-only peer gate.
            let authenticated = if self.root_path_custody {
                stream
                    .ensure_current_user_or_root_peer()
                    .map_err(AgentdError::Io)
            } else {
                ensure_control_peer(&stream)
            };
            if let Err(error) = authenticated {
                eprintln!("rejecting unauthenticated Agentd control peer: {error}");
                continue;
            }
            let Ok(permit) = Arc::clone(&self.connections).try_acquire_owned() else {
                let mut stream = stream;
                let _ = timeout(OVERLOAD_WRITE_TIMEOUT, async {
                    stream.write_all(AGENTD_CONTROL_OVERLOAD_FRAME).await?;
                    stream.shutdown().await
                })
                .await;
                continue;
            };
            let state = Arc::clone(&self.state);
            let cancellation = self.cancellation.child_token();
            let execution = crate::NeuralCognitiveExecutionV1::with_deadline(
                std::time::Instant::now() + IO_TIMEOUT,
                cancellation.clone(),
            );
            connections.spawn(async move {
                let _permit = permit;
                let _cancel_on_exit = cancellation.drop_guard();
                let observation = Arc::new(diagnostics::ConnectionObservation::default());
                let result = tokio::time::timeout_at(
                    tokio::time::Instant::from_std(execution.deadline()),
                    diagnostics::observe(
                        Arc::clone(&observation),
                        serve_connection_for::<NotesControlProfile>(stream, state, &execution),
                    ),
                )
                .await;
                observed_connection_result(result, &observation)
            });
        }
        // Stop admission, then join all accepted requests. Dropping this task
        // drops the owned JoinSet; no accepted continuation is detached here.
        while let Some(completion) = connections.join_next().await {
            retain_control_connection_failure(&mut failure, completion);
        }
        if let Some(error) = failure {
            return Err(error);
        }
        Ok(())
    }
}

fn observed_connection_result(
    result: Result<Result<(), AgentdError>, tokio::time::error::Elapsed>,
    observation: &diagnostics::ConnectionObservation,
) -> Result<(), AgentdError> {
    match result {
        Ok(Ok(())) => Ok(()),
        Ok(Err(error)) => {
            eprintln!(
                "{}",
                observation.failure(diagnostics::handler_error_class(&error))
            );
            Err(error)
        }
        Err(_) => {
            eprintln!("{}", observation.failure("timeout"));
            Err(AgentdError::Protocol(
                "agentd control connection timed out".into(),
            ))
        }
    }
}

fn retain_control_connection_failure(
    failure: &mut Option<AgentdError>,
    completion: Result<Result<(), AgentdError>, tokio::task::JoinError>,
) {
    let error = match completion {
        Ok(Ok(())) => return,
        Ok(Err(error)) => error,
        Err(error) => {
            AgentdError::Protocol(format!("agentd control connection task failed: {error}"))
        }
    };
    if failure.is_none() {
        *failure = Some(error);
    }
}

#[cfg(not(windows))]
impl Drop for AgentdControlServer {
    fn drop(&mut self) {
        #[cfg(target_os = "linux")]
        if self.root_path_custody {
            return;
        }
        // On Windows the path is not unlinked by an old owner: a newer
        // generation can own the same rendezvous after a restart.
        #[cfg(unix)]
        {
            // A displaced predecessor must not unlink a successor's rendezvous or
            // another replacement object. The private namespace still belongs to
            // the trusted operator; this is not an atomic unlink against a hostile
            // same-UID process changing the path between observation and removal.
            match control_socket_identity(&self.socket_path) {
                Ok(Some(identity)) if identity == self.socket_identity => {}
                Ok(_) => return,
                Err(error) if error.kind() == ErrorKind::NotFound => return,
                Err(error) => {
                    eprintln!(
                        "failed to inspect owned agentd control socket {}: {error}",
                        self.socket_path.display()
                    );
                    return;
                }
            }
            if let Err(error) = std::fs::remove_file(&self.socket_path)
                && error.kind() != ErrorKind::NotFound
            {
                eprintln!(
                    "failed to remove agentd control socket {}: {error}",
                    self.socket_path.display()
                );
            }
        }
    }
}

#[cfg(unix)]
fn control_socket_identity(path: &Path) -> std::io::Result<Option<(u64, u64)>> {
    use std::os::unix::fs::FileTypeExt;
    use std::os::unix::fs::MetadataExt;

    let metadata = std::fs::symlink_metadata(path)?;
    Ok(metadata
        .file_type()
        .is_socket()
        .then_some((metadata.dev(), metadata.ino())))
}

async fn serve_connection(
    stream: ControlStream,
    state: Arc<AgentdState>,
    execution: &crate::NeuralCognitiveExecutionV1,
) -> Result<(), AgentdError> {
    serve_connection_for::<FullControlProfile>(stream, state, execution).await
}

async fn serve_connection_for<P: ControlProfile>(
    stream: ControlStream,
    state: Arc<AgentdState>,
    execution: &crate::NeuralCognitiveExecutionV1,
) -> Result<(), AgentdError> {
    let (reader, mut writer) = tokio::io::split(stream);
    let frame = frames::read_frame(reader).await?;
    record_phase(ControlPhase::DecodeFrame);
    let request: AgentdRequest = serde_json::from_slice(&frame)?;
    let response = if request.schema_version != AGENTD_CONTROL_SCHEMA_VERSION {
        error_response(
            &state,
            request.request_id,
            request.spawn_generation,
            "unsupported_schema",
            "unsupported agentd control schema",
        )
    } else {
        let request_id = request.request_id;
        let spawn_generation = request.spawn_generation;
        match P::response(&state, request, execution).await {
            Ok(response) => response,
            Err(error) => error_response(
                &state,
                request_id,
                spawn_generation,
                "request_rejected",
                &error.to_string(),
            ),
        }
    };
    record_phase(ControlPhase::EncodeResponse);
    let mut bytes = serde_json::to_vec(&response)?;
    bytes.push(b'\n');
    if bytes.len() as u64 > MAX_CONTROL_FRAME_BYTES {
        return Err(AgentdError::Protocol(
            "agentd control response exceeded frame bound".to_string(),
        ));
    }
    record_phase(ControlPhase::WriteResponse);
    frames::write_frame(&mut writer, &bytes).await
}

fn error_response(
    state: &AgentdState,
    request_id: u64,
    spawn_generation: u64,
    code: &str,
    message: &str,
) -> AgentdResponse {
    AgentdResponse {
        schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
        request_id,
        agent_id: state.identity().agent_id.clone(),
        spawn_generation: state.identity().spawn_generation,
        current_generation: spawn_generation,
        payload: AgentdPayload::Error {
            code: code.to_string(),
            message: bounded_message(message),
        },
    }
}

fn bounded_message(message: &str) -> String {
    message.chars().take(512).collect()
}

#[cfg(not(windows))]
async fn prepare_socket(socket_path: &Path) -> Result<(), AgentdError> {
    let parent = socket_path.parent().ok_or_else(|| {
        AgentdError::Invalid("agentd control socket has no parent directory".to_string())
    })?;
    codex_uds::prepare_private_socket_directory(parent)
        .await
        .map_err(|error| io_context("prepare agentd control socket directory", parent, error))?;
    // Winsock may report ConnectionRefused for a socket pathname that has
    // never existed. Confirm absence without following a link or treating
    // an inspection error as absence.
    match tokio::fs::symlink_metadata(socket_path).await {
        Ok(_) => {}
        Err(error) if error.kind() == ErrorKind::NotFound => return Ok(()),
        Err(error) => {
            return Err(io_context(
                "inspect agentd control socket",
                socket_path,
                error,
            ));
        }
    }
    match UnixStream::connect(socket_path).await {
        Ok(_) => {
            return Err(AgentdError::Io(std::io::Error::new(
                ErrorKind::AddrInUse,
                format!(
                    "agentd control socket is already live at {}",
                    socket_path.display()
                ),
            )));
        }
        Err(error)
            if matches!(
                error.kind(),
                ErrorKind::NotFound | ErrorKind::ConnectionRefused
            ) => {}
        Err(error) => {
            return Err(io_context(
                /* operation */ "probe existing agentd control socket",
                /* path */ socket_path,
                /* source */ error,
            ));
        }
    }
    // A failed connection probe does not prove that the pathname is absent.
    // Recheck without following links before classifying an existing entry.
    match tokio::fs::symlink_metadata(socket_path).await {
        Ok(_) => {}
        Err(error) if error.kind() == ErrorKind::NotFound => return Ok(()),
        Err(error) => {
            return Err(io_context(
                "inspect agentd control socket after probe",
                socket_path,
                error,
            ));
        }
    }
    if codex_uds::is_stale_socket_path(socket_path)
        .await
        .map_err(|error| io_context("inspect stale agentd control socket", socket_path, error))?
    {
        tokio::fs::remove_file(socket_path).await.map_err(|error| {
            io_context("remove stale agentd control socket", socket_path, error)
        })?;
        Ok(())
    } else {
        Err(AgentdError::Io(std::io::Error::new(
            ErrorKind::AlreadyExists,
            format!(
                "agentd control socket path is not a stale socket: {}",
                socket_path.display()
            ),
        )))
    }
}

#[cfg(unix)]
async fn set_owner_only(path: &Path) -> Result<(), AgentdError> {
    use std::os::unix::fs::PermissionsExt;

    tokio::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))
        .await
        .map_err(|error| {
            io_context(
                "set owner-only agentd control socket permissions",
                path,
                error,
            )
        })?;
    Ok(())
}

#[cfg(all(not(unix), not(windows)))]
async fn set_owner_only(_path: &Path) -> Result<(), AgentdError> {
    Ok(())
}

#[cfg(unix)]
fn ensure_control_peer(stream: &UnixStream) -> Result<(), AgentdError> {
    stream.ensure_current_user_peer().map_err(AgentdError::Io)
}

#[cfg(all(test, unix))]
#[path = "control_lifecycle_tests.rs"]
mod control_lifecycle_tests;

#[cfg(test)]
#[path = "control_native_tests.rs"]
mod native_tests;
#[cfg(all(test, windows))]
#[path = "control_peer_tests.rs"]
mod peer_auth_tests;

#[cfg(all(test, unix))]
mod tests {
    use super::*;

    fn control_owner_test_state(root: &Path) -> anyhow::Result<Arc<AgentdState>> {
        let fleet_path = root.join("fleet");
        let fleet_root = codex_hepta_paths::HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = codex_hepta_fleet::FleetRegistry::initialize(fleet_root.clone())?;
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace)?;
        let agent_id =
            codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        let record = registry.register(codex_hepta_fleet::AgentManifest::new(
            agent_id.clone(),
            codex_hepta_fleet::WorkspaceBinding::new(&workspace, &fleet_root)?,
            codex_hepta_fleet::ResourceBudget::local_default(),
        )?)?;
        registry.compare_and_transition(
            &agent_id,
            /* expected_generation */ 0,
            codex_hepta_fleet::AgentLifecycle::Starting,
        )?;
        let identity = crate::AgentdIdentity {
            agent_id,
            layout: record.layout.clone(),
            spawn_generation: 1,
            fleet_root: fleet_path,
            workspace,
            resources: record.manifest.resources,
            home_root: record.layout.home_root().to_path_buf(),
            run_root: record.layout.run_root().to_path_buf(),
            control_socket: root.join("control.sock"),
            app_server_socket: root.join("app.sock"),
        };
        Ok(Arc::new(AgentdState::new_with_intuition_profile(
            identity,
            registry,
            /* event_capacity */ 16,
            crate::intuition_policy_serving::ServingProfile::Production,
        )?))
    }

    #[tokio::test]
    async fn control_server_drop_removes_its_own_socket() -> anyhow::Result<()> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().canonicalize()?;
        let state = control_owner_test_state(&root)?;
        let socket = root.join("control.sock");
        let server =
            AgentdControlServer::bind(socket.clone(), state, CancellationToken::new()).await?;
        assert!(control_socket_identity(&socket)?.is_some());
        drop(server);
        assert!(matches!(
            std::fs::symlink_metadata(&socket),
            Err(error) if error.kind() == ErrorKind::NotFound
        ));
        Ok(())
    }

    #[tokio::test]
    async fn control_server_drop_keeps_a_live_successor_socket() -> anyhow::Result<()> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().canonicalize()?;
        let state = control_owner_test_state(&root)?;
        let socket = root.join("control.sock");
        let predecessor =
            AgentdControlServer::bind(socket.clone(), Arc::clone(&state), CancellationToken::new())
                .await?;
        let predecessor_identity = control_socket_identity(&socket)?;
        // This fixture owns the private directory and replaces its own rendezvous.
        std::fs::remove_file(&socket)?;
        let mut successor =
            AgentdControlServer::bind(socket.clone(), state, CancellationToken::new()).await?;
        let successor_identity = control_socket_identity(&socket)?;
        assert_ne!(predecessor_identity, successor_identity);
        drop(predecessor);
        assert_eq!(control_socket_identity(&socket)?, successor_identity);
        let client = UnixStream::connect(&socket).await?;
        let peer = successor.listener.accept().await?;
        ensure_control_peer(&peer)?;
        drop(peer);
        drop(client);
        drop(successor);
        assert!(matches!(
            std::fs::symlink_metadata(&socket),
            Err(error) if error.kind() == ErrorKind::NotFound
        ));
        Ok(())
    }

    #[tokio::test]
    async fn control_socket_identity_matches_the_bound_path_after_permission_setup()
    -> anyhow::Result<()> {
        let temp = tempfile::tempdir()?;
        let socket = temp.path().join("control.sock");
        let unrelated = temp.path().join("state");
        std::fs::write(&unrelated, b"state")?;
        let _listener = UnixListener::bind(&socket).await?;
        let identity = control_socket_identity(&socket)?;
        assert!(identity.is_some());
        set_owner_only(&socket).await?;
        assert_eq!(control_socket_identity(&socket)?, identity);
        assert_eq!(control_socket_identity(&unrelated)?, None);
        Ok(())
    }

    #[tokio::test]
    async fn control_peer_check_runs_before_control_frames() {
        let temp_dir = tempfile::tempdir().expect("temporary directory");
        let socket_path = temp_dir.path().join("agentd-control.sock");
        let mut listener = UnixListener::bind(&socket_path)
            .await
            .expect("control listener should bind");
        let client_path = socket_path.clone();
        let client_task = tokio::spawn(async move { UnixStream::connect(client_path).await });
        let server_stream = listener
            .accept()
            .await
            .expect("control peer should connect");
        ensure_control_peer(&server_stream).expect("same-UID control peer should pass");
        let _client_stream = client_task
            .await
            .expect("client task should join")
            .expect("client should connect");
    }

    #[test]
    fn accept_path_authenticates_before_consuming_a_permit() {
        let source = include_str!("control.rs");
        let peer_check = source
            .find("ensure_control_peer(&stream)")
            .expect("accept path must authenticate the peer");
        let permit = source
            .find("try_acquire_owned")
            .expect("accept path must retain the bounded permit");
        assert!(
            peer_check < permit,
            "peer authentication must precede permit allocation"
        );
    }
}
