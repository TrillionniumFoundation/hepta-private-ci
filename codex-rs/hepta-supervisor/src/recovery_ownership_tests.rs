//! Real lease/registry files with an injected process driver. These are source
//! regression cases, not evidence of native Agentd or target-host execution.

use std::sync::Arc;
use std::sync::Mutex;
use std::time::Instant;

use anyhow::Result;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ReleaseId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;

use crate::AdoptSpec;
use crate::Adoption;
use crate::AgentCommand;
use crate::ManagedProcess;
use crate::MatrixAdoptSpec;
use crate::ProcessDriver;
use crate::ProcessDriverError;
use crate::ProcessExit;
use crate::ProcessIdentity;
use crate::ProcessObservation;
use crate::ProcessState;
use crate::SpawnSpec;
use crate::SpawnedProcess;
use crate::Supervisor;
use crate::SupervisorConfig;
use crate::SupervisorEventKind;
use crate::lease::MATRIX_PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::MatrixProcessLease;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::read_lease;
use crate::lease::read_matrix_lease;
use crate::lease::write_lease;
use crate::lease::write_matrix_lease;
use crate::runtime::AgentSlot;
use crate::runtime::MatrixRuntimePhase;

type ControlOrder = Arc<Mutex<Vec<&'static str>>>;

#[derive(Clone, Copy)]
enum AdoptionResult {
    Owned,
    Missing,
    Rejected,
    Error,
}

struct ProcessStateFixture {
    adoption: AdoptionResult,
    adoption_count: usize,
    signals: usize,
    drops: usize,
    fail_kill: bool,
    fail_stop: bool,
    exited: bool,
    control_order: Option<(&'static str, ControlOrder)>,
}

impl Default for ProcessStateFixture {
    fn default() -> Self {
        Self {
            adoption: AdoptionResult::Owned,
            adoption_count: 0,
            signals: 0,
            drops: 0,
            fail_kill: false,
            fail_stop: false,
            exited: false,
            control_order: None,
        }
    }
}

fn record_signal(state: &mut ProcessStateFixture) {
    state.signals += 1;
    if let Some((name, order)) = &state.control_order {
        order.lock().expect("control order").push(name);
    }
}

struct Process(Arc<Mutex<ProcessStateFixture>>);

impl ManagedProcess for Process {
    fn poll(&mut self, _max_logs: usize) -> Result<ProcessObservation, ProcessDriverError> {
        let state = self.0.lock().expect("process state");
        Ok(ProcessObservation {
            state: if state.exited {
                ProcessState::Exited(ProcessExit {
                    success: false,
                    code: None,
                })
            } else {
                ProcessState::Running {
                    healthy: true,
                    drained: false,
                }
            },
            logs: Vec::new(),
        })
    }

    fn request_drain(&mut self) -> Result<(), ProcessDriverError> {
        record_signal(&mut self.0.lock().expect("process state"));
        Ok(())
    }

    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        let mut state = self.0.lock().expect("process state");
        record_signal(&mut state);
        if state.fail_stop {
            return Err(ProcessDriverError::new("injected stop failure"));
        }
        Ok(())
    }

    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        let mut state = self.0.lock().expect("process state");
        record_signal(&mut state);
        if state.fail_kill {
            return Err(ProcessDriverError::new("injected termination failure"));
        }
        Ok(())
    }
}

impl Drop for Process {
    fn drop(&mut self) {
        self.0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .drops += 1;
    }
}

#[derive(Clone)]
struct Driver {
    main: Arc<Mutex<ProcessStateFixture>>,
    matrix: Arc<Mutex<ProcessStateFixture>>,
    spawns: Arc<Mutex<usize>>,
    allow_spawns: Arc<Mutex<bool>>,
}

fn adopt(state: &Arc<Mutex<ProcessStateFixture>>) -> Result<Adoption<Process>, ProcessDriverError> {
    let mut value = state.lock().expect("process state");
    value.adoption_count += 1;
    match value.adoption {
        AdoptionResult::Owned => Ok(Adoption::Adopted(Process(Arc::clone(state)))),
        AdoptionResult::Missing => Ok(Adoption::Missing),
        AdoptionResult::Rejected => Ok(Adoption::Rejected),
        AdoptionResult::Error => Err(ProcessDriverError::new("injected adoption failure")),
    }
}

impl ProcessDriver for Driver {
    type Process = Process;

    fn spawn(&mut self, spec: &SpawnSpec) -> Result<SpawnedProcess<Process>, ProcessDriverError> {
        *self.spawns.lock().expect("spawn count") += 1;
        if !*self.allow_spawns.lock().expect("spawn permission") {
            return Err(ProcessDriverError::new("unexpected replacement spawn"));
        }
        self.main.lock().expect("main state").exited = false;
        Ok(SpawnedProcess {
            identity: ProcessIdentity::new(
                /*system_id*/ 44,
                format!("replacement-{}", spec.generation),
            )
            .map_err(|error| ProcessDriverError::new(error.to_string()))?,
            process: Process(Arc::clone(&self.main)),
        })
    }

    fn adopt(&mut self, _spec: &AdoptSpec) -> Result<Adoption<Process>, ProcessDriverError> {
        adopt(&self.main)
    }

    fn adopt_matrixd(
        &mut self,
        _spec: &MatrixAdoptSpec,
    ) -> Result<Adoption<Process>, ProcessDriverError> {
        adopt(&self.matrix)
    }
}

struct Fixture {
    _temp: tempfile::TempDir,
    registry: FleetRegistry,
    agent: AgentId,
    driver: Driver,
    supervisor: Supervisor<Driver>,
    slot: AgentSlot<Process>,
    control_order: ControlOrder,
    now: Instant,
}

impl Fixture {
    fn new() -> Result<Self> {
        let temp = tempfile::tempdir()?;
        let root = HeptaFleetRoot::parse(temp.path().join("fleet"))?;
        let registry = FleetRegistry::initialize(root.clone())?;
        let workspace = temp.path().join("workspace");
        std::fs::create_dir(&workspace)?;
        let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        registry.register(AgentManifest::new(
            agent.clone(),
            WorkspaceBinding::new(workspace.canonicalize()?, &root)?,
            ResourceBudget::local_default(),
        )?)?;
        let control_order = Arc::new(Mutex::new(Vec::new()));
        let driver = Driver {
            main: Arc::new(Mutex::new(ProcessStateFixture {
                control_order: Some(("main", Arc::clone(&control_order))),
                ..ProcessStateFixture::default()
            })),
            matrix: Arc::new(Mutex::new(ProcessStateFixture {
                control_order: Some(("matrix", Arc::clone(&control_order))),
                ..ProcessStateFixture::default()
            })),
            spawns: Arc::new(Mutex::new(0)),
            allow_spawns: Arc::new(Mutex::new(false)),
        };
        let now = Instant::now();
        let config = SupervisorConfig::local_default();
        let (supervisor, report) =
            Supervisor::recover(registry.clone(), driver.clone(), config.clone(), now)?;
        assert!(report.faults.is_empty());
        Ok(Self {
            _temp: temp,
            registry,
            agent,
            driver,
            supervisor,
            slot: AgentSlot::new(&config),
            control_order,
            now,
        })
    }

    fn record(&self) -> Result<AgentRecord> {
        Ok(self.registry.load_agent(&self.agent)?)
    }

    fn publish_main(&self, release: &str) -> Result<ProcessLease> {
        let stopped = self.record()?.lifecycle.generation;
        let starting =
            self.registry
                .compare_and_transition(&self.agent, stopped, AgentLifecycle::Starting)?;
        self.registry.compare_and_transition(
            &self.agent,
            starting.generation,
            AgentLifecycle::Running,
        )?;
        let lease = ProcessLease {
            schema_version: PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: self.agent.clone(),
            spawn_generation: starting.generation,
            release_id: ReleaseId::parse(release)?,
            identity: ProcessIdentity::new(/*system_id*/ 42, "owned-main-test")?,
        };
        write_lease(self.record()?.layout.run_root(), &lease)?;
        Ok(lease)
    }

    fn publish_matrix(&self, attached: u64) -> Result<MatrixProcessLease> {
        let lease = MatrixProcessLease {
            schema_version: MATRIX_PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: self.agent.clone(),
            attached_agent_generation: attached,
            release_id: ReleaseId::parse("unversioned")?,
            binding_revision: 1,
            binding_digest: Sha256Digest::for_bytes(b"fixture-binding"),
            process_incarnation: "owned-matrix-test".to_string(),
            plane_epoch: 1,
            identity: ProcessIdentity::new(/*system_id*/ 43, "matrix-os-lifetime-test")?,
        };
        write_matrix_lease(self.record()?.layout.matrixd_process_lease(), &lease)?;
        Ok(lease)
    }

    fn recover(&mut self) -> Result<(), crate::SupervisorError> {
        let record = self.registry.load_agent(&self.agent)?;
        self.supervisor
            .recover_slot(&self.agent, &mut self.slot, &record, self.now)
    }

    fn assert_no_spawn(&self) {
        assert_eq!(*self.driver.spawns.lock().expect("spawn count"), 0);
    }

    fn assert_matrix_retained(&self, lease: &MatrixProcessLease) -> Result<()> {
        let runtime = self
            .slot
            .matrix
            .runtime
            .as_ref()
            .expect("retained Matrix owner");
        assert!(runtime.fenced && !runtime.healthy);
        assert_eq!(&runtime.identity, &lease.identity);
        assert_eq!(
            read_matrix_lease(self.record()?.layout.matrixd_process_lease())?,
            Some(lease.clone())
        );
        assert_eq!(self.driver.matrix.lock().expect("matrix state").drops, 0);
        self.assert_no_spawn();
        Ok(())
    }
}

#[test]
fn rejected_matrix_identity_preserves_lease_and_blocks_main_start() -> Result<()> {
    let mut f = Fixture::new()?;
    let lease = f.publish_matrix(/*attached*/ 1)?;
    f.driver.matrix.lock().expect("matrix state").adoption = AdoptionResult::Rejected;
    f.recover()?;
    assert!(f.slot.matrix.runtime.is_none());
    assert_eq!(
        read_matrix_lease(f.record()?.layout.matrixd_process_lease())?,
        Some(lease)
    );
    assert_eq!(f.driver.matrix.lock().expect("matrix state").signals, 0);
    let command = AgentCommand::new(f._temp.path().join("unused-agentd"), Vec::new())?;
    assert!(
        f.supervisor
            .start_slot(&f.agent, &mut f.slot, command, f.now)
            .is_err()
    );
    f.assert_no_spawn();
    Ok(())
}

#[test]
fn main_release_rejection_still_acquires_and_contains_matrix() -> Result<()> {
    let mut f = Fixture::new()?;
    let main = f.publish_main("not-admitted")?;
    let matrix = f.publish_matrix(main.spawn_generation)?;
    f.driver.main.lock().expect("main state").fail_kill = true;
    f.driver.matrix.lock().expect("matrix state").fail_kill = true;
    assert!(f.recover().is_err());
    let runtime = f.slot.runtime.as_ref().expect("retained main owner");
    assert!(runtime.fenced && !runtime.healthy);
    assert_eq!(runtime.identity, main.identity);
    assert_eq!(f.driver.main.lock().expect("main state").drops, 0);
    assert_eq!(
        f.driver.matrix.lock().expect("matrix state").adoption_count,
        1
    );
    assert_eq!(f.driver.matrix.lock().expect("matrix state").signals, 1);
    f.assert_matrix_retained(&matrix)?;
    Ok(())
}

#[test]
fn main_driver_error_cannot_skip_matrix_ownership() -> Result<()> {
    let mut f = Fixture::new()?;
    let main = f.publish_main("unversioned")?;
    let matrix = f.publish_matrix(main.spawn_generation)?;
    f.driver.main.lock().expect("main state").adoption = AdoptionResult::Error;
    assert!(f.recover().is_err());
    assert_eq!(
        f.driver.matrix.lock().expect("matrix state").adoption_count,
        1
    );
    f.assert_matrix_retained(&matrix)?;
    Ok(())
}

#[test]
fn invalid_matrix_binding_is_checked_after_acquiring_exact_owner() -> Result<()> {
    let mut f = Fixture::new()?;
    let matrix = f.publish_matrix(/*attached*/ 1)?;
    std::fs::write(f.record()?.layout.matrix_public_binding(), b"not json")?;
    f.driver.matrix.lock().expect("matrix state").fail_kill = true;
    assert!(f.recover().is_err());
    assert_eq!(
        f.driver.matrix.lock().expect("matrix state").adoption_count,
        1
    );
    f.assert_matrix_retained(&matrix)?;
    assert!(!matches!(
        f.slot.matrix.runtime.as_ref().expect("matrix owner").phase,
        MatrixRuntimePhase::Killing
    ));
    Ok(())
}

#[test]
fn acknowledged_matrix_kill_preserves_owner_and_lease_until_exit() -> Result<()> {
    let mut f = Fixture::new()?;
    let matrix = f.publish_matrix(/*attached*/ 1)?;
    assert!(f.recover().is_err());
    f.assert_matrix_retained(&matrix)?;
    assert!(matches!(
        f.slot.matrix.runtime.as_ref().expect("matrix owner").phase,
        MatrixRuntimePhase::Killing
    ));
    f.driver.matrix.lock().expect("matrix state").exited = true;
    f.supervisor
        .tick_matrix_companion(&f.agent, &mut f.slot, f.now)?;
    assert!(f.slot.matrix.runtime.is_none());
    assert!(read_matrix_lease(f.record()?.layout.matrixd_process_lease())?.is_none());
    assert_eq!(f.driver.matrix.lock().expect("matrix state").drops, 1);
    f.assert_no_spawn();
    Ok(())
}

#[test]
fn proven_missing_matrix_is_distinct_from_rejected_identity() -> Result<()> {
    let mut f = Fixture::new()?;
    f.publish_matrix(/*attached*/ 1)?;
    f.driver.matrix.lock().expect("matrix state").adoption = AdoptionResult::Missing;
    f.recover()?;
    assert!(read_matrix_lease(f.record()?.layout.matrixd_process_lease())?.is_none());
    assert!(f.slot.matrix.runtime.is_none());
    assert_eq!(f.driver.matrix.lock().expect("matrix state").signals, 0);
    f.assert_no_spawn();
    Ok(())
}

#[test]
fn repeated_matrix_recovery_cannot_replace_retained_owner() -> Result<()> {
    let mut f = Fixture::new()?;
    let matrix = f.publish_matrix(/*attached*/ 1)?;
    f.driver.matrix.lock().expect("matrix state").fail_kill = true;
    assert!(f.recover().is_err());
    assert!(f.recover().is_err());
    assert_eq!(
        f.driver.matrix.lock().expect("matrix state").adoption_count,
        1
    );
    f.assert_matrix_retained(&matrix)?;
    Ok(())
}

#[test]
fn rejected_main_identity_preserves_its_unresolved_lease_without_signalling() -> Result<()> {
    let mut f = Fixture::new()?;
    let lease = f.publish_main("unversioned")?;
    f.driver.main.lock().expect("main").adoption = AdoptionResult::Rejected;
    f.recover()?;
    assert!(f.slot.runtime.is_none());
    assert_eq!(read_lease(f.record()?.layout.run_root())?, Some(lease));
    let state = f.driver.main.lock().expect("main");
    assert_eq!(
        (state.adoption_count, state.signals, state.drops),
        (1, 0, 0)
    );
    f.assert_no_spawn();
    Ok(())
}

#[test]
fn failed_recovery_control_retains_the_adopted_main_before_signal_retry() -> Result<()> {
    for stopped in [false, true] {
        let mut f = Fixture::new()?;
        let lease = f.publish_main("unversioned")?;
        let record = f.record()?;
        if stopped {
            let draining = f.registry.compare_and_transition(
                &f.agent,
                record.lifecycle.generation,
                AgentLifecycle::Draining,
            )?;
            f.registry.compare_and_transition(
                &f.agent,
                draining.generation,
                AgentLifecycle::Stopped,
            )?;
            f.driver.main.lock().expect("main").fail_kill = true;
        } else {
            f.registry.compare_and_transition(
                &f.agent,
                record.lifecycle.generation,
                AgentLifecycle::Failed,
            )?;
            f.driver.main.lock().expect("main").fail_stop = true;
        }
        assert!(f.recover().is_err());
        let runtime = f.slot.runtime.as_ref().expect("retained main");
        assert_eq!(runtime.identity, lease.identity);
        assert!(!runtime.healthy);
        assert!(!matches!(
            runtime.phase,
            crate::runtime::RuntimePhase::Killing
        ));
        assert!(f.slot.pending_control.is_some());
        assert_eq!(
            read_lease(f.record()?.layout.run_root())?,
            Some(lease.clone())
        );
        {
            let state = f.driver.main.lock().expect("main");
            assert_eq!(
                (state.adoption_count, state.signals, state.drops),
                (1, 1, 0)
            );
        }
        {
            let mut state = f.driver.main.lock().expect("main");
            state.fail_kill = false;
            state.fail_stop = false;
        }
        f.supervisor.tick_slot(&f.agent, &mut f.slot, f.now)?;
        let runtime = f.slot.runtime.as_ref().expect("same retained main");
        assert_eq!(runtime.identity, lease.identity);
        assert!(!runtime.healthy);
        if stopped {
            assert!(matches!(
                runtime.phase,
                crate::runtime::RuntimePhase::Killing
            ));
        } else {
            assert!(matches!(
                runtime.phase,
                crate::runtime::RuntimePhase::Stopping { .. }
            ));
        }
        let state = f.driver.main.lock().expect("main");
        assert_eq!(
            (state.adoption_count, state.signals, state.drops),
            (1, 2, 0)
        );
        f.assert_no_spawn();
    }
    Ok(())
}

#[test]
fn invalid_main_lifecycle_distance_retains_independently_adopted_ownership() -> Result<()> {
    let mut f = Fixture::new()?;
    let lease = f.publish_main("unversioned")?;
    let mut record = f.record()?;
    record.lifecycle.generation += 100;
    assert!(
        f.supervisor
            .recover_slot(&f.agent, &mut f.slot, &record, f.now)
            .is_err()
    );
    let runtime = f.slot.runtime.as_ref().expect("retained main");
    assert_eq!(runtime.identity, lease.identity);
    assert!(runtime.fenced && !runtime.healthy);
    assert_eq!(read_lease(f.record()?.layout.run_root())?, Some(lease));
    let state = f.driver.main.lock().expect("main");
    assert_eq!(
        (state.adoption_count, state.signals, state.drops),
        (1, 1, 0)
    );
    Ok(())
}

#[test]
fn overflowing_recovery_deadline_cannot_drop_the_acquired_main() -> Result<()> {
    let mut f = Fixture::new()?;
    let lease = f.publish_main("unversioned")?;
    let mut record = f.record()?;
    record.lifecycle.lifecycle = AgentLifecycle::Starting;
    record.lifecycle.generation = lease.spawn_generation;
    f.supervisor.config.health_timeout = std::time::Duration::MAX;
    assert!(
        f.supervisor
            .recover_slot(&f.agent, &mut f.slot, &record, f.now)
            .is_err()
    );
    let runtime = f.slot.runtime.as_ref().expect("retained main");
    assert_eq!(runtime.identity, lease.identity);
    assert!(runtime.fenced && !runtime.healthy);
    assert_eq!(read_lease(f.record()?.layout.run_root())?, Some(lease));
    let state = f.driver.main.lock().expect("main");
    assert_eq!(
        (state.adoption_count, state.signals, state.drops),
        (1, 1, 0)
    );
    Ok(())
}

#[test]
fn repeated_main_recovery_cannot_replace_the_retained_owner() -> Result<()> {
    let mut f = Fixture::new()?;
    let lease = f.publish_main("unversioned")?;
    f.recover()?;
    assert!(f.recover().is_err());
    assert_eq!(
        f.slot.runtime.as_ref().expect("same main").identity,
        lease.identity
    );
    let state = f.driver.main.lock().expect("main");
    assert_eq!(
        (state.adoption_count, state.signals, state.drops),
        (1, 0, 0)
    );
    Ok(())
}

#[test]
fn foreign_agent_main_lease_never_grants_adoption_or_signal_authority() -> Result<()> {
    let mut f = Fixture::new()?;
    let mut lease = f.publish_main("unversioned")?;
    lease.agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?;
    let path = f
        .record()?
        .layout
        .run_root()
        .join("supervisor-process.json");
    let bytes = serde_json::to_vec(&lease)?;
    std::fs::write(&path, &bytes)?;
    assert!(f.recover().is_err());
    assert!(f.slot.runtime.is_none());
    assert_eq!(std::fs::read(path)?, bytes);
    let state = f.driver.main.lock().expect("main");
    assert_eq!(
        (state.adoption_count, state.signals, state.drops),
        (0, 0, 0)
    );
    Ok(())
}

#[test]
fn foreign_agent_matrix_lease_never_grants_adoption_or_signal_authority() -> Result<()> {
    let mut f = Fixture::new()?;
    let mut lease = f.publish_matrix(/*attached*/ 1)?;
    lease.agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?;
    let path = f.record()?.layout.matrixd_process_lease().to_path_buf();
    let bytes = serde_json::to_vec(&lease)?;
    std::fs::write(&path, &bytes)?;
    assert!(f.recover().is_err());
    assert!(f.slot.matrix.runtime.is_none());
    assert_eq!(std::fs::read(path)?, bytes);
    let state = f.driver.matrix.lock().expect("matrix");
    assert_eq!(
        (state.adoption_count, state.signals, state.drops),
        (0, 0, 0)
    );
    Ok(())
}

#[path = "recovery_release_ownership_tests.rs"]
mod release_ownership_tests;

#[test]
fn recovery_attempts_companion_containment_before_the_main_terminal_control() -> Result<()> {
    for stopped in [false, true] {
        let mut f = Fixture::new()?;
        let main = f.publish_main("unversioned")?;
        f.publish_matrix(main.spawn_generation)?;
        let record = f.record()?;
        if stopped {
            let draining = f.registry.compare_and_transition(
                &f.agent,
                record.lifecycle.generation,
                AgentLifecycle::Draining,
            )?;
            f.registry.compare_and_transition(
                &f.agent,
                draining.generation,
                AgentLifecycle::Stopped,
            )?;
        } else {
            f.registry.compare_and_transition(
                &f.agent,
                record.lifecycle.generation,
                AgentLifecycle::Failed,
            )?;
        }
        // Companion semantic admission is denied, but its independently owned
        // process must be contained before the main Stop/Kill attempt.
        assert!(f.recover().is_err());
        assert_eq!(*f.control_order.lock().expect("order"), ["matrix", "main"]);
        assert!(f.slot.runtime.is_some());
        assert!(f.slot.matrix.runtime.is_some());
        assert_eq!(f.driver.main.lock().expect("main").drops, 0);
        assert_eq!(f.driver.matrix.lock().expect("matrix").drops, 0);
    }
    Ok(())
}

#[path = "constructor_recovery_tests.rs"]
mod constructor_recovery_tests;
