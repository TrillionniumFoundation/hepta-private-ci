//! The native child protocol used by the paired-process integration tests.
//!
//! Kept separate from the supervisor test executable so its registered release
//! contains only the child fixture, while production hashes still cover every byte.

use std::io::BufRead;
use std::io::BufReader;
use std::io::Read;
use std::io::Write;
use std::os::unix::net::UnixListener;
use std::os::unix::net::UnixStream;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;
use std::time::Instant;

use anyhow::Context;
use anyhow::Result;
use codex_hepta_agent_protocol::AGENTD_CONTROL_SCHEMA_VERSION;
use codex_hepta_agent_protocol::AgentdPayload;
use codex_hepta_agent_protocol::AgentdRequest;
use codex_hepta_agent_protocol::AgentdResponse;
use codex_hepta_agent_protocol::HealthSnapshot;
use codex_hepta_agent_protocol::MAX_CONTROL_FRAME_BYTES;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentLifecycleState;
use codex_hepta_matrix_protocol::MATRIXD_CONTROL_SCHEMA_VERSION;
use codex_hepta_matrix_protocol::MatrixdHealth;
use codex_hepta_matrix_protocol::MatrixdLifecycle;
use codex_hepta_matrix_protocol::MatrixdPayload;
use codex_hepta_matrix_protocol::MatrixdRequest;
use codex_hepta_matrix_protocol::MatrixdResponse;
use codex_hepta_paths::HeptaFleetRoot;

mod agent_fixture;

pub(crate) fn run() -> Result<()> {
    if std::env::var_os("HEPTA_MATRIXD_CONTROL_SOCKET").is_some() {
        run_matrix_child()
    } else {
        run_agent_child()
    }
}

fn run_agent_child() -> Result<()> {
    let fleet_root = HeptaFleetRoot::from_env()?;
    let agent_id = AgentId::parse(std::env::var("HEPTA_AGENT_ID")?)?;
    let spawn_generation = std::env::var("HEPTA_AGENT_GENERATION")?.parse::<u64>()?;
    let layout = fleet_root.layout().agent(&agent_id);
    let socket = layout.agentd_control_socket().to_path_buf();
    prepare_fixture_socket(&socket)?;
    let listener = UnixListener::bind(&socket)?;
    let mut admission_closed = false;
    for stream in listener.incoming() {
        let Some((stream, request)) = read_fixture_request::<AgentdRequest>(stream?)? else {
            continue;
        };
        let run_root = PathBuf::from(
            std::env::var_os("HEPTA_AGENT_RUN_ROOT").context("HEPTA_AGENT_RUN_ROOT")?,
        );
        let home_root =
            PathBuf::from(std::env::var_os("HEPTA_AGENT_HOME").context("HEPTA_AGENT_HOME")?);
        let workspace = std::env::current_dir()?;
        let lifecycle = latest_lifecycle(&run_root)?;
        anyhow::ensure!(
            lifecycle.agent_id == agent_id,
            "fixture lifecycle agent identity differs"
        );
        let payload = agent_fixture::payload(
            &request,
            spawn_generation,
            lifecycle.generation,
            HealthSnapshot {
                promotion_ready: true,
                ready: lifecycle.lifecycle == AgentLifecycle::Running && !admission_closed,
                fenced: false,
                lifecycle: lifecycle.lifecycle,
                process_id: std::process::id(),
                workspace,
                home_root,
                run_root,
            },
        );
        if let AgentdPayload::Drain(snapshot) = &payload {
            admission_closed = snapshot.admission_closed;
        }
        let response = AgentdResponse {
            schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
            request_id: request.request_id,
            agent_id: agent_id.clone(),
            spawn_generation,
            current_generation: lifecycle.generation,
            payload,
        };
        write_fixture_response(stream, &response)?;
    }
    Ok(())
}

fn latest_lifecycle(run_root: &Path) -> Result<AgentLifecycleState> {
    let mut latest: Option<(u64, PathBuf)> = None;
    for entry in std::fs::read_dir(run_root)? {
        let entry = entry?;
        let Some(name) = entry.file_name().to_str().map(str::to_owned) else {
            continue;
        };
        let Some(value) = name
            .strip_prefix("lifecycle-")
            .and_then(|value| value.strip_suffix(".json"))
        else {
            continue;
        };
        let Ok(generation) = value.parse::<u64>() else {
            continue;
        };
        if latest
            .as_ref()
            .is_none_or(|(current, _)| generation > *current)
        {
            latest = Some((generation, entry.path()));
        }
    }
    let (_, path) = latest.context("fixture lifecycle state")?;
    Ok(serde_json::from_slice(&std::fs::read(path)?)?)
}

fn run_matrix_child() -> Result<()> {
    let agent_id = AgentId::parse(std::env::var("HEPTA_AGENT_ID")?)?;
    let agent_generation = std::env::var("HEPTA_AGENT_GENERATION")?.parse::<u64>()?;
    let binding_revision = std::env::var("HEPTA_MATRIX_BINDING_REVISION")?.parse::<u64>()?;
    let binding_digest = Sha256Digest::parse(std::env::var("HEPTA_MATRIX_BINDING_DIGEST")?)
        .map_err(anyhow::Error::msg)?;
    let release_id = std::env::var("HEPTA_MATRIX_RELEASE_ID")?;
    let process_incarnation = std::env::var("HEPTA_MATRIX_PROCESS_INCARNATION")?;
    let plane_epoch = std::env::var("HEPTA_MATRIX_PLANE_EPOCH")?.parse::<u64>()?;
    let socket = PathBuf::from(
        std::env::var_os("HEPTA_MATRIXD_CONTROL_SOCKET").context("HEPTA_MATRIXD_CONTROL_SOCKET")?,
    );
    prepare_fixture_socket(&socket)?;
    let listener = UnixListener::bind(&socket)?;
    for stream in listener.incoming() {
        let Some((stream, request)) = read_fixture_request::<MatrixdRequest>(stream?)? else {
            continue;
        };
        let response = MatrixdResponse {
            schema_version: MATRIXD_CONTROL_SCHEMA_VERSION,
            request_id: request.request_id,
            agent_id: agent_id.clone(),
            release_id: release_id.clone(),
            binding_revision,
            binding_digest: binding_digest.clone(),
            attached_agent_generation: agent_generation,
            process_incarnation: process_incarnation.clone(),
            plane_epoch,
            payload: MatrixdPayload::Health(MatrixdHealth {
                lifecycle: MatrixdLifecycle::Ready,
                process_id: std::process::id(),
                agentd_connected: true,
                matrix_sync_connected: true,
                fenced: false,
            }),
        };
        write_fixture_response(stream, &response)?;
    }
    Ok(())
}

pub(crate) fn read_fixture_request<T: serde::de::DeserializeOwned>(
    stream: UnixStream,
) -> Result<Option<(UnixStream, T)>> {
    // Like the existing Unix socket fixtures, use FIONBIO rather than
    // setsockopt: Darwin can reject socket options after the peer has closed.
    stream.set_nonblocking(/*nonblocking*/ true)?;
    let deadline = Instant::now() + Duration::from_millis(/*millis*/ 200);
    let mut reader = BufReader::new(stream);
    let mut frame = Vec::new();
    let read = loop {
        if let Err(error) = remaining_fixture_budget(deadline) {
            break Err(error);
        }
        // A nonblocking read can retain partial bytes before WouldBlock.
        // The next attempt shares both the original bound and the deadline.
        let remaining = MAX_CONTROL_FRAME_BYTES + 1 - frame.len() as u64;
        match reader
            .by_ref()
            .take(remaining)
            .read_until(b'\n', &mut frame)
        {
            Ok(count) => break remaining_fixture_budget(deadline).map(|_| count),
            Err(error)
                if matches!(
                    error.kind(),
                    std::io::ErrorKind::WouldBlock | std::io::ErrorKind::Interrupted
                ) =>
            {
                if let Err(error) = wait_for_fixture_io(deadline) {
                    break Err(error);
                }
            }
            Err(error) => break Err(error),
        }
    };
    match read {
        Ok(_) if frame.len() as u64 > MAX_CONTROL_FRAME_BYTES => {
            anyhow::bail!("fixture requires one bounded complete control frame")
        }
        // An earlier probe can disconnect before delivering a full frame.
        Ok(_) if !frame.ends_with(b"\n") => Ok(None),
        Ok(_) => Ok(Some((reader.into_inner(), serde_json::from_slice(&frame)?))),
        Err(error)
            if matches!(
                error.kind(),
                std::io::ErrorKind::ConnectionReset
                    | std::io::ErrorKind::WouldBlock
                    | std::io::ErrorKind::TimedOut
            ) =>
        {
            Ok(None)
        }
        Err(error) => Err(error.into()),
    }
}

pub(crate) fn write_fixture_response(
    mut stream: UnixStream,
    response: &impl serde::Serialize,
) -> Result<()> {
    let mut payload = serde_json::to_vec(response)?;
    payload.push(b'\n');
    stream.set_nonblocking(/*nonblocking*/ true)?;
    let deadline = Instant::now() + Duration::from_millis(/*millis*/ 200);
    let mut written = 0;
    while written < payload.len() {
        remaining_fixture_budget(deadline)?;
        match stream.write(&payload[written..]) {
            Ok(0) => return Err(std::io::Error::from(std::io::ErrorKind::WriteZero).into()),
            Ok(count) => written += count,
            Err(error)
                if matches!(
                    error.kind(),
                    std::io::ErrorKind::WouldBlock | std::io::ErrorKind::Interrupted
                ) =>
            {
                wait_for_fixture_io(deadline)?;
            }
            // A probe may close while the fixture replies. Only that
            // connection is gone, not the listening child.
            Err(error)
                if matches!(
                    error.kind(),
                    std::io::ErrorKind::BrokenPipe | std::io::ErrorKind::ConnectionReset
                ) =>
            {
                return Ok(());
            }
            Err(error) => return Err(error.into()),
        }
    }
    remaining_fixture_budget(deadline)?;
    Ok(())
}

fn remaining_fixture_budget(deadline: Instant) -> std::io::Result<Duration> {
    deadline
        .checked_duration_since(Instant::now())
        .filter(|remaining| !remaining.is_zero())
        .ok_or_else(|| {
            std::io::Error::new(
                std::io::ErrorKind::TimedOut,
                "paired fixture I/O deadline expired",
            )
        })
}

fn wait_for_fixture_io(deadline: Instant) -> std::io::Result<()> {
    let remaining = remaining_fixture_budget(deadline)?;
    std::thread::sleep(remaining.min(Duration::from_millis(/*millis*/ 1)));
    remaining_fixture_budget(deadline)?;
    Ok(())
}

fn prepare_fixture_socket(path: &Path) -> Result<()> {
    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent)?;
    }
    if let Err(error) = std::fs::remove_file(path)
        && error.kind() != std::io::ErrorKind::NotFound
    {
        return Err(error.into());
    }
    Ok(())
}

#[cfg(test)]
#[path = "io_tests.rs"]
mod io_tests;
