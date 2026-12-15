use std::sync::Arc;
use std::sync::Mutex;
use std::time::Instant;

use anyhow::Result;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ReleaseId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use crate::AdoptSpec;
use crate::Adoption;
use crate::ManagedProcess;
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
use crate::SupervisorError;
use crate::lease::MATRIX_PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::MatrixProcessLease;
use crate::lease::write_matrix_lease;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::DeferredAgentAction;
use crate::runtime::DeferredAgentActionKind;
use crate::runtime::MatrixRuntime;
use crate::runtime::MatrixRuntimePhase;
use crate::runtime::RuntimePhase;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Failure {
    None,
    Poll,
    Stop,
    Kill,
    KillAndPoll,
}

struct State {
    name: &'static str,
    kill_order: Arc<Mutex<Vec<&'static str>>>,
    failure: Failure,
    observation: ProcessState,
    drains: usize,
    stops: usize,
    polls: usize,
    kills: usize,
    drops: usize,
}

struct Process(Arc<Mutex<State>>);

impl ManagedProcess for Process {
    fn poll(&mut self, _max_logs: usize) -> Result<ProcessObservation, ProcessDriverError> {
        let mut state = self.0.lock().expect("test process state");
        state.polls += 1;
        if matches!(state.failure, Failure::Poll | Failure::KillAndPoll) {
            return Err(ProcessDriverError::new(format!(
                "injected {} poll failure",
                state.name
            )));
        }
        Ok(ProcessObservation {
            state: state.observation.clone(),
            logs: Vec::new(),
        })
    }

    fn request_drain(&mut self) -> Result<(), ProcessDriverError> {
        let mut state = self.0.lock().expect("test process state");
        if state.name != "main" {
            return Err(ProcessDriverError::new(
                "unexpected drain in companion test",
            ));
        }
        state.drains += 1;
        Ok(())
    }

    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        let mut state = self.0.lock().expect("test process state");
        state.stops += 1;
        if state.failure == Failure::Stop {
            return Err(ProcessDriverError::new("injected stop failure"));
        }
        Ok(())
    }

    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        let mut state = self.0.lock().expect("test process state");
        state
            .kill_order
            .lock()
            .expect("kill order")
            .push(state.name);
        state.kills += 1;
        if matches!(state.failure, Failure::Kill | Failure::KillAndPoll) {
            return Err(ProcessDriverError::new(format!(
                "injected {} kill failure",
                state.name
            )));
        }
        Ok(())
    }
}

impl Drop for Process {
    fn drop(&mut self) {
        // Preserve the primary assertion if unwinding poisoned this test mutex.
        self.0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .drops += 1;
    }
}

struct Driver;

impl ProcessDriver for Driver {
    type Process = Process;

    fn spawn(&mut self, _spec: &SpawnSpec) -> Result<SpawnedProcess<Process>, ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected replacement spawn"))
    }

    fn adopt(&mut self, _spec: &AdoptSpec) -> Result<Adoption<Process>, ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected adoption"))
    }
}

struct Fixture {
    _temp: tempfile::TempDir,
    registry: FleetRegistry,
    agent: AgentId,
    supervisor: Supervisor<Driver>,
    slot: AgentSlot<Process>,
    companion: Arc<Mutex<State>>,
    main: Arc<Mutex<State>>,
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
        let config = SupervisorConfig::local_default();
        let (supervisor, report) =
            Supervisor::recover(registry.clone(), Driver, config.clone(), Instant::now())?;
        assert!(report.faults.is_empty());
        let stopped = registry.load()?.agents[&agent].lifecycle.generation;
        let starting =
            registry.compare_and_transition(&agent, stopped, AgentLifecycle::Starting)?;
        let running = registry.compare_and_transition(
            &agent,
            starting.generation,
            AgentLifecycle::Running,
        )?;
        let kill_order = Arc::new(Mutex::new(Vec::new()));
        let main = Arc::new(Mutex::new(State {
            name: "main",
            kill_order: Arc::clone(&kill_order),
            failure: Failure::None,
            observation: ProcessState::Running {
                healthy: true,
                drained: false,
            },
            drains: 0,
            stops: 0,
            polls: 0,
            kills: 0,
            drops: 0,
        }));
        let companion = Arc::new(Mutex::new(State {
            name: "matrix",
            kill_order,
            failure: Failure::None,
            observation: ProcessState::Running {
                healthy: false,
                drained: false,
            },
            drains: 0,
            stops: 0,
            polls: 0,
            kills: 0,
            drops: 0,
        }));
        let release_id = ReleaseId::parse("companion-test")?;
        let mut slot = AgentSlot::new(&config);
        slot.runtime = Some(AgentRuntime {
            process: Process(Arc::clone(&main)),
            identity: ProcessIdentity::new(/*system_id*/ 42, "main-test-incarnation")?,
            spawn_generation: starting.generation,
            release_id: release_id.clone(),
            generation: running.generation,
            phase: RuntimePhase::Running,
            healthy: true,
            fenced: false,
        });
        slot.matrix.runtime = Some(MatrixRuntime {
            process: Process(Arc::clone(&companion)),
            identity: ProcessIdentity::new(/*system_id*/ 43, "companion-test-incarnation")?,
            attached_agent_generation: starting.generation,
            release_id,
            binding_revision: 1,
            binding_digest: Sha256Digest::for_bytes(b"binding"),
            process_incarnation: "companion-test".to_string(),
            plane_epoch: 1,
            phase: MatrixRuntimePhase::Running,
            pending_stop_deadline: None,
            healthy: true,
            fenced: false,
        });
        Ok(Self {
            _temp: temp,
            registry,
            agent,
            supervisor,
            slot,
            companion,
            main,
        })
    }

    fn tick(&mut self, now: Instant) -> Result<(), SupervisorError> {
        self.supervisor
            .tick_matrix_companion(&self.agent, &mut self.slot, now)
    }

    fn assert_retained(&self) {
        let runtime = self.slot.matrix.runtime.as_ref().expect("retained owner");
        assert_eq!(runtime.identity.system_id(), 43);
        assert!(!runtime.healthy);
        assert_eq!(self.companion.lock().expect("state").drops, 0);
        assert_eq!(self.main.lock().expect("main state").kills, 0);
    }
}

#[test]
fn poll_error_retains_exact_companion_and_invalidates_stale_health() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.companion.lock().expect("state").failure = Failure::Poll;
    assert!(fixture.tick(Instant::now()).is_err());
    fixture.assert_retained();
    fixture.companion.lock().expect("state").failure = Failure::None;
    fixture.tick(Instant::now())?;
    fixture.assert_retained();
    Ok(())
}

#[test]
fn failed_stop_is_not_an_acknowledged_phase_and_is_retried() -> Result<()> {
    let mut fixture = Fixture::new()?;
    let now = Instant::now();
    fixture
        .slot
        .matrix
        .runtime
        .as_mut()
        .expect("companion")
        .phase = MatrixRuntimePhase::AwaitingHealth { deadline: now };
    fixture.companion.lock().expect("state").failure = Failure::Stop;
    assert!(fixture.tick(now).is_err());
    fixture.assert_retained();
    assert!(matches!(
        fixture
            .slot
            .matrix
            .runtime
            .as_ref()
            .expect("companion")
            .phase,
        MatrixRuntimePhase::AwaitingHealth { .. }
    ));
    fixture.companion.lock().expect("state").failure = Failure::None;
    fixture.tick(now)?;
    assert_eq!(fixture.companion.lock().expect("state").stops, 2);
    assert!(matches!(
        fixture
            .slot
            .matrix
            .runtime
            .as_ref()
            .expect("companion")
            .phase,
        MatrixRuntimePhase::Stopping { .. }
    ));
    Ok(())
}

#[test]
fn failed_kill_retains_stopping_phase_and_is_retried() -> Result<()> {
    let mut fixture = Fixture::new()?;
    let now = Instant::now();
    fixture
        .slot
        .matrix
        .runtime
        .as_mut()
        .expect("companion")
        .phase = MatrixRuntimePhase::Stopping { deadline: now };
    fixture.companion.lock().expect("state").failure = Failure::Kill;
    assert!(fixture.tick(now).is_err());
    fixture.assert_retained();
    assert!(matches!(
        fixture
            .slot
            .matrix
            .runtime
            .as_ref()
            .expect("companion")
            .phase,
        MatrixRuntimePhase::Stopping { .. }
    ));
    fixture.companion.lock().expect("state").failure = Failure::None;
    fixture.tick(now)?;
    assert_eq!(fixture.companion.lock().expect("state").kills, 2);
    assert!(matches!(
        fixture
            .slot
            .matrix
            .runtime
            .as_ref()
            .expect("companion")
            .phase,
        MatrixRuntimePhase::Killing
    ));
    Ok(())
}

#[test]
fn generation_mismatch_kill_error_does_not_drop_unfenced_owner() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture
        .slot
        .runtime
        .as_mut()
        .expect("main")
        .spawn_generation = 7;
    fixture.companion.lock().expect("state").failure = Failure::Kill;
    assert!(fixture.tick(Instant::now()).is_err());
    fixture.assert_retained();
    fixture.companion.lock().expect("state").failure = Failure::None;
    fixture.tick(Instant::now())?;
    let runtime = fixture.slot.matrix.runtime.as_ref().expect("companion");
    assert!(runtime.fenced);
    assert_eq!(fixture.companion.lock().expect("state").kills, 2);
    Ok(())
}

#[test]
fn exited_companion_is_retained_until_exact_durable_lease_cleanup() -> Result<()> {
    let mut fixture = Fixture::new()?;
    let layout = fixture.registry.layout().agent(&fixture.agent);
    let path = layout.matrixd_process_lease();
    std::fs::create_dir_all(path.parent().expect("lease parent"))?;
    std::fs::write(path, b"{torn lease}")?;
    fixture.companion.lock().expect("state").observation = ProcessState::Exited(ProcessExit {
        success: false,
        code: Some(1),
    });
    assert!(fixture.tick(Instant::now()).is_err());
    fixture.assert_retained();
    assert_eq!(std::fs::read(path)?, b"{torn lease}");
    let runtime = fixture.slot.matrix.runtime.as_ref().expect("companion");
    let lease = MatrixProcessLease {
        schema_version: MATRIX_PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: fixture.agent.clone(),
        attached_agent_generation: runtime.attached_agent_generation,
        release_id: runtime.release_id.clone(),
        binding_revision: runtime.binding_revision,
        binding_digest: runtime.binding_digest.clone(),
        process_incarnation: runtime.process_incarnation.clone(),
        plane_epoch: runtime.plane_epoch,
        identity: runtime.identity.clone(),
    };
    std::fs::remove_file(path)?;
    write_matrix_lease(path, &lease)?;
    fixture.tick(Instant::now())?;
    assert!(fixture.slot.matrix.runtime.is_none());
    assert_eq!(fixture.companion.lock().expect("state").drops, 1);
    assert!(!path.exists());
    Ok(())
}

#[test]
fn deferred_stop_survives_driver_failure_until_retry_succeeds() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.slot.matrix.runtime = None;
    let action = DeferredAgentAction {
        kind: DeferredAgentActionKind::Stop,
        deadline: Instant::now() + fixture.supervisor.config.stop_grace,
        spawn_generation: fixture
            .slot
            .runtime
            .as_ref()
            .expect("main")
            .spawn_generation,
    };
    fixture.slot.deferred_agent_action = Some(action);
    fixture.main.lock().expect("state").failure = Failure::Stop;
    assert!(fixture.tick(Instant::now()).is_err());
    assert_eq!(fixture.slot.deferred_agent_action, Some(action));
    fixture.main.lock().expect("state").failure = Failure::None;
    fixture.tick(Instant::now())?;
    assert_eq!(fixture.slot.deferred_agent_action, None);
    assert_eq!(fixture.main.lock().expect("state").stops, 2);
    Ok(())
}

#[test]
fn deferred_companion_stop_retries_the_unacknowledged_signal() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.companion.lock().expect("state").failure = Failure::Stop;
    let now = Instant::now();
    assert!(
        fixture
            .supervisor
            .defer_agent_action_for_matrix(
                &fixture.agent,
                &mut fixture.slot,
                DeferredAgentActionKind::Stop,
                now,
                now + fixture.supervisor.config.stop_grace,
            )
            .is_err()
    );
    assert!(matches!(
        fixture
            .slot
            .matrix
            .runtime
            .as_ref()
            .expect("companion")
            .phase,
        MatrixRuntimePhase::Running
    ));
    fixture.companion.lock().expect("state").failure = Failure::None;
    assert!(fixture.supervisor.defer_agent_action_for_matrix(
        &fixture.agent,
        &mut fixture.slot,
        DeferredAgentActionKind::Stop,
        now,
        now + fixture.supervisor.config.stop_grace,
    )?);
    assert_eq!(fixture.companion.lock().expect("state").stops, 2);
    Ok(())
}

#[path = "matrix_containment_tests.rs"]
mod containment;

#[path = "matrix_control_deadline_tests.rs"]
mod control_deadline;

fn publish_current_matrix_lease(fixture: &Fixture) -> Result<()> {
    let runtime = fixture.slot.matrix.runtime.as_ref().expect("owned Matrix");
    let lease = MatrixProcessLease {
        schema_version: MATRIX_PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: fixture.agent.clone(),
        attached_agent_generation: runtime.attached_agent_generation,
        release_id: runtime.release_id.clone(),
        binding_revision: runtime.binding_revision,
        binding_digest: runtime.binding_digest.clone(),
        process_incarnation: runtime.process_incarnation.clone(),
        plane_epoch: runtime.plane_epoch,
        identity: runtime.identity.clone(),
    };
    write_matrix_lease(
        fixture
            .registry
            .layout()
            .agent(&fixture.agent)
            .matrixd_process_lease(),
        &lease,
    )?;
    Ok(())
}

#[test]
fn terminal_matrix_log_tail_suppresses_control_and_generation_fence_signals() -> Result<()> {
    let mut f = Fixture::new()?;
    let now = Instant::now();
    let exit = ProcessExit {
        success: false,
        code: Some(7),
    };
    publish_current_matrix_lease(&f)?;
    f.companion.lock().expect("state").observation = ProcessState::ExitedPendingLogs(exit);
    f.tick(now)?;
    assert!(f.supervisor.defer_agent_action_for_matrix(
        &f.agent,
        &mut f.slot,
        DeferredAgentActionKind::Stop,
        now,
        now + f.supervisor.config.stop_grace,
    )?);
    f.supervisor.kill_matrix_now(&f.agent, &mut f.slot)?;
    f.slot.runtime.as_mut().expect("main").spawn_generation += 1;
    f.tick(now + f.supervisor.config.stop_grace * 2)?;
    {
        let state = f.companion.lock().expect("state");
        assert_eq!(
            (state.polls, state.stops, state.kills, state.drops),
            (2, 0, 0, 0)
        );
    }
    f.companion.lock().expect("state").observation = ProcessState::Exited(exit);
    f.tick(now + f.supervisor.config.stop_grace * 3)?;
    assert!(f.slot.matrix.runtime.is_none());
    assert!(
        !f.registry
            .layout()
            .agent(&f.agent)
            .matrixd_process_lease()
            .exists()
    );
    let state = f.companion.lock().expect("state");
    assert_eq!(
        (state.polls, state.stops, state.kills, state.drops),
        (3, 0, 0, 1)
    );
    Ok(())
}

#[test]
fn terminal_matrix_log_tail_rejects_changed_or_resurrected_observations() -> Result<()> {
    let exit = ProcessExit {
        success: false,
        code: Some(7),
    };
    let changed = ProcessExit {
        success: true,
        code: Some(0),
    };
    for unexpected in [
        ProcessState::Running {
            healthy: true,
            drained: false,
        },
        ProcessState::Exited(changed),
        ProcessState::ExitedPendingLogs(changed),
    ] {
        let mut f = Fixture::new()?;
        let now = Instant::now();
        publish_current_matrix_lease(&f)?;
        let path = f
            .registry
            .layout()
            .agent(&f.agent)
            .matrixd_process_lease()
            .to_path_buf();
        let bytes = std::fs::read(&path)?;
        f.companion.lock().expect("state").observation = ProcessState::ExitedPendingLogs(exit);
        f.tick(now)?;
        f.companion.lock().expect("state").observation = unexpected;
        assert!(f.tick(now).is_err());
        f.assert_retained();
        assert_eq!(std::fs::read(&path)?, bytes);
        {
            let state = f.companion.lock().expect("state");
            assert_eq!((state.stops, state.kills, state.drops), (0, 0, 0));
        }
        f.companion.lock().expect("state").observation = ProcessState::Exited(exit);
        f.tick(now)?;
        assert!(f.slot.matrix.runtime.is_none());
        assert!(!path.exists());
    }
    Ok(())
}

#[test]
fn main_poll_failure_still_contains_matrix_and_records_both_matrix_faults() -> Result<()> {
    let mut f = Fixture::new()?;
    let now = Instant::now();
    f.main.lock().expect("main").failure = Failure::Poll;
    f.companion.lock().expect("matrix").failure = Failure::KillAndPoll;
    let error = f
        .supervisor
        .tick_slot(&f.agent, &mut f.slot, now)
        .expect_err("main fault");
    assert!(error.to_string().contains("injected main poll failure"));
    let messages: Vec<_> = f
        .slot
        .events
        .items
        .iter()
        .filter_map(|event| {
            if let crate::SupervisorEventKind::DriverFault(message) = &event.kind {
                Some(message.as_str())
            } else {
                None
            }
        })
        .collect();
    assert!(
        messages
            .iter()
            .any(|message| message.contains("injected matrix kill failure"))
    );
    assert!(
        messages
            .iter()
            .any(|message| message.contains("injected matrix poll failure"))
    );
    assert!(f.slot.runtime.is_some() && f.slot.matrix.runtime.is_some());
    assert!(!f.slot.runtime.as_ref().expect("main").healthy);
    let matrix = f.slot.matrix.runtime.as_ref().expect("matrix");
    assert!(matrix.fenced && !matrix.healthy);
    assert!(!matches!(matrix.phase, MatrixRuntimePhase::Killing));
    {
        let state = f.companion.lock().expect("matrix");
        assert_eq!((state.polls, state.kills, state.drops), (1, 1, 0));
    }
    f.companion.lock().expect("matrix").failure = Failure::None;
    assert!(f.supervisor.tick_slot(&f.agent, &mut f.slot, now).is_err());
    assert!(matches!(
        f.slot.matrix.runtime.as_ref().expect("matrix").phase,
        MatrixRuntimePhase::Killing
    ));
    assert_eq!(f.companion.lock().expect("matrix").kills, 2);
    Ok(())
}

#[cfg(unix)]
#[test]
fn matrix_exit_unlink_sync_retry_retains_exact_owner_without_repolling() -> Result<()> {
    let mut f = Fixture::new()?;
    let now = Instant::now();
    publish_current_matrix_lease(&f)?;
    let path = f
        .registry
        .layout()
        .agent(&f.agent)
        .matrixd_process_lease()
        .to_path_buf();
    f.companion.lock().expect("state").observation = ProcessState::Exited(ProcessExit {
        success: false,
        code: Some(2),
    });
    assert!(
        crate::durability::with_qualification_fault(
            "matrix_process_lease.directory_sync",
            std::io::ErrorKind::Other,
            || f.tick(now),
        )
        .is_err()
    );
    f.assert_retained();
    assert!(!path.exists());
    f.companion.lock().expect("state").failure = Failure::Poll;
    f.tick(now)?;
    assert!(f.slot.matrix.runtime.is_none());
    let state = f.companion.lock().expect("state");
    assert_eq!((state.polls, state.kills, state.drops), (1, 0, 1));
    Ok(())
}

#[test]
fn delayed_matrix_health_expiry_cannot_replenish_stop_grace() -> Result<()> {
    let mut f = Fixture::new()?;
    let now = Instant::now();
    f.slot.matrix.runtime.as_mut().expect("matrix").phase =
        MatrixRuntimePhase::AwaitingHealth { deadline: now };
    f.tick(now + f.supervisor.config.stop_grace)?;
    let state = f.companion.lock().expect("state");
    assert_eq!((state.stops, state.kills, state.drops), (0, 1, 0));
    assert!(matches!(
        f.slot.matrix.runtime.as_ref().expect("matrix").phase,
        MatrixRuntimePhase::Killing
    ));
    Ok(())
}

#[test]
fn failed_fenced_matrix_kill_cannot_be_downgraded_by_deferred_stop() -> Result<()> {
    let mut f = Fixture::new()?;
    let now = Instant::now();
    f.companion.lock().expect("matrix").failure = Failure::Kill;
    assert!(f.supervisor.kill_matrix_now(&f.agent, &mut f.slot).is_err());
    assert!(
        f.supervisor
            .defer_agent_action_for_matrix(
                &f.agent,
                &mut f.slot,
                DeferredAgentActionKind::Stop,
                now,
                now + f.supervisor.config.stop_grace,
            )
            .is_err()
    );
    let matrix = f.slot.matrix.runtime.as_ref().expect("owned Matrix");
    assert!(matrix.fenced && !matrix.healthy);
    {
        let state = f.companion.lock().expect("matrix");
        assert_eq!((state.stops, state.kills, state.drops), (0, 2, 0));
    }
    f.companion.lock().expect("matrix").failure = Failure::None;
    f.tick(now)?;
    assert_eq!(f.companion.lock().expect("matrix").kills, 3);
    assert!(matches!(
        f.slot.matrix.runtime.as_ref().expect("matrix").phase,
        MatrixRuntimePhase::Killing
    ));
    Ok(())
}

#[test]
fn late_deferred_matrix_stop_cannot_replenish_an_expired_health_budget() -> Result<()> {
    for unhealthy in [false, true] {
        let mut f = Fixture::new()?;
        let now = Instant::now();
        f.slot.matrix.runtime.as_mut().expect("matrix").phase = if unhealthy {
            MatrixRuntimePhase::Unhealthy { deadline: now }
        } else {
            MatrixRuntimePhase::AwaitingHealth { deadline: now }
        };
        assert!(f.supervisor.defer_agent_action_for_matrix(
            &f.agent,
            &mut f.slot,
            DeferredAgentActionKind::Stop,
            now + f.supervisor.config.stop_grace,
            now + f.supervisor.config.stop_grace * 2,
        )?);
        let state = f.companion.lock().expect("state");
        assert_eq!((state.stops, state.kills, state.drops), (0, 1, 0));
        assert!(matches!(
            f.slot.matrix.runtime.as_ref().expect("matrix").phase,
            MatrixRuntimePhase::Killing
        ));
    }
    Ok(())
}

#[path = "matrix_deferred_deadline_tests.rs"]
mod deferred_deadline;

#[path = "matrix_generation_fence_tests.rs"]
mod generation_fence;
