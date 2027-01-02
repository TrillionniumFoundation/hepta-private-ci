use std::path::PathBuf;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::ReleaseId;

use crate::AgentCommand;
use crate::ProcessDriverError;
use crate::ProcessExit;
use crate::ProcessIdentity;
use crate::ProcessLog;

#[derive(Clone, Debug, Eq, PartialEq, serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct SpawnSpec {
    pub agent_id: AgentId,
    pub generation: u64,
    pub fleet_root: PathBuf,
    pub workspace: PathBuf,
    pub home_root: PathBuf,
    pub run_root: PathBuf,
    pub control_socket: PathBuf,
    pub logs_root: PathBuf,
    pub command: AgentCommand,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AdoptSpec {
    pub agent_id: AgentId,
    pub registry_generation: u64,
    pub spawn_generation: u64,
    pub workspace: PathBuf,
    pub home_root: PathBuf,
    pub run_root: PathBuf,
    pub control_socket: PathBuf,
    pub identity: ProcessIdentity,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MatrixSpawnSpec {
    pub agent_id: AgentId,
    pub agent_generation: u64,
    pub binding_revision: u64,
    pub binding_digest: Sha256Digest,
    pub release_id: ReleaseId,
    pub process_incarnation: String,
    pub plane_epoch: u64,
    pub fleet_root: PathBuf,
    pub workspace: PathBuf,
    pub matrix_root: PathBuf,
    pub control_socket: PathBuf,
    pub agentd_control_socket: PathBuf,
    pub logs_root: PathBuf,
    pub command: AgentCommand,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MatrixAdoptSpec {
    pub agent_id: AgentId,
    pub agent_generation: u64,
    pub binding_revision: u64,
    pub binding_digest: Sha256Digest,
    pub release_id: ReleaseId,
    pub process_incarnation: String,
    pub plane_epoch: u64,
    pub control_socket: PathBuf,
    pub identity: ProcessIdentity,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ProcessState {
    Running {
        healthy: bool,
        drained: bool,
    },
    /// The OS exit is known; retain bounded output capture before finalizing
    /// the lifecycle. The exited identity must never receive another signal.
    ExitedPendingLogs(ProcessExit),
    Exited(ProcessExit),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProcessObservation {
    pub state: ProcessState,
    pub logs: Vec<ProcessLog>,
}

/// One independently controlled agent child.
///
/// Every method must return promptly and must never wait for process exit or health.
pub trait ManagedProcess: Send {
    /// Reports a known setup failure retained by this owned process.
    ///
    /// Observe without polling, signalling or consuming logs. Drivers that
    /// retain a handle after setup fails must report that failure here.
    /// None means no setup failure is reported; it establishes no readiness,
    /// serving eligibility or exit proof. Poll, deadline and adoption checks
    /// remain required even when this method returns None.
    fn initialization_failure(&self) -> Option<&str> {
        None
    }

    fn poll(&mut self, max_logs: usize) -> Result<ProcessObservation, ProcessDriverError>;
    fn request_drain(&mut self) -> Result<(), ProcessDriverError>;
    fn request_stop(&mut self) -> Result<(), ProcessDriverError>;
    fn kill(&mut self) -> Result<(), ProcessDriverError>;
}

pub struct SpawnedProcess<P> {
    pub identity: ProcessIdentity,
    pub process: P,
}

pub enum Adoption<P> {
    Adopted(P),
    Missing,
    Rejected,
}

/// Creates or verifies per-agent child processes without owning a shared execution queue.
///
/// Spawn and adoption must be bounded operations. Runtime polling and control live on each
/// [`ManagedProcess`] handle so one child has no shared wait path with another child.
/// Main-child spawn errors are indeterminate by default. A driver may use
/// [`ProcessDriverError::before_process_creation`] only if it refused before
/// invoking any process-creation operation; an OS error alone is insufficient.
pub trait ProcessDriver {
    type Process: ManagedProcess;

    /// An unclassified error may follow child creation. Use
    /// [`ProcessDriverError::before_spawn`] only when this call created no child.
    fn spawn(
        &mut self,
        spec: &SpawnSpec,
    ) -> Result<SpawnedProcess<Self::Process>, ProcessDriverError>;

    fn adopt(&mut self, spec: &AdoptSpec) -> Result<Adoption<Self::Process>, ProcessDriverError>;

    fn spawn_matrixd(
        &mut self,
        _spec: &MatrixSpawnSpec,
    ) -> Result<SpawnedProcess<Self::Process>, ProcessDriverError> {
        Err(ProcessDriverError::new(
            "process driver does not support matrixd companions",
        ))
    }

    fn adopt_matrixd(
        &mut self,
        _spec: &MatrixAdoptSpec,
    ) -> Result<Adoption<Self::Process>, ProcessDriverError> {
        Err(ProcessDriverError::new(
            "process driver does not support matrixd companion adoption",
        ))
    }
}
