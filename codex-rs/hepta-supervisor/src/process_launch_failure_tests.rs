//! Spawn failure classification must not fabricate process absence.
use super::Driver;
use super::State;
use super::TestFleet;
use super::command;
use super::config;
use crate::ProcessDriver;
use crate::ProcessDriverError;
use crate::SpawnSpec;
use crate::Supervisor;
use crate::process_exit_witness::ProcessExitWitnessPhase;
use crate::process_exit_witness::{self as witness};
use anyhow::Result;
use pretty_assertions::assert_eq;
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
    assert_eq!(stored.phase, ProcessExitWitnessPhase::LaunchPrepared);
    assert!(stored.process_identity.is_none());
    let path = root.join(witness::PROCESS_EXIT_WITNESS_FILE);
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
    assert_eq!(aborted.phase, ProcessExitWitnessPhase::AbortedBeforeOwner);
    #[cfg(unix)]
    {
        let launch = crate::process_launch_witness::read(root)?.expect("explicit no-child proof");
        assert!(launch.completed());
        assert!(launch.refused_without_child());
        assert!(!launch.before_creation());
        assert!(
            !crate::process_launch_witness::failed_restart_was_before_creation(
                root,
                &record.lifecycle,
                launch.restart_attempt,
            )?
        );
    }
    assert!(state.lock().expect("process state").identity.is_none());
    supervisor.start(&fleet.first, command()?, now)?;
    let published = witness::read(root)?.expect("new published owner");
    assert_eq!(published.phase, ProcessExitWitnessPhase::LeasePublished);
    assert!(published.spawn_generation > aborted.spawn_generation);
    assert_eq!(state.lock().expect("process state").spawns, 2);
    Ok(())
}
#[cfg(unix)]
#[test]
fn unix_creation_call_error_does_not_prove_child_absence() -> Result<()> {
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
    // Command::spawn has crossed the OS creation-call boundary. Preserve the
    // conservative incoming contract; an error is not an explicit absence proof.
    assert!(!error.proves_no_spawn());
    assert!(!error.process_creation_was_not_attempted());
    let explicit_no_child = ProcessDriverError::before_spawn("trusted explicit no-child proof");
    assert!(explicit_no_child.proves_no_spawn());
    assert!(!explicit_no_child.process_creation_was_not_attempted());
    assert!(!ProcessDriverError::new("unknown boundary").proves_no_spawn());
    assert!(
        !ProcessDriverError::from(std::io::Error::from(ErrorKind::PermissionDenied))
            .proves_no_spawn()
    );
    Ok(())
}
