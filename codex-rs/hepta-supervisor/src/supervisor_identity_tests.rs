use std::collections::BTreeMap;
use std::fs;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use super::Supervisor;
use crate::AdoptSpec;
use crate::Adoption;
use crate::AgentCommand;
use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::ProcessDriverError;
use crate::ProcessExit;
use crate::ProcessIdentity;
use crate::ProcessObservation;
use crate::ProcessState;
use crate::SpawnSpec;
use crate::SpawnedProcess;
use crate::SupervisorConfig;
use crate::SupervisorError;

#[derive(Clone, Default)]
struct Observed {
    spawns: Arc<AtomicU64>,
    polls: Arc<Mutex<BTreeMap<AgentId, usize>>>,
    kills: Arc<AtomicU64>,
}

struct Driver(Observed);

struct Process {
    agent_id: AgentId,
    observed: Observed,
    stopped: bool,
}

impl ProcessDriver for Driver {
    type Process = Process;

    fn spawn(&mut self, spec: &SpawnSpec) -> Result<SpawnedProcess<Process>, ProcessDriverError> {
        let number = self.0.spawns.fetch_add(1, Ordering::SeqCst) + 1;
        let identity = ProcessIdentity::new(number, format!("admitted-owner-{number}"))
            .map_err(|error| ProcessDriverError::new(error.to_string()))?;
        Ok(SpawnedProcess {
            identity,
            process: Process {
                agent_id: spec.agent_id.clone(),
                observed: self.0.clone(),
                stopped: false,
            },
        })
    }

    fn adopt(&mut self, _spec: &AdoptSpec) -> Result<Adoption<Process>, ProcessDriverError> {
        Ok(Adoption::Missing)
    }
}

impl ManagedProcess for Process {
    fn poll(&mut self, _max_logs: usize) -> Result<ProcessObservation, ProcessDriverError> {
        *self
            .observed
            .polls
            .lock()
            .expect("poll observations")
            .entry(self.agent_id.clone())
            .or_default() += 1;
        Ok(ProcessObservation {
            state: if self.stopped {
                ProcessState::Exited(ProcessExit {
                    success: false,
                    code: Some(137),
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
        Ok(())
    }

    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        self.stopped = true;
        Ok(())
    }

    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        self.observed.kills.fetch_add(1, Ordering::SeqCst);
        self.stopped = true;
        Ok(())
    }
}

fn config() -> SupervisorConfig {
    SupervisorConfig {
        health_timeout: Duration::from_secs(5),
        drain_timeout: Duration::from_secs(5),
        stop_grace: Duration::from_secs(1),
        event_capacity: 256,
        log_capacity: 16,
        max_log_bytes: 1_024,
        driver_poll_batch: 256,
        restart_max_attempts: 3,
        restart_window: Duration::from_secs(300),
        restart_backoff_base: Duration::from_millis(1),
    }
}

struct Fixture {
    temp: tempfile::TempDir,
    registry: FleetRegistry,
    first: AgentRecord,
    second: AgentRecord,
    observed: Observed,
    supervisor: Supervisor<Driver>,
    now: Instant,
}

impl Fixture {
    fn new() -> anyhow::Result<Self> {
        let temp = tempfile::tempdir()?;
        let root = HeptaFleetRoot::parse(temp.path().join("fleet"))?;
        let registry = FleetRegistry::initialize(root.clone())?;
        let mut records = Vec::new();
        for (identity, workspace) in [
            ("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12", "workspace-a"),
            ("019153a4-3088-7e03-a56a-9b1964f75dd3", "workspace-b"),
        ] {
            let path = temp.path().join(workspace);
            fs::create_dir(&path)?;
            records.push(registry.register(AgentManifest::new(
                AgentId::parse(identity)?,
                WorkspaceBinding::new(path.canonicalize()?, &root)?,
                ResourceBudget::local_default(),
            )?)?);
        }
        let observed = Observed::default();
        let now = Instant::now();
        let (supervisor, report) =
            Supervisor::recover(registry.clone(), Driver(observed.clone()), config(), now)?;
        assert!(report.faults.is_empty());
        Ok(Self {
            temp,
            registry,
            first: records.remove(0),
            second: records.remove(0),
            observed,
            supervisor,
            now,
        })
    }

    fn command(&self) -> anyhow::Result<AgentCommand> {
        Ok(AgentCommand::new(
            self.temp.path().join("owned-fixture-program"),
            Vec::new(),
        )?)
    }

    fn start_first(&mut self) -> anyhow::Result<()> {
        let command = self.command()?;
        self.supervisor
            .start(&self.first.manifest.agent_id, command, self.now)?;
        assert!(self.supervisor.tick(self.now).faults.is_empty());
        assert!(
            self.supervisor
                .snapshot(&self.first.manifest.agent_id)
                .expect("snapshot")
                .healthy
        );
        Ok(())
    }

    fn first_polls(&self) -> usize {
        self.observed
            .polls
            .lock()
            .expect("poll observations")
            .get(&self.first.manifest.agent_id)
            .copied()
            .unwrap_or_default()
    }
}

// Keep the fixture independent of an extra TOML dev dependency. JSON string
// quoting is valid TOML basic-string quoting for these generated UTF-8 paths.
fn write_manifest(record: &AgentRecord, manifest: &AgentManifest) -> anyhow::Result<()> {
    let agent_id = serde_json::to_string(manifest.agent_id.as_str())?;
    let workspace = serde_json::to_string(manifest.workspace.as_path())?;
    let resources = &manifest.resources;
    let contents = format!(
        "schema_version = {}\nagent_id = {agent_id}\n\n[workspace]\nroot = {workspace}\n\n[resources]\nmax_concurrent_turns = {}\nmemory_limit_mib = {}\nmax_tool_processes = {}\nturn_queue_capacity = {}\n",
        manifest.schema_version,
        resources.max_concurrent_turns,
        resources.memory_limit_mib,
        resources.max_tool_processes,
        resources.turn_queue_capacity,
    );
    fs::write(record.layout.agent_config(), contents)?;
    Ok(())
}

#[test]
fn current_owner_generation_is_read_fresh_without_caching_lifecycle() -> anyhow::Result<()> {
    let f = Fixture::new()?;
    let id = &f.first.manifest.agent_id;
    let changed = f.registry.compare_and_transition(
        id,
        /*expected_generation*/ 0,
        AgentLifecycle::Starting,
    )?;
    let current = f.supervisor.record(id)?;
    assert_eq!(current.lifecycle, changed);
    assert_eq!(current.manifest, f.first.manifest);
    assert_eq!(current.layout, f.first.layout);
    Ok(())
}

#[test]
fn valid_budget_and_workspace_drift_require_fresh_global_admission() -> anyhow::Result<()> {
    let f = Fixture::new()?;
    let mut changed = f.first.manifest.clone();
    changed.resources.max_concurrent_turns += 1;
    write_manifest(&f.first, &changed)?;
    assert!(f.registry.load().is_ok());
    assert!(f.supervisor.record(&changed.agent_id).is_err());
    assert!(
        f.supervisor
            .record_for_admission(&changed.agent_id)
            .is_err()
    );

    let (readmitted, report) = Supervisor::recover(
        f.registry.clone(),
        Driver(f.observed.clone()),
        config(),
        f.now,
    )?;
    assert!(report.faults.is_empty());
    assert_eq!(readmitted.record(&changed.agent_id)?.manifest, changed);

    let replacement = f.temp.path().join("replacement-workspace");
    fs::create_dir(&replacement)?;
    changed.workspace = WorkspaceBinding::new(
        replacement.canonicalize()?,
        f.registry.layout().fleet_root(),
    )?;
    write_manifest(&f.first, &changed)?;
    assert!(f.registry.load().is_ok());
    assert!(readmitted.record(&changed.agent_id).is_err());
    Ok(())
}

#[test]
fn running_owner_identity_drift_is_rejected_before_driver_poll() -> anyhow::Result<()> {
    let mut f = Fixture::new()?;
    f.start_first()?;
    let polls = f.first_polls();
    let mut changed = f.first.manifest.clone();
    changed.resources.turn_queue_capacity += 1;
    write_manifest(&f.first, &changed)?;
    assert!(f.registry.load().is_ok());
    let report = f.supervisor.tick(f.now + Duration::from_millis(1));
    assert!(
        report
            .faults
            .iter()
            .any(|fault| fault.agent_id == changed.agent_id)
    );
    assert_eq!(f.first_polls(), polls);
    let snapshot = f
        .supervisor
        .snapshot(&changed.agent_id)
        .expect("owned snapshot");
    assert!(snapshot.active);
    assert!(!snapshot.healthy);
    assert_eq!(f.observed.spawns.load(Ordering::SeqCst), 1);
    Ok(())
}

#[test]
fn corrupt_peer_does_not_block_healthy_owner_but_global_admission_still_rejects_it()
-> anyhow::Result<()> {
    let mut f = Fixture::new()?;
    f.start_first()?;
    let polls = f.first_polls();
    fs::write(f.second.layout.agent_config(), b"not a valid manifest")?;
    assert!(f.registry.load().is_err());
    assert!(
        f.supervisor
            .record_for_admission(&f.first.manifest.agent_id)
            .is_err()
    );
    assert!(f.supervisor.record(&f.first.manifest.agent_id).is_ok());
    let report = f.supervisor.tick(f.now + Duration::from_millis(1));
    assert!(
        !report
            .faults
            .iter()
            .any(|fault| fault.agent_id == f.first.manifest.agent_id)
    );
    assert_eq!(f.first_polls(), polls + 1);
    assert!(
        f.supervisor
            .snapshot(&f.first.manifest.agent_id)
            .expect("owned snapshot")
            .healthy
    );
    Ok(())
}

#[test]
fn new_main_spawn_retains_full_workspace_isolation_check() -> anyhow::Result<()> {
    let mut f = Fixture::new()?;
    let mut changed = f.second.manifest.clone();
    changed.workspace = f.first.manifest.workspace.clone();
    write_manifest(&f.second, &changed)?;
    assert!(f.registry.load().is_err());
    assert!(f.supervisor.record(&f.first.manifest.agent_id).is_ok());
    let command = f.command()?;
    assert!(
        f.supervisor
            .start(&f.first.manifest.agent_id, command, f.now)
            .is_err()
    );
    assert_eq!(f.observed.spawns.load(Ordering::SeqCst), 0);
    Ok(())
}

#[test]
fn newly_registered_agent_requires_a_new_globally_validated_constructor() -> anyhow::Result<()> {
    let mut f = Fixture::new()?;
    let id = AgentId::parse("019153a4-3088-7e03-a56a-000000000003")?;
    let workspace = f.temp.path().join("workspace-c");
    fs::create_dir(&workspace)?;
    f.registry.register(AgentManifest::new(
        id.clone(),
        WorkspaceBinding::new(workspace.canonicalize()?, f.registry.layout().fleet_root())?,
        ResourceBudget::local_default(),
    )?)?;
    assert!(matches!(
        f.supervisor.record(&id),
        Err(SupervisorError::UnknownAgent(_))
    ));
    let command = f.command()?;
    assert!(matches!(
        f.supervisor.start(&id, command, f.now),
        Err(SupervisorError::UnknownAgent(_))
    ));
    assert_eq!(f.observed.spawns.load(Ordering::SeqCst), 0);
    let (readmitted, report) = Supervisor::recover(
        f.registry.clone(),
        Driver(f.observed.clone()),
        config(),
        f.now,
    )?;
    assert!(report.faults.is_empty());
    assert_eq!(readmitted.record(&id)?.manifest.agent_id, id);
    Ok(())
}

#[test]
fn a_fresh_generation_still_fences_the_exact_running_owner() -> anyhow::Result<()> {
    let mut f = Fixture::new()?;
    f.start_first()?;
    let id = &f.first.manifest.agent_id;
    let current = f.registry.load_agent(id)?;
    let changed = f.registry.compare_and_transition(
        id,
        current.lifecycle.generation,
        AgentLifecycle::Draining,
    )?;
    f.supervisor.tick(f.now + Duration::from_millis(1));
    assert_eq!(f.observed.kills.load(Ordering::SeqCst), 1);
    assert!(!f.supervisor.snapshot(id).expect("snapshot").healthy);
    assert_eq!(f.registry.load_agent(id)?.lifecycle, changed);
    assert_eq!(f.observed.spawns.load(Ordering::SeqCst), 1);
    Ok(())
}
