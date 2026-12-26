//! Exact returned-owner retention over current launch and lease acknowledgements.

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
use crate::process_launch_settlement::TickLaunchFleet;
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
    supervisor.tick_slot(&fleet.first, &mut slot, now, &TickLaunchFleet::new())?;
    state.lock().expect("process state").exited = true;
    supervisor.tick_slot(&fleet.first, &mut slot, now, &TickLaunchFleet::new())?;
    assert!(slot.restart_pending);
    let eligible = now + Duration::from_secs(/*secs*/ 1);
    assert!(
        crate::durability::with_qualification_fault(
            "process_lease.file_write",
            ErrorKind::StorageFull,
            || supervisor.tick_slot(&fleet.first, &mut slot, eligible, &TickLaunchFleet::new())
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
    supervisor.tick_slot(&fleet.first, &mut slot, eligible, &TickLaunchFleet::new())?;
    supervisor.tick_slot(
        &fleet.first,
        &mut slot,
        eligible + Duration::from_secs(/*secs*/ 1),
        &TickLaunchFleet::new(),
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

#[test]
fn publication_failures_retain_the_exact_owner_until_exit() -> Result<()> {
    for point in [
        "launch_owner.file_write",
        "launch_owner.file_sync",
        "launch_owner.directory_sync",
        "process_lease.file_write",
        "process_lease.file_sync",
        "process_lease.directory_sync",
    ] {
        for first_kill_fails in [false, true] {
            let fleet = TestFleet::new()?;
            let state = Arc::new(Mutex::new(State {
                first_kill_fails,
                ..State::default()
            }));
            let now = Instant::now();
            let (mut supervisor, report) = Supervisor::recover(
                fleet.registry.clone(),
                Driver(Arc::clone(&state)),
                config(),
                now,
            )?;
            assert!(report.faults.is_empty());
            assert!(
                crate::durability::with_qualification_fault(point, ErrorKind::StorageFull, || {
                    supervisor.start(&fleet.first, command()?, now)
                },)
                .is_err()
            );
            let snapshot = supervisor.snapshot(&fleet.first).expect("retained owner");
            assert!(snapshot.active && snapshot.runtime_fenced && !snapshot.healthy);
            assert!(!snapshot.restart_pending);
            assert_eq!(snapshot.process_system_id, Some(42));
            assert!(supervisor.start(&fleet.first, command()?, now).is_err());
            {
                let state = state.lock().expect("process state");
                assert_eq!(
                    (state.spawns, state.adopts, state.polls, state.kills),
                    (1, 0, 0, 1)
                );
            }
            assert!(supervisor.tick(now).faults.is_empty());
            let snapshot = supervisor
                .snapshot(&fleet.first)
                .expect("same retained owner");
            assert!(snapshot.active && snapshot.runtime_fenced && !snapshot.healthy);
            let record = fleet.registry.load()?.agents[&fleet.first].clone();
            assert_eq!(record.lifecycle.lifecycle, AgentLifecycle::Failed);
            let lease = crate::lease::read_lease(record.layout.run_root())?
                .expect("exact acknowledged failed owner");
            assert_eq!(
                Some(lease.identity.clone()),
                state.lock().expect("process state").identity
            );
            assert!(
                crate::process_launch_witness::read(record.layout.run_root())?
                    .expect("failed launch fence")
                    .recovery_fenced(&lease)
            );
            assert_eq!(
                state.lock().expect("process state").kills,
                if first_kill_fails { 2 } else { 1 }
            );
            state.lock().expect("process state").exited = true;
            assert!(supervisor.tick(now).faults.is_empty());
            assert!(
                !supervisor
                    .snapshot(&fleet.first)
                    .expect("observed exit")
                    .active
            );
            assert!(
                !supervisor
                    .snapshot(&fleet.first)
                    .expect("no redrive")
                    .restart_pending
            );
            assert!(crate::lease::read_lease(record.layout.run_root())?.is_none());
            assert_eq!(state.lock().expect("process state").spawns, 1);
            assert_eq!(state.lock().expect("process state").adopts, 0);
        }
    }
    Ok(())
}

#[test]
fn failed_kill_retries_without_discarding_an_unpublished_owner() -> Result<()> {
    let fleet = TestFleet::new()?;
    let state = Arc::new(Mutex::new(State {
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
    assert!(report.faults.is_empty());
    assert!(
        crate::durability::with_qualification_fault(
            "launch_owner.file_write",
            ErrorKind::StorageFull,
            || supervisor.start(&fleet.first, command()?, now),
        )
        .is_err()
    );
    assert_eq!(state.lock().expect("process state").kills, 1);
    let report = crate::durability::with_qualification_fault(
        "launch_owner.file_write",
        ErrorKind::StorageFull,
        || supervisor.tick(now),
    );
    assert_eq!(report.faults.len(), 1);
    let snapshot = supervisor
        .snapshot(&fleet.first)
        .expect("same owned process");
    assert!(snapshot.active && snapshot.runtime_fenced && !snapshot.healthy);
    {
        let state = state.lock().expect("process state");
        assert_eq!(
            (state.spawns, state.adopts, state.polls, state.kills),
            (1, 0, 0, 2)
        );
    }
    assert!(supervisor.tick(now).faults.is_empty());
    assert_eq!(state.lock().expect("process state").kills, 2);
    state.lock().expect("process state").exited = true;
    assert!(supervisor.tick(now).faults.is_empty());
    assert!(!supervisor.snapshot(&fleet.first).expect("retired").active);
    assert_eq!(state.lock().expect("process state").spawns, 1);
    Ok(())
}

#[test]
fn retained_failed_launch_rechecks_every_real_publication_ack() -> Result<()> {
    for point in [
        "launch_recovery.file_sync",
        "launch_recovery.directory_sync",
        "launch_lease.file_sync",
        "launch_lease.directory_sync",
        "launch_handoff.file_sync",
        "launch_handoff.directory_sync",
    ] {
        let fleet = TestFleet::new()?;
        let state = Arc::new(Mutex::new(State::default()));
        let now = Instant::now();
        let (mut supervisor, _) = Supervisor::recover(
            fleet.registry.clone(),
            Driver(Arc::clone(&state)),
            config(),
            now,
        )?;
        assert!(
            crate::durability::with_qualification_fault(
                "process_lease.file_write",
                ErrorKind::StorageFull,
                || supervisor.start(&fleet.first, command()?, now),
            )
            .is_err()
        );
        for _ in 0..2 {
            let report =
                crate::durability::with_qualification_fault(point, ErrorKind::StorageFull, || {
                    supervisor.tick(now)
                });
            assert_eq!(report.faults.len(), 1);
            let snapshot = supervisor
                .snapshot(&fleet.first)
                .expect("unacknowledged owner");
            assert!(snapshot.active && snapshot.runtime_fenced && !snapshot.healthy);
            assert!(!snapshot.restart_pending);
            let state = state.lock().expect("process state");
            assert_eq!(
                (state.spawns, state.adopts, state.polls, state.kills),
                (1, 0, 0, 1)
            );
        }
        assert!(supervisor.tick(now).faults.is_empty());
        state.lock().expect("process state").exited = true;
        assert!(supervisor.tick(now).faults.is_empty());
        assert!(
            !supervisor
                .snapshot(&fleet.first)
                .expect("observed exit")
                .active
        );
        assert_eq!(state.lock().expect("process state").spawns, 1);
    }
    Ok(())
}

#[test]
fn failed_publication_cannot_replace_foreign_lease_or_lifecycle() -> Result<()> {
    for change_lease in [true, false] {
        let fleet = TestFleet::new()?;
        let state = Arc::new(Mutex::new(State::default()));
        let now = Instant::now();
        let (mut supervisor, _) = Supervisor::recover(
            fleet.registry.clone(),
            Driver(Arc::clone(&state)),
            config(),
            now,
        )?;
        assert!(
            crate::durability::with_qualification_fault(
                "process_lease.file_write",
                ErrorKind::StorageFull,
                || supervisor.start(&fleet.first, command()?, now),
            )
            .is_err()
        );
        let record = fleet.registry.load()?.agents[&fleet.first].clone();
        let root = record.layout.run_root();
        let witness_path = root.join("supervisor-launch-attempt.json");
        let witness_bytes = std::fs::read(&witness_path)?;
        if change_lease {
            crate::lease::write_lease(
                root,
                &ProcessLease {
                    schema_version: PROCESS_LEASE_SCHEMA_VERSION,
                    agent_id: fleet.first.clone(),
                    spawn_generation: record.lifecycle.generation,
                    release_id: ReleaseId::parse("unversioned")?,
                    identity: ProcessIdentity::new(/*system_id*/ 99, "foreign-owner")?,
                },
            )?;
        } else {
            fleet.registry.compare_and_transition(
                &fleet.first,
                record.lifecycle.generation,
                AgentLifecycle::Running,
            )?;
        }
        let before = fleet.registry.load()?.agents[&fleet.first]
            .lifecycle
            .clone();
        let lease = crate::lease::read_lease(root)?;
        let lease_bytes = lease
            .as_ref()
            .map(|_| std::fs::read(root.join("supervisor-process.json")))
            .transpose()?;
        assert_eq!(supervisor.tick(now).faults.len(), 1);
        assert_eq!(std::fs::read(witness_path)?, witness_bytes);
        assert_eq!(
            fleet.registry.load()?.agents[&fleet.first].lifecycle,
            before
        );
        assert_eq!(crate::lease::read_lease(root)?, lease);
        assert_eq!(
            lease_bytes,
            crate::lease::read_lease(root)?
                .as_ref()
                .map(|_| std::fs::read(root.join("supervisor-process.json")))
                .transpose()?
        );
        let snapshot = supervisor.snapshot(&fleet.first).expect("still retained");
        assert!(snapshot.active && snapshot.runtime_fenced && !snapshot.healthy);
        let state = state.lock().expect("process state");
        assert_eq!(
            (state.spawns, state.adopts, state.polls, state.kills),
            (1, 0, 0, 1)
        );
    }
    Ok(())
}

fn bound_replacement(
    fleet: &TestFleet,
    state: &Arc<Mutex<State>>,
    configuration: &crate::SupervisorConfig,
) -> Result<(
    AgentRecord,
    ProcessLease,
    crate::restart_budget::RestartBudgetState,
)> {
    let before = fleet.registry.load()?.agents[&fleet.first].clone();
    let claim = crate::restart_budget::claim_restart(
        before.layout.run_root(),
        configuration.restart_max_attempts,
        configuration.restart_window,
        configuration.restart_backoff_base,
    )?;
    let budget = crate::restart_journal::read_main_restart_budget(before.layout.run_root())?
        .expect("actual canonical claim");
    let starting = fleet.registry.compare_and_transition(
        &fleet.first,
        before.lifecycle.generation,
        AgentLifecycle::Starting,
    )?;
    let release = crate::AgentRelease::unversioned(command()?)?;
    let launch = crate::process_launch_witness::begin(
        before.layout.run_root(),
        starting.clone(),
        release.release_id().clone(),
        claim.attempt,
    )?;
    let spec = SpawnSpec {
        agent_id: fleet.first.clone(),
        generation: starting.generation,
        fleet_root: fleet.registry.layout().fleet_root().as_path().to_path_buf(),
        workspace: before.manifest.workspace.as_path().to_path_buf(),
        home_root: before.layout.home_root().to_path_buf(),
        run_root: before.layout.run_root().to_path_buf(),
        control_socket: before.layout.agentd_control_socket().to_path_buf(),
        logs_root: before.layout.logs_root().to_path_buf(),
        command: release.command().clone(),
    };
    let spawned = Driver(Arc::clone(state)).spawn(&spec)?;
    let lease = ProcessLease {
        schema_version: PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: fleet.first.clone(),
        spawn_generation: starting.generation,
        release_id: release.release_id().clone(),
        identity: spawned.identity,
    };
    crate::process_launch_witness::bind_owner(before.layout.run_root(), &launch, &lease)?;
    drop(spawned.process);
    Ok((
        fleet.registry.load()?.agents[&fleet.first].clone(),
        lease,
        budget,
    ))
}

#[test]
fn failed_replacement_claim_cancellation_requires_real_file_and_parent_ack() -> Result<()> {
    for point in [
        "restart_journal.file_sync",
        "restart_journal.directory_sync",
    ] {
        let fleet = TestFleet::new()?;
        let state = Arc::new(Mutex::new(State::default()));
        let configuration = config();
        let (record, lease, mut expected) = bound_replacement(&fleet, &state, &configuration)?;
        let now = Instant::now();
        for _ in 0..2 {
            let (interrupted, report) =
                crate::durability::with_qualification_fault(point, ErrorKind::StorageFull, || {
                    Supervisor::recover(
                        fleet.registry.clone(),
                        Driver(Arc::clone(&state)),
                        configuration.clone(),
                        now,
                    )
                })?;
            assert_eq!(report.faults.len(), 1);
            assert!(
                !interrupted
                    .snapshot(&fleet.first)
                    .expect("blocked owner")
                    .active
            );
            assert_eq!(state.lock().expect("process state").adopts, 0);
            assert_eq!(state.lock().expect("process state").kills, 0);
            assert_eq!(
                fleet.registry.load()?.agents[&fleet.first].lifecycle,
                record.lifecycle
            );
            assert!(
                crate::process_launch_witness::read(record.layout.run_root())?
                    .expect("durable recovery fence")
                    .has_recovery_fence()
            );
            drop(interrupted);
        }
        let (mut recovered, report) = Supervisor::recover(
            fleet.registry.clone(),
            Driver(Arc::clone(&state)),
            configuration,
            now,
        )?;
        assert!(report.faults.is_empty());
        expected.pending = false;
        assert_eq!(
            crate::restart_journal::read_main_restart_budget(record.layout.run_root())?,
            Some(expected.clone())
        );
        let snapshot = recovered
            .snapshot(&fleet.first)
            .expect("actual recovered owner");
        assert!(snapshot.active && snapshot.runtime_fenced && !snapshot.healthy);
        assert_eq!(snapshot.process_system_id, Some(lease.identity.system_id()));
        assert!(!snapshot.restart_pending);
        state.lock().expect("process state").exited = true;
        assert!(recovered.tick(now).faults.is_empty());
        assert!(
            !recovered
                .snapshot(&fleet.first)
                .expect("retired owner")
                .active
        );
        assert_eq!(
            crate::restart_journal::read_main_restart_budget(record.layout.run_root())?,
            Some(expected)
        );
        let state = state.lock().expect("process state");
        assert_eq!(
            (state.spawns, state.adopts, state.polls, state.kills),
            (1, 1, 1, 1)
        );
    }
    Ok(())
}

#[test]
fn failed_replacement_cannot_cancel_another_canonical_attempt() -> Result<()> {
    let fleet = TestFleet::new()?;
    let state = Arc::new(Mutex::new(State::default()));
    let configuration = config();
    let (record, _, mut foreign) = bound_replacement(&fleet, &state, &configuration)?;
    foreign.attempts += 1;
    crate::restart_journal::write_main_restart_budget(record.layout.run_root(), &foreign)?;
    let budget_path = record
        .layout
        .run_root()
        .join(crate::restart_journal::RESTART_JOURNAL_FILE);
    let bytes = std::fs::read(&budget_path)?;
    let (_, report) = Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        configuration,
        Instant::now(),
    )?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(std::fs::read(budget_path)?, bytes);
    assert_eq!(
        crate::restart_journal::read_main_restart_budget(record.layout.run_root())?,
        Some(foreign)
    );
    assert!(crate::lease::read_lease(record.layout.run_root())?.is_none());
    assert_eq!(
        fleet.registry.load()?.agents[&fleet.first].lifecycle,
        record.lifecycle
    );
    let state = state.lock().expect("process state");
    assert_eq!(
        (state.spawns, state.adopts, state.polls, state.kills),
        (1, 0, 0, 0)
    );
    Ok(())
}

#[test]
fn completed_failed_handoff_recovery_reacknowledges_only_its_owned_claim() -> Result<()> {
    for point in [
        "restart_journal.file_sync",
        "restart_journal.directory_sync",
    ] {
        let fleet = TestFleet::new()?;
        let state = Arc::new(Mutex::new(State::default()));
        let configuration = config();
        let (record, lease, original) = bound_replacement(&fleet, &state, &configuration)?;
        let root = record.layout.run_root();
        let bound = crate::process_launch_witness::read(root)?.expect("actual bound owner");
        crate::process_launch_witness::recover_bound_owner(root, &bound, &record.lifecycle)?;
        assert!(
            crate::process_launch_witness::read(root)?
                .expect("completed failed handoff")
                .recovery_fenced(&lease)
        );
        // The old current publisher could complete the recovery handoff without
        // retiring the pending claim. Recreate that real, valid persisted cut
        // through the existing canonical writer, never by editing JSON bytes.
        crate::restart_journal::write_main_restart_budget(root, &original)?;
        let now = Instant::now();
        let (interrupted, report) =
            crate::durability::with_qualification_fault(point, ErrorKind::StorageFull, || {
                Supervisor::recover(
                    fleet.registry.clone(),
                    Driver(Arc::clone(&state)),
                    configuration.clone(),
                    now,
                )
            })?;
        assert_eq!(report.faults.len(), 1);
        assert!(
            !interrupted
                .snapshot(&fleet.first)
                .expect("blocked ACK")
                .active
        );
        assert_eq!(state.lock().expect("process state").adopts, 0);
        assert_eq!(state.lock().expect("process state").kills, 0);
        drop(interrupted);

        let (mut recovered, report) = Supervisor::recover(
            fleet.registry.clone(),
            Driver(Arc::clone(&state)),
            configuration,
            now,
        )?;
        assert!(report.faults.is_empty());
        let mut expected = original;
        expected.pending = false;
        assert_eq!(
            crate::restart_journal::read_main_restart_budget(root)?,
            Some(expected.clone())
        );
        let snapshot = recovered
            .snapshot(&fleet.first)
            .expect("same recovered owner");
        assert!(snapshot.active && snapshot.runtime_fenced && !snapshot.healthy);
        assert_eq!(snapshot.process_system_id, Some(lease.identity.system_id()));
        assert!(!snapshot.restart_pending);
        state.lock().expect("process state").exited = true;
        assert!(recovered.tick(now).faults.is_empty());
        assert!(
            !recovered
                .snapshot(&fleet.first)
                .expect("actual exit")
                .active
        );
        assert_eq!(
            crate::restart_journal::read_main_restart_budget(root)?,
            Some(expected)
        );
        let state = state.lock().expect("process state");
        assert_eq!(
            (state.spawns, state.adopts, state.polls, state.kills),
            (1, 1, 1, 1)
        );
    }
    Ok(())
}

#[test]
fn completed_old_fence_cannot_cancel_a_later_lifecycle_or_same_numbered_window() -> Result<()> {
    for new_window in [false, true] {
        let fleet = TestFleet::new()?;
        let state = Arc::new(Mutex::new(State::default()));
        let configuration = config();
        let (record, lease, original) = bound_replacement(&fleet, &state, &configuration)?;
        let root = record.layout.run_root();
        let bound = crate::process_launch_witness::read(root)?.expect("actual bound owner");
        crate::process_launch_witness::recover_bound_owner(root, &bound, &record.lifecycle)?;
        let completed =
            crate::process_launch_witness::read(root)?.expect("completed failed handoff");
        assert!(completed.recovery_fenced(&lease));
        let running = fleet.registry.compare_and_transition(
            &fleet.first,
            record.lifecycle.generation,
            AgentLifecycle::Running,
        )?;
        let later = fleet.registry.compare_and_transition(
            &fleet.first,
            running.generation,
            AgentLifecycle::Failed,
        )?;
        assert!(later != completed.starting && later != completed.failed);
        // The ordinary lease-distance check still admits this exact old lease.
        // The regression must exercise the stricter claim-owner lifecycle check.
        crate::lease::validate_lease(&lease, &fleet.first, later.generation, later.lifecycle)?;
        let mut pending = original;
        if new_window {
            pending.window_started_unix_ms = pending
                .window_started_unix_ms
                .checked_add(1)
                .expect("fixture window fits u64");
            pending.next_eligible_unix_ms = pending
                .next_eligible_unix_ms
                .checked_add(1)
                .expect("fixture eligibility fits u64");
        }
        assert_eq!(pending.attempts, 1);
        assert!(pending.pending);
        crate::restart_journal::write_main_restart_budget(root, &pending)?;
        let budget_path = root.join(crate::restart_journal::RESTART_JOURNAL_FILE);
        let lease_path = root.join("supervisor-process.json");
        let witness_path = root.join("supervisor-launch-attempt.json");
        let before_budget = std::fs::read(&budget_path)?;
        let before_lease = std::fs::read(&lease_path)?;
        let before_witness = std::fs::read(&witness_path)?;
        let (recovered, report) = Supervisor::recover(
            fleet.registry.clone(),
            Driver(Arc::clone(&state)),
            configuration,
            Instant::now(),
        )?;
        assert_eq!(report.faults.len(), 1);
        assert!(
            !recovered
                .snapshot(&fleet.first)
                .expect("old owner refused")
                .active
        );
        assert_eq!(std::fs::read(budget_path)?, before_budget);
        assert_eq!(std::fs::read(lease_path)?, before_lease);
        assert_eq!(std::fs::read(witness_path)?, before_witness);
        assert_eq!(
            crate::restart_journal::read_main_restart_budget(root)?,
            Some(pending)
        );
        assert_eq!(crate::lease::read_lease(root)?, Some(lease));
        assert_eq!(fleet.registry.load()?.agents[&fleet.first].lifecycle, later);
        let state = state.lock().expect("process state");
        assert_eq!(
            (state.spawns, state.adopts, state.polls, state.kills),
            (1, 0, 0, 0)
        );
    }
    Ok(())
}

#[test]
fn completed_exit_preserves_a_new_same_generation_window_claim() -> Result<()> {
    let fleet = TestFleet::new()?;
    let state = Arc::new(Mutex::new(State::default()));
    let configuration = config();
    let now = Instant::now();
    let (mut supervisor, report) = Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        configuration.clone(),
        now,
    )?;
    assert!(report.faults.is_empty());
    supervisor.start(&fleet.first, command()?, now)?;
    assert!(supervisor.tick(now).faults.is_empty());
    state.lock().expect("process state").exited = true;
    assert!(supervisor.tick(now).faults.is_empty());
    assert!(
        supervisor
            .snapshot(&fleet.first)
            .expect("queued replacement")
            .restart_pending
    );
    let eligible = now + Duration::from_secs(/*secs*/ 1);
    let failed = crate::durability::with_qualification_fault(
        "process_lease.file_write",
        ErrorKind::StorageFull,
        || supervisor.tick(eligible),
    );
    assert_eq!(failed.faults.len(), 1);
    assert!(supervisor.tick(eligible).faults.is_empty());
    let record = fleet.registry.load()?.agents[&fleet.first].clone();
    let root = record.layout.run_root();
    let completed = crate::process_launch_witness::read(root)?.expect("completed failed launch");
    let lease = crate::lease::read_lease(root)?.expect("retained failed owner");
    assert!(completed.recovery_fenced(&lease));
    assert_eq!(record.lifecycle, completed.failed);
    state.lock().expect("process state").exited = true;
    assert!(supervisor.tick(eligible).faults.is_empty());
    let snapshot = supervisor
        .snapshot(&fleet.first)
        .expect("settled actual exit");
    assert!(!snapshot.active && !snapshot.restart_pending);
    assert!(crate::lease::read_lease(root)?.is_none());
    assert_eq!(
        fleet.registry.load()?.agents[&fleet.first].lifecycle,
        completed.failed
    );

    // Use the canonical writer to represent an expired, already-consumed window.
    // The public restart entry point must create the new claim itself.
    let mut expired = crate::restart_journal::read_main_restart_budget(root)?
        .expect("consumed failed replacement");
    assert_eq!((expired.attempts, expired.pending), (1, false));
    expired.window_started_unix_ms = 1;
    expired.next_eligible_unix_ms = 1;
    crate::restart_journal::write_main_restart_budget(root, &expired)?;
    supervisor.restart(&fleet.first, eligible)?;
    let pending =
        crate::restart_journal::read_main_restart_budget(root)?.expect("new public restart claim");
    assert_eq!(pending.attempts, completed.restart_attempt);
    assert!(pending.pending);
    assert!(pending.window_started_unix_ms > expired.window_started_unix_ms);
    assert_eq!(
        fleet.registry.load()?.agents[&fleet.first].lifecycle,
        completed.failed
    );
    assert!(crate::lease::read_lease(root)?.is_none());
    let snapshot = supervisor
        .snapshot(&fleet.first)
        .expect("new claim before another spawn");
    assert!(!snapshot.active && snapshot.restart_pending);
    assert_eq!(snapshot.restart_attempt, 1);
    let budget_path = root.join(crate::restart_journal::RESTART_JOURNAL_FILE);
    let witness_path = root.join("supervisor-launch-attempt.json");
    let before_budget = std::fs::read(&budget_path)?;
    let before_witness = std::fs::read(&witness_path)?;
    let before_process = {
        let state = state.lock().expect("process state");
        (state.spawns, state.adopts, state.polls, state.kills)
    };
    drop(supervisor);
    let (recovered, report) = Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        configuration,
        eligible,
    )?;
    assert!(report.faults.is_empty());
    let snapshot = recovered
        .snapshot(&fleet.first)
        .expect("same new pending claim");
    assert!(!snapshot.active && snapshot.restart_pending);
    assert_eq!(snapshot.restart_attempt, 1);
    assert_eq!(
        crate::restart_journal::read_main_restart_budget(root)?,
        Some(pending)
    );
    assert_eq!(std::fs::read(budget_path)?, before_budget);
    assert_eq!(std::fs::read(witness_path)?, before_witness);
    assert!(crate::lease::read_lease(root)?.is_none());
    assert_eq!(
        fleet.registry.load()?.agents[&fleet.first].lifecycle,
        completed.failed
    );
    let state = state.lock().expect("process state");
    assert_eq!(
        (state.spawns, state.adopts, state.polls, state.kills),
        before_process
    );
    Ok(())
}
