//! Constructed exact-owner termination retries over real registry and lease files.

use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
use std::time::Instant;

use anyhow::Result;
use codex_hepta_contracts::AgentId;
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
use crate::SupervisorEventKind;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::read_lease;
use crate::lease::write_lease;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::RuntimePhase;

#[derive(Default)]
struct Calls {
    polls: usize,
    signals: usize,
    failed_kills: usize,
    drops: usize,
    exited: bool,
    pending_logs: bool,
}

struct Process(Arc<Mutex<Calls>>);

impl ManagedProcess for Process {
    fn poll(&mut self, _max_logs: usize) -> Result<ProcessObservation, ProcessDriverError> {
        let mut calls = self.0.lock().expect("calls");
        calls.polls += 1;
        let exit = ProcessExit {
            success: false,
            code: Some(17),
        };
        let state = if !calls.exited {
            ProcessState::Running {
                healthy: true,
                drained: false,
            }
        } else if calls.pending_logs {
            ProcessState::ExitedPendingLogs(exit)
        } else {
            ProcessState::Exited(exit)
        };
        Ok(ProcessObservation {
            state,
            logs: Vec::new(),
        })
    }

    fn request_drain(&mut self) -> Result<(), ProcessDriverError> {
        Err(ProcessDriverError::new("fenced owner must not drain"))
    }

    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        Err(ProcessDriverError::new(
            "fenced owner already requires termination",
        ))
    }

    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        let mut calls = self.0.lock().expect("calls");
        calls.signals += 1;
        if calls.failed_kills != 0 {
            calls.failed_kills -= 1;
            return Err(ProcessDriverError::new("constructed termination failure"));
        }
        Ok(())
    }
}

impl Drop for Process {
    fn drop(&mut self) {
        self.0.lock().expect("calls").drops += 1;
    }
}

struct Driver;

impl ProcessDriver for Driver {
    type Process = Process;

    fn spawn(&mut self, _spec: &SpawnSpec) -> Result<SpawnedProcess<Process>, ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected replacement spawn"))
    }

    fn adopt(&mut self, _spec: &AdoptSpec) -> Result<Adoption<Process>, ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected second adoption"))
    }
}

#[test]
fn fenced_termination_retries_failed_kill_without_admitting_health_or_respawning() -> Result<()> {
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
    let (mut supervisor, report) =
        Supervisor::recover(registry.clone(), Driver, config.clone(), now)?;
    assert!(report.faults.is_empty());
    let stopped = registry.load()?.agents[&agent].lifecycle.generation;
    let starting = registry.compare_and_transition(&agent, stopped, AgentLifecycle::Starting)?;
    let running =
        registry.compare_and_transition(&agent, starting.generation, AgentLifecycle::Running)?;
    let failed =
        registry.compare_and_transition(&agent, running.generation, AgentLifecycle::Failed)?;
    let lease = ProcessLease {
        schema_version: PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: agent.clone(),
        spawn_generation: starting.generation,
        release_id: ReleaseId::parse("unversioned")?,
        identity: ProcessIdentity::new(/*system_id*/ 42, "fenced-termination-test")?,
    };
    let records = registry.load()?;
    let run_root = records.agents[&agent].layout.run_root();
    write_lease(run_root, &lease)?;
    let calls = Arc::new(Mutex::new(Calls {
        failed_kills: 1,
        ..Calls::default()
    }));
    let limit = now + Duration::from_secs(2);
    let mut slot = AgentSlot::new(&config);
    slot.runtime = Some(AgentRuntime {
        process: Process(Arc::clone(&calls)),
        identity: lease.identity.clone(),
        spawn_generation: lease.spawn_generation,
        release_id: lease.release_id.clone(),
        generation: failed.generation,
        phase: RuntimePhase::Stopping { deadline: limit },
        healthy: true,
        fenced: true,

        #[cfg(unix)]
        pending_exit: None,
        #[cfg(unix)]
        pending_launch_ack: false,
    });

    supervisor.tick_slot(&agent, &mut slot, now)?;
    assert!(!slot.runtime.as_ref().expect("retained owner").healthy);
    assert_eq!(calls.lock().expect("calls").signals, 0);
    assert!(supervisor.tick_slot(&agent, &mut slot, limit).is_err());
    assert_eq!(calls.lock().expect("calls").signals, 1);
    let runtime = slot
        .runtime
        .as_ref()
        .expect("failed kill retains exact owner");
    assert!(!runtime.healthy);
    assert!(runtime.fenced);
    assert_eq!(runtime.identity, lease.identity);
    assert!(matches!(runtime.phase, RuntimePhase::Stopping { .. }));
    assert_eq!(read_lease(run_root)?, Some(lease.clone()));

    supervisor.tick_slot(&agent, &mut slot, limit)?;
    assert_eq!(calls.lock().expect("calls").signals, 2);
    assert!(matches!(
        slot.runtime
            .as_ref()
            .expect("accepted kill retains owner")
            .phase,
        RuntimePhase::Killing
    ));
    supervisor.tick_slot(&agent, &mut slot, limit)?;
    assert_eq!(calls.lock().expect("calls").signals, 2);
    assert!(!slot.runtime.as_ref().expect("live fenced owner").healthy);
    {
        let mut calls = calls.lock().expect("calls");
        calls.exited = true;
        calls.pending_logs = true;
    }
    supervisor.tick_slot(&agent, &mut slot, limit)?;
    assert!(slot.runtime.is_some());
    assert_eq!(read_lease(run_root)?, Some(lease));
    calls.lock().expect("calls").pending_logs = false;
    supervisor.tick_slot(&agent, &mut slot, limit)?;
    assert!(slot.runtime.is_none());
    assert!(slot.observed_exit.is_none());
    assert!(!slot.restart_pending);
    assert!(read_lease(run_root)?.is_none());
    assert_eq!(registry.load()?.agents[&agent].lifecycle, failed);
    assert_eq!(
        slot.events
            .items
            .iter()
            .filter(|event| { matches!(event.kind, SupervisorEventKind::KillRequested) })
            .count(),
        1
    );
    assert_eq!(
        slot.events
            .items
            .iter()
            .filter(|event| { matches!(event.kind, SupervisorEventKind::Exited(_)) })
            .count(),
        1
    );
    let calls = calls.lock().expect("calls");
    assert_eq!((calls.polls, calls.signals, calls.drops), (6, 2, 1));
    Ok(())
}
