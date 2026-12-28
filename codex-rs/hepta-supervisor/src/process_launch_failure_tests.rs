//! Spawn failure classification must not fabricate process absence.
use super::Driver;
use super::State;
use super::TestFleet;
use super::command;
use super::config;
#[cfg(unix)]
use crate::ProcessDriver;
#[cfg(unix)]
use crate::ProcessDriverError;
#[cfg(unix)]
use crate::SpawnSpec;
use crate::Supervisor;
#[cfg(not(unix))]
use crate::legacy_process_exit_witness as witness;
#[cfg(not(unix))]
use crate::legacy_process_exit_witness::ProcessExitWitnessPhase;
#[cfg(unix)]
use crate::process_launch_witness as witness;
use anyhow::Result;
use pretty_assertions::assert_eq;
#[cfg(unix)]
use std::io::ErrorKind;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Instant;

#[test]
fn ambiguous_spawn_error_preserves_prepared_witness_across_daemon_recovery() -> Result<()> {
    let fleet = TestFleet::new()?;
    let state = Arc::new(Mutex::new(State {
        spawn_error_after_owner: true,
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
    assert!(supervisor.start(&fleet.first, command()?, now).is_err());
    let record = fleet.registry.load()?.agents[&fleet.first].clone();
    let root = record.layout.run_root();
    let stored = witness::read(root)?.expect("prepared witness");
    #[cfg(not(unix))]
    {
        assert_eq!(stored.phase, ProcessExitWitnessPhase::LaunchPrepared);
        assert!(stored.process_identity.is_none());
    }
    #[cfg(unix)]
    {
        assert_eq!(stored.phase_label(), "invoking");
        assert!(stored.bound_owner().is_none());
    }
    #[cfg(not(unix))]
    let path = root.join(witness::PROCESS_EXIT_WITNESS_FILE);
    #[cfg(unix)]
    let path = root.join("supervisor-launch-attempt.json");
    let bytes = std::fs::read(&path)?;
    assert!(state.lock().expect("process state").identity.is_some());
    assert!(supervisor.start(&fleet.first, command()?, now).is_err());
    drop(supervisor);
    let (mut supervisor, report) = Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        config(),
        now,
    )?;
    assert_eq!(report.faults.len(), 1);
    assert!(supervisor.start(&fleet.first, command()?, now).is_err());
    assert_eq!(std::fs::read(path)?, bytes);
    let state = state.lock().expect("process state");
    assert_eq!(
        (state.spawns, state.adopts, state.polls, state.kills),
        (1, 0, 0, 0)
    );
    Ok(())
}
#[test]
fn proven_pre_owner_spawn_error_allows_a_later_generation() -> Result<()> {
    let fleet = TestFleet::new()?;
    let state = Arc::new(Mutex::new(State {
        spawn_error_before_owner: true,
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
    assert!(supervisor.start(&fleet.first, command()?, now).is_err());
    let record = fleet.registry.load()?.agents[&fleet.first].clone();
    let root = record.layout.run_root();
    let aborted = witness::read(root)?.expect("definite abort");
    #[cfg(not(unix))]
    assert_eq!(aborted.phase, ProcessExitWitnessPhase::AbortedBeforeOwner);
    #[cfg(unix)]
    assert!(aborted.settled_before_creation());
    assert!(state.lock().expect("process state").identity.is_none());
    supervisor.start(&fleet.first, command()?, now)?;
    let published = witness::read(root)?.expect("new published owner");
    #[cfg(not(unix))]
    {
        assert_eq!(published.phase, ProcessExitWitnessPhase::LeasePublished);
        assert!(published.spawn_generation > aborted.spawn_generation);
    }
    #[cfg(unix)]
    {
        let lease = crate::lease::read_lease(root)?.expect("published exact owner");
        assert!(published.owns_handoff(&lease));
        assert!(published.starting.generation > aborted.starting.generation);
    }
    assert_eq!(state.lock().expect("process state").spawns, 2);
    Ok(())
}
#[cfg(unix)]
#[test]
fn unix_raw_precreation_refusal_is_distinct_from_missing_executable() -> Result<()> {
    let fleet = TestFleet::new()?;
    let record = fleet.registry.load()?.agents[&fleet.first].clone();
    let spec = SpawnSpec {
        agent_id: fleet.first.clone(),
        generation: record.lifecycle.generation + 1,
        fleet_root: fleet.registry.layout().fleet_root().as_path().to_path_buf(),
        workspace: record.manifest.workspace.as_path().to_path_buf(),
        home_root: record.layout.home_root().to_path_buf(),
        run_root: record.layout.run_root().to_path_buf(),
        control_socket: record.layout.agentd_control_socket().to_path_buf(),
        logs_root: record.layout.logs_root().to_path_buf(),
        command: crate::AgentCommand::new(
            record
                .layout
                .run_root()
                .join("definitely-missing-executable"),
            Vec::new(),
        )?,
    };
    let mut driver = crate::unix::UnixProcessDriver::new(/*log_channel_capacity*/ 1)?;
    let error = match driver.spawn(&spec) {
        Ok(_) => panic!("missing executable unexpectedly spawned"),
        Err(error) => error,
    };
    // Command::spawn errors do not prove that no process-creation operation ran.
    assert!(!error.process_creation_was_not_attempted());
    let mut raw = spec;
    raw.command
        .args
        .push(std::ffi::OsString::from("raw\0argument"));
    let refused = match driver.spawn(&raw) {
        Ok(_) => panic!("raw NUL unexpectedly reached process creation"),
        Err(error) => error,
    };
    assert!(refused.process_creation_was_not_attempted());
    assert!(!ProcessDriverError::new("unknown boundary").process_creation_was_not_attempted());
    assert!(
        !ProcessDriverError::from(std::io::Error::from(ErrorKind::PermissionDenied))
            .process_creation_was_not_attempted()
    );
    Ok(())
}
