//! Constructed daemon-loss cuts over real files with an exact fake process owner.
use super::TestFleet;
use super::command;
use super::config;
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
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::read_lease;
use crate::lease::remove_lease;
use crate::lease::write_lease;
use crate::legacy_process_exit_witness::ExitCleanup;
use crate::legacy_process_exit_witness::ProcessExitObservationKind;
use crate::legacy_process_exit_witness::ProcessExitWitnessPhase;
use crate::legacy_process_exit_witness::{self as witness};
use crate::runtime::AgentSlot;
use anyhow::Result;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_fleet::ReleaseId;
use pretty_assertions::assert_eq;
use std::io::ErrorKind;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
use std::time::Instant;
#[derive(Default)]
struct State {
    identity: Option<ProcessIdentity>,
    spawns: usize,
    adopts: usize,
    polls: usize,
    kills: usize,
    exited: bool,
    reject: bool,
    first_kill_fails: bool,
    spawn_error_before_owner: bool,
    spawn_error_after_owner: bool,
}
struct Process(Arc<Mutex<State>>);
struct Driver(Arc<Mutex<State>>);
impl ManagedProcess for Process {
    fn poll(&mut self, _max_logs: usize) -> Result<ProcessObservation, ProcessDriverError> {
        let mut state = self.0.lock().expect("process state");
        state.polls += 1;
        Ok(ProcessObservation {
            state: if state.exited {
                ProcessState::Exited(ProcessExit {
                    success: false,
                    code: Some(17),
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
        Err(ProcessDriverError::new("unexpected drain"))
    }
    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected stop"))
    }
    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        let mut state = self.0.lock().expect("process state");
        state.kills += 1;
        if state.first_kill_fails && state.kills == 1 {
            return Err(ProcessDriverError::new("first signal failed"));
        }
        Ok(())
    }
}
impl ProcessDriver for Driver {
    type Process = Process;
    fn spawn(&mut self, spec: &SpawnSpec) -> Result<SpawnedProcess<Process>, ProcessDriverError> {
        let identity =
            ProcessIdentity::new(/*system_id*/ 42, format!("owner-{}", spec.generation))
                .expect("fixed valid identity");
        let mut state = self.0.lock().expect("process state");
        state.spawns += 1;
        if state.spawn_error_before_owner {
            state.spawn_error_before_owner = false;
            return Err(ProcessDriverError::before_process_creation(
                "definite pre-owner failure",
            ));
        }
        state.identity = Some(identity.clone());
        state.exited = false;
        if state.spawn_error_after_owner {
            return Err(ProcessDriverError::new(
                "initialization failed after creating child",
            ));
        }
        Ok(SpawnedProcess {
            identity,
            process: Process(Arc::clone(&self.0)),
        })
    }
    fn adopt(&mut self, spec: &AdoptSpec) -> Result<Adoption<Process>, ProcessDriverError> {
        let mut state = self.0.lock().expect("process state");
        state.adopts += 1;
        if state.reject || state.identity.as_ref() != Some(&spec.identity) {
            Ok(Adoption::Rejected)
        } else if state.exited {
            Ok(Adoption::Missing)
        } else {
            Ok(Adoption::Adopted(Process(Arc::clone(&self.0))))
        }
    }
}
fn prepared(fleet: &TestFleet) -> Result<(AgentRecord, ProcessLease)> {
    let record = fleet.registry.load()?.agents[&fleet.first].clone();
    let starting = fleet.registry.compare_and_transition(
        &fleet.first,
        record.lifecycle.generation,
        AgentLifecycle::Starting,
    )?;
    let lease = ProcessLease {
        schema_version: PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: fleet.first.clone(),
        spawn_generation: starting.generation,
        release_id: ReleaseId::parse("unversioned")?,
        identity: ProcessIdentity::new(/*system_id*/ 42, "recovered-owner")?,
    };
    witness::prepare(
        record.layout.run_root(),
        &lease.agent_id,
        lease.spawn_generation,
        &lease.release_id,
    )?;
    Ok((fleet.registry.load()?.agents[&fleet.first].clone(), lease))
}

#[test]
fn prepared_launch_and_vanished_published_lease_never_become_false_absence() -> Result<()> {
    for published in [false, true] {
        let fleet = TestFleet::new()?;
        let (record, lease) = prepared(&fleet)?;
        let root = record.layout.run_root();
        if published {
            witness::bind_owner(root, &lease)?;
            write_lease(root, &lease)?;
            witness::mark_lease_published(root, &lease)?;
            remove_lease(root, &lease)?;
        }
        let path = root.join(witness::PROCESS_EXIT_WITNESS_FILE);
        let bytes = std::fs::read(&path)?;
        let state = Arc::new(Mutex::new(State::default()));
        let now = Instant::now();
        let (mut supervisor, report) = Supervisor::recover(
            fleet.registry.clone(),
            Driver(Arc::clone(&state)),
            config(),
            now,
        )?;
        assert_eq!(report.faults.len(), 1);
        assert!(supervisor.start(&fleet.first, command()?, now).is_err());
        assert_eq!(std::fs::read(path)?, bytes);
        assert_eq!(
            fleet.registry.load()?.agents[&fleet.first].lifecycle,
            record.lifecycle
        );
        let state = state.lock().expect("process state");
        assert_eq!((state.spawns, state.adopts, state.kills), (0, 0, 0));
    }
    Ok(())
}
#[test]
fn unpublished_owner_is_adopted_and_retained_until_exact_exit() -> Result<()> {
    let fleet = TestFleet::new()?;
    let (record, lease) = prepared(&fleet)?;
    let root = record.layout.run_root();
    witness::bind_owner(root, &lease)?;
    let state = Arc::new(Mutex::new(State {
        identity: Some(lease.identity),
        first_kill_fails: true,
        ..State::default()
    }));
    let now = Instant::now();
    let (mut supervisor, report) = Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        config(),
        now,
    )?;
    assert_eq!(report.faults.len(), 1);
    assert!(
        supervisor
            .snapshot(&fleet.first)
            .expect("retained owner")
            .active
    );
    assert!(
        !supervisor
            .snapshot(&fleet.first)
            .expect("fenced owner")
            .healthy
    );
    assert!(supervisor.start(&fleet.first, command()?, now).is_err());
    assert!(supervisor.tick(now).faults.is_empty());
    assert!(
        supervisor
            .snapshot(&fleet.first)
            .expect("still owns signalled child")
            .active
    );
    assert_eq!(state.lock().expect("process state").kills, 2);
    state.lock().expect("process state").exited = true;
    assert!(supervisor.tick(now).faults.is_empty());
    assert!(
        !supervisor
            .snapshot(&fleet.first)
            .expect("retired owner")
            .active
    );
    assert_eq!(
        witness::read(root)?.expect("completed witness").phase,
        ProcessExitWitnessPhase::Completed
    );
    assert_eq!(
        fleet.registry.load()?.agents[&fleet.first]
            .lifecycle
            .lifecycle,
        AgentLifecycle::Failed
    );
    assert!(crate::restart_journal::read_main_restart_budget(root)?.is_none());
    let state = state.lock().expect("process state");
    assert_eq!(
        (state.spawns, state.adopts, state.polls, state.kills),
        (0, 1, 2, 2)
    );
    Ok(())
}

#[test]
fn rejected_unpublished_identity_preserves_its_lease_witness() -> Result<()> {
    let fleet = TestFleet::new()?;
    let (record, lease) = prepared(&fleet)?;
    let root = record.layout.run_root();
    witness::bind_owner(root, &lease)?;
    let path = root.join(witness::PROCESS_EXIT_WITNESS_FILE);
    let bytes = std::fs::read(&path)?;
    let state = Arc::new(Mutex::new(State {
        reject: true,
        ..State::default()
    }));
    let (supervisor, report) = Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        config(),
        Instant::now(),
    )?;
    assert_eq!(report.faults.len(), 1);
    assert!(
        !supervisor
            .snapshot(&fleet.first)
            .expect("rejected owner")
            .active
    );
    assert_eq!(std::fs::read(path)?, bytes);
    assert_eq!(state.lock().expect("process state").kills, 0);
    Ok(())
}
#[cfg(unix)]
#[test]
fn daemon_recovery_replays_exit_after_unlink_without_another_poll_or_signal() -> Result<()> {
    let fleet = TestFleet::new()?;
    let state = Arc::new(Mutex::new(State::default()));
    let now = Instant::now();
    let config = config();
    let (mut supervisor, report) = Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        config.clone(),
        now,
    )?;
    assert!(report.faults.is_empty());
    let mut slot = AgentSlot::new(&config);
    // Materialize an actual legacy launch with its original durable record and
    // the returned process handle; new starts continue to use modern witnesses.
    let (record, mut lease) = prepared(&fleet)?;
    let command = command()?;
    let spawned = supervisor.driver.spawn(&SpawnSpec {
        agent_id: fleet.first.clone(),
        generation: record.lifecycle.generation,
        fleet_root: fleet.registry.layout().fleet_root().as_path().to_path_buf(),
        workspace: record.manifest.workspace.as_path().to_path_buf(),
        home_root: record.layout.home_root().to_path_buf(),
        run_root: record.layout.run_root().to_path_buf(),
        control_socket: record.layout.agentd_control_socket().to_path_buf(),
        logs_root: record.layout.logs_root().to_path_buf(),
        command: command.clone(),
    })?;
    lease.identity = spawned.identity.clone();
    witness::bind_owner(record.layout.run_root(), &lease)?;
    write_lease(record.layout.run_root(), &lease)?;
    witness::mark_lease_published(record.layout.run_root(), &lease)?;
    slot.last_command = Some(command.clone());
    slot.active_release = Some(crate::AgentRelease::unversioned(command)?);
    slot.exit_lease_removal = Some(crate::lease::ProcessLeaseRemoval::new(
        record.layout.run_root(),
        &lease,
    ));
    slot.runtime = Some(crate::runtime::AgentRuntime {
        process: spawned.process,
        identity: spawned.identity,
        spawn_generation: lease.spawn_generation,
        release_id: lease.release_id,
        generation: record.lifecycle.generation,
        phase: crate::runtime::RuntimePhase::AwaitingHealth {
            deadline: now + config.health_timeout,
        },
        healthy: false,
        fenced: false,
        pending_exit: None,
        pending_launch_ack: false,
    });
    state.lock().expect("process state").exited = true;
    assert!(
        crate::durability::with_qualification_fault(
            "process_lease.directory_sync",
            ErrorKind::StorageFull,
            || supervisor.tick_slot(
                &fleet.first,
                &mut slot,
                now,
                #[cfg(unix)]
                &crate::process_launch_settlement::TickLaunchFleet::new(),
            )
        )
        .is_err()
    );
    let record = fleet.registry.load()?.agents[&fleet.first].clone();
    let root = record.layout.run_root();
    assert!(read_lease(root)?.is_none());
    let observed = witness::read(root)?.expect("durable observed exit");
    assert_eq!(observed.phase, ProcessExitWitnessPhase::ExitObserved);
    drop(slot);
    drop(supervisor);
    let (_, report) = Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        config,
        now,
    )?;
    assert!(report.faults.is_empty());
    let completed = witness::read(root)?.expect("completed witness");
    assert_eq!(completed.phase, ProcessExitWitnessPhase::Completed);
    assert_eq!(
        (completed.exit(), completed.cleanup),
        (observed.exit(), observed.cleanup)
    );
    assert_eq!(
        fleet.registry.load()?.agents[&fleet.first]
            .lifecycle
            .lifecycle,
        AgentLifecycle::Failed
    );
    let state = state.lock().expect("process state");
    assert_eq!(
        (state.spawns, state.adopts, state.polls, state.kills),
        (1, 0, 1, 0)
    );
    Ok(())
}

#[test]
fn stale_exit_cleanup_cannot_mutate_a_later_lifecycle_or_remove_its_lease() -> Result<()> {
    let fleet = TestFleet::new()?;
    let (record, lease) = prepared(&fleet)?;
    let root = record.layout.run_root();
    witness::bind_owner(root, &lease)?;
    write_lease(root, &lease)?;
    witness::mark_lease_published(root, &lease)?;
    witness::observe(
        root,
        &lease,
        ProcessExitObservationKind::PolledExit,
        ProcessExit {
            success: false,
            code: Some(17),
        },
        ExitCleanup {
            generation: record.lifecycle.generation,
            lifecycle: Some(AgentLifecycle::Failed),
        },
    )?;
    fleet.registry.compare_and_transition(
        &fleet.first,
        record.lifecycle.generation,
        AgentLifecycle::Stopped,
    )?;
    let before = fleet.registry.load()?.agents[&fleet.first]
        .lifecycle
        .clone();
    let state = Arc::new(Mutex::new(State::default()));
    let (_, report) = Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        config(),
        Instant::now(),
    )?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(
        fleet.registry.load()?.agents[&fleet.first].lifecycle,
        before
    );
    assert_eq!(read_lease(root)?, Some(lease));
    assert_eq!(
        witness::read(root)?.expect("unresolved witness").phase,
        ProcessExitWitnessPhase::ExitObserved
    );
    assert_eq!(state.lock().expect("process state").adopts, 0);
    Ok(())
}
#[test]
fn failed_replacement_publication_consumes_one_canonical_attempt_without_retry_loop() -> Result<()>
{
    let fleet = TestFleet::new()?;
    let state = Arc::new(Mutex::new(State::default()));
    let now = Instant::now();
    let config = config();
    let (mut supervisor, report) = Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        config.clone(),
        now,
    )?;
    assert!(report.faults.is_empty());
    let mut slot = AgentSlot::new(&config);
    supervisor.start_slot(&fleet.first, &mut slot, command()?, now)?;
    supervisor.tick_slot(
        &fleet.first,
        &mut slot,
        now,
        #[cfg(unix)]
        &crate::process_launch_settlement::TickLaunchFleet::new(),
    )?;
    state.lock().expect("process state").exited = true;
    supervisor.tick_slot(
        &fleet.first,
        &mut slot,
        now,
        #[cfg(unix)]
        &crate::process_launch_settlement::TickLaunchFleet::new(),
    )?;
    assert!(slot.restart_pending);
    let eligible = now + Duration::from_secs(/*secs*/ 1);
    assert!(
        crate::durability::with_qualification_fault(
            "process_lease.file_write",
            ErrorKind::StorageFull,
            || supervisor.tick_slot(
                &fleet.first,
                &mut slot,
                eligible,
                #[cfg(unix)]
                &crate::process_launch_settlement::TickLaunchFleet::new(),
            )
        )
        .is_err()
    );
    assert!(slot.runtime.is_some());
    assert!(!slot.restart_pending);
    let record = fleet.registry.load()?.agents[&fleet.first].clone();
    let root = record.layout.run_root();
    let budget = crate::restart_journal::read_main_restart_budget(root)?.expect("consumed attempt");
    assert_eq!((budget.attempts, budget.pending), (1, false));
    state.lock().expect("process state").exited = true;
    supervisor.tick_slot(
        &fleet.first,
        &mut slot,
        eligible,
        #[cfg(unix)]
        &crate::process_launch_settlement::TickLaunchFleet::new(),
    )?;
    supervisor.tick_slot(
        &fleet.first,
        &mut slot,
        eligible + Duration::from_secs(/*secs*/ 1),
        #[cfg(unix)]
        &crate::process_launch_settlement::TickLaunchFleet::new(),
    )?;
    assert!(slot.runtime.is_none());
    assert!(!slot.restart_pending);
    assert_eq!(
        crate::restart_journal::read_main_restart_budget(root)?,
        Some(budget)
    );
    assert_eq!(state.lock().expect("process state").spawns, 2);
    Ok(())
}

#[path = "process_launch_failure_tests.rs"]
mod launch_failure_tests;

#[path = "legacy_exit_current_boundary_tests.rs"]
mod current_boundary_tests;

#[cfg(unix)]
#[path = "legacy_exit_bridge_recovery_tests.rs"]
mod bridge_recovery_tests;
