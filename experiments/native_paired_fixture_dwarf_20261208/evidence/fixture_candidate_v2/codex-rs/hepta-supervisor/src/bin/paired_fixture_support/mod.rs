//! The native child protocol used by the paired-process integration tests.
//!
//! Kept separate from the supervisor test executable so its registered release
//! contains only the child fixture, while production hashes still cover every byte.

use std::io::BufRead;
use std::io::BufReader;
use std::io::Write;
use std::os::unix::net::UnixListener;
use std::os::unix::net::UnixStream;
use std::path::Path;
use std::path::PathBuf;

use anyhow::Context;
use anyhow::Result;
use codex_hepta_agent_protocol::AGENTD_CONTROL_SCHEMA_VERSION;
use codex_hepta_agent_protocol::AgentdMethod;
use codex_hepta_agent_protocol::AgentdRequest;
use codex_hepta_agent_protocol::DrainSnapshot;
use codex_hepta_agent_protocol::HealthSnapshot;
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

// The child only constructs these three response variants. Serializing the
// complete production payload enum would also instantiate serializers for
// unrelated automation, event and memory payloads in this private executable.
// Keep the original request decoder, common snapshots, field order and tags;
// the integration test checks these bytes against the production response type.
#[derive(serde::Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct AgentdResponse {
    pub(crate) schema_version: u32,
    pub(crate) request_id: u64,
    pub(crate) agent_id: AgentId,
    pub(crate) spawn_generation: u64,
    pub(crate) current_generation: u64,
    pub(crate) payload: AgentdPayload,
}

#[derive(serde::Serialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub(crate) enum AgentdPayload {
    Health(HealthSnapshot),
    Drain(DrainSnapshot),
    Error { code: String, message: String },
}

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
        let payload = if request.schema_version != AGENTD_CONTROL_SCHEMA_VERSION
            || request.spawn_generation != spawn_generation
        {
            AgentdPayload::Error {
                code: "invalid_fixture_envelope".to_string(),
                message: "fixture schema or spawn generation does not match".to_string(),
            }
        } else {
            match request.method {
                AgentdMethod::Health => AgentdPayload::Health(HealthSnapshot {
                    promotion_ready: true,
                    ready: lifecycle.lifecycle == AgentLifecycle::Running && !admission_closed,
                    fenced: false,
                    lifecycle: lifecycle.lifecycle,
                    process_id: std::process::id(),
                    workspace,
                    home_root,
                    run_root,
                }),
                AgentdMethod::Drain
                    if lifecycle.lifecycle == AgentLifecycle::Draining
                        && spawn_generation.checked_add(2) == Some(lifecycle.generation) =>
                {
                    // This child admits no work. Acknowledge only the persisted
                    // draining generation, never a Health response.
                    admission_closed = true;
                    AgentdPayload::Drain(DrainSnapshot {
                        admission_closed,
                        running_turns: 0,
                        drained: true,
                        lifecycle: lifecycle.lifecycle,
                        fenced: false,
                    })
                }
                _ => AgentdPayload::Error {
                    code: "invalid_fixture_method_or_lifecycle".to_string(),
                    message: "fixture supports health and the exact drain transition".to_string(),
                },
            }
        };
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
    let mut reader = BufReader::new(stream);
    let mut frame = Vec::new();
    match reader.read_until(b'\n', &mut frame) {
        // An earlier probe can disconnect before delivering a full frame.
        Ok(_) if !frame.ends_with(b"\n") => Ok(None),
        Ok(_) => Ok(Some((reader.into_inner(), serde_json::from_slice(&frame)?))),
        Err(error) if error.kind() == std::io::ErrorKind::ConnectionReset => Ok(None),
        Err(error) => Err(error.into()),
    }
}

pub(crate) fn write_fixture_response(
    mut stream: UnixStream,
    response: &impl serde::Serialize,
) -> Result<()> {
    let mut payload = serde_json::to_vec(response)?;
    payload.push(b'\n');
    // A probe may time out and close its stream while the fixture is
    // replying. Only that connection is gone, not the listening child.
    if let Err(error) = stream.write_all(&payload)
        && !matches!(
            error.kind(),
            std::io::ErrorKind::BrokenPipe | std::io::ErrorKind::ConnectionReset
        )
    {
        return Err(error.into());
    }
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
