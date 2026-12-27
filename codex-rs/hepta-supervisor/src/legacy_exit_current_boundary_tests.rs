//! Legacy files retain their own exact owner; modern launches keep modern proofs.
use super::Driver;
use super::State;
use super::TestFleet;
use super::command;
use super::config;
#[cfg(unix)]
use super::prepared;
use super::witness;
use anyhow::Result;
use codex_hepta_fleet::ReleaseId;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Instant;

#[test]
fn empty_lifecycle_does_not_skip_prepared_or_corrupt_legacy_input() -> Result<()> {
    for corrupt in [false, true] {
        let fleet = TestFleet::new()?;
        let record = fleet.registry.load()?.agents[&fleet.first].clone();
        let root = record.layout.run_root();
        let path = root.join(witness::PROCESS_EXIT_WITNESS_FILE);
        if corrupt {
            std::fs::write(&path, b"not a legacy witness")?;
        } else {
            witness::prepare(
                root,
                &fleet.first,
                /*spawn_generation*/ 1,
                &ReleaseId::parse("unversioned")?,
            )?;
        }
        let bytes = std::fs::read(&path)?;
        let state = Arc::new(Mutex::new(State::default()));
        let now = Instant::now();
        let (mut supervisor, report) = crate::Supervisor::recover(
            fleet.registry.clone(),
            Driver(Arc::clone(&state)),
            config(),
            now,
        )?;
        assert_eq!(report.faults.len(), 1);
        assert!(supervisor.start(&fleet.first, command()?, now).is_err());
        assert_eq!(std::fs::read(&path)?, bytes);
        assert_eq!(
            fleet.registry.load()?.agents[&fleet.first].lifecycle,
            record.lifecycle
        );
        let state = state.lock().expect("process state");
        assert_eq!(
            (state.spawns, state.adopts, state.polls, state.kills),
            (0, 0, 0, 0)
        );
    }
    Ok(())
}

#[cfg(unix)]
#[test]
fn legacy_owner_cannot_override_unresolved_modern_launch() -> Result<()> {
    let fleet = TestFleet::new()?;
    let (record, lease) = prepared(&fleet)?;
    let root = record.layout.run_root();
    witness::bind_owner(root, &lease)?;
    let launch = crate::process_launch_witness::begin(
        root,
        record.lifecycle.clone(),
        lease.release_id.clone(),
        /*restart_attempt*/ 0,
    )?;
    let old_path = root.join(witness::PROCESS_EXIT_WITNESS_FILE);
    let new_path = root.join("supervisor-launch-attempt.json");
    let old_bytes = std::fs::read(&old_path)?;
    let new_bytes = std::fs::read(&new_path)?;
    let state = Arc::new(Mutex::new(State {
        identity: Some(lease.identity),
        ..State::default()
    }));
    let now = Instant::now();
    let (mut supervisor, report) = crate::Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        config(),
        now,
    )?;
    assert_eq!(report.faults.len(), 1);
    assert!(supervisor.start(&fleet.first, command()?, now).is_err());
    assert_eq!(std::fs::read(old_path)?, old_bytes);
    assert_eq!(std::fs::read(new_path)?, new_bytes);
    assert_eq!(
        crate::process_launch_witness::read(root)?.expect("modern launch"),
        launch
    );
    assert_eq!(
        fleet.registry.load()?.agents[&fleet.first].lifecycle,
        record.lifecycle
    );
    let state = state.lock().expect("process state");
    assert_eq!(
        (state.spawns, state.adopts, state.polls, state.kills),
        (0, 0, 0, 0)
    );
    Ok(())
}

#[cfg(unix)]
#[test]
fn completed_legacy_missing_owner_does_not_select_cleanup_for_a_new_launch() -> Result<()> {
    let fleet = TestFleet::new()?;
    let (record, lease) = prepared(&fleet)?;
    let root = record.layout.run_root();
    witness::bind_owner(root, &lease)?;
    crate::lease::write_lease(root, &lease)?;
    witness::mark_lease_published(root, &lease)?;
    let state = Arc::new(Mutex::new(State {
        identity: Some(lease.identity.clone()),
        exited: true,
        ..State::default()
    }));
    let now = Instant::now();
    let (mut supervisor, report) = crate::Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        config(),
        now,
    )?;
    assert!(report.faults.is_empty());
    let completed = witness::read(root)?.expect("legacy exact missing owner completed");
    assert_eq!(
        completed.phase,
        crate::legacy_process_exit_witness::ProcessExitWitnessPhase::Completed
    );
    assert_eq!(
        completed.observation_kind,
        Some(crate::legacy_process_exit_witness::ProcessExitObservationKind::ExactIdentityMissing)
    );
    let old_bytes = std::fs::read(root.join(witness::PROCESS_EXIT_WITNESS_FILE))?;
    supervisor.start(&fleet.first, command()?, now)?;
    let fresh_lease = crate::lease::read_lease(root)?.expect("modern published lease");
    assert!(fresh_lease.spawn_generation > lease.spawn_generation);
    assert!(
        crate::process_launch_witness::read(root)?
            .expect("modern handoff")
            .owns_handoff(&fresh_lease)
    );
    assert!(supervisor.tick(now).faults.is_empty());
    state.lock().expect("process state").exited = true;
    assert!(supervisor.tick(now).faults.is_empty());
    let modern = crate::process_exit_witness::read(root)?.expect("modern exact observed exit");
    assert!(modern.completed());
    assert_eq!(modern.lease, fresh_lease);
    assert_eq!(
        std::fs::read(root.join(witness::PROCESS_EXIT_WITNESS_FILE))?,
        old_bytes
    );
    assert!(crate::lease::read_lease(root)?.is_none());
    let state = state.lock().expect("process state");
    assert_eq!(
        (state.spawns, state.adopts, state.polls, state.kills),
        (1, 1, 2, 0)
    );
    Ok(())
}
