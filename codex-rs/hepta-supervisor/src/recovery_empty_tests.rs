use pretty_assertions::assert_eq;

use super::*;
use crate::release_transaction::DurableReleaseTransaction;
use crate::release_transaction::RELEASE_TRANSACTION_FILE;
use crate::release_transaction::ReleaseTransactionKind;
use crate::release_transaction::ReleaseTransactionPhase;
use crate::release_transaction::write_release_transaction;
use crate::restart_journal::RESTART_JOURNAL_FILE;

pub(super) fn run_files(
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
    let root = fleet.registry.layout().fleet_root().clone();
    // Match the daemon fixture's normal registration shape and roster size.
    // Assert admission itself rather than only equal end states.
    for index in 0..254_u16 {
        let id = format!("018f4f72-{index:04x}-7{index:03x}-8{index:03x}-{index:012x}");
        register_agent(
            &fleet.registry,
            &root,
            fleet._temp.path(),
            &id,
            &format!("empty-workspace-{index:03}"),
        )?;
    }
    let open_started = Instant::now();
    let registry = FleetRegistry::open_existing(root)?;
    eprintln!(
        "empty roster fresh registry open: {:?}",
        open_started.elapsed()
    );
    let before = registry.load()?;
    assert_eq!(before.agents.len(), 256);
    let admission_started = Instant::now();
    let mut files_before = BTreeMap::new();
    for (agent, admitted) in &before.agents {
        assert_eq!(admitted.lifecycle.generation, 0);
        assert!(crate::recovery_empty::is_new_empty_owner(
            &registry, agent, admitted,
        )?);
        files_before.insert(agent.clone(), run_files(&registry, agent)?);
    }
    eprintln!(
        "256 explicit empty admissions: {:?}",
        admission_started.elapsed()
    );
    let control = FakeControl::default();
    let (supervisor, report) =
        Supervisor::recover(registry.clone(), control.driver(), config(), Instant::now())?;
    assert!(report.faults.is_empty());
    for agent in before.agents.keys() {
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
    assert_eq!(registry.load()?, before);
    for (agent, original) in files_before {
        assert_eq!(run_files(&registry, &agent)?, original);
    }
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
    // The first owner remains empty. A legal completed lifecycle attempt gives
    // the second owner the nonzero generation required by release transactions.
    let initial = fleet.registry.load_agent(&fleet.second)?;
    let starting = fleet.registry.compare_and_transition(
        &fleet.second,
        initial.lifecycle.generation,
        AgentLifecycle::Starting,
    )?;
    fleet.registry.compare_and_transition(
        &fleet.second,
        starting.generation,
        AgentLifecycle::Stopped,
    )?;
    let record = fleet.registry.load_agent(&fleet.second)?;
    assert!(record.lifecycle.generation > 0);
    assert!(!crate::recovery_empty::is_new_empty_owner(
        &fleet.registry,
        &fleet.second,
        &record,
    )?);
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
        record.release_state.generation,
        record.lifecycle.generation,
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

#[test]
fn lease_read_fault_keeps_original_classification_and_hydrates_budget() -> anyhow::Result<()> {
    let fleet = TestFleet::new()?;
    let record = fleet.registry.load_agent(&fleet.first)?;
    let run_root = record.layout.run_root();
    crate::restart_budget::claim_restart(
        run_root,
        /*maximum_attempts*/ 3,
        Duration::from_secs(/*secs*/ 60),
        Duration::from_millis(/*millis*/ 10),
    )?;
    let budget_before = std::fs::read(run_root.join(RESTART_JOURNAL_FILE))?;
    // An ordinary filesystem type error must use the existing process-fault
    // recovery path and cannot suppress the durable restart budget.
    std::fs::create_dir(run_root.join("supervisor-process.json"))?;
    assert!(matches!(
        crate::lease::read_lease(run_root),
        Err(SupervisorError::CorruptLease(_)),
    ));
    assert!(!crate::recovery_empty::is_new_empty_owner(
        &fleet.registry,
        &fleet.first,
        &record,
    )?);
    let control = FakeControl::default();
    let (recovered, report) = Supervisor::recover(
        fleet.registry.clone(),
        control.driver(),
        config(),
        Instant::now(),
    )?;
    assert_eq!(report.faults.len(), 1);
    let state = recovered
        .snapshot(&fleet.first)
        .ok_or_else(|| anyhow::anyhow!("missing recovered owner"))?;
    assert!(state.restart_pending);
    assert_eq!(state.restart_attempt, 1);
    assert_eq!(
        std::fs::read(run_root.join(RESTART_JOURNAL_FILE))?,
        budget_before
    );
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
