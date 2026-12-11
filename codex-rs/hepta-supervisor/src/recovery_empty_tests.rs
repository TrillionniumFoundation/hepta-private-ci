use pretty_assertions::assert_eq;

use super::*;
use crate::release_transaction::DurableReleaseTransaction;
use crate::release_transaction::RELEASE_TRANSACTION_FILE;
use crate::release_transaction::ReleaseTransactionKind;
use crate::release_transaction::ReleaseTransactionPhase;
use crate::release_transaction::write_release_transaction;
use crate::restart_journal::RESTART_JOURNAL_FILE;

fn run_files(
    registry: &FleetRegistry,
    agent_id: &AgentId,
) -> anyhow::Result<BTreeMap<PathBuf, Vec<u8>>> {
    let record = registry.load_agent(agent_id)?;
    let mut result = BTreeMap::new();
    for entry in std::fs::read_dir(record.layout.run_root())? {
        let entry = entry?;
        anyhow::ensure!(
            entry.file_type()?.is_file(),
            "fixture expected regular run files"
        );
        result.insert(entry.path(), std::fs::read(entry.path())?);
    }
    Ok(result)
}

#[test]
fn new_empty_owners_recover_without_processes_or_durable_writes() -> anyhow::Result<()> {
    let fleet = TestFleet::new()?;
    let before = fleet.registry.load()?;
    let first_files = run_files(&fleet.registry, &fleet.first)?;
    let second_files = run_files(&fleet.registry, &fleet.second)?;
    let control = FakeControl::default();
    let (supervisor, report) = Supervisor::recover(
        fleet.registry.clone(),
        control.driver(),
        config(),
        Instant::now(),
    )?;
    assert!(report.faults.is_empty());
    for agent in [&fleet.first, &fleet.second] {
        let state = supervisor
            .snapshot(agent)
            .ok_or_else(|| anyhow::anyhow!("missing recovered owner"))?;
        assert!(!state.active);
        assert!(!state.healthy);
        assert!(state.runtime_generation.is_none());
        assert!(state.active_release.is_none());
        assert!(state.previous_release.is_none());
        assert!(!state.release_change_pending);
        assert!(!state.restart_pending);
        assert_eq!(state.restart_attempt, 0);
        assert_eq!(state.release_state_generation, 0);
        assert_eq!(state.control_revision, 0);
        assert!(state.events.is_empty());
        assert!(state.logs.is_empty());
        assert!(!state.matrix.configured);
        assert!(!state.matrix.active);
        assert!(!state.has_last_command);
    }
    let world = control
        .world
        .lock()
        .map_err(|_| anyhow::anyhow!("fake world poisoned"))?;
    assert!(world.processes.is_empty());
    assert_eq!(world.next_id, 0);
    drop(world);
    assert_eq!(fleet.registry.load()?, before);
    assert_eq!(run_files(&fleet.registry, &fleet.first)?, first_files);
    assert_eq!(run_files(&fleet.registry, &fleet.second)?, second_files);
    Ok(())
}

#[test]
fn later_nonempty_owner_recovers_fresh_budget_and_terminal_transaction() -> anyhow::Result<()> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let (empty, _) = Supervisor::recover(
        fleet.registry.clone(),
        control.driver(),
        config(),
        Instant::now(),
    )?;
    drop(empty);
    // The first owner remains empty; the second now has real durable state.
    let record = fleet.registry.load_agent(&fleet.second)?;
    let run_root = record.layout.run_root();
    crate::restart_budget::claim_restart(
        run_root,
        /*maximum_attempts*/ 3,
        Duration::from_secs(/*secs*/ 60),
        Duration::from_millis(/*millis*/ 10),
    )?;
    let transaction = DurableReleaseTransaction::new(
        fleet.second.to_string(),
        ReleaseTransactionKind::Upgrade,
        "unversioned",
        "fixture-release",
        /*rollback_predecessor*/ None,
        /*source_binding*/ None,
        /*target_binding*/ None,
        /*expected_release_state_generation*/ 0,
        /*expected_lifecycle_generation*/ 0,
    )?
    .with_phase(ReleaseTransactionPhase::Aborted)?;
    write_release_transaction(run_root, &transaction)?;
    let budget_bytes = std::fs::read(run_root.join(RESTART_JOURNAL_FILE))?;
    let transaction_bytes = std::fs::read(run_root.join(RELEASE_TRANSACTION_FILE))?;
    let before = fleet.registry.load()?;
    let (recovered, report) = Supervisor::recover(
        fleet.registry.clone(),
        control.driver(),
        config(),
        Instant::now(),
    )?;
    assert!(report.faults.is_empty());
    let state = recovered
        .snapshot(&fleet.second)
        .ok_or_else(|| anyhow::anyhow!("missing recovered owner"))?;
    assert!(state.restart_pending);
    assert_eq!(state.restart_attempt, 1);
    assert_eq!(state.release_state_generation, 0);
    let slot = recovered
        .slots
        .get(&fleet.second)
        .ok_or_else(|| anyhow::anyhow!("missing recovered slot"))?;
    assert_eq!(slot.release_transaction.as_ref(), Some(&transaction));
    assert!(slot.restart_not_before.is_some());
    assert!(slot.signed_intent.is_none());
    assert_eq!(
        std::fs::read(run_root.join(RESTART_JOURNAL_FILE))?,
        budget_bytes
    );
    assert_eq!(
        std::fs::read(run_root.join(RELEASE_TRANSACTION_FILE))?,
        transaction_bytes
    );
    assert_eq!(fleet.registry.load()?, before);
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
