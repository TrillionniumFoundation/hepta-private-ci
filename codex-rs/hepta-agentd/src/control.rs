use std::io::ErrorKind;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use codex_uds::UnixListener;
use codex_uds::UnixStream;
use tokio::io::AsyncWriteExt;
use tokio::sync::Semaphore;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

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

const CONNECTION_CAPACITY: usize = 32;
const IO_TIMEOUT: Duration = Duration::from_secs(2);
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
    listener: UnixListener,
    #[cfg(unix)]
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
        prepare_socket(&socket_path).await?;
        let listener = UnixListener::bind(&socket_path)
            .await
            .map_err(|error| io_context("bind agentd control socket", &socket_path, error))?;
        #[cfg(unix)]
        let socket_identity = control_socket_identity(&socket_path)?.ok_or_else(|| {
            AgentdError::Protocol("bound control socket was replaced".to_string())
        })?;
        set_owner_only(&socket_path).await?;
        #[cfg(unix)]
        if control_socket_identity(&socket_path)? != Some(socket_identity) {
            return Err(AgentdError::Protocol(
                "bound control socket changed during permission setup".to_string(),
            ));
        }
        Ok(Self {
            listener,
            #[cfg(unix)]
            socket_path,
            #[cfg(unix)]
            socket_identity,
            #[cfg(target_os = "linux")]
            root_path_custody: false,
            state,
            cancellation,
            connections: Arc::new(Semaphore::new(CONNECTION_CAPACITY)),
        })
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
                tokio::time::timeout_at(
                    tokio::time::Instant::from_std(execution.deadline()),
                    serve_connection(stream, state, &execution),
                )
                .await
                .map_err(|_| AgentdError::Protocol("agentd control connection timed out".into()))?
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
                tokio::time::timeout_at(
                    tokio::time::Instant::from_std(execution.deadline()),
                    serve_connection_for::<NotesControlProfile>(stream, state, &execution),
                )
                .await
                .map_err(|_| AgentdError::Protocol("agentd control connection timed out".into()))?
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
    stream: UnixStream,
    state: Arc<AgentdState>,
    execution: &crate::NeuralCognitiveExecutionV1,
) -> Result<(), AgentdError> {
    serve_connection_for::<FullControlProfile>(stream, state, execution).await
}

async fn serve_connection_for<P: ControlProfile>(
    stream: UnixStream,
    state: Arc<AgentdState>,
    execution: &crate::NeuralCognitiveExecutionV1,
) -> Result<(), AgentdError> {
    let (reader, mut writer) = tokio::io::split(stream);
    let frame = frames::read_frame(reader).await?;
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
    let mut bytes = serde_json::to_vec(&response)?;
    bytes.push(b'\n');
    if bytes.len() as u64 > MAX_CONTROL_FRAME_BYTES {
        return Err(AgentdError::Protocol(
            "agentd control response exceeded frame bound".to_string(),
        ));
    }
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

#[cfg(not(unix))]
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

#[cfg(all(test, unix))]
mod tests {
    use super::*;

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
