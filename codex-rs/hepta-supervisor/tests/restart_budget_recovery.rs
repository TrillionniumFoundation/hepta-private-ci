#![allow(
    clippy::expect_used,
    reason = "integration assertions and fixture setup must fail the test immediately"
)]

use std::collections::BTreeMap;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ReleaseId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_supervisor::AdoptSpec;
use codex_hepta_supervisor::Adoption;
use codex_hepta_supervisor::AgentFault;
use codex_hepta_supervisor::AgentRelease;
use codex_hepta_supervisor::ManagedProcess;
use codex_hepta_supervisor::ProcessDriver;
use codex_hepta_supervisor::ProcessDriverError;
use codex_hepta_supervisor::ProcessExit;
use codex_hepta_supervisor::ProcessIdentity;
use codex_hepta_supervisor::ProcessObservation;
use codex_hepta_supervisor::ProcessState;
use codex_hepta_supervisor::SpawnSpec;
use codex_hepta_supervisor::SpawnedProcess;
use codex_hepta_supervisor::Supervisor;
use codex_hepta_supervisor::SupervisorConfig;
use codex_hepta_supervisor::SupervisorError;
use codex_hepta_supervisor::SupervisorEventKind;
use codex_hepta_supervisor::TickReport;
use pretty_assertions::assert_eq;
use serde::Deserialize;

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";

#[derive(Clone, Default)]
struct FakeControl {
    world: Arc<Mutex<FakeWorld>>,
}

#[derive(Default)]
struct FakeWorld {
    next_id: u64,
    processes: BTreeMap<u64, FakeState>,
}

struct FakeState {
    agent_id: AgentId,
    identity: ProcessIdentity,
    healthy: bool,
    exit: Option<ProcessExit>,
}

struct FakeDriver {
    world: Arc<Mutex<FakeWorld>>,
}

struct FakeProcess {
    id: u64,
    world: Arc<Mutex<FakeWorld>>,
}

impl FakeControl {
    fn driver(&self) -> FakeDriver {
        FakeDriver {
            world: self.world.clone(),
        }
    }

    fn spawn_count(&self, agent_id: &AgentId) -> usize {
        self.world
            .lock()
            .expect("fake world lock")
            .processes
            .values()
            .filter(|state| &state.agent_id == agent_id)
            .count()
    }

    fn update_latest(&self, agent_id: &AgentId, update: impl FnOnce(&mut FakeState)) {
        let mut world = self.world.lock().expect("fake world lock");
        let state = world
            .processes
            .values_mut()
            .rev()
            .find(|state| &state.agent_id == agent_id)
            .expect("fake process");
        update(state);
    }

    fn healthy(&self, agent_id: &AgentId) {
        self.update_latest(agent_id, |state| state.healthy = true);
    }

    fn crash(&self, agent_id: &AgentId) {
        self.update_latest(agent_id, |state| {
            state.exit = Some(ProcessExit {
                success: false,
                code: Some(17),
            });
        });
    }
}

impl ProcessDriver for FakeDriver {
    type Process = FakeProcess;

    fn spawn(
        &mut self,
        spec: &SpawnSpec,
    ) -> Result<SpawnedProcess<Self::Process>, ProcessDriverError> {
        let mut world = self.world.lock().expect("fake world lock");
        world.next_id += 1;
        let id = world.next_id;
        let identity =
            ProcessIdentity::new(id, format!("restart-recovery-{id}-{}", spec.generation))
                .map_err(|error| ProcessDriverError::new(error.to_string()))?;
        world.processes.insert(
            id,
            FakeState {
                agent_id: spec.agent_id.clone(),
                identity: identity.clone(),
                healthy: false,
                exit: None,
            },
        );
        Ok(SpawnedProcess {
            identity,
            process: FakeProcess {
                id,
                world: self.world.clone(),
            },
        })
    }

    fn adopt(&mut self, spec: &AdoptSpec) -> Result<Adoption<Self::Process>, ProcessDriverError> {
        let world = self.world.lock().expect("fake world lock");
        let Some((&id, _)) = world.processes.iter().find(|(_, state)| {
            state.agent_id == spec.agent_id
                && state.identity == spec.identity
                && state.exit.is_none()
        }) else {
            return Ok(Adoption::Missing);
        };
        Ok(Adoption::Adopted(FakeProcess {
            id,
            world: self.world.clone(),
        }))
    }
}

impl ManagedProcess for FakeProcess {
    fn poll(&mut self, _max_logs: usize) -> Result<ProcessObservation, ProcessDriverError> {
        let world = self.world.lock().expect("fake world lock");
        let state = world.processes.get(&self.id).expect("fake process");
        Ok(ProcessObservation {
            state: state.exit.map_or(
                ProcessState::Running {
                    healthy: state.healthy,
                    drained: false,
                },
                ProcessState::Exited,
            ),
            logs: Vec::new(),
        })
    }

    fn request_drain(&mut self) -> Result<(), ProcessDriverError> {
        Ok(())
    }

    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        Ok(())
    }

    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        Ok(())
    }
}

fn config() -> SupervisorConfig {
    SupervisorConfig {
        health_timeout: Duration::from_secs(5),
        drain_timeout: Duration::from_secs(5),
        stop_grace: Duration::from_secs(1),
        event_capacity: 128,
        log_capacity: 16,
        max_log_bytes: 1_024,
        driver_poll_batch: 16,
        restart_max_attempts: 3,
        restart_window: Duration::from_secs(300),
        restart_backoff_base: Duration::from_millis(250),
    }
}

#[derive(Debug, Deserialize, Eq, PartialEq)]
struct RestartBudgetProjection {
    attempts: u32,
    pending: bool,
}

#[derive(Deserialize)]
struct RestartRecordProjection {
    main: RestartBudgetProjection,
}

fn persisted_restart_budget(run_root: &Path) -> Result<RestartBudgetProjection, SupervisorError> {
    // Observe the actual durable owner record without widening private control APIs.
    let bytes = std::fs::read(run_root.join("supervisor-restart-budget.json"))?;
    let record: RestartRecordProjection = serde_json::from_slice(&bytes)
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
    Ok(record.main)
}

#[test]
fn restart_budget_survives_repeated_supervisord_recovery() -> Result<(), SupervisorError> {
    let temp = tempfile::tempdir()?;
    let root = HeptaFleetRoot::parse(temp.path().join("fleet"))
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
    let registry = FleetRegistry::initialize(root.clone())?;
    let workspace = temp.path().join("workspace");
    std::fs::create_dir(&workspace)?;
    let agent_id =
        AgentId::parse(AGENT_ID).map_err(|error| SupervisorError::Invalid(error.to_string()))?;
    registry.register(AgentManifest::new(
        agent_id.clone(),
        WorkspaceBinding::new(workspace.canonicalize()?, &root)?,
        ResourceBudget::local_default(),
    )?)?;
    let run_root = registry
        .load()?
        .agent(&agent_id)
        .expect("registered agent")
        .layout
        .run_root()
        .to_path_buf();

    let release_id = ReleaseId::parse("restart-budget-release")?;
    let release_source = temp.path().join("restart-budget-release");
    std::fs::write(&release_source, b"#!/bin/sh\nexit 0\n")?;
    registry.install_release(release_id.clone(), &release_source, Vec::new())?;
    registry.allow_release(&agent_id, &release_id)?;
    let release = AgentRelease::try_from(registry.resolve_release(&agent_id, &release_id)?)?;

    let control = FakeControl::default();
    let mut now = Instant::now();
    let (mut supervisor, recovered) =
        Supervisor::recover(registry.clone(), control.driver(), config(), now)?;
    assert_eq!(recovered, TickReport::default());
    supervisor.start_release(&agent_id, release, now)?;
    control.healthy(&agent_id);
    assert_eq!(supervisor.tick(now), TickReport::default());

    // Consume attempt 1, then let that replacement become healthy.
    now += Duration::from_millis(1);
    control.crash(&agent_id);
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert_eq!(
        persisted_restart_budget(&run_root)?,
        RestartBudgetProjection {
            attempts: 1,
            pending: true,
        }
    );
    assert_eq!(control.spawn_count(&agent_id), 1);
    assert_eq!(
        supervisor.tick(now + Duration::from_millis(249)),
        TickReport::default()
    );
    assert_eq!(control.spawn_count(&agent_id), 1);
    now += Duration::from_millis(250);
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert_eq!(control.spawn_count(&agent_id), 2);
    control.healthy(&agent_id);
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert_eq!(
        persisted_restart_budget(&run_root)?,
        RestartBudgetProjection {
            attempts: 1,
            pending: false,
        }
    );
    drop(supervisor);

    // Recover supervisord around the same live child. The next failure must
    // consume attempt 2 and retain the 500 ms delay instead of resetting to 1.
    let (mut supervisor, recovered) =
        Supervisor::recover(registry.clone(), control.driver(), config(), now)?;
    assert_eq!(recovered, TickReport::default());
    let snapshot = supervisor.snapshot(&agent_id).expect("snapshot");
    assert_eq!(
        (
            snapshot.active,
            snapshot.restart_attempt(),
            snapshot.restart_pending()
        ),
        (true, 1, false)
    );
    assert_eq!(
        persisted_restart_budget(&run_root)?,
        RestartBudgetProjection {
            attempts: 1,
            pending: false,
        }
    );
    now += Duration::from_millis(1);
    control.crash(&agent_id);
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert_eq!(
        persisted_restart_budget(&run_root)?,
        RestartBudgetProjection {
            attempts: 2,
            pending: true,
        }
    );
    let queued = supervisor.snapshot(&agent_id).expect("queued snapshot");
    assert!(!queued.active);
    assert_eq!(
        queued
            .events
            .iter()
            .filter(|event| matches!(
                event.kind,
                SupervisorEventKind::AutomaticRestartQueued { attempt: 2 }
            ))
            .count(),
        1
    );
    assert!(
        queued
            .events
            .iter()
            .any(|event| matches!(&event.kind, SupervisorEventKind::RestartQueued))
    );
    assert_eq!(
        supervisor.tick(now + Duration::from_millis(499)),
        TickReport::default()
    );
    assert_eq!(control.spawn_count(&agent_id), 2);
    now += Duration::from_millis(500);
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert_eq!(control.spawn_count(&agent_id), 3);
    control.healthy(&agent_id);
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert_eq!(
        persisted_restart_budget(&run_root)?,
        RestartBudgetProjection {
            attempts: 2,
            pending: false,
        }
    );
    drop(supervisor);

    // Repeat once more: the recovered counter must advance to attempt 3.
    let (mut supervisor, recovered) =
        Supervisor::recover(registry.clone(), control.driver(), config(), now)?;
    assert_eq!(recovered, TickReport::default());
    let snapshot = supervisor.snapshot(&agent_id).expect("snapshot");
    assert_eq!(
        (
            snapshot.active,
            snapshot.restart_attempt(),
            snapshot.restart_pending()
        ),
        (true, 2, false)
    );
    assert_eq!(
        persisted_restart_budget(&run_root)?,
        RestartBudgetProjection {
            attempts: 2,
            pending: false,
        }
    );
    now += Duration::from_millis(1);
    control.crash(&agent_id);
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert_eq!(
        persisted_restart_budget(&run_root)?,
        RestartBudgetProjection {
            attempts: 3,
            pending: true,
        }
    );
    assert_eq!(
        supervisor
            .snapshot(&agent_id)
            .expect("queued snapshot")
            .events
            .iter()
            .filter(|event| matches!(
                event.kind,
                SupervisorEventKind::AutomaticRestartQueued { attempt: 3 }
            ))
            .count(),
        1
    );
    assert!(
        supervisor
            .snapshot(&agent_id)
            .expect("queued snapshot")
            .events
            .iter()
            .any(|event| matches!(&event.kind, SupervisorEventKind::RestartQueued))
    );
    assert_eq!(
        supervisor.tick(now + Duration::from_millis(999)),
        TickReport::default()
    );
    assert_eq!(control.spawn_count(&agent_id), 3);
    now += Duration::from_secs(1);
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert_eq!(control.spawn_count(&agent_id), 4);
    control.healthy(&agent_id);
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert_eq!(
        persisted_restart_budget(&run_root)?,
        RestartBudgetProjection {
            attempts: 3,
            pending: false,
        }
    );
    drop(supervisor);

    // A fourth crash after yet another supervisord recovery is budget
    // exhaustion, not a fresh attempt 1. This is an observable fault, not a
    // successful tick, and must retain the exact agent and error identity.
    let (mut supervisor, recovered) =
        Supervisor::recover(registry.clone(), control.driver(), config(), now)?;
    assert_eq!(recovered, TickReport::default());
    let snapshot = supervisor.snapshot(&agent_id).expect("snapshot");
    assert_eq!(
        (
            snapshot.active,
            snapshot.restart_attempt(),
            snapshot.restart_pending()
        ),
        (true, 3, false)
    );
    assert_eq!(
        persisted_restart_budget(&run_root)?,
        RestartBudgetProjection {
            attempts: 3,
            pending: false,
        }
    );
    now += Duration::from_millis(1);
    control.crash(&agent_id);
    let budget_fault = SupervisorError::RestartBudgetExhausted(agent_id.clone()).to_string();
    assert_eq!(
        supervisor.tick(now),
        TickReport {
            faults: vec![AgentFault {
                agent_id: agent_id.clone(),
                message: budget_fault.clone(),
            }],
        }
    );
    let snapshot = supervisor.snapshot(&agent_id).expect("snapshot");
    assert!(!snapshot.active);
    assert!(snapshot.events.iter().any(|event| matches!(
        &event.kind, SupervisorEventKind::DriverFault(message) if message == &budget_fault
    )));
    assert_eq!(
        snapshot
            .events
            .iter()
            .filter(|event| matches!(
                event.kind,
                SupervisorEventKind::AutomaticRestartBudgetExhausted { attempts: 3 }
            ))
            .count(),
        1
    );
    assert_eq!(
        persisted_restart_budget(&run_root)?,
        RestartBudgetProjection {
            attempts: 3,
            pending: false,
        }
    );
    assert_eq!(control.spawn_count(&agent_id), 4);

    assert_eq!(
        supervisor.tick(now + Duration::from_secs(10)),
        TickReport::default()
    );
    assert_eq!(control.spawn_count(&agent_id), 4);

    // Recovery must not leave a retry queued after budget exhaustion.
    assert_eq!(
        supervisor.tick(now + Duration::from_secs(30)),
        TickReport::default()
    );
    assert_eq!(control.spawn_count(&agent_id), 4);
    assert!(!supervisor.snapshot(&agent_id).expect("snapshot").active);

    let run_root = registry
        .load()?
        .agents
        .get(&agent_id)
        .expect("registered agent")
        .layout
        .run_root()
        .to_path_buf();
    let journal_path = run_root.join("supervisor-restart-budget.json");
    let exhausted_bytes = std::fs::read(&journal_path)?;
    let record: serde_json::Value =
        serde_json::from_slice(&exhausted_bytes).expect("restart record");
    assert_eq!(record["schema_version"], 2);
    assert_eq!(record["main"]["attempts"], 3);
    assert_eq!(record["main"]["pending"], false);

    // A fresh supervisor must not reset the durable exhausted budget.
    // Stay within the real wall-clock budget window; Instant only schedules ticks.
    drop(supervisor);
    now += Duration::from_secs(30);
    for offset in [0, 2] {
        let recovered_at = now + Duration::from_secs(offset);
        let (mut reopened, report) =
            Supervisor::recover(registry.clone(), control.driver(), config(), recovered_at)?;
        assert_eq!(report, TickReport::default());
        assert!(!reopened.snapshot(&agent_id).expect("snapshot").active);
        assert_eq!(std::fs::read(&journal_path)?, exhausted_bytes);
        assert!(matches!(
            reopened.restart(&agent_id, recovered_at),
            Err(SupervisorError::RestartBudgetExhausted(ref actual)) if actual == &agent_id
        ));
        assert_eq!(std::fs::read(&journal_path)?, exhausted_bytes);
        assert_eq!(
            reopened.tick(recovered_at + Duration::from_secs(1)),
            TickReport::default()
        );
        assert_eq!(control.spawn_count(&agent_id), 4);
    }
    Ok(())
}

struct LineageFixture {
    _temp: tempfile::TempDir,
    registry: FleetRegistry,
    agent_id: AgentId,
    run_root: PathBuf,
    release: AgentRelease,
    control: FakeControl,
}

impl LineageFixture {
    fn new() -> Result<Self, SupervisorError> {
        let temp = tempfile::tempdir()?;
        let root = HeptaFleetRoot::parse(temp.path().join("fleet"))
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        let registry = FleetRegistry::initialize(root.clone())?;
        let workspace = temp.path().join("workspace");
        std::fs::create_dir(&workspace)?;
        let agent_id = AgentId::parse(AGENT_ID)
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        registry.register(AgentManifest::new(
            agent_id.clone(),
            WorkspaceBinding::new(workspace.canonicalize()?, &root)?,
            ResourceBudget::local_default(),
        )?)?;
        let run_root = registry
            .load()?
            .agent(&agent_id)
            .expect("registered agent")
            .layout
            .run_root()
            .to_path_buf();
        let release_id = ReleaseId::parse("lineage-recovery-release")?;
        let release_source = temp.path().join("lineage-recovery-release");
        std::fs::write(&release_source, b"#!/bin/sh\nexit 0\n")?;
        registry.install_release(release_id.clone(), &release_source, Vec::new())?;
        registry.allow_release(&agent_id, &release_id)?;
        let release = AgentRelease::try_from(registry.resolve_release(&agent_id, &release_id)?)?;
        Ok(Self {
            _temp: temp,
            registry,
            agent_id,
            run_root,
            release,
            control: FakeControl::default(),
        })
    }
}

#[test]
fn recovered_live_predecessor_cannot_complete_its_queued_replacement() -> Result<(), SupervisorError>
{
    let fixture = LineageFixture::new()?;
    let agent = &fixture.agent_id;
    let control = &fixture.control;
    let now = Instant::now();
    let (mut supervisor, report) =
        Supervisor::recover(fixture.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    supervisor.start_release(agent, fixture.release.clone(), now)?;
    control.healthy(agent);
    assert_eq!(supervisor.tick(now), TickReport::default());
    let predecessor = supervisor
        .snapshot(agent)
        .expect("predecessor")
        .process_system_id;
    supervisor.restart(agent, now)?;
    let budget_path = fixture.run_root.join("supervisor-restart-budget.json");
    let lineage_path = fixture.run_root.join("supervisor-restart-lineage.json");
    let pending_budget = std::fs::read(&budget_path)?;
    let predecessor_lineage = std::fs::read(&lineage_path)?;
    drop(supervisor);

    let (mut recovered, report) =
        Supervisor::recover(fixture.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    let snapshot = recovered.snapshot(agent).expect("recovered predecessor");
    assert_eq!(
        (
            snapshot.active,
            snapshot.restart_pending(),
            snapshot.restart_attempt(),
            snapshot.process_system_id
        ),
        (true, true, 1, predecessor),
    );
    assert_eq!(
        recovered.tick(now + Duration::from_millis(/*millis*/ 249)),
        TickReport::default(),
    );
    assert_eq!(control.spawn_count(agent), 1);
    assert_eq!(std::fs::read(&budget_path)?, pending_budget);
    assert_eq!(std::fs::read(&lineage_path)?, predecessor_lineage);

    control.crash(agent);
    let eligible = now + Duration::from_secs(/*secs*/ 10);
    assert_eq!(recovered.tick(eligible), TickReport::default());
    assert_eq!(control.spawn_count(agent), 2);
    assert_ne!(
        recovered
            .snapshot(agent)
            .expect("replacement")
            .process_system_id,
        predecessor,
    );
    assert_eq!(
        persisted_restart_budget(&fixture.run_root)?,
        RestartBudgetProjection {
            attempts: 1,
            pending: true
        },
    );
    control.healthy(agent);
    assert_eq!(recovered.tick(eligible), TickReport::default());
    assert_eq!(
        persisted_restart_budget(&fixture.run_root)?,
        RestartBudgetProjection {
            attempts: 1,
            pending: false
        },
    );
    Ok(())
}

#[test]
fn recovered_exact_replacement_waits_for_health_without_spawning_again()
-> Result<(), SupervisorError> {
    let fixture = LineageFixture::new()?;
    let agent = &fixture.agent_id;
    let control = &fixture.control;
    let now = Instant::now();
    let (mut supervisor, report) =
        Supervisor::recover(fixture.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    supervisor.start_release(agent, fixture.release.clone(), now)?;
    control.healthy(agent);
    assert_eq!(supervisor.tick(now), TickReport::default());
    control.crash(agent);
    assert_eq!(supervisor.tick(now), TickReport::default());
    let eligible = now + Duration::from_secs(/*secs*/ 1);
    assert_eq!(supervisor.tick(eligible), TickReport::default());
    assert_eq!(control.spawn_count(agent), 2);
    let replacement = supervisor
        .snapshot(agent)
        .expect("replacement")
        .process_system_id;
    let budget_path = fixture.run_root.join("supervisor-restart-budget.json");
    let pending_bytes = std::fs::read(&budget_path)?;
    drop(supervisor);

    let (mut recovered, report) = Supervisor::recover(
        fixture.registry.clone(),
        control.driver(),
        config(),
        eligible,
    )?;
    assert_eq!(report, TickReport::default());
    let snapshot = recovered.snapshot(agent).expect("adopted replacement");
    assert_eq!(
        (
            snapshot.active,
            snapshot.restart_pending(),
            snapshot.restart_attempt(),
            snapshot.process_system_id
        ),
        (true, false, 1, replacement),
    );
    assert_eq!(recovered.tick(eligible), TickReport::default());
    assert_eq!(control.spawn_count(agent), 2);
    assert_eq!(std::fs::read(&budget_path)?, pending_bytes);
    control.healthy(agent);
    assert_eq!(recovered.tick(eligible), TickReport::default());
    assert_eq!(
        persisted_restart_budget(&fixture.run_root)?,
        RestartBudgetProjection {
            attempts: 1,
            pending: false
        },
    );
    control.crash(agent);
    assert_eq!(recovered.tick(eligible), TickReport::default());
    assert_eq!(control.spawn_count(agent), 2);
    assert_eq!(
        persisted_restart_budget(&fixture.run_root)?,
        RestartBudgetProjection {
            attempts: 2,
            pending: true
        },
    );
    Ok(())
}

#[test]
fn an_exact_replacement_exit_before_health_consumes_its_original_attempt()
-> Result<(), SupervisorError> {
    let fixture = LineageFixture::new()?;
    let agent = &fixture.agent_id;
    let control = &fixture.control;
    let now = Instant::now();
    let (mut supervisor, report) =
        Supervisor::recover(fixture.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    supervisor.start_release(agent, fixture.release.clone(), now)?;
    control.healthy(agent);
    assert_eq!(supervisor.tick(now), TickReport::default());
    control.crash(agent);
    assert_eq!(supervisor.tick(now), TickReport::default());
    let eligible = now + Duration::from_secs(/*secs*/ 1);
    assert_eq!(supervisor.tick(eligible), TickReport::default());
    assert_eq!(control.spawn_count(agent), 2);
    control.crash(agent);
    assert_eq!(supervisor.tick(eligible), TickReport::default());
    assert!(
        !supervisor
            .snapshot(agent)
            .expect("exited replacement")
            .active
    );
    assert_eq!(
        persisted_restart_budget(&fixture.run_root)?,
        RestartBudgetProjection {
            attempts: 1,
            pending: false
        },
    );
    let budget_path = fixture.run_root.join("supervisor-restart-budget.json");
    let consumed_bytes = std::fs::read(&budget_path)?;
    drop(supervisor);

    let (mut recovered, report) = Supervisor::recover(
        fixture.registry.clone(),
        control.driver(),
        config(),
        eligible,
    )?;
    assert_eq!(report, TickReport::default());
    let snapshot = recovered.snapshot(agent).expect("consumed restart");
    assert_eq!(
        (
            snapshot.active,
            snapshot.restart_pending(),
            snapshot.restart_attempt()
        ),
        (false, false, 1),
    );
    assert_eq!(
        recovered.tick(eligible + Duration::from_secs(/*secs*/ 10)),
        TickReport::default(),
    );
    assert_eq!(control.spawn_count(agent), 2);
    assert_eq!(std::fs::read(&budget_path)?, consumed_bytes);
    Ok(())
}

#[test]
fn corrupt_lineage_reports_a_fault_without_losing_the_exact_live_owner()
-> Result<(), SupervisorError> {
    let fixture = LineageFixture::new()?;
    let agent = &fixture.agent_id;
    let control = &fixture.control;
    let now = Instant::now();
    let (mut supervisor, report) =
        Supervisor::recover(fixture.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    supervisor.start_release(agent, fixture.release.clone(), now)?;
    control.healthy(agent);
    assert_eq!(supervisor.tick(now), TickReport::default());
    supervisor.restart(agent, now)?;
    let owner = supervisor
        .snapshot(agent)
        .expect("original owner")
        .process_system_id;
    let lineage_path = fixture.run_root.join("supervisor-restart-lineage.json");
    let corrupt = b"{not valid lineage";
    std::fs::write(&lineage_path, corrupt)?;
    drop(supervisor);

    let (mut recovered, report) =
        Supervisor::recover(fixture.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(report.faults[0].agent_id, *agent);
    assert!(!report.faults[0].message.is_empty());
    let snapshot = recovered.snapshot(agent).expect("retained owner");
    assert_eq!(
        (
            snapshot.active,
            snapshot.healthy,
            snapshot.restart_pending(),
            snapshot.process_system_id
        ),
        (true, false, false, owner),
    );
    assert!(snapshot.events.iter().any(|event| matches!(
        &event.kind,
        SupervisorEventKind::DriverFault(message) if message == &report.faults[0].message
    )));
    assert_eq!(std::fs::read(&lineage_path)?, corrupt);
    assert_eq!(
        recovered.tick(now + Duration::from_secs(/*secs*/ 1)),
        TickReport::default(),
    );
    assert_eq!(control.spawn_count(agent), 1);
    assert!(recovered.snapshot(agent).expect("still owned").active);
    assert_eq!(std::fs::read(&lineage_path)?, corrupt);
    Ok(())
}
