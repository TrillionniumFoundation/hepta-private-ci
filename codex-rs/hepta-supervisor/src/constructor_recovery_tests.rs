//! Constructor faults retain both exact owners and deny new lifecycle effects.

use pretty_assertions::assert_eq;

use super::*;

fn assert_constructor_fault_keeps_owners(file: &str) -> Result<()> {
    let f = Fixture::new()?;
    let main = f.publish_main("unversioned")?;
    let matrix = f.publish_matrix(main.spawn_generation)?;
    f.driver.main.lock().expect("main").fail_kill = true;
    f.driver.matrix.lock().expect("matrix").fail_kill = true;
    let path = f.record()?.layout.run_root().join(file);
    let corrupt = b"unreadable durable recovery evidence";
    std::fs::write(&path, corrupt)?;
    let (mut recovered, report) = Supervisor::recover(
        f.registry.clone(),
        f.driver.clone(),
        SupervisorConfig::local_default(),
        f.now,
    )?;
    assert!(!report.faults.is_empty());
    assert!(recovered.production_recovery_required(&f.agent)?);
    assert!(recovered.any_production_recovery_required());
    let snapshot = recovered.snapshot(&f.agent).expect("retained slot");
    assert_eq!(
        (
            snapshot.active,
            snapshot.healthy,
            snapshot.runtime_fenced,
            snapshot.matrix.active,
            snapshot.matrix.healthy
        ),
        (true, false, true, true, false)
    );
    for state in [&f.driver.main, &f.driver.matrix] {
        let state = state.lock().expect("owner state");
        assert_eq!(
            (state.adoption_count, state.signals, state.drops),
            (1, 1, 0)
        );
    }
    assert_eq!(*f.control_order.lock().expect("order"), ["matrix", "main"]);
    let command = AgentCommand::new(std::env::current_exe()?, Vec::new())?;
    assert!(recovered.start(&f.agent, command.clone(), f.now).is_err());
    assert!(
        recovered
            .start_release(&f.agent, crate::AgentRelease::unversioned(command)?, f.now)
            .is_err()
    );
    assert!(recovered.drain(&f.agent, f.now).is_err());
    assert!(recovered.stop(&f.agent, f.now).is_err());
    assert!(recovered.kill(&f.agent).is_err());
    assert!(recovered.restart(&f.agent, f.now).is_err());
    assert!(recovered.rollback(&f.agent, f.now).is_err());
    assert_eq!(
        recovered.snapshot(&f.agent).expect("slot").control_revision,
        0
    );
    // A failed main signal cannot skip the companion's retry and vice versa.
    assert!(!recovered.tick(f.now).faults.is_empty());
    for state in [&f.driver.main, &f.driver.matrix] {
        let state = state.lock().expect("owner state");
        assert_eq!((state.signals, state.drops), (2, 0));
    }
    assert_eq!(read_lease(f.record()?.layout.run_root())?, Some(main));
    assert_eq!(
        read_matrix_lease(f.record()?.layout.matrixd_process_lease())?,
        Some(matrix)
    );
    assert_eq!(std::fs::read(&path)?, corrupt);
    f.assert_no_spawn();
    // Exact exits permit cleanup even when both kill calls still fail.
    f.driver.main.lock().expect("main").exited = true;
    f.driver.matrix.lock().expect("matrix").exited = true;
    assert!(recovered.tick(f.now).faults.is_empty());
    let snapshot = recovered.snapshot(&f.agent).expect("cleaned slot");
    assert_eq!((snapshot.active, snapshot.matrix.active), (false, false));
    assert!(read_lease(f.record()?.layout.run_root())?.is_none());
    assert!(read_matrix_lease(f.record()?.layout.matrixd_process_lease())?.is_none());
    for state in [&f.driver.main, &f.driver.matrix] {
        assert_eq!(state.lock().expect("owner state").drops, 1);
    }
    // Removing a corrupt file does not silently re-authorize this instance.
    std::fs::remove_file(&path)?;
    assert!(recovered.tick(f.now).faults.is_empty());
    assert!(recovered.production_recovery_required(&f.agent)?);
    assert!(recovered.restart(&f.agent, f.now).is_err());
    f.assert_no_spawn();
    Ok(())
}

#[test]
fn constructor_corrupt_restart_preserves_owned_main_and_matrix() -> Result<()> {
    assert_constructor_fault_keeps_owners(crate::restart_journal::RESTART_JOURNAL_FILE)
}

#[test]
fn constructor_corrupt_release_preserves_owned_main_and_matrix() -> Result<()> {
    assert_constructor_fault_keeps_owners(crate::release_transaction::RELEASE_TRANSACTION_FILE)
}

#[test]
fn constructor_corrupt_signed_intent_preserves_owned_main_and_matrix() -> Result<()> {
    assert_constructor_fault_keeps_owners(crate::signed_intent::SIGNED_INTENT_FILE)
}

#[test]
fn constructor_corrupt_recovery_directive_preserves_owned_main_and_matrix() -> Result<()> {
    assert_constructor_fault_keeps_owners(crate::signed_intent::SIGNED_INTENT_RECOVERY_FILE)
}

#[test]
fn constructor_later_agent_fault_cannot_discard_an_earlier_owner() -> Result<()> {
    let f = Fixture::new()?;
    let main = f.publish_main("unversioned")?;
    let second = AgentId::parse("019153a4-3088-7e03-a56a-9b1964f75dd3")?;
    let workspace = f._temp.path().join("second-workspace");
    std::fs::create_dir(&workspace)?;
    f.registry.register(AgentManifest::new(
        second.clone(),
        WorkspaceBinding::new(workspace.canonicalize()?, f.registry.layout().fleet_root())?,
        ResourceBudget::local_default(),
    )?)?;
    let record = f.registry.load_agent(&second)?;
    std::fs::write(
        record
            .layout
            .run_root()
            .join(crate::signed_intent::SIGNED_INTENT_FILE),
        b"corrupt",
    )?;
    let (mut recovered, report) = Supervisor::recover(
        f.registry.clone(),
        f.driver.clone(),
        SupervisorConfig::local_default(),
        f.now,
    )?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(report.faults[0].agent_id, second);
    assert!(recovered.any_production_recovery_required());
    assert!(!recovered.production_recovery_required(&f.agent)?);
    assert!(recovered.production_recovery_required(&second)?);
    assert!(recovered.tick(f.now).faults.is_empty());
    let snapshot = recovered.snapshot(&f.agent).expect("earlier owner");
    assert_eq!(
        (snapshot.active, snapshot.healthy, snapshot.runtime_fenced),
        (true, true, false)
    );
    assert_eq!(read_lease(f.record()?.layout.run_root())?, Some(main));
    let state = f.driver.main.lock().expect("earlier owner state");
    assert_eq!(
        (state.adoption_count, state.signals, state.drops),
        (1, 0, 0)
    );
    Ok(())
}
