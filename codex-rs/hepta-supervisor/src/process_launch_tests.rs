use super::*;
use pretty_assertions::assert_eq;

use std::io::ErrorKind;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

fn first_record(fleet: &TestFleet) -> Result<codex_hepta_fleet::AgentRecord, SupervisorError> {
    fleet.registry.load_agent(&fleet.first).map_err(Into::into)
}
fn native_driver() -> Result<crate::UnixProcessDriver, SupervisorError> {
    crate::UnixProcessDriver::new(8).map_err(|error| SupervisorError::Invalid(error.to_string()))
}
#[derive(Default)]
struct OwnedTestChild {
    child: Option<Child>,
    calls: usize,
}
impl Drop for OwnedTestChild {
    fn drop(&mut self) {
        if let Some(mut child) = self.child.take() {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}
struct AmbiguousRealDriver {
    owned: Arc<Mutex<OwnedTestChild>>,
}
impl ProcessDriver for AmbiguousRealDriver {
    type Process = FakeProcess;
    fn spawn(
        &mut self,
        _spec: &SpawnSpec,
    ) -> Result<SpawnedProcess<FakeProcess>, ProcessDriverError> {
        let mut state = self.owned.lock().expect("owned child fixture");
        state.calls += 1;
        assert!(
            state.child.is_none(),
            "a pending launch must never be repeated"
        );
        state.child = Some(
            Command::new("/bin/sleep")
                .arg("30")
                .stdin(Stdio::null())
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .spawn()?,
        );
        Err(ProcessDriverError::new(
            "fixture lost the return after actual child creation",
        ))
    }
    fn adopt(&mut self, _spec: &AdoptSpec) -> Result<Adoption<FakeProcess>, ProcessDriverError> {
        Err(ProcessDriverError::new(
            "an unleased child cannot be adopted by guessing",
        ))
    }
}
struct ToggleDriver {
    inner: FakeDriver,
    unknown: Arc<AtomicBool>,
    calls: Arc<AtomicUsize>,
}
impl ProcessDriver for ToggleDriver {
    type Process = FakeProcess;
    fn spawn(
        &mut self,
        spec: &SpawnSpec,
    ) -> Result<SpawnedProcess<FakeProcess>, ProcessDriverError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        if self.unknown.load(Ordering::SeqCst) {
            return Err(ProcessDriverError::new("unclassified main launch failure"));
        }
        self.inner.spawn(spec)
    }
    fn adopt(&mut self, spec: &AdoptSpec) -> Result<Adoption<FakeProcess>, ProcessDriverError> {
        self.inner.adopt(spec)
    }
}

#[test]
fn idle_tick_checks_the_launch_witness_without_starting_or_rewriting() -> Result<(), SupervisorError>
{
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (mut supervisor, _) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    let before = first_record(&fleet)?;
    let witness = before
        .layout
        .run_root()
        .join("supervisor-launch-attempt.json");
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert!(!witness.exists());

    let malformed = b"not a launch witness\n";
    std::fs::write(&witness, malformed)?;
    let report = supervisor.tick(now);
    assert_eq!(report.faults.len(), 1);
    assert_eq!(report.faults[0].agent_id, fleet.first);
    assert_eq!(std::fs::read(&witness)?, malformed);
    assert_eq!(first_record(&fleet)?.lifecycle, before.lifecycle);
    assert_eq!(control.spawn_count(&fleet.first), 0);
    Ok(())
}

#[test]
fn actual_child_after_generic_error_stays_fenced_across_recovery() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let owned = Arc::new(Mutex::new(OwnedTestChild::default()));
    let now = Instant::now();
    let (mut supervisor, _) = Supervisor::recover(
        fleet.registry.clone(),
        AmbiguousRealDriver {
            owned: owned.clone(),
        },
        config(),
        now,
    )?;
    assert!(matches!(
        supervisor.start(&fleet.first, command()?, now),
        Err(SupervisorError::Driver { .. })
    ));
    let before = first_record(&fleet)?;
    assert_eq!(before.lifecycle.lifecycle, AgentLifecycle::Starting);
    assert!(crate::lease::read_lease(before.layout.run_root())?.is_none());
    let witness_path = before
        .layout
        .run_root()
        .join("supervisor-launch-attempt.json");
    let witness_bytes = std::fs::read(&witness_path)?;
    {
        let mut state = owned.lock().expect("owned child");
        assert_eq!(state.calls, 1);
        assert!(
            state
                .child
                .as_mut()
                .expect("actual child")
                .try_wait()?
                .is_none()
        );
    }
    drop(supervisor);
    let (mut recovered, report) = Supervisor::recover(
        fleet.registry.clone(),
        AmbiguousRealDriver {
            owned: owned.clone(),
        },
        config(),
        now,
    )?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(first_record(&fleet)?.lifecycle, before.lifecycle);
    assert!(matches!(
        recovered.start(&fleet.first, command()?, now),
        Err(SupervisorError::UnresolvedLaunch(_))
    ));
    assert!(matches!(
        recovered.restart(&fleet.first, now),
        Err(SupervisorError::UnresolvedLaunch(_))
    ));
    assert_eq!(std::fs::read(&witness_path)?, witness_bytes);
    assert!(
        !recovered
            .snapshot(&fleet.first)
            .expect("owner")
            .events
            .iter()
            .any(|event| event.kind == SupervisorEventKind::OrphanMissing)
    );
    let mut state = owned.lock().expect("owned child");
    assert_eq!(state.calls, 1);
    assert!(
        state
            .child
            .as_mut()
            .expect("same actual child")
            .try_wait()?
            .is_none()
    );
    Ok(())
}

#[test]
fn unix_pre_creation_refusal_allows_a_later_distinct_launch() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let marker = fleet._temp.path().join("must-not-run");
    let args = vec![
        "-c".into(),
        "printf created > \"$1\"".into(),
        "launch-test".into(),
        marker.as_os_str().to_owned(),
        std::ffi::OsString::from("invalid\0argument"),
    ];
    let invalid = AgentCommand::new("/bin/sh", args)?;
    let (mut supervisor, _) = Supervisor::recover(
        fleet.registry.clone(),
        native_driver()?,
        config(),
        Instant::now(),
    )?;
    assert!(matches!(
        supervisor.start(&fleet.first, invalid, Instant::now()),
        Err(SupervisorError::Driver { .. })
    ));
    assert!(!marker.exists());
    let failed = first_record(&fleet)?;
    assert_eq!(failed.lifecycle.lifecycle, AgentLifecycle::Failed);
    let refused =
        crate::process_launch_witness::read(failed.layout.run_root())?.expect("refusal record");
    assert!(refused.settled_before_creation());
    let valid = AgentCommand::new("/bin/sh", vec!["-c".into(), "exit 0".into()])?;
    supervisor.start(&fleet.first, valid, Instant::now())?;
    assert!(
        supervisor
            .snapshot(&fleet.first)
            .expect("real replacement")
            .active
    );
    let deadline = Instant::now() + Duration::from_secs(5);
    while supervisor.snapshot(&fleet.first).expect("owner").active {
        assert!(Instant::now() < deadline, "owned shell must be reaped");
        assert_eq!(supervisor.tick(Instant::now()), TickReport::default());
        std::thread::sleep(Duration::from_millis(10));
    }
    assert!(!marker.exists());
    Ok(())
}

#[test]
fn generic_os_spawn_error_keeps_the_durable_launch_fence() -> Result<(), SupervisorError> {
    assert!(!ProcessDriverError::new("unknown").process_creation_was_not_attempted());
    assert!(
        !ProcessDriverError::from(std::io::Error::from(ErrorKind::NotFound))
            .process_creation_was_not_attempted()
    );
    let fleet = TestFleet::new()?;
    let missing = AgentCommand::new(fleet._temp.path().join("missing-executable"), Vec::new())?;
    let (mut supervisor, _) = Supervisor::recover(
        fleet.registry.clone(),
        native_driver()?,
        config(),
        Instant::now(),
    )?;
    assert!(matches!(
        supervisor.start(&fleet.first, missing, Instant::now()),
        Err(SupervisorError::Driver { .. })
    ));
    let record = first_record(&fleet)?;
    assert_eq!(record.lifecycle.lifecycle, AgentLifecycle::Starting);
    let witness =
        crate::process_launch_witness::read(record.layout.run_root())?.expect("pending call");
    assert!(!witness.completed());
    assert!(!witness.before_creation());
    drop(supervisor);
    let (_, report) = Supervisor::recover(
        fleet.registry.clone(),
        native_driver()?,
        config(),
        Instant::now(),
    )?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(first_record(&fleet)?.lifecycle, record.lifecycle);
    Ok(())
}

#[test]
fn unknown_restart_keeps_one_canonical_claim_without_redrive() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let unknown = Arc::new(AtomicBool::new(false));
    let calls = Arc::new(AtomicUsize::new(0));
    let driver = ToggleDriver {
        inner: control.driver(),
        unknown: unknown.clone(),
        calls: calls.clone(),
    };
    let now = Instant::now();
    let (mut supervisor, _) = Supervisor::recover(fleet.registry.clone(), driver, config(), now)?;
    supervisor.start(&fleet.first, command()?, now)?;
    control.set_healthy(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    supervisor.restart(&fleet.first, now)?;
    control.set_drained(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    control.set_exit(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    unknown.store(true, Ordering::SeqCst);
    assert_eq!(
        supervisor.tick(now + Duration::from_millis(2)).faults.len(),
        1
    );
    let record = first_record(&fleet)?;
    let journal = record
        .layout
        .run_root()
        .join(crate::restart_journal::RESTART_JOURNAL_FILE);
    let before = std::fs::read(&journal)?;
    let snapshot = supervisor.snapshot(&fleet.first).expect("pending owner");
    assert!(snapshot.restart_pending);
    assert_eq!(snapshot.restart_attempt, 1);
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    for delta in [20, 40, 80] {
        assert_eq!(
            supervisor
                .tick(now + Duration::from_millis(delta))
                .faults
                .len(),
            1
        );
    }
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    assert_eq!(std::fs::read(&journal)?, before);
    assert!(matches!(
        supervisor.restart(&fleet.first, now),
        Err(SupervisorError::UnresolvedLaunch(_))
    ));
    assert_eq!(std::fs::read(&journal)?, before);
    Ok(())
}

#[test]
fn pre_creation_refusal_resumes_only_its_exact_failed_successor() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    control.reject_spawn_program(fake_program("hepta-agentd"));
    let (mut supervisor, _) = Supervisor::recover(
        fleet.registry.clone(),
        control.driver(),
        config(),
        Instant::now(),
    )?;
    let outcome = crate::durability::with_qualification_fault(
        "launch_lifecycle.directory_sync",
        ErrorKind::Other,
        || {
            supervisor.start(
                &fleet.first,
                command().expect("fixture command"),
                Instant::now(),
            )
        },
    );
    assert!(outcome.is_err());
    let failed = first_record(&fleet)?;
    assert_eq!(failed.lifecycle.lifecycle, AgentLifecycle::Failed);
    assert!(
        !crate::process_launch_witness::read(failed.layout.run_root())?
            .expect("unacknowledged")
            .completed()
    );
    drop(supervisor);
    let (mut recovered, report) = Supervisor::recover(
        fleet.registry.clone(),
        control.driver(),
        config(),
        Instant::now(),
    )?;
    assert_eq!(report, TickReport::default());
    assert_eq!(first_record(&fleet)?.lifecycle, failed.lifecycle);
    assert!(
        crate::process_launch_witness::read(failed.layout.run_root())?
            .expect("acknowledged")
            .settled_before_creation()
    );
    assert_eq!(recovered.tick(Instant::now()), TickReport::default());
    assert_eq!(control.spawn_count(&fleet.first), 0);
    assert_eq!(first_record(&fleet)?.lifecycle, failed.lifecycle);
    Ok(())
}

#[test]
fn old_refusal_cannot_claim_a_later_external_generation() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    control.reject_spawn_program(fake_program("hepta-agentd"));
    let (mut supervisor, _) = Supervisor::recover(
        fleet.registry.clone(),
        control.driver(),
        config(),
        Instant::now(),
    )?;
    assert!(
        crate::durability::with_qualification_fault(
            "launch_lifecycle.directory_sync",
            ErrorKind::Other,
            || supervisor.start(
                &fleet.first,
                command().expect("fixture command"),
                Instant::now()
            ),
        )
        .is_err()
    );
    let failed = first_record(&fleet)?;
    let later = fleet.registry.compare_and_transition(
        &fleet.first,
        failed.lifecycle.generation,
        AgentLifecycle::Starting,
    )?;
    fleet.registry.compare_and_transition(
        &fleet.first,
        later.generation,
        AgentLifecycle::Failed,
    )?;
    let external = first_record(&fleet)?;
    let path = external
        .layout
        .run_root()
        .join("supervisor-launch-attempt.json");
    let before = std::fs::read(&path)?;
    drop(supervisor);
    let (mut recovered, report) = Supervisor::recover(
        fleet.registry.clone(),
        control.driver(),
        config(),
        Instant::now(),
    )?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(first_record(&fleet)?.lifecycle, external.lifecycle);
    assert!(matches!(
        recovered.start(&fleet.first, command()?, Instant::now()),
        Err(SupervisorError::UnresolvedLaunch(_))
    ));
    assert_eq!(std::fs::read(&path)?, before);
    assert_eq!(control.spawn_count(&fleet.first), 0);
    Ok(())
}

#[test]
fn lease_handoff_acknowledgement_loss_keeps_the_original_handle() -> Result<(), SupervisorError> {
    for point in ["launch_lease.file_sync", "launch_handoff.directory_sync"] {
        let fleet = TestFleet::new()?;
        let control = FakeControl::default();
        let now = Instant::now();
        let (mut supervisor, _) =
            Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
        assert!(
            crate::durability::with_qualification_fault(point, ErrorKind::Other, || supervisor
                .start(&fleet.first, command().expect("fixture command"), now),)
            .is_err()
        );
        assert!(
            supervisor
                .snapshot(&fleet.first)
                .expect("retained runtime")
                .active
        );
        assert_eq!(control.spawn_count(&fleet.first), 1);
        let before = first_record(&fleet)?;
        let lease =
            crate::lease::read_lease(before.layout.run_root())?.expect("exact published lease");
        let witness =
            crate::process_launch_witness::read(before.layout.run_root())?.expect("handoff record");
        assert_eq!(
            witness.completed(),
            point == "launch_handoff.directory_sync"
        );
        // Even when the matching HandedOff bytes survived rename, the caller
        // has not acknowledged them. A fresh sync failure must still fail.
        let retry = crate::durability::with_qualification_fault(
            "launch_handoff.file_sync",
            ErrorKind::Other,
            || supervisor.tick(now),
        );
        assert_eq!(retry.faults.len(), 1);
        assert!(
            supervisor
                .snapshot(&fleet.first)
                .expect("same retained runtime")
                .active
        );
        assert_eq!(control.spawn_count(&fleet.first), 1);
        assert_eq!(
            crate::lease::read_lease(before.layout.run_root())?,
            Some(lease.clone())
        );
        assert_eq!(supervisor.tick(now), TickReport::default());
        assert!(
            crate::process_launch_witness::read(before.layout.run_root())?
                .expect("durable handoff")
                .owns_handoff(&lease)
        );
        control.set_healthy(&fleet.first);
        assert_eq!(supervisor.tick(now), TickReport::default());
        assert_eq!(control.spawn_count(&fleet.first), 1);
    }
    Ok(())
}

#[test]
fn pending_launch_cannot_claim_or_remove_a_foreign_lease() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let now = Instant::now();
    let (mut supervisor, _) =
        Supervisor::recover(fleet.registry.clone(), native_driver()?, config(), now)?;
    let missing = AgentCommand::new(fleet._temp.path().join("missing-binary"), Vec::new())?;
    assert!(supervisor.start(&fleet.first, missing, now).is_err());
    let record = first_record(&fleet)?;
    let foreign = crate::lease::ProcessLease {
        schema_version: crate::lease::PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: fleet.first.clone(),
        spawn_generation: record.lifecycle.generation,
        release_id: ReleaseId::parse("foreign-release")?,
        identity: ProcessIdentity::new(42, "foreign-identity")?,
    };
    crate::lease::write_lease(record.layout.run_root(), &foreign)?;
    let lease_path = record.layout.run_root().join("supervisor-process.json");
    let before = std::fs::read(&lease_path)?;
    drop(supervisor);
    let (_, report) = Supervisor::recover(fleet.registry.clone(), native_driver()?, config(), now)?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(std::fs::read(&lease_path)?, before);
    assert_eq!(
        crate::lease::read_lease(record.layout.run_root())?,
        Some(foreign)
    );
    assert_eq!(first_record(&fleet)?.lifecycle, record.lifecycle);
    Ok(())
}

#[test]
fn unknown_target_launch_does_not_begin_an_automatic_rollback() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let unknown = Arc::new(AtomicBool::new(false));
    let calls = Arc::new(AtomicUsize::new(0));
    let driver = ToggleDriver {
        inner: control.driver(),
        unknown: unknown.clone(),
        calls: calls.clone(),
    };
    let now = Instant::now();
    let (mut supervisor, _) = Supervisor::recover(fleet.registry.clone(), driver, config(), now)?;
    let source = admitted_release(&fleet, &fleet.first, "launch-source")?;
    let target = admitted_release(&fleet, &fleet.first, "launch-target")?;
    supervisor.start_release(&fleet.first, source, now)?;
    control.set_healthy(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    supervisor.upgrade(&fleet.first, target, now)?;
    control.set_drained(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    unknown.store(true, Ordering::SeqCst);
    control.set_exit(&fleet.first);
    assert_eq!(supervisor.tick(now).faults.len(), 1);
    let record = first_record(&fleet)?;
    let transaction =
        crate::release_transaction::read_release_transaction(record.layout.run_root())
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
            .expect("durable target phase");
    assert_eq!(
        transaction.phase,
        crate::release_transaction::ReleaseTransactionPhase::TargetStarting
    );
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    assert_eq!(
        supervisor
            .tick(now + Duration::from_millis(20))
            .faults
            .len(),
        1
    );
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    let after = crate::release_transaction::read_release_transaction(record.layout.run_root())
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        .expect("retained transaction");
    assert_eq!(after, transaction);
    assert!(
        !supervisor
            .snapshot(&fleet.first)
            .expect("owner")
            .events
            .iter()
            .any(|event| matches!(
                event.kind,
                SupervisorEventKind::AutomaticRollbackQueued { .. }
            ))
    );
    Ok(())
}

#[test]
fn completed_handoff_does_not_adopt_or_remove_a_different_full_lease() -> Result<(), SupervisorError>
{
    for mutate_release in [false, true] {
        let fleet = TestFleet::new()?;
        let control = FakeControl::default();
        let now = Instant::now();
        let (mut supervisor, _) =
            Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
        supervisor.start(&fleet.first, command()?, now)?;
        let record = first_record(&fleet)?;
        let original =
            crate::lease::read_lease(record.layout.run_root())?.expect("exact original lease");
        assert!(
            crate::process_launch_witness::read(record.layout.run_root())?
                .expect("completed handoff")
                .owns_handoff(&original)
        );
        let mut foreign = original.clone();
        if mutate_release {
            foreign.release_id = ReleaseId::parse("foreign-release")?;
        } else {
            foreign.identity = ProcessIdentity::new(999, "foreign-exact-generation")?;
        }
        assert_eq!(foreign.agent_id, original.agent_id);
        assert_eq!(foreign.spawn_generation, original.spawn_generation);
        let lease_path = record.layout.run_root().join("supervisor-process.json");
        std::fs::write(
            &lease_path,
            serde_json::to_vec(&foreign)
                .map_err(|error| SupervisorError::Invalid(error.to_string()))?,
        )?;
        let lease_bytes = std::fs::read(&lease_path)?;
        drop(supervisor);
        let (recovered, report) =
            Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
        assert_eq!(report.faults.len(), 1);
        assert!(
            !recovered
                .snapshot(&fleet.first)
                .expect("fenced owner")
                .active
        );
        assert_eq!(first_record(&fleet)?.lifecycle, record.lifecycle);
        assert_eq!(std::fs::read(&lease_path)?, lease_bytes);
        assert_eq!(control.spawn_count(&fleet.first), 1);
        assert_eq!(control.counts(&fleet.first), (0, 0, 0));
    }
    Ok(())
}

#[test]
fn tick_sweep_rechecks_a_witness_created_between_owners() -> Result<(), SupervisorError> {
    use std::os::unix::fs::PermissionsExt;

    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (mut supervisor, recovery) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(recovery, TickReport::default());
    let launch_fleet = crate::process_launch_settlement::TickLaunchFleet::new();
    assert_eq!(
        supervisor.tick_agent(&fleet.first, now, &launch_fleet),
        TickReport::default()
    );
    let cached = launch_fleet
        .get()
        .expect("validated sweep snapshot")
        .clone();
    let before = fleet.registry.load_agent(&fleet.second)?;
    let witness_path = before
        .layout
        .run_root()
        .join("supervisor-launch-attempt.json");
    assert!(!witness_path.exists());

    let malformed = b"not a launch witness\n";
    std::fs::write(&witness_path, malformed)?;
    std::fs::set_permissions(
        &witness_path,
        std::fs::Permissions::from_mode(/*mode*/ 0o600),
    )?;
    let expected_error = crate::process_launch_witness::read(before.layout.run_root())
        .expect_err("the new witness is malformed")
        .to_string();
    assert_eq!(
        supervisor.tick_agent(&fleet.second, now, &launch_fleet),
        TickReport {
            faults: vec![crate::AgentFault {
                agent_id: fleet.second.clone(),
                message: expected_error,
            }],
        }
    );
    assert_eq!(std::fs::read(&witness_path)?, malformed);
    assert_eq!(
        fleet.registry.load_agent(&fleet.second)?.lifecycle,
        before.lifecycle
    );
    assert_eq!(control.spawn_count(&fleet.first), 0);
    assert_eq!(control.spawn_count(&fleet.second), 0);
    assert_eq!(launch_fleet.get(), Some(&cached));
    Ok(())
}

#[test]
fn tick_sweep_revalidates_peers_before_resuming_refusal() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    control.reject_spawn_program(fake_program("hepta-agentd"));
    let now = Instant::now();
    let (mut supervisor, recovery) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(recovery, TickReport::default());
    let launch_fleet = crate::process_launch_settlement::TickLaunchFleet::new();
    assert_eq!(
        supervisor.tick_agent(&fleet.first, now, &launch_fleet),
        TickReport::default()
    );
    let cached = launch_fleet
        .get()
        .expect("validated sweep snapshot")
        .clone();
    let refused_command = command()?;
    let refused = crate::durability::with_qualification_fault(
        "launch_lifecycle.directory_sync",
        ErrorKind::Other,
        || supervisor.start(&fleet.second, refused_command, now),
    );
    assert!(refused.is_err());
    let failed = fleet.registry.load_agent(&fleet.second)?;
    assert_eq!(failed.lifecycle.lifecycle, AgentLifecycle::Failed);
    let pending = crate::process_launch_witness::read(failed.layout.run_root())?
        .expect("unacknowledged pre-creation refusal");
    assert!(pending.before_creation());
    assert!(!pending.completed());
    assert_ne!(
        cached.agent(&fleet.second).expect("cached peer").lifecycle,
        failed.lifecycle
    );
    let witness_path = failed
        .layout
        .run_root()
        .join("supervisor-launch-attempt.json");
    let witness_before = std::fs::read(&witness_path)?;
    let first = first_record(&fleet)?;
    let original_manifest = std::fs::read(first.layout.agent_config())?;
    std::fs::write(first.layout.agent_config(), b"invalid peer manifest\n")?;
    let expected_error = fleet
        .registry
        .load()
        .expect_err("fresh fleet admission must reject the peer")
        .to_string();

    // If cached admission lets acknowledgement start, this fault makes the
    // error differ from the required peer-admission rejection.
    let report = crate::durability::with_qualification_fault(
        "launch_attempt.file_sync",
        ErrorKind::PermissionDenied,
        || supervisor.tick_agent(&fleet.second, now, &launch_fleet),
    );
    assert_eq!(
        report,
        TickReport {
            faults: vec![crate::AgentFault {
                agent_id: fleet.second.clone(),
                message: expected_error,
            }],
        }
    );
    assert_eq!(std::fs::read(&witness_path)?, witness_before);
    assert_eq!(
        crate::process_launch_witness::read(failed.layout.run_root())?,
        Some(pending)
    );
    assert_eq!(
        fleet.registry.load_agent(&fleet.second)?.lifecycle,
        failed.lifecycle
    );
    assert_eq!(control.spawn_count(&fleet.second), 0);

    std::fs::write(first.layout.agent_config(), &original_manifest)?;
    assert_eq!(
        supervisor.tick_agent(&fleet.second, now, &launch_fleet),
        TickReport::default()
    );
    assert!(
        crate::process_launch_witness::read(failed.layout.run_root())?
            .expect("acknowledged pre-creation refusal")
            .settled_before_creation()
    );
    assert_eq!(
        fleet.registry.load_agent(&fleet.second)?.lifecycle,
        failed.lifecycle
    );
    assert_eq!(first_record(&fleet)?.lifecycle, first.lifecycle);
    assert_eq!(control.spawn_count(&fleet.first), 0);
    assert_eq!(control.spawn_count(&fleet.second), 0);
    assert_eq!(launch_fleet.get(), Some(&cached));
    Ok(())
}

#[path = "process_recovery_owner_tests.rs"]
mod process_recovery_owner_tests;

#[path = "process_launch_publication_tests.rs"]
mod publication_tests;
