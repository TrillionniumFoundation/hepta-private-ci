use pretty_assertions::assert_eq;

use super::recovery_empty_tests::run_files;
use super::*;

#[test]
fn empty_restart_rejection_is_admitted_without_writes_or_processes() -> anyhow::Result<()> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let (supervisor, _) = Supervisor::recover(
        fleet.registry.clone(),
        control.driver(),
        config(),
        Instant::now(),
    )?;
    let admitted = fleet.registry.load_agent(&fleet.first)?;
    let before_files = run_files(&fleet.registry, &fleet.first)?;
    let before_registry = fleet.registry.load()?;
    let before_snapshot = supervisor.snapshot(&fleet.first);
    assert!(supervisor.new_owner_restart_has_no_command(&fleet.first, &admitted));
    assert!(matches!(
        supervisor.preflight_restart(&fleet.first),
        Err(SupervisorError::NoPreviousCommand(id)) if id == fleet.first
    ));
    assert_eq!(supervisor.snapshot(&fleet.first), before_snapshot);
    assert_eq!(fleet.registry.load()?, before_registry);
    assert_eq!(run_files(&fleet.registry, &fleet.first)?, before_files);
    assert!(
        control
            .world
            .lock()
            .map_err(|_| anyhow::anyhow!("fake world poisoned"))?
            .processes
            .is_empty()
    );
    Ok(())
}

#[test]
fn fresh_restart_budget_disables_empty_rejection_without_changing_budget() -> anyhow::Result<()> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let (supervisor, _) = Supervisor::recover(
        fleet.registry.clone(),
        control.driver(),
        config(),
        Instant::now(),
    )?;
    let admitted = fleet.registry.load_agent(&fleet.first)?;
    assert!(supervisor.new_owner_restart_has_no_command(&fleet.first, &admitted));
    crate::restart_budget::claim_restart(
        admitted.layout.run_root(),
        /*maximum_attempts*/ 3,
        Duration::from_secs(/*secs*/ 60),
        Duration::from_millis(/*millis*/ 10),
    )?;
    let before_files = run_files(&fleet.registry, &fleet.first)?;
    assert!(!supervisor.new_owner_restart_has_no_command(&fleet.first, &admitted));
    assert!(matches!(
        supervisor.preflight_restart(&fleet.first),
        Err(SupervisorError::NoPreviousCommand(id)) if id == fleet.first
    ));
    assert_eq!(run_files(&fleet.registry, &fleet.first)?, before_files);
    Ok(())
}

#[test]
fn admitted_active_release_keeps_the_complete_restart_path() -> anyhow::Result<()> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let (mut supervisor, _) = Supervisor::recover(
        fleet.registry.clone(),
        control.driver(),
        config(),
        Instant::now(),
    )?;
    let initial = fleet.registry.load_agent(&fleet.first)?;
    assert!(supervisor.new_owner_restart_has_no_command(&fleet.first, &initial));
    let release = admitted_release(&fleet, &fleet.first, "restart-fixture")?;
    supervisor.start_release(&fleet.first, release, Instant::now())?;
    let current = fleet.registry.load_agent(&fleet.first)?;
    let before_files = run_files(&fleet.registry, &fleet.first)?;
    let before_snapshot = supervisor.snapshot(&fleet.first);
    assert!(!supervisor.new_owner_restart_has_no_command(&fleet.first, &initial));
    assert!(!supervisor.new_owner_restart_has_no_command(&fleet.first, &current));
    supervisor.preflight_restart(&fleet.first)?;
    assert_eq!(supervisor.snapshot(&fleet.first), before_snapshot);
    assert_eq!(run_files(&fleet.registry, &fleet.first)?, before_files);
    Ok(())
}
