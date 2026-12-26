use std::io::Read;
use std::os::unix::ffi::OsStrExt;
use std::path::PathBuf;
#[cfg(any(not(target_os = "macos"), test))]
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc::Receiver;
use std::sync::mpsc::SyncSender;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_agent_protocol::AGENTD_CONTROL_SCHEMA_VERSION;
use codex_hepta_agent_protocol::AgentdPayload;
use codex_hepta_agent_protocol::AgentdRequest;
use codex_hepta_agent_protocol::AgentdResponse;
use codex_hepta_agent_protocol::MAX_CONTROL_FRAME_BYTES;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_matrix_protocol::MATRIXD_CONTROL_SCHEMA_VERSION;
use codex_hepta_matrix_protocol::MAX_MATRIXD_CONTROL_FRAME_BYTES;
use codex_hepta_matrix_protocol::MatrixdHealth;
use codex_hepta_matrix_protocol::MatrixdLifecycle;
use codex_hepta_matrix_protocol::MatrixdMethod;
use codex_hepta_matrix_protocol::MatrixdPayload;
use codex_hepta_matrix_protocol::MatrixdRequest;
use codex_hepta_matrix_protocol::MatrixdResponse;

use crate::AdoptSpec;
use crate::Adoption;
use crate::MatrixAdoptSpec;
use crate::MatrixSpawnSpec;
use crate::ProcessDriver;
use crate::ProcessDriverError;
use crate::ProcessIdentity;
use crate::ProcessLog;
use crate::ProcessStream;
use crate::SpawnSpec;
use crate::driver::SpawnedProcess;

#[path = "unix_health_diagnostics.rs"]
mod health_diagnostics;
use health_diagnostics::HealthProbeDiagnostics;
use health_diagnostics::HealthProbeFailure;

#[cfg(target_os = "linux")]
#[path = "precreated.rs"]
mod precreated;
#[cfg(target_os = "linux")]
pub use precreated::PrecreatedChild;
#[cfg(target_os = "linux")]
pub use precreated::PrecreatedProcessDriver;
#[cfg(target_os = "linux")]
pub use precreated::receive_precreated_spawn;
#[cfg(target_os = "linux")]
pub use precreated::receive_precreated_spawn_with_descriptor;

#[cfg(target_os = "macos")]
#[path = "unix_child_handoff_macos.rs"]
mod child_handoff;

#[cfg(test)]
#[path = "unix_connect.rs"]
mod connect;

#[path = "unix_process.rs"]
mod process;

#[path = "unix_control_io.rs"]
mod control_io;

#[path = "unix_peer_identity.rs"]
mod peer_identity;
#[path = "unix_process_ref.rs"]
mod process_ref;

use process::ReapedExit;
use process_ref::ProcessRef;

const LOG_CHUNK_BYTES: usize = 4_096;
const HEALTH_PROBE_INTERVAL: Duration = Duration::from_millis(50);
const HEALTH_PROBE_IO_TIMEOUT: Duration = Duration::from_millis(200);
const ADOPTION_PROBE_ATTEMPTS: u64 = 3;

/// Unix child wrapper with non-blocking polling and bounded per-child log channels.
pub struct UnixProcessDriver {
    log_channel_capacity: usize,
}

impl UnixProcessDriver {
    pub fn new(log_channel_capacity: usize) -> Result<Self, ProcessDriverError> {
        if !(1..=16_384).contains(&log_channel_capacity) {
            return Err(ProcessDriverError::new(
                "Unix child log channel capacity must be between 1 and 16384",
            ));
        }
        Ok(Self {
            log_channel_capacity,
        })
    }
}

pub struct UnixManagedProcess {
    handle: UnixProcessHandle,
    reaped_exit: Option<ReapedExit>,
    logs: Receiver<ProcessLog>,
    health_probe: HealthProbe,
    agent_control: Option<AgentHealthProbeIdentity>,
    drain_requested: bool,
    next_drain_request_id: u64,
}

enum UnixProcessHandle {
    #[cfg(any(not(target_os = "macos"), test))]
    Child(Child),
    #[cfg(target_os = "macos")]
    OwnedChild(child_handoff::OwnedChild),
    Adopted(ProcessRef),
    #[cfg(target_os = "linux")]
    Precreated(precreated::PinnedChild),
}

impl ProcessDriver for UnixProcessDriver {
    type Process = UnixManagedProcess;

    fn spawn(
        &mut self,
        spec: &SpawnSpec,
    ) -> Result<SpawnedProcess<Self::Process>, ProcessDriverError> {
        // Check the raw inputs before Command converts them to C strings.
        // Errors returned by Command::spawn remain indeterminate.
        if spec.command.program.as_os_str().as_bytes().contains(&0)
            || spec
                .command
                .args
                .iter()
                .any(|arg| arg.as_bytes().contains(&0))
        {
            return Err(ProcessDriverError::before_process_creation(
                "child program or argument contains NUL",
            ));
        }
        let mut command = Command::new(&spec.command.program);
        command
            .args(&spec.command.args)
            .current_dir(&spec.workspace)
            .env("CODEX_HOME", &spec.home_root)
            .env("CODEX_SQLITE_HOME", &spec.home_root)
            .env("HEPTA_AGENT_ID", spec.agent_id.to_string())
            .env("HEPTA_AGENT_GENERATION", spec.generation.to_string())
            .env("HEPTA_FLEET_ROOT", &spec.fleet_root)
            .env("HEPTA_AGENT_HOME", &spec.home_root)
            .env("HEPTA_AGENT_RUN_ROOT", &spec.run_root)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        #[cfg(target_os = "macos")]
        let mut child = child_handoff::reserve(HealthProbeIdentity::Agentd(
            AgentHealthProbeIdentity::from_spawn(spec, /*process_id*/ 0),
        ))
        .map_err(|error| ProcessDriverError::before_process_creation(error.to_string()))?
        .spawn(&mut command)
        .map_err(|error| ProcessDriverError::new(error.to_string()))?;
        #[cfg(not(target_os = "macos"))]
        let mut child = command
            .spawn()
            .map_err(|error| ProcessDriverError::new(error.to_string()))?;
        let agent_control = AgentHealthProbeIdentity::from_spawn(spec, child.id());
        let health_probe =
            match HealthProbe::spawn(HealthProbeIdentity::Agentd(agent_control.clone())) {
                Ok(probe) => probe,
                Err(error) => {
                    let _ = child.kill();
                    return Err(error);
                }
            };
        #[cfg(target_os = "macos")]
        let stdout = child.take_stdout()?;
        #[cfg(not(target_os = "macos"))]
        let stdout = child.stdout.take();
        let Some(stdout) = stdout else {
            let _ = child.kill();
            return Err(ProcessDriverError::new("child stdout pipe is missing"));
        };
        #[cfg(target_os = "macos")]
        let stderr = child.take_stderr()?;
        #[cfg(not(target_os = "macos"))]
        let stderr = child.stderr.take();
        let Some(stderr) = stderr else {
            let _ = child.kill();
            return Err(ProcessDriverError::new("child stderr pipe is missing"));
        };
        let (sender, logs) = std::sync::mpsc::sync_channel(self.log_channel_capacity);
        spawn_log_reader(stdout, ProcessStream::Stdout, sender.clone());
        spawn_log_reader(stderr, ProcessStream::Stderr, sender);
        let identity = ProcessIdentity::new(
            u64::from(child.id()),
            format!("unix-pid-{}-generation-{}", child.id(), spec.generation),
        )
        .map_err(|error| ProcessDriverError::new(error.to_string()))?;
        Ok(SpawnedProcess {
            identity,
            process: UnixManagedProcess {
                #[cfg(target_os = "macos")]
                handle: UnixProcessHandle::OwnedChild(child),
                #[cfg(not(target_os = "macos"))]
                handle: UnixProcessHandle::Child(child),
                reaped_exit: None,
                logs,
                health_probe,
                agent_control: Some(agent_control),
                drain_requested: false,
                next_drain_request_id: 1,
            },
        })
    }

    fn adopt(&mut self, spec: &AdoptSpec) -> Result<Adoption<Self::Process>, ProcessDriverError> {
        if !process_exists(spec.identity.system_id())? {
            return Ok(Adoption::Missing);
        }
        let process_id = u32::try_from(spec.identity.system_id())
            .map_err(|_| ProcessDriverError::new("stored child PID does not fit u32"))?;
        let Some(reference) = ProcessRef::open(process_id)? else {
            return Ok(Adoption::Missing);
        };
        let agent_control = AgentHealthProbeIdentity::from_adopt(spec, process_id);
        let health_identity = HealthProbeIdentity::Agentd(agent_control.clone());
        #[cfg(target_os = "macos")]
        let retained = child_handoff::prepare(&health_identity)?;
        if prove_adoption_identity(&health_identity) {
            if reference.exited()? {
                return Ok(Adoption::Missing);
            }
            let health_probe = HealthProbe::spawn(health_identity)?;
            let (_sender, logs) = std::sync::mpsc::sync_channel(1);
            #[cfg(target_os = "macos")]
            let handle = match retained {
                Some(retained) => UnixProcessHandle::OwnedChild(retained.claim()?),
                None => UnixProcessHandle::Adopted(reference),
            };
            #[cfg(not(target_os = "macos"))]
            let handle = UnixProcessHandle::Adopted(reference);
            return Ok(Adoption::Adopted(UnixManagedProcess {
                handle,
                reaped_exit: None,
                logs,
                health_probe,
                agent_control: Some(agent_control),
                drain_requested: false,
                next_drain_request_id: 1,
            }));
        }

        // A stale lease PID may already belong to an unrelated process. Failed
        // exact UDS identity proof never grants signal authority over that PID;
        // recovery quarantines the lease and reports Rejected instead.
        Ok(Adoption::Rejected)
    }

    fn spawn_matrixd(
        &mut self,
        spec: &MatrixSpawnSpec,
    ) -> Result<SpawnedProcess<Self::Process>, ProcessDriverError> {
        let mut command = Command::new(&spec.command.program);
        command
            .args(&spec.command.args)
            .current_dir(&spec.workspace)
            .env("HEPTA_FLEET_ROOT", &spec.fleet_root)
            .env("HEPTA_AGENT_ID", spec.agent_id.to_string())
            .env("HEPTA_AGENT_GENERATION", spec.agent_generation.to_string())
            .env(
                "HEPTA_MATRIX_BINDING_REVISION",
                spec.binding_revision.to_string(),
            )
            .env("HEPTA_MATRIX_RELEASE_ID", spec.release_id.as_str())
            .env("HEPTA_MATRIX_BINDING_DIGEST", spec.binding_digest.as_str())
            .env(
                "HEPTA_MATRIX_PROCESS_INCARNATION",
                &spec.process_incarnation,
            )
            .env("HEPTA_MATRIX_PLANE_EPOCH", spec.plane_epoch.to_string())
            .env("HEPTA_MATRIXD_CONTROL_SOCKET", &spec.control_socket)
            .env("HEPTA_AGENTD_CONTROL_SOCKET", &spec.agentd_control_socket)
            .env("HEPTA_MATRIX_ROOT", &spec.matrix_root)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        #[cfg(target_os = "macos")]
        let mut child = child_handoff::reserve(HealthProbeIdentity::Matrixd(
            MatrixHealthProbeIdentity::from_spawn(spec, /*process_id*/ 0),
        ))?
        .spawn(&mut command)?;
        #[cfg(not(target_os = "macos"))]
        let mut child = command.spawn()?;
        let health_probe = match HealthProbe::spawn(HealthProbeIdentity::Matrixd(
            MatrixHealthProbeIdentity::from_spawn(spec, child.id()),
        )) {
            Ok(probe) => probe,
            Err(error) => {
                let _ = child.kill();
                return Err(error);
            }
        };
        #[cfg(target_os = "macos")]
        let stdout = child.take_stdout()?;
        #[cfg(not(target_os = "macos"))]
        let stdout = child.stdout.take();
        let Some(stdout) = stdout else {
            let _ = child.kill();
            return Err(ProcessDriverError::new(
                "matrixd child stdout pipe is missing",
            ));
        };
        #[cfg(target_os = "macos")]
        let stderr = child.take_stderr()?;
        #[cfg(not(target_os = "macos"))]
        let stderr = child.stderr.take();
        let Some(stderr) = stderr else {
            let _ = child.kill();
            return Err(ProcessDriverError::new(
                "matrixd child stderr pipe is missing",
            ));
        };
        let (sender, logs) = std::sync::mpsc::sync_channel(self.log_channel_capacity);
        spawn_log_reader(stdout, ProcessStream::Stdout, sender.clone());
        spawn_log_reader(stderr, ProcessStream::Stderr, sender);
        let identity = ProcessIdentity::new(
            u64::from(child.id()),
            format!(
                "unix-matrix-pid-{}-agent-generation-{}",
                child.id(),
                spec.agent_generation
            ),
        )
        .map_err(|error| ProcessDriverError::new(error.to_string()))?;
        Ok(SpawnedProcess {
            identity,
            process: UnixManagedProcess {
                #[cfg(target_os = "macos")]
                handle: UnixProcessHandle::OwnedChild(child),
                #[cfg(not(target_os = "macos"))]
                handle: UnixProcessHandle::Child(child),
                reaped_exit: None,
                logs,
                health_probe,
                agent_control: None,
                drain_requested: false,
                next_drain_request_id: 1,
            },
        })
    }

    fn adopt_matrixd(
        &mut self,
        spec: &MatrixAdoptSpec,
    ) -> Result<Adoption<Self::Process>, ProcessDriverError> {
        if !process_exists(spec.identity.system_id())? {
            return Ok(Adoption::Missing);
        }
        let process_id = u32::try_from(spec.identity.system_id())
            .map_err(|_| ProcessDriverError::new("stored matrixd PID does not fit u32"))?;
        let Some(reference) = ProcessRef::open(process_id)? else {
            return Ok(Adoption::Missing);
        };
        let health_identity =
            HealthProbeIdentity::Matrixd(MatrixHealthProbeIdentity::from_adopt(spec, process_id));
        #[cfg(target_os = "macos")]
        let retained = child_handoff::prepare(&health_identity)?;
        if prove_adoption_identity(&health_identity) {
            if reference.exited()? {
                return Ok(Adoption::Missing);
            }
            let health_probe = HealthProbe::spawn(health_identity)?;
            let (_sender, logs) = std::sync::mpsc::sync_channel(1);
            #[cfg(target_os = "macos")]
            let handle = match retained {
                Some(retained) => UnixProcessHandle::OwnedChild(retained.claim()?),
                None => UnixProcessHandle::Adopted(reference),
            };
            #[cfg(not(target_os = "macos"))]
            let handle = UnixProcessHandle::Adopted(reference);
            return Ok(Adoption::Adopted(UnixManagedProcess {
                handle,
                reaped_exit: None,
                logs,
                health_probe,
                agent_control: None,
                drain_requested: false,
                next_drain_request_id: 1,
            }));
        }

        // See agentd adoption above: no exact handshake means no authority to
        // signal a possibly reused PID.
        Ok(Adoption::Rejected)
    }
}

struct HealthProbe {
    ready: Arc<AtomicBool>,
    shutdown: Arc<AtomicBool>,
}

impl HealthProbe {
    fn spawn(identity: HealthProbeIdentity) -> Result<Self, ProcessDriverError> {
        let ready = Arc::new(AtomicBool::new(false));
        let shutdown = Arc::new(AtomicBool::new(false));
        let worker_ready = Arc::clone(&ready);
        let worker_shutdown = Arc::clone(&shutdown);
        std::thread::Builder::new()
            .name(format!("hepta-health-{}", identity.agent_id()))
            .spawn(move || run_health_probe(identity, worker_ready, worker_shutdown))
            .map_err(ProcessDriverError::from)?;
        Ok(Self { ready, shutdown })
    }

    fn ready(&self) -> bool {
        self.ready.load(Ordering::Acquire)
    }

    fn shutdown(&self) {
        self.shutdown.store(true, Ordering::Release);
        self.ready.store(false, Ordering::Release);
    }
}

impl Drop for HealthProbe {
    fn drop(&mut self) {
        self.shutdown();
    }
}

#[derive(Clone, Eq, PartialEq)]
enum HealthProbeIdentity {
    Agentd(AgentHealthProbeIdentity),
    Matrixd(MatrixHealthProbeIdentity),
}

impl HealthProbeIdentity {
    fn agent_id(&self) -> &AgentId {
        match self {
            Self::Agentd(identity) => &identity.agent_id,
            Self::Matrixd(identity) => &identity.agent_id,
        }
    }
}

#[derive(Clone, Eq, PartialEq)]
struct AgentHealthProbeIdentity {
    agent_id: AgentId,
    spawn_generation: u64,
    process_id: u32,
    workspace: PathBuf,
    home_root: PathBuf,
    run_root: PathBuf,
    control_socket: PathBuf,
}

impl AgentHealthProbeIdentity {
    fn from_spawn(spec: &SpawnSpec, process_id: u32) -> Self {
        Self {
            agent_id: spec.agent_id.clone(),
            spawn_generation: spec.generation,
            process_id,
            workspace: spec.workspace.clone(),
            home_root: spec.home_root.clone(),
            run_root: spec.run_root.clone(),
            control_socket: spec.control_socket.clone(),
        }
    }

    fn from_adopt(spec: &AdoptSpec, process_id: u32) -> Self {
        Self {
            agent_id: spec.agent_id.clone(),
            spawn_generation: spec.spawn_generation,
            process_id,
            workspace: spec.workspace.clone(),
            home_root: spec.home_root.clone(),
            run_root: spec.run_root.clone(),
            control_socket: spec.control_socket.clone(),
        }
    }
}

#[derive(Clone, Eq, PartialEq)]
struct MatrixHealthProbeIdentity {
    agent_id: AgentId,
    agent_generation: u64,
    binding_revision: u64,
    binding_digest: Sha256Digest,
    release_id: String,
    process_incarnation: String,
    plane_epoch: u64,
    process_id: u32,
    control_socket: PathBuf,
}

impl MatrixHealthProbeIdentity {
    fn from_spawn(spec: &MatrixSpawnSpec, process_id: u32) -> Self {
        Self {
            agent_id: spec.agent_id.clone(),
            agent_generation: spec.agent_generation,
            binding_revision: spec.binding_revision,
            binding_digest: spec.binding_digest.clone(),
            release_id: spec.release_id.as_str().to_string(),
            process_incarnation: spec.process_incarnation.clone(),
            plane_epoch: spec.plane_epoch,
            process_id,
            control_socket: spec.control_socket.clone(),
        }
    }

    fn from_adopt(spec: &MatrixAdoptSpec, process_id: u32) -> Self {
        Self {
            agent_id: spec.agent_id.clone(),
            agent_generation: spec.agent_generation,
            binding_revision: spec.binding_revision,
            binding_digest: spec.binding_digest.clone(),
            release_id: spec.release_id.as_str().to_string(),
            process_incarnation: spec.process_incarnation.clone(),
            plane_epoch: spec.plane_epoch,
            process_id,
            control_socket: spec.control_socket.clone(),
        }
    }
}

fn run_health_probe(
    identity: HealthProbeIdentity,
    ready: Arc<AtomicBool>,
    shutdown: Arc<AtomicBool>,
) {
    let mut request_id = 1_u64;
    let mut diagnostics = HealthProbeDiagnostics::default();
    while !shutdown.load(Ordering::Acquire) {
        let started = Instant::now();
        let observation = query_health_once(&identity, request_id);
        let next_ready = observation.as_ref().is_ok_and(|value| value.ready);
        let previous_ready = ready.load(Ordering::Acquire);
        ready.store(next_ready, Ordering::Release);
        if previous_ready && !next_ready {
            diagnostics.record(
                identity.agent_id(),
                request_id,
                started.elapsed(),
                &observation,
            );
        }
        request_id = request_id.wrapping_add(1).max(1);
        std::thread::sleep(HEALTH_PROBE_INTERVAL);
    }
    ready.store(false, Ordering::Release);
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct HealthProbeObservation {
    exact_identity: bool,
    ready: bool,
}

fn prove_adoption_identity(identity: &HealthProbeIdentity) -> bool {
    for request_id in 1..=ADOPTION_PROBE_ATTEMPTS {
        if query_health_once(identity, request_id)
            .is_ok_and(|observation| observation.exact_identity)
        {
            return true;
        }
        if request_id != ADOPTION_PROBE_ATTEMPTS {
            std::thread::sleep(HEALTH_PROBE_INTERVAL);
        }
    }
    false
}

fn query_health_once(
    identity: &HealthProbeIdentity,
    request_id: u64,
) -> Result<HealthProbeObservation, HealthProbeFailure> {
    match identity {
        HealthProbeIdentity::Agentd(identity) => query_agent_health_once(identity, request_id),
        HealthProbeIdentity::Matrixd(identity) => query_matrix_health_once(identity, request_id),
    }
}

// A complete newline-delimited request can be answered before the peer closes
// its socket. Darwin can report that close during shutdown; the caller still
// needs to read and validate the response.
fn finish_control_request(shutdown: std::io::Result<()>) -> std::io::Result<()> {
    match shutdown {
        Err(error) if error.kind() == std::io::ErrorKind::NotConnected => Ok(()),
        result => result,
    }
}

fn query_agent_health_once(
    identity: &AgentHealthProbeIdentity,
    request_id: u64,
) -> Result<HealthProbeObservation, HealthProbeFailure> {
    let request = AgentdRequest::health(request_id, identity.spawn_generation);
    let mut bytes = serde_json::to_vec(&request)?;
    bytes.push(b'\n');
    if bytes.len() as u64 > MAX_CONTROL_FRAME_BYTES {
        return Ok(HealthProbeObservation {
            exact_identity: false,
            ready: false,
        });
    }

    let response_bytes = control_io::exchange_frame(
        &identity.control_socket,
        identity.process_id,
        /*reference*/ None,
        &bytes,
        MAX_CONTROL_FRAME_BYTES,
        HEALTH_PROBE_IO_TIMEOUT,
    )?;
    let count = response_bytes.len();
    if count == 0 || count as u64 > MAX_CONTROL_FRAME_BYTES || !response_bytes.ends_with(b"\n") {
        return Ok(HealthProbeObservation {
            exact_identity: false,
            ready: false,
        });
    }
    let response: AgentdResponse = serde_json::from_slice(&response_bytes)?;
    let exact_envelope = response.schema_version == AGENTD_CONTROL_SCHEMA_VERSION
        && response.request_id == request_id
        && response.agent_id == identity.agent_id
        && response.spawn_generation == identity.spawn_generation;
    let AgentdPayload::Health(health) = response.payload else {
        return Ok(HealthProbeObservation {
            exact_identity: false,
            ready: false,
        });
    };
    let generation_matches = match health.lifecycle {
        AgentLifecycle::Starting => response.current_generation == identity.spawn_generation,
        AgentLifecycle::Running => identity
            .spawn_generation
            .checked_add(1)
            .is_some_and(|generation| response.current_generation == generation),
        AgentLifecycle::Draining => identity
            .spawn_generation
            .checked_add(2)
            .is_some_and(|generation| response.current_generation == generation),
        AgentLifecycle::Stopped | AgentLifecycle::Failed => false,
    };
    let readiness_matches = match health.lifecycle {
        AgentLifecycle::Starting => health.promotion_ready && !health.ready,
        AgentLifecycle::Running => health.promotion_ready && health.ready,
        AgentLifecycle::Draining | AgentLifecycle::Stopped | AgentLifecycle::Failed => false,
    };
    let exact_identity = exact_envelope
        && generation_matches
        && !health.fenced
        && health.process_id == identity.process_id
        && health.workspace == identity.workspace
        && health.home_root == identity.home_root
        && health.run_root == identity.run_root;
    Ok(HealthProbeObservation {
        exact_identity,
        ready: exact_identity && readiness_matches,
    })
}

// Retain the transport stage and original I/O source without changing the
// error kind used by the existing incomplete-drain classification.
#[derive(Debug, thiserror::Error)]
#[error("Agentd drain {stage}: {source}")]
struct DrainIoError {
    stage: &'static str,
    #[source]
    source: std::io::Error,
}

fn drain_io_error(stage: &'static str, source: std::io::Error) -> std::io::Error {
    std::io::Error::new(source.kind(), DrainIoError { stage, source })
}

fn read_agent_drain_frame(
    identity: &AgentHealthProbeIdentity,
    reference: Option<&ProcessRef>,
    request: &[u8],
) -> std::io::Result<Vec<u8>> {
    control_io::exchange_drain_frame(
        &identity.control_socket,
        identity.process_id,
        reference,
        request,
        MAX_CONTROL_FRAME_BYTES,
        HEALTH_PROBE_IO_TIMEOUT,
    )
}

fn query_agent_drain_once(
    identity: &AgentHealthProbeIdentity,
    reference: Option<&ProcessRef>,
    request_id: u64,
) -> Result<bool, ProcessDriverError> {
    let request = AgentdRequest::drain(request_id, identity.spawn_generation);
    let mut bytes = serde_json::to_vec(&request)?;
    bytes.push(b'\n');
    if bytes.len() as u64 > MAX_CONTROL_FRAME_BYTES {
        return Err(ProcessDriverError::new(
            "Agentd drain request exceeded the bounded control frame",
        ));
    }
    interpret_agent_drain_response(
        identity,
        request_id,
        read_agent_drain_frame(identity, reference, &bytes),
    )
}

fn interpret_agent_drain_response(
    identity: &AgentHealthProbeIdentity,
    request_id: u64,
    response: std::io::Result<Vec<u8>>,
) -> Result<bool, ProcessDriverError> {
    let response_bytes = match response {
        Ok(response) => response,
        Err(error)
            if matches!(
                error.kind(),
                std::io::ErrorKind::NotFound
                    | std::io::ErrorKind::ConnectionRefused
                    | std::io::ErrorKind::ConnectionReset
                    | std::io::ErrorKind::ConnectionAborted
                    | std::io::ErrorKind::NotConnected
                    | std::io::ErrorKind::BrokenPipe
                    | std::io::ErrorKind::TimedOut
                    | std::io::ErrorKind::WouldBlock
                    | std::io::ErrorKind::UnexpectedEof
                    | std::io::ErrorKind::Interrupted
            ) =>
        {
            // Shutdown can remove the control socket before waitpid sees exit.
            // No response is NOT a drain acknowledgement. Preserve the existing
            // deadline/escalation path instead of aborting lifecycle observation.
            return Ok(false);
        }
        Err(error) => return Err(error.into()),
    };
    parse_agent_drain_response(identity, request_id, &response_bytes)
}

fn parse_agent_drain_response(
    identity: &AgentHealthProbeIdentity,
    request_id: u64,
    response_bytes: &[u8],
) -> Result<bool, ProcessDriverError> {
    if response_bytes.is_empty() {
        return Ok(false);
    }
    if response_bytes.len() as u64 > MAX_CONTROL_FRAME_BYTES || !response_bytes.ends_with(b"\n") {
        return Err(ProcessDriverError::new(
            "Agentd drain response was not a bounded complete frame",
        ));
    }
    let response: AgentdResponse = serde_json::from_slice(response_bytes)?;
    let exact_identity = response.schema_version == AGENTD_CONTROL_SCHEMA_VERSION
        && response.request_id == request_id
        && response.agent_id == identity.agent_id
        && response.spawn_generation == identity.spawn_generation;
    let exact_envelope = exact_identity
        && identity
            .spawn_generation
            .checked_add(2)
            .is_some_and(|generation| response.current_generation == generation);
    let snapshot = match response.payload {
        AgentdPayload::Drain(snapshot) => snapshot,
        AgentdPayload::Error { code, message } if exact_identity => {
            // Retain the owner's bounded rejection without treating it as an acknowledgement.
            let code: String = code.chars().take(64).collect();
            let message: String = message.chars().take(512).collect();
            return Err(ProcessDriverError::new(format!(
                "Agentd drain request rejected: response_generation={}, code={code:?}, message={message:?}",
                response.current_generation
            )));
        }
        _ => {
            return Err(ProcessDriverError::new(
                "Agentd drain request did not return a drain acknowledgement",
            ));
        }
    };
    if !exact_envelope
        || snapshot.lifecycle != AgentLifecycle::Draining
        || snapshot.fenced
        || !snapshot.admission_closed
    {
        return Err(ProcessDriverError::new(
            "Agentd drain acknowledgement did not bind the current draining generation",
        ));
    }
    Ok(snapshot.drained && snapshot.running_turns == 0)
}

fn query_matrix_health_once(
    identity: &MatrixHealthProbeIdentity,
    request_id: u64,
) -> Result<HealthProbeObservation, HealthProbeFailure> {
    let request = MatrixdRequest {
        schema_version: MATRIXD_CONTROL_SCHEMA_VERSION,
        request_id,
        agent_id: identity.agent_id.clone(),
        fence: None,
        method: MatrixdMethod::Health,
    };
    let mut bytes = serde_json::to_vec(&request)?;
    bytes.push(b'\n');
    if bytes.len() as u64 > MAX_MATRIXD_CONTROL_FRAME_BYTES {
        return Ok(HealthProbeObservation {
            exact_identity: false,
            ready: false,
        });
    }

    let response_bytes = control_io::exchange_frame(
        &identity.control_socket,
        identity.process_id,
        /*reference*/ None,
        &bytes,
        MAX_MATRIXD_CONTROL_FRAME_BYTES,
        HEALTH_PROBE_IO_TIMEOUT,
    )?;
    let count = response_bytes.len();
    if count == 0
        || count as u64 > MAX_MATRIXD_CONTROL_FRAME_BYTES
        || !response_bytes.ends_with(b"\n")
    {
        return Ok(HealthProbeObservation {
            exact_identity: false,
            ready: false,
        });
    }
    let response: MatrixdResponse = serde_json::from_slice(&response_bytes)?;
    if response.validate().is_err() {
        return Ok(HealthProbeObservation {
            exact_identity: false,
            ready: false,
        });
    }
    let exact_envelope = response.schema_version == MATRIXD_CONTROL_SCHEMA_VERSION
        && response.request_id == request_id
        && response.agent_id == identity.agent_id
        && response.release_id == identity.release_id
        && response.binding_revision == identity.binding_revision
        && response.binding_digest == identity.binding_digest
        && response.attached_agent_generation == identity.agent_generation
        && response.process_incarnation == identity.process_incarnation
        && response.plane_epoch == identity.plane_epoch;
    let MatrixdPayload::Health(MatrixdHealth {
        lifecycle,
        process_id,
        agentd_connected,
        matrix_sync_connected,
        fenced,
    }) = response.payload
    else {
        return Ok(HealthProbeObservation {
            exact_identity: false,
            ready: false,
        });
    };
    let exact_identity = exact_envelope && process_id == identity.process_id && !fenced;
    let ready = exact_identity
        && lifecycle == MatrixdLifecycle::Ready
        && agentd_connected
        && matrix_sync_connected;
    Ok(HealthProbeObservation {
        exact_identity,
        ready,
    })
}

fn spawn_log_reader(
    mut reader: impl Read + Send + 'static,
    stream: ProcessStream,
    sender: SyncSender<ProcessLog>,
) {
    std::thread::spawn(move || {
        let mut buffer = [0_u8; LOG_CHUNK_BYTES];
        loop {
            let count = match reader.read(&mut buffer) {
                Ok(0) | Err(_) => break,
                Ok(count) => count,
            };
            let _ = sender.try_send(ProcessLog {
                stream,
                bytes: buffer[..count].to_vec(),
            });
        }
    });
}

fn send_signal(pid: u32, signal: i32) -> Result<(), ProcessDriverError> {
    let pid = i32::try_from(pid)
        .map_err(|_| ProcessDriverError::new("child PID does not fit Unix pid_t"))?;
    // SAFETY: `pid` comes from std::process::Child and `signal` is a fixed libc signal constant.
    if unsafe { libc::kill(pid, signal) } == -1 {
        Err(std::io::Error::last_os_error().into())
    } else {
        Ok(())
    }
}

fn process_exists(system_id: u64) -> Result<bool, ProcessDriverError> {
    let pid = i32::try_from(system_id)
        .map_err(|_| ProcessDriverError::new("stored child PID does not fit Unix pid_t"))?;
    // SAFETY: signal 0 performs an existence/permission check without delivering a signal.
    if unsafe { libc::kill(pid, 0) } == 0 {
        return Ok(true);
    }
    let error = std::io::Error::last_os_error();
    if error.raw_os_error() == Some(libc::ESRCH) {
        Ok(false)
    } else if error.raw_os_error() == Some(libc::EPERM) {
        Ok(true)
    } else {
        Err(error.into())
    }
}

#[cfg(test)]
#[path = "unix_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "unix_drain_tests.rs"]
mod drain_tests;

#[cfg(test)]
#[path = "unix_exit_log_tests.rs"]
mod exit_log_tests;

#[cfg(test)]
#[path = "unix_peer_identity_tests.rs"]
mod peer_identity_tests;

#[cfg(test)]
#[path = "unix_socket_fixture_io.rs"]
mod socket_fixture_io;

#[cfg(test)]
#[path = "unix_health_diagnostics_tests.rs"]
mod health_diagnostics_tests;
