use std::io::ErrorKind;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use codex_uds::UnixListener;
use codex_uds::UnixStream;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;
use tokio::sync::Semaphore;
use tokio::time::timeout;
use tokio::time::timeout_at;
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

const CONNECTION_CAPACITY: usize = 32;
const IO_TIMEOUT: Duration = Duration::from_secs(2);
const OVERLOAD_WRITE_TIMEOUT: Duration = Duration::from_millis(50);

pub(crate) struct AgentdControlServer {
    listener: UnixListener,
    socket_path: PathBuf,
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
        set_owner_only(&socket_path).await?;
        Ok(Self {
            listener,
            socket_path,
            state,
            cancellation,
            connections: Arc::new(Semaphore::new(CONNECTION_CAPACITY)),
        })
    }

    pub(crate) async fn run(mut self) -> Result<(), AgentdError> {
        loop {
            let stream = tokio::select! {
                _ = self.cancellation.cancelled() => return Ok(()),
                accepted = self.listener.accept() => accepted?,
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
            tokio::spawn(async move {
                let _permit = permit;
                let _ = serve_connection(stream, state).await;
            });
        }
    }
}

impl Drop for AgentdControlServer {
    fn drop(&mut self) {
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

async fn serve_connection(stream: UnixStream, state: Arc<AgentdState>) -> Result<(), AgentdError> {
    // Legacy methods keep their original total connection deadline. Only the
    // versioned packet operation separates provider work from bounded framing.
    let connection_deadline = tokio::time::Instant::now() + IO_TIMEOUT;
    let (reader, mut writer) = tokio::io::split(stream);
    let mut reader = BufReader::new(reader).take(MAX_CONTROL_FRAME_BYTES + 1);
    let mut frame = Vec::new();
    let count = timeout_at(connection_deadline, reader.read_until(b'\n', &mut frame))
        .await
        .map_err(|_| AgentdError::Protocol("agentd control frame read timed out".to_string()))??;
    if count == 0 || count as u64 > MAX_CONTROL_FRAME_BYTES || !frame.ends_with(b"\n") {
        return Err(AgentdError::Protocol(
            "agentd control request must be one bounded newline JSON frame".to_string(),
        ));
    }
    let request: AgentdRequest = serde_json::from_slice(&frame)?;
    let packet_budget = request
        .method
        .pon_packet_control_timeout_ms()
        .map(Duration::from_millis);
    let response = if request.schema_version != AGENTD_CONTROL_SCHEMA_VERSION {
        error_response(
            &state,
            request.request_id,
            request.spawn_generation,
            "unsupported_schema",
            "unsupported agentd control schema",
        )
    } else {
        let operation_deadline = packet_budget
            .map(|budget| tokio::time::Instant::now() + budget)
            .unwrap_or(connection_deadline);
        let provider_deadline = packet_budget.map(|budget| std::time::Instant::now() + budget);
        match timeout_at(operation_deadline, async {
            if provider_deadline.is_some() {
                state
                    .response_with_effect_deadline(
                        request.request_id,
                        request.spawn_generation,
                        request.method,
                        provider_deadline,
                    )
                    .await
            } else {
                state
                    .response(request.request_id, request.spawn_generation, request.method)
                    .await
            }
        })
        .await
        {
            Ok(Ok(response)) => response,
            Ok(Err(error)) => error_response(
                &state,
                request.request_id,
                request.spawn_generation,
                "request_rejected",
                &error.to_string(),
            ),
            Err(_) if packet_budget.is_some() => error_response(
                &state,
                request.request_id,
                request.spawn_generation,
                "effect_outcome_unknown",
                "packet operation deadline elapsed; outcome is unknown; reconcile the exact original intent and command using durable owner evidence",
            ),
            Err(_) => {
                return Err(AgentdError::Protocol(
                    "agentd control operation timed out".to_string(),
                ));
            }
        }
    };
    let mut bytes = serde_json::to_vec(&response)?;
    bytes.push(b'\n');
    if bytes.len() as u64 > MAX_CONTROL_FRAME_BYTES {
        return Err(AgentdError::Protocol(
            "agentd control response exceeded frame bound".to_string(),
        ));
    }
    let write_deadline = if packet_budget.is_some() {
        tokio::time::Instant::now() + IO_TIMEOUT
    } else {
        connection_deadline
    };
    timeout_at(write_deadline, async {
        writer.write_all(&bytes).await?;
        writer.shutdown().await
    })
    .await
    .map_err(|_| AgentdError::Protocol("agentd control frame write timed out".to_string()))??;
    Ok(())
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
    let probe_kind = match UnixStream::connect(socket_path).await {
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
            ) =>
        {
            error.kind()
        }
        Err(error) => {
            return Err(io_context(
                /* operation */ "probe existing agentd control socket",
                /* path */ socket_path,
                /* source */ error,
            ));
        }
    };
    // A failed connect can follow a dangling symlink or AF_UNIX reparse
    // point. Recheck the entry itself before treating NotFound as absence.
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
    // The Windows fallback only checks existence, so it cannot establish
    // that an entry surviving a NotFound probe can be safely replaced.
    if cfg!(windows) && probe_kind == ErrorKind::NotFound {
        return Err(AgentdError::Io(std::io::Error::new(
            ErrorKind::AlreadyExists,
            format!(
                "agentd control socket entry could not be verified as stale: {}",
                socket_path.display()
            ),
        )));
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

#[cfg(test)]
#[path = "control_socket_entry_tests.rs"]
mod socket_entry_tests;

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
