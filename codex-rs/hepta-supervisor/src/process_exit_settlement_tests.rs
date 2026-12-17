use super::*;
use pretty_assertions::assert_eq;

#[cfg(unix)]
#[test]
fn observed_exit_resumes_after_lease_unlink_directory_sync_failure() -> Result<(), SupervisorError>
{
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (mut supervisor, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    supervisor.start(&fleet.first, command()?, now)?;
    control.set_healthy(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    supervisor.stop(&fleet.first, now)?;
    let before = fleet.registry.load_agent(&fleet.first)?;
    assert_eq!(before.lifecycle.lifecycle, AgentLifecycle::Draining);
    let counts = control.counts(&fleet.first);
    control.set_exit(&fleet.first);
    let failed = crate::durability::with_qualification_fault(
        "process_lease.directory_sync",
        std::io::ErrorKind::Other,
        || supervisor.tick(now),
    );
    assert_eq!(failed.faults.len(), 1);
    assert!(crate::lease::read_lease(before.layout.run_root())?.is_none());
    assert!(
        supervisor
            .snapshot(&fleet.first)
            .expect("retained owner")
            .active
    );
    assert_eq!(supervisor.tick(now), TickReport::default());
    let after = fleet.registry.load_agent(&fleet.first)?;
    assert_eq!(after.lifecycle.lifecycle, AgentLifecycle::Stopped);
    assert_eq!(after.lifecycle.generation, before.lifecycle.generation + 1);
    let settled = supervisor.snapshot(&fleet.first).expect("settled owner");
    assert!(!settled.active);
    assert!(!settled.restart_pending);
    assert_eq!(control.spawn_count(&fleet.first), 1);
    assert_eq!(control.counts(&fleet.first), counts);
    assert_eq!(
        settled
            .events
            .iter()
            .filter(|event| {
                event.kind
                    == SupervisorEventKind::Exited(ProcessExit {
                        success: true,
                        code: Some(0),
                    })
            })
            .count(),
        1
    );
    Ok(())
}

#[cfg(unix)]
#[test]
fn reopened_owner_preserves_observed_stop_exit_after_lease_unlink_failure()
-> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (mut supervisor, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    supervisor.start(&fleet.first, command()?, now)?;
    control.set_healthy(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    supervisor.stop(&fleet.first, now)?;
    let before = fleet.registry.load_agent(&fleet.first)?;
    assert_eq!(before.lifecycle.lifecycle, AgentLifecycle::Draining);
    let counts = control.counts(&fleet.first);
    control.set_exit(&fleet.first);
    let failed = crate::durability::with_qualification_fault(
        "process_lease.directory_sync",
        std::io::ErrorKind::Other,
        || supervisor.tick(now),
    );
    assert_eq!(failed.faults.len(), 1);
    assert!(crate::lease::read_lease(before.layout.run_root())?.is_none());
    drop(supervisor);
    let (recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    let after = fleet.registry.load_agent(&fleet.first)?;
    assert_eq!(after.lifecycle.lifecycle, AgentLifecycle::Stopped);
    assert_eq!(after.lifecycle.generation, before.lifecycle.generation + 1);
    let settled = recovered.snapshot(&fleet.first).expect("recovered exit");
    assert!(!settled.active);
    assert!(!settled.restart_pending);
    assert_eq!(control.spawn_count(&fleet.first), 1);
    assert_eq!(control.counts(&fleet.first), counts);
    assert!(settled.events.iter().any(|event| {
        event.kind
            == SupervisorEventKind::Exited(ProcessExit {
                success: true,
                code: Some(0),
            })
    }));
    assert!(
        !settled
            .events
            .iter()
            .any(|event| { event.kind == SupervisorEventKind::OrphanMissing })
    );
    Ok(())
}

struct ExitFixture {
    fleet: TestFleet,
    control: FakeControl,
    supervisor: Supervisor<FakeDriver>,
    now: Instant,
    before: codex_hepta_fleet::AgentRecord,
}

impl ExitFixture {
    fn draining() -> Result<Self, SupervisorError> {
        let fleet = TestFleet::new()?;
        let control = FakeControl::default();
        let now = Instant::now();
        let (mut supervisor, report) =
            Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
        assert_eq!(report, TickReport::default());
        supervisor.start(&fleet.first, command()?, now)?;
        control.set_healthy(&fleet.first);
        assert_eq!(supervisor.tick(now), TickReport::default());
        supervisor.stop(&fleet.first, now)?;
        let before = fleet.registry.load_agent(&fleet.first)?;
        assert_eq!(before.lifecycle.lifecycle, AgentLifecycle::Draining);
        control.set_exit(&fleet.first);
        Ok(Self {
            fleet,
            control,
            supervisor,
            now,
            before,
        })
    }

    fn failed_tick(&mut self, point: &str) -> TickReport {
        crate::durability::with_qualification_fault(point, std::io::ErrorKind::Other, || {
            self.supervisor.tick(self.now)
        })
    }
}

#[test]
fn matching_observed_exit_requires_file_and_parent_resynchronization() -> Result<(), SupervisorError>
{
    for point in ["observed_exit.file_sync", "observed_exit.directory_sync"] {
        let mut fixture = ExitFixture::draining()?;
        let root = fixture.before.layout.run_root().to_path_buf();
        let lease = crate::lease::read_lease(&root)?;
        let counts = fixture.control.counts(&fixture.fleet.first);
        // The original publication is visible, but its acknowledgement failed.
        assert_eq!(
            fixture
                .failed_tick("observed_exit.publication_ack")
                .faults
                .len(),
            1
        );
        let bytes = std::fs::read(root.join("supervisor-observed-exit.json"))?;
        assert_eq!(fixture.failed_tick(point).faults.len(), 1);
        assert_eq!(
            std::fs::read(root.join("supervisor-observed-exit.json"))?,
            bytes
        );
        assert_eq!(crate::lease::read_lease(&root)?, lease);
        assert_eq!(
            fixture
                .fleet
                .registry
                .load_agent(&fixture.fleet.first)?
                .lifecycle,
            fixture.before.lifecycle
        );
        assert_eq!(fixture.control.counts(&fixture.fleet.first), counts);
        assert_eq!(fixture.supervisor.tick(fixture.now), TickReport::default());
        assert_eq!(
            fixture
                .fleet
                .registry
                .load_agent(&fixture.fleet.first)?
                .lifecycle
                .generation,
            fixture.before.lifecycle.generation + 1
        );
        assert!(crate::lease::read_lease(&root)?.is_none());
    }
    Ok(())
}

#[test]
fn exact_successor_and_completed_replay_do_not_repeat_the_transition() -> Result<(), SupervisorError>
{
    let mut fixture = ExitFixture::draining()?;
    let root = fixture.before.layout.run_root().to_path_buf();
    let counts = fixture.control.counts(&fixture.fleet.first);
    // The lifecycle CAS published its successor; its required acknowledgement fails.
    assert_eq!(
        fixture
            .failed_tick("observed_exit_lifecycle.file_sync")
            .faults
            .len(),
        1
    );
    let successor = fixture
        .fleet
        .registry
        .load_agent(&fixture.fleet.first)?
        .lifecycle;
    assert_eq!(
        successor.generation,
        fixture.before.lifecycle.generation + 1
    );
    assert_eq!(successor.lifecycle, AgentLifecycle::Stopped);
    assert!(
        !crate::process_exit_witness::read(&root)?
            .expect("observed")
            .completed()
    );
    assert!(crate::lease::read_lease(&root)?.is_none());

    // This time Completed was published, but its acknowledgement was lost.
    assert_eq!(
        fixture
            .failed_tick("observed_exit.publication_ack")
            .faults
            .len(),
        1
    );
    assert!(
        crate::process_exit_witness::read(&root)?
            .expect("completed")
            .completed()
    );
    let completed_bytes = std::fs::read(root.join("supervisor-observed-exit.json"))?;
    assert_eq!(fixture.supervisor.tick(fixture.now), TickReport::default());
    assert_eq!(
        std::fs::read(root.join("supervisor-observed-exit.json"))?,
        completed_bytes
    );
    assert_eq!(
        fixture
            .fleet
            .registry
            .load_agent(&fixture.fleet.first)?
            .lifecycle,
        successor
    );
    assert_eq!(fixture.control.counts(&fixture.fleet.first), counts);
    let snapshot = fixture
        .supervisor
        .snapshot(&fixture.fleet.first)
        .expect("settled");
    assert_eq!(
        snapshot
            .events
            .iter()
            .filter(|event| matches!(event.kind, SupervisorEventKind::Exited(_)))
            .count(),
        1
    );
    assert!(
        !snapshot
            .events
            .iter()
            .any(|event| matches!(event.kind, SupervisorEventKind::GenerationFenced { .. }))
    );

    drop(fixture.supervisor);
    let (mut recovered, report) = Supervisor::recover(
        fixture.fleet.registry.clone(),
        fixture.control.driver(),
        config(),
        fixture.now,
    )?;
    assert_eq!(report, TickReport::default());
    assert!(
        !recovered
            .snapshot(&fixture.fleet.first)
            .expect("completed owner")
            .active
    );
    recovered.start(&fixture.fleet.first, command()?, fixture.now)?;
    let next_lease = crate::lease::read_lease(&root)?.expect("new lease");
    assert_eq!(next_lease.spawn_generation, successor.generation + 1);
    assert_eq!(
        std::fs::read(root.join("supervisor-observed-exit.json"))?,
        completed_bytes
    );
    drop(recovered);
    let (adopted, report) = Supervisor::recover(
        fixture.fleet.registry.clone(),
        fixture.control.driver(),
        config(),
        fixture.now,
    )?;
    assert_eq!(report, TickReport::default());
    assert!(
        adopted
            .snapshot(&fixture.fleet.first)
            .expect("new owner")
            .active
    );
    assert_eq!(crate::lease::read_lease(&root)?, Some(next_lease));
    assert_eq!(fixture.control.spawn_count(&fixture.fleet.first), 2);
    assert_eq!(
        std::fs::read(root.join("supervisor-observed-exit.json"))?,
        completed_bytes
    );
    Ok(())
}

#[test]
fn missing_lease_without_an_observation_cannot_settle_the_exit() -> Result<(), SupervisorError> {
    let mut fixture = ExitFixture::draining()?;
    let root = fixture.before.layout.run_root().to_path_buf();
    let lease = crate::lease::read_lease(&root)?.expect("published lease");
    crate::lease::remove_lease(&root, &lease)?;
    let counts = fixture.control.counts(&fixture.fleet.first);
    assert_eq!(fixture.supervisor.tick(fixture.now).faults.len(), 1);
    assert!(crate::process_exit_witness::read(&root)?.is_none());
    assert_eq!(
        fixture
            .fleet
            .registry
            .load_agent(&fixture.fleet.first)?
            .lifecycle,
        fixture.before.lifecycle
    );
    assert_eq!(fixture.control.counts(&fixture.fleet.first), counts);
    assert_eq!(fixture.control.spawn_count(&fixture.fleet.first), 1);
    crate::lease::write_lease(&root, &lease)?;
    assert_eq!(fixture.supervisor.tick(fixture.now), TickReport::default());
    assert_eq!(
        fixture
            .fleet
            .registry
            .load_agent(&fixture.fleet.first)?
            .lifecycle
            .lifecycle,
        AgentLifecycle::Stopped
    );
    Ok(())
}

#[test]
fn acknowledged_exit_cannot_remove_a_foreign_process_lease() -> Result<(), SupervisorError> {
    let mut fixture = ExitFixture::draining()?;
    let root = fixture.before.layout.run_root().to_path_buf();
    assert_eq!(
        fixture
            .failed_tick("observed_exit.publication_ack")
            .faults
            .len(),
        1
    );
    let original = crate::lease::read_lease(&root)?.expect("original lease");
    let mut foreign = original.clone();
    foreign.identity = ProcessIdentity::new(/*system_id*/ 99_999, "foreign-incarnation")?;
    crate::lease::remove_lease(&root, &original)?;
    crate::lease::write_lease(&root, &foreign)?;
    let lease_bytes = std::fs::read(root.join("supervisor-process.json"))?;
    let counts = fixture.control.counts(&fixture.fleet.first);
    assert_eq!(fixture.supervisor.tick(fixture.now).faults.len(), 1);
    assert_eq!(
        std::fs::read(root.join("supervisor-process.json"))?,
        lease_bytes
    );
    assert_eq!(
        fixture
            .fleet
            .registry
            .load_agent(&fixture.fleet.first)?
            .lifecycle,
        fixture.before.lifecycle
    );
    assert_eq!(fixture.control.counts(&fixture.fleet.first), counts);
    drop(fixture.supervisor);
    assert!(matches!(
        Supervisor::recover(
            fixture.fleet.registry.clone(),
            fixture.control.driver(),
            config(),
            fixture.now,
        ),
        Err(SupervisorError::CorruptLease(_))
    ));
    assert_eq!(
        std::fs::read(root.join("supervisor-process.json"))?,
        lease_bytes
    );
    assert_eq!(fixture.control.spawn_count(&fixture.fleet.first), 1);
    Ok(())
}

#[test]
fn old_observation_cannot_claim_an_arbitrary_later_generation() -> Result<(), SupervisorError> {
    let mut fixture = ExitFixture::draining()?;
    let root = fixture.before.layout.run_root().to_path_buf();
    assert_eq!(
        fixture
            .failed_tick("observed_exit.publication_ack")
            .faults
            .len(),
        1
    );
    let stopped = fixture.fleet.registry.compare_and_transition(
        &fixture.fleet.first,
        fixture.before.lifecycle.generation,
        AgentLifecycle::Stopped,
    )?;
    let later = fixture.fleet.registry.compare_and_transition(
        &fixture.fleet.first,
        stopped.generation,
        AgentLifecycle::Starting,
    )?;
    let lease_bytes = std::fs::read(root.join("supervisor-process.json"))?;
    let witness_bytes = std::fs::read(root.join("supervisor-observed-exit.json"))?;
    let counts = fixture.control.counts(&fixture.fleet.first);
    assert_eq!(fixture.supervisor.tick(fixture.now).faults.len(), 1);
    assert_eq!(
        fixture
            .fleet
            .registry
            .load_agent(&fixture.fleet.first)?
            .lifecycle,
        later
    );
    assert_eq!(
        std::fs::read(root.join("supervisor-process.json"))?,
        lease_bytes
    );
    assert_eq!(
        std::fs::read(root.join("supervisor-observed-exit.json"))?,
        witness_bytes
    );
    assert_eq!(fixture.control.counts(&fixture.fleet.first), counts);
    drop(fixture.supervisor);
    assert!(matches!(
        Supervisor::recover(
            fixture.fleet.registry.clone(),
            fixture.control.driver(),
            config(),
            fixture.now,
        ),
        Err(SupervisorError::CorruptLease(_))
    ));
    assert_eq!(
        fixture
            .fleet
            .registry
            .load_agent(&fixture.fleet.first)?
            .lifecycle,
        later
    );
    assert_eq!(fixture.control.spawn_count(&fixture.fleet.first), 1);
    Ok(())
}

#[test]
fn exit_acknowledgement_retry_preserves_the_canonical_restart_claim() -> Result<(), SupervisorError>
{
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (mut supervisor, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    supervisor.start_release(
        &fleet.first,
        admitted_release(&fleet, &fleet.first, "observed-exit-restart")?,
        now,
    )?;
    control.set_healthy(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    let record = fleet.registry.load_agent(&fleet.first)?;
    control.set_exit(&fleet.first);
    let failed = crate::durability::with_qualification_fault(
        "process_lease.directory_sync",
        std::io::ErrorKind::Other,
        || supervisor.tick(now),
    );
    assert_eq!(failed.faults.len(), 1);
    let claim = crate::restart_journal::read_main_restart_budget(record.layout.run_root())?
        .expect("durable pending claim");
    assert_eq!((claim.attempts, claim.pending), (1, true));
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert_eq!(
        crate::restart_journal::read_main_restart_budget(record.layout.run_root())?,
        Some(claim)
    );
    assert_eq!(control.spawn_count(&fleet.first), 1);
    assert_eq!(
        supervisor.tick(now + config().restart_backoff_base),
        TickReport::default()
    );
    assert_eq!(control.spawn_count(&fleet.first), 2);
    control.set_healthy(&fleet.first);
    assert_eq!(
        supervisor.tick(now + config().restart_backoff_base),
        TickReport::default()
    );
    let finished = crate::restart_journal::read_main_restart_budget(record.layout.run_root())?
        .expect("retained consumed budget");
    assert_eq!((finished.attempts, finished.pending), (1, false));
    Ok(())
}

#[test]
fn pending_exit_rejects_control_effects_without_consuming_restart_budget()
-> Result<(), SupervisorError> {
    let mut fixture = ExitFixture::draining()?;
    let root = fixture.before.layout.run_root().to_path_buf();
    assert_eq!(
        fixture
            .failed_tick("observed_exit.publication_ack")
            .faults
            .len(),
        1
    );
    let lease = crate::lease::read_lease(&root)?;
    let witness_bytes = std::fs::read(root.join("supervisor-observed-exit.json"))?;
    let claim = crate::restart_journal::read_main_restart_budget(&root)?;
    let counts = fixture.control.counts(&fixture.fleet.first);
    let target = AgentRelease::unversioned(AgentCommand::new(
        fake_program("replacement-agentd"),
        Vec::new(),
    )?)?;
    let results = [
        fixture.supervisor.preflight_drain(&fixture.fleet.first),
        fixture
            .supervisor
            .preflight_stop_or_kill(&fixture.fleet.first),
        fixture.supervisor.preflight_restart(&fixture.fleet.first),
        fixture
            .supervisor
            .preflight_upgrade(&fixture.fleet.first, &target),
        fixture.supervisor.drain(&fixture.fleet.first, fixture.now),
        fixture.supervisor.stop(&fixture.fleet.first, fixture.now),
        fixture.supervisor.kill(&fixture.fleet.first),
        fixture
            .supervisor
            .restart(&fixture.fleet.first, fixture.now),
        fixture
            .supervisor
            .upgrade(&fixture.fleet.first, target, fixture.now),
    ];
    for result in results {
        assert!(matches!(result, Err(SupervisorError::Invalid(message))
            if message.contains("observed exit awaiting durable settlement")));
    }
    assert_eq!(
        crate::restart_journal::read_main_restart_budget(&root)?,
        claim
    );
    assert_eq!(crate::lease::read_lease(&root)?, lease);
    assert_eq!(
        std::fs::read(root.join("supervisor-observed-exit.json"))?,
        witness_bytes
    );
    assert_eq!(
        fixture
            .fleet
            .registry
            .load_agent(&fixture.fleet.first)?
            .lifecycle,
        fixture.before.lifecycle
    );
    assert_eq!(fixture.control.counts(&fixture.fleet.first), counts);
    assert_eq!(fixture.control.spawn_count(&fixture.fleet.first), 1);
    assert_eq!(fixture.supervisor.tick(fixture.now), TickReport::default());
    Ok(())
}

#[test]
fn exhausted_restart_fault_is_retained_until_unix_exit_cleanup_finishes()
-> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let mut config = config();
    config.restart_max_attempts = 1;
    let (mut supervisor, report) = Supervisor::recover(
        fleet.registry.clone(),
        control.driver(),
        config.clone(),
        now,
    )?;
    assert_eq!(report, TickReport::default());
    supervisor.start_release(
        &fleet.first,
        admitted_release(&fleet, &fleet.first, "exhausted-exit-restart")?,
        now,
    )?;
    control.set_healthy(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    let record = fleet.registry.load_agent(&fleet.first)?;
    let root = record.layout.run_root();
    crate::restart_budget::claim_restart(
        root,
        config.restart_max_attempts,
        config.restart_window,
        config.restart_backoff_base,
    )
    .expect("seed consumed restart");
    crate::restart_budget::complete_restart(root).expect("consume first claim");
    let expected = SupervisorError::RestartBudgetExhausted(fleet.first.clone()).to_string();
    let counts = control.counts(&fleet.first);
    control.set_exit(&fleet.first);
    let blocked = crate::durability::with_qualification_fault(
        "process_lease.directory_sync",
        std::io::ErrorKind::Other,
        || supervisor.tick(now),
    );
    assert_eq!(blocked.faults.len(), 1);
    assert_ne!(blocked.faults[0].message, expected);
    let retained = supervisor.snapshot(&fleet.first).expect("retained owner");
    assert!(retained.active);
    assert!(!retained.healthy);
    let settled = supervisor.tick(now);
    assert_eq!(settled.faults.len(), 1);
    assert_eq!(settled.faults[0].agent_id, fleet.first);
    assert_eq!(settled.faults[0].message, expected);
    assert_eq!(supervisor.tick(now), TickReport::default());
    let retired = supervisor.snapshot(&fleet.first).expect("settled owner");
    assert!(!retired.active);
    assert!(!retired.restart_pending);
    assert_eq!(control.counts(&fleet.first), counts);
    assert_eq!(control.spawn_count(&fleet.first), 1);
    Ok(())
}
