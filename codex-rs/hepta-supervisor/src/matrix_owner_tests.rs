//! Constructed driver and durable-cleanup failures over real owner files.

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
use crate::AgentCommand;
use crate::AgentRelease;
use crate::ManagedProcess;
use crate::MatrixAdoptSpec;
use crate::MatrixSpawnSpec;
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
use crate::SupervisorEventKind;
use crate::lease::MATRIX_PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::MatrixProcessLease;
use crate::lease::read_matrix_lease;
use crate::lease::remove_matrix_lease;
use crate::lease::write_matrix_lease;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::DeferredAgentAction;
use crate::runtime::DeferredAgentActionKind;
use crate::runtime::MatrixRuntime;
use crate::runtime::MatrixRuntimePhase;
use crate::runtime::RuntimePhase;

#[derive(Default)]
struct Calls {
    polls: usize,
    kills: usize,
    stops: usize,
    drains: usize,
    drops: usize,
    poll_failures: usize,
    kill_failures: usize,
    stop_failures: usize,
    drain_failures: usize,
    healthy: bool,
    exit: Option<ProcessExit>,
    delivered_exit: bool,
    pending_exit_logs: usize,
    initialization_failure: Option<&'static str>,
}

struct Process(Arc<Mutex<Calls>>);

impl ManagedProcess for Process {
    fn initialization_failure(&self) -> Option<&str> {
        self.0.lock().expect("calls").initialization_failure
    }

    fn poll(&mut self, _max_logs: usize) -> Result<ProcessObservation, ProcessDriverError> {
        let mut calls = self.0.lock().expect("calls");
        calls.polls += 1;
        if calls.poll_failures != 0 {
            calls.poll_failures -= 1;
            return Err(ProcessDriverError::new("constructed poll failure"));
        }
        if calls.delivered_exit {
            return Err(ProcessDriverError::new(
                "terminal observation already consumed",
            ));
        }
        let state = if let Some(exit) = calls.exit {
            if calls.pending_exit_logs != 0 {
                calls.pending_exit_logs -= 1;
                ProcessState::ExitedPendingLogs(exit)
            } else {
                calls.delivered_exit = true;
                ProcessState::Exited(exit)
            }
        } else {
            ProcessState::Running {
                healthy: calls.healthy,
                drained: false,
            }
        };
        Ok(ProcessObservation {
            state,
            logs: Vec::new(),
        })
    }

    fn request_drain(&mut self) -> Result<(), ProcessDriverError> {
        let mut calls = self.0.lock().expect("calls");
        calls.drains += 1;
        if calls.drain_failures != 0 {
            calls.drain_failures -= 1;
            return Err(ProcessDriverError::new("constructed drain failure"));
        }
        Ok(())
    }

    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        let mut calls = self.0.lock().expect("calls");
        calls.stops += 1;
        if calls.stop_failures != 0 {
            calls.stop_failures -= 1;
            return Err(ProcessDriverError::new("constructed stop failure"));
        }
        Ok(())
    }

    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        let mut calls = self.0.lock().expect("calls");
        calls.kills += 1;
        if calls.kill_failures != 0 {
            calls.kill_failures -= 1;
            return Err(ProcessDriverError::new("constructed kill failure"));
        }
        Ok(())
    }
}

impl Drop for Process {
    fn drop(&mut self) {
        self.0.lock().expect("calls").drops += 1;
    }
}

#[derive(Default)]
struct Driver {
    matrix_calls: Option<Arc<Mutex<Calls>>>,
    matrix_identity: Option<ProcessIdentity>,
    matrix_spawns: usize,
    matrix_adoptions: usize,
}

impl ProcessDriver for Driver {
    type Process = Process;

    fn spawn(&mut self, _spec: &SpawnSpec) -> Result<SpawnedProcess<Process>, ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected replacement spawn"))
    }

    fn adopt(&mut self, _spec: &AdoptSpec) -> Result<Adoption<Process>, ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected second adoption"))
    }

    fn spawn_matrixd(
        &mut self,
        _spec: &MatrixSpawnSpec,
    ) -> Result<SpawnedProcess<Process>, ProcessDriverError> {
        self.matrix_spawns += 1;
        let calls = self
            .matrix_calls
            .as_ref()
            .ok_or_else(|| ProcessDriverError::new("unexpected Matrix spawn"))?;
        let identity = self
            .matrix_identity
            .clone()
            .ok_or_else(|| ProcessDriverError::new("missing constructed Matrix identity"))?;
        Ok(SpawnedProcess {
            identity,
            process: Process(Arc::clone(calls)),
        })
    }

    fn adopt_matrixd(
        &mut self,
        spec: &MatrixAdoptSpec,
    ) -> Result<Adoption<Process>, ProcessDriverError> {
        self.matrix_adoptions += 1;
        let calls = self
            .matrix_calls
            .as_ref()
            .ok_or_else(|| ProcessDriverError::new("unexpected Matrix adoption"))?;
        if self.matrix_identity.as_ref() != Some(&spec.identity) {
            return Err(ProcessDriverError::new("Matrix adoption identity differs"));
        }
        Ok(Adoption::Adopted(Process(Arc::clone(calls))))
    }
}

struct Fixture {
    _temp: tempfile::TempDir,
    registry: FleetRegistry,
    agent: AgentId,
    now: Instant,
    supervisor: Supervisor<Driver>,
    slot: AgentSlot<Process>,
    lease: MatrixProcessLease,
    calls: Arc<Mutex<Calls>>,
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
        let now = Instant::now();
        let config = SupervisorConfig::local_default();
        let (supervisor, report) =
            Supervisor::recover(registry.clone(), Driver::default(), config.clone(), now)?;
        assert!(report.faults.is_empty());
        let stopped = registry.load()?.agents[&agent].lifecycle.generation;
        let starting =
            registry.compare_and_transition(&agent, stopped, AgentLifecycle::Starting)?;
        let running = registry.compare_and_transition(
            &agent,
            starting.generation,
            AgentLifecycle::Running,
        )?;
        let release_id = ReleaseId::parse("matrix-owner-test")?;
        let lease = MatrixProcessLease {
            schema_version: MATRIX_PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: agent.clone(),
            attached_agent_generation: starting.generation,
            release_id: release_id.clone(),
            binding_revision: 1,
            binding_digest: Sha256Digest::for_bytes(b"matrix-owner-test"),
            process_incarnation: "matrix-owner-test".to_owned(),
            plane_epoch: 1,
            identity: ProcessIdentity::new(/*system_id*/ 42, "matrix-owner-test")?,
        };
        write_matrix_lease(
            registry.layout().agent(&agent).matrixd_process_lease(),
            &lease,
        )?;
        let calls = Arc::new(Mutex::new(Calls {
            healthy: true,
            ..Calls::default()
        }));
        let mut slot = AgentSlot::new(&config);
        slot.runtime = Some(AgentRuntime {
            process: Process(Arc::new(Mutex::new(Calls::default()))),
            identity: ProcessIdentity::new(/*system_id*/ 41, "matrix-parent-test")?,
            spawn_generation: starting.generation,
            release_id,
            generation: running.generation,
            phase: RuntimePhase::Running,
            healthy: true,
            fenced: false,

            #[cfg(unix)]
            pending_exit: None,
            #[cfg(unix)]
            pending_launch_ack: false,
        });
        slot.matrix.runtime = Some(MatrixRuntime {
            process: Process(Arc::clone(&calls)),
            identity: lease.identity.clone(),
            attached_agent_generation: lease.attached_agent_generation,
            release_id: lease.release_id.clone(),
            binding_revision: lease.binding_revision,
            binding_digest: lease.binding_digest.clone(),
            process_incarnation: lease.process_incarnation.clone(),
            plane_epoch: lease.plane_epoch,
            phase: MatrixRuntimePhase::Running,
            healthy: true,
            fenced: false,
        });
        Ok(Self {
            _temp: temp,
            registry,
            agent,
            now,
            supervisor,
            slot,
            lease,
            calls,
        })
    }

    fn prepare_companion_creation(&mut self) -> Result<()> {
        let layout = self.registry.layout().agent(&self.agent);
        remove_matrix_lease(layout.matrixd_process_lease(), &self.lease)?;
        // Retire the fixture's initial constructed handle before creating the
        // independently counted handle used by spawn/adoption regressions.
        self.slot.matrix.runtime = None;
        self.calls = Arc::new(Mutex::new(Calls {
            healthy: true,
            ..Calls::default()
        }));
        self.supervisor.driver = Driver {
            matrix_calls: Some(Arc::clone(&self.calls)),
            matrix_identity: Some(self.lease.identity.clone()),
            ..Driver::default()
        };
        let binding = serde_json::json!({
            "schema_version": 1,
            "agent_id": self.agent,
            "revision": 1,
            "homeserver": "https://matrix.example.test",
            "expected_mxid": format!("@{}:example.test", &self.agent.as_str()[..8]),
            "expected_device_id": "HEPTA1",
            "allowed_rooms": ["!room:example.test"],
            "allowed_senders": ["@operator:example.test"],
            "require_explicit_mention": true
        });
        std::fs::write(
            layout.matrix_public_binding(),
            serde_json::to_vec(&binding)?,
        )?;
        let record = self.supervisor.record(&self.agent)?;
        let binding = super::load_binding(&record, &self.agent)?.expect("public binding");
        self.lease.binding_digest = codex_hepta_matrix_protocol::matrix_binding_digest(&binding)?;
        let command = AgentCommand::new(std::env::current_exe()?.canonicalize()?, Vec::new())?;
        self.slot.active_release = Some(AgentRelease::with_matrixd(
            self.lease.release_id.as_str(),
            command.clone(),
            command,
        )?);
        self.slot.matrix.configured = true;
        Ok(())
    }

    fn fail_publication_with_rejected_kill(&mut self, point: &str) {
        self.calls.lock().expect("calls").kill_failures = 1;
        crate::durability::with_qualification_fault(point, std::io::ErrorKind::Other, || {
            self.supervisor
                .start_matrix_companion(&self.agent, &mut self.slot, self.now);
        });
    }

    fn owned_lease(&self) -> MatrixProcessLease {
        let runtime = self.slot.matrix.runtime.as_ref().expect("retained owner");
        MatrixProcessLease {
            schema_version: MATRIX_PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: self.agent.clone(),
            attached_agent_generation: runtime.attached_agent_generation,
            release_id: runtime.release_id.clone(),
            binding_revision: runtime.binding_revision,
            binding_digest: runtime.binding_digest.clone(),
            process_incarnation: runtime.process_incarnation.clone(),
            plane_epoch: runtime.plane_epoch,
            identity: runtime.identity.clone(),
        }
    }

    fn tick(&mut self, now: Instant) -> Result<(), SupervisorError> {
        self.supervisor
            .tick_matrix_companion(&self.agent, &mut self.slot, now)
    }

    fn assert_owned(&self) {
        let runtime = self
            .slot
            .matrix
            .runtime
            .as_ref()
            .expect("retained exact owner");
        assert_eq!(runtime.identity, self.lease.identity);
        assert!(!runtime.healthy);
        assert_eq!(self.calls.lock().expect("calls").drops, 0);
    }
}

#[test]
fn matrix_driver_failures_keep_the_owner_and_retry_required_termination() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.calls.lock().expect("calls").poll_failures = 1;
    assert!(fixture.tick(fixture.now).is_err());
    fixture.assert_owned();
    fixture.tick(fixture.now)?;
    assert!(fixture.slot.matrix.runtime.as_ref().expect("owner").healthy);
    assert_eq!(fixture.calls.lock().expect("calls").polls, 2);

    fixture.slot.runtime.as_mut().expect("parent").healthy = false;
    fixture.calls.lock().expect("calls").kill_failures = 1;
    assert!(fixture.tick(fixture.now).is_err());
    fixture.assert_owned();
    // Returning parent readiness cannot cancel termination already required
    // for this exact Matrix incarnation.
    fixture.slot.runtime.as_mut().expect("parent").healthy = true;
    fixture.tick(fixture.now)?;
    let runtime = fixture.slot.matrix.runtime.as_ref().expect("owner");
    assert!(runtime.fenced);
    assert!(!runtime.healthy);
    assert!(matches!(runtime.phase, MatrixRuntimePhase::Killing));
    assert_eq!(fixture.calls.lock().expect("calls").kills, 2);
    fixture.tick(fixture.now)?;
    assert_eq!(fixture.calls.lock().expect("calls").kills, 2);
    assert_eq!(
        read_matrix_lease(
            fixture
                .registry
                .layout()
                .agent(&fixture.agent)
                .matrixd_process_lease()
        )?,
        Some(fixture.lease)
    );
    Ok(())
}

#[test]
fn matrix_deferred_control_survives_registry_read_failure() -> Result<()> {
    for kind in [
        DeferredAgentActionKind::Stop,
        DeferredAgentActionKind::Drain,
    ] {
        let mut fixture = Fixture::new()?;
        let layout = fixture.registry.layout().agent(&fixture.agent);
        remove_matrix_lease(layout.matrixd_process_lease(), &fixture.lease)?;
        fixture.slot.matrix.runtime = None;
        let action = DeferredAgentAction {
            kind,
            spawn_generation: fixture
                .slot
                .runtime
                .as_ref()
                .expect("parent")
                .spawn_generation,
        };
        fixture.slot.deferred_agent_action = Some(action);
        let manifest = layout.agent_config();
        let held = manifest.with_extension("held");
        std::fs::rename(manifest, &held)?;
        assert!(fixture.tick(fixture.now).is_err());
        assert_eq!(fixture.slot.deferred_agent_action, Some(action));
        assert!(matches!(
            fixture.slot.runtime.as_ref().expect("parent").phase,
            RuntimePhase::Running
        ));
        std::fs::rename(held, manifest)?;
        fixture.tick(fixture.now)?;
        assert_eq!(fixture.slot.deferred_agent_action, None);
        assert_eq!(
            fixture.registry.load()?.agents[&fixture.agent]
                .lifecycle
                .lifecycle,
            AgentLifecycle::Draining
        );
    }
    Ok(())
}

#[test]
fn matrix_deferred_signal_failure_keeps_the_main_deadline_without_replaying_ack() -> Result<()> {
    for kind in [
        DeferredAgentActionKind::Stop,
        DeferredAgentActionKind::Drain,
    ] {
        let mut fixture = Fixture::new()?;
        let layout = fixture.registry.layout().agent(&fixture.agent);
        remove_matrix_lease(layout.matrixd_process_lease(), &fixture.lease)?;
        fixture.slot.matrix.runtime = None;
        let parent = fixture.slot.runtime.as_ref().expect("parent");
        let calls = Arc::clone(&parent.process.0);
        let action = DeferredAgentAction {
            kind,
            spawn_generation: parent.spawn_generation,
        };
        match kind {
            DeferredAgentActionKind::Drain => calls.lock().expect("calls").drain_failures = 1,
            DeferredAgentActionKind::Stop => calls.lock().expect("calls").stop_failures = 1,
        }
        fixture.slot.deferred_agent_action = Some(action);
        assert!(fixture.tick(fixture.now).is_err());
        assert_eq!(fixture.slot.deferred_agent_action, Some(action));
        assert!(matches!(
            fixture.slot.runtime.as_ref().expect("parent").phase,
            RuntimePhase::Running
        ));
        let expected_deadline = fixture.now
            + match kind {
                DeferredAgentActionKind::Drain => fixture.supervisor.config.drain_timeout,
                DeferredAgentActionKind::Stop => fixture.supervisor.config.stop_grace,
            };
        match fixture.slot.pending_control {
            Some(crate::control::pending::PendingControl::Drain { deadline, .. })
            | Some(crate::control::pending::PendingControl::Stop { deadline, .. }) => {
                assert_eq!(deadline, expected_deadline);
            }
            value => panic!("missing original pending control: {value:?}"),
        }
        for now in [
            fixture.now,
            fixture.now + std::time::Duration::from_millis(1),
        ] {
            fixture.tick(now)?;
            assert_eq!(fixture.slot.deferred_agent_action, None);
            assert!(fixture.slot.pending_control.is_none());
            match (kind, fixture.slot.runtime.as_ref().expect("parent").phase) {
                (DeferredAgentActionKind::Drain, RuntimePhase::Draining { deadline })
                | (DeferredAgentActionKind::Stop, RuntimePhase::Stopping { deadline }) => {
                    assert_eq!(deadline, expected_deadline);
                }
                value => panic!("main owner did not retain its phase: {value:?}"),
            }
        }
        let calls = calls.lock().expect("calls");
        match kind {
            DeferredAgentActionKind::Drain => assert_eq!((calls.drains, calls.stops), (2, 0)),
            DeferredAgentActionKind::Stop => assert_eq!((calls.drains, calls.stops), (0, 2)),
        }
    }
    Ok(())
}

#[test]
fn matrix_failed_stop_and_overdue_kill_keep_the_owner() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.slot.matrix.runtime.as_mut().expect("owner").phase =
        MatrixRuntimePhase::AwaitingHealth {
            deadline: fixture.now,
        };
    {
        let mut calls = fixture.calls.lock().expect("calls");
        calls.healthy = false;
        calls.stop_failures = 1;
        calls.kill_failures = 1;
    }
    assert!(fixture.tick(fixture.now).is_err());
    fixture.assert_owned();
    let deadline = fixture.now + fixture.supervisor.config.stop_grace;
    assert!(fixture.tick(deadline).is_err());
    fixture.assert_owned();
    assert!(matches!(
        fixture.slot.matrix.runtime.as_ref().expect("owner").phase,
        MatrixRuntimePhase::AwaitingHealth { .. }
    ));
    assert_eq!(fixture.slot.matrix.pending_stop_deadline, Some(deadline));
    fixture.tick(deadline)?;
    let calls = fixture.calls.lock().expect("calls");
    assert_eq!((calls.stops, calls.kills, calls.drops), (1, 2, 0));
    Ok(())
}

#[derive(Clone, Copy)]
enum CleanupCut {
    MissingLease,
    #[cfg(unix)]
    DirectorySync,
    #[cfg(unix)]
    ReappearedLease,
    ChangedLease,
}

#[test]
fn matrix_exit_cleanup_retains_one_terminal_observation_and_strict_lease_identity() -> Result<()> {
    for cut in [
        CleanupCut::MissingLease,
        #[cfg(unix)]
        CleanupCut::DirectorySync,
        #[cfg(unix)]
        CleanupCut::ReappearedLease,
        CleanupCut::ChangedLease,
    ] {
        let mut fixture = Fixture::new()?;
        let layout = fixture.registry.layout().agent(&fixture.agent);
        let path = layout.matrixd_process_lease();
        let exit = ProcessExit {
            success: false,
            code: Some(17),
        };
        fixture.calls.lock().expect("calls").exit = Some(exit);
        if matches!(cut, CleanupCut::MissingLease | CleanupCut::ChangedLease) {
            remove_matrix_lease(path, &fixture.lease)?;
            assert!(fixture.tick(fixture.now).is_err());
        } else {
            crate::durability::with_qualification_fault(
                "matrix_process_lease.directory_sync",
                std::io::ErrorKind::Other,
                || assert!(fixture.tick(fixture.now).is_err()),
            );
        }
        fixture.assert_owned();
        assert_eq!(fixture.calls.lock().expect("calls").polls, 1);
        fixture
            .supervisor
            .kill_matrix_now(&fixture.agent, &mut fixture.slot)?;
        assert!(fixture.supervisor.defer_agent_action_for_matrix(
            &fixture.agent,
            &mut fixture.slot,
            DeferredAgentActionKind::Drain,
            fixture.now,
        )?);
        {
            let calls = fixture.calls.lock().expect("calls");
            assert_eq!((calls.kills, calls.stops), (0, 0));
        }
        match cut {
            CleanupCut::MissingLease => write_matrix_lease(path, &fixture.lease)?,
            #[cfg(unix)]
            CleanupCut::DirectorySync => {}
            #[cfg(unix)]
            CleanupCut::ReappearedLease => {
                write_matrix_lease(path, &fixture.lease)?;
                assert!(fixture.tick(fixture.now).is_err());
                fixture.assert_owned();
                assert_eq!(read_matrix_lease(path)?, Some(fixture.lease.clone()));
                remove_matrix_lease(path, &fixture.lease)?;
            }
            CleanupCut::ChangedLease => {
                let mut changed = fixture.lease.clone();
                changed.plane_epoch += 1;
                write_matrix_lease(path, &changed)?;
                assert!(fixture.tick(fixture.now).is_err());
                fixture.assert_owned();
                assert_eq!(read_matrix_lease(path)?, Some(changed.clone()));
                remove_matrix_lease(path, &changed)?;
                write_matrix_lease(path, &fixture.lease)?;
            }
        }
        fixture.tick(fixture.now)?;
        assert!(fixture.slot.matrix.runtime.is_none());
        assert_eq!(read_matrix_lease(path)?, None);
        let calls = fixture.calls.lock().expect("calls");
        assert_eq!(
            (calls.polls, calls.kills, calls.stops, calls.drops),
            (1, 0, 0, 1)
        );
        assert_eq!(
            fixture
                .slot
                .events
                .items
                .iter()
                .filter(|event| {
                    matches!(event.kind, SupervisorEventKind::MatrixExited(value) if value == exit)
                })
                .count(),
            1
        );
    }
    Ok(())
}

#[test]
fn matrix_initialization_failure_retains_exact_spawn_owner_until_exit_cleanup() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.prepare_companion_creation()?;
    {
        let mut calls = fixture.calls.lock().expect("calls");
        calls.initialization_failure = Some("constructed Matrix initialization failure");
        calls.kill_failures = 1;
    }
    fixture
        .supervisor
        .start_matrix_companion(&fixture.agent, &mut fixture.slot, fixture.now);
    fixture.assert_owned();
    assert!(fixture.slot.matrix.degraded);
    let runtime = fixture
        .slot
        .matrix
        .runtime
        .as_ref()
        .expect("owned failed setup");
    assert!(runtime.fenced);
    assert!(
        matches!(runtime.phase, MatrixRuntimePhase::Stopping { deadline } if deadline == fixture.now)
    );
    let lease = fixture.owned_lease();
    let layout = fixture.registry.layout().agent(&fixture.agent);
    let path = layout.matrixd_process_lease();
    assert_eq!(read_matrix_lease(path)?, Some(lease.clone()));
    {
        let calls = fixture.calls.lock().expect("calls");
        assert_eq!((calls.polls, calls.kills, calls.drops), (0, 1, 0));
    }
    fixture.tick(fixture.now)?;
    fixture.assert_owned();
    assert!(matches!(
        fixture.slot.matrix.runtime.as_ref().expect("owner").phase,
        MatrixRuntimePhase::Killing
    ));
    assert_eq!(read_matrix_lease(path)?, Some(lease));
    fixture.calls.lock().expect("calls").exit = Some(ProcessExit {
        success: false,
        code: Some(17),
    });
    fixture.tick(fixture.now)?;
    assert!(fixture.slot.matrix.runtime.is_none());
    assert_eq!(read_matrix_lease(path)?, None);
    let calls = fixture.calls.lock().expect("calls");
    assert_eq!((calls.polls, calls.kills, calls.drops), (2, 2, 1));
    Ok(())
}

#[test]
fn matrix_initialization_failure_retains_exact_adopted_owner_and_rejects_readiness() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.prepare_companion_creation()?;
    let layout = fixture.registry.layout().agent(&fixture.agent);
    let path = layout.matrixd_process_lease();
    write_matrix_lease(path, &fixture.lease)?;
    {
        let mut calls = fixture.calls.lock().expect("calls");
        calls.initialization_failure = Some("constructed Matrix adoption setup failure");
        calls.kill_failures = 1;
    }
    let record = fixture.supervisor.record(&fixture.agent)?;
    let result = fixture.supervisor.recover_matrix_companion(
        &fixture.agent,
        &mut fixture.slot,
        &record,
        fixture.now,
    );
    assert!(matches!(result, Err(SupervisorError::Driver { .. })));
    fixture.assert_owned();
    assert_eq!(fixture.supervisor.driver.matrix_adoptions, 1);
    assert!(fixture.slot.matrix.runtime.as_ref().expect("owner").fenced);
    assert!(
        !fixture
            .slot
            .events
            .items
            .iter()
            .any(|event| { matches!(event.kind, SupervisorEventKind::MatrixOrphanAdopted) })
    );
    assert!(
        fixture
            .slot
            .events
            .items
            .iter()
            .any(|event| { matches!(event.kind, SupervisorEventKind::MatrixOrphanRejected) })
    );
    assert_eq!(read_matrix_lease(path)?, Some(fixture.lease.clone()));
    {
        let calls = fixture.calls.lock().expect("calls");
        assert_eq!((calls.polls, calls.kills, calls.drops), (0, 1, 0));
    }
    fixture.tick(fixture.now)?;
    fixture.assert_owned();
    assert_eq!(read_matrix_lease(path)?, Some(fixture.lease.clone()));
    fixture.calls.lock().expect("calls").exit = Some(ProcessExit {
        success: false,
        code: Some(17),
    });
    fixture.tick(fixture.now)?;
    assert!(fixture.slot.matrix.runtime.is_none());
    assert_eq!(read_matrix_lease(path)?, None);
    let calls = fixture.calls.lock().expect("calls");
    assert_eq!((calls.polls, calls.kills, calls.drops), (2, 2, 1));
    Ok(())
}

#[path = "matrix_start_recovery_tests.rs"]
mod start_recovery_tests;
