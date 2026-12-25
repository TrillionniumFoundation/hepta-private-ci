use super::*;
use pretty_assertions::assert_eq;

use crate::lease::ProcessLease;
use crate::process_absence_witness;
use crate::process_launch_witness;

fn required<T>(value: Option<T>, what: &str) -> Result<T, SupervisorError> {
    value.ok_or_else(|| SupervisorError::Invalid(what.to_owned()))
}

fn adoption_count(control: &FakeControl) -> Result<usize, SupervisorError> {
    let world = control
        .world
        .lock()
        .map_err(|_| SupervisorError::Invalid("fixture world lock poisoned".to_owned()))?;
    Ok(world.adoption_requests)
}

fn bound_unpublished_owner(
    fleet: &TestFleet,
    control: &FakeControl,
) -> Result<(codex_hepta_fleet::AgentRecord, ProcessLease), SupervisorError> {
    let before = first_record(fleet)?;
    let starting = fleet.registry.compare_and_transition(
        &fleet.first,
        before.lifecycle.generation,
        AgentLifecycle::Starting,
    )?;
    let release = AgentRelease::unversioned(command()?)?;
    let launch = process_launch_witness::begin(
        before.layout.run_root(),
        starting.clone(),
        release.release_id().clone(),
        /*restart_attempt*/ 0,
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
    let spawned = control
        .driver()
        .spawn(&spec)
        .map_err(|error| crate::runtime::driver_error(&fleet.first, error))?;
    let lease = ProcessLease {
        schema_version: crate::lease::PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: fleet.first.clone(),
        spawn_generation: starting.generation,
        release_id: release.release_id().clone(),
        identity: spawned.identity,
    };
    process_launch_witness::bind_owner(before.layout.run_root(), &launch, &lease)?;
    let witness_path = before
        .layout
        .run_root()
        .join("supervisor-launch-attempt.json");
    let bound_bytes = std::fs::read(&witness_path)?;
    process_launch_witness::bind_owner(before.layout.run_root(), &launch, &lease)?;
    assert_eq!(std::fs::read(witness_path)?, bound_bytes);
    drop(spawned.process);
    Ok((first_record(fleet)?, lease))
}

fn missing_published_owner(
    fleet: &TestFleet,
    control: &FakeControl,
    now: Instant,
) -> Result<codex_hepta_fleet::AgentRecord, SupervisorError> {
    let (mut supervisor, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    supervisor.start(&fleet.first, command()?, now)?;
    control.set_exit(&fleet.first);
    drop(supervisor);
    first_record(fleet)
}

#[test]
fn unpublished_bound_owner_is_recovered_fenced_until_exact_failed_exit()
-> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (before, lease) = bound_unpublished_owner(&fleet, &control)?;
    assert!(crate::lease::read_lease(before.layout.run_root())?.is_none());
    let pending = crate::diagnose_recovery(
        before.layout.run_root(),
        &crate::RecoveryDiagnosticContext::default(),
    );
    assert!(pending.recovery_required);
    assert_eq!(
        pending.process_launch_witness_phase.as_deref(),
        Some("owner_bound")
    );
    assert!(pending.process_launch_witness_sha256.is_some());

    let (mut recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    let snapshot = required(
        recovered.snapshot(&fleet.first),
        /*what*/ "recovered owner",
    )?;
    assert!(snapshot.active && snapshot.runtime_fenced && !snapshot.healthy);
    assert_eq!(snapshot.process_system_id, Some(lease.identity.system_id()));
    assert_eq!(snapshot.spawn_generation, Some(lease.spawn_generation));
    assert_eq!(control.counts(&fleet.first), (0, 0, 1));
    assert_eq!(adoption_count(&control)?, 1);
    assert_eq!(control.spawn_count(&fleet.first), 1);
    let failed = first_record(&fleet)?;
    assert_eq!(failed.lifecycle.lifecycle, AgentLifecycle::Failed);
    assert_eq!(failed.lifecycle.generation, before.lifecycle.generation + 1);
    assert_eq!(
        crate::lease::read_lease(failed.layout.run_root())?,
        Some(lease.clone())
    );

    control.set_healthy(&fleet.first);
    assert_eq!(recovered.tick(now), TickReport::default());
    assert!(
        !required(
            recovered.snapshot(&fleet.first),
            /*what*/ "fenced owner"
        )?
        .healthy
    );
    assert!(
        crate::diagnose_recovery(
            failed.layout.run_root(),
            &crate::RecoveryDiagnosticContext::default(),
        )
        .recovery_required
    );
    control.update(&fleet.first, |state| {
        state.exit = Some(ProcessExit {
            success: false,
            code: Some(9),
        });
    });
    assert_eq!(recovered.tick(now), TickReport::default());
    let terminal = required(
        recovered.snapshot(&fleet.first),
        /*what*/ "settled owner",
    )?;
    assert!(!terminal.active && !terminal.restart_pending);
    assert!(terminal.events.iter().any(|event| {
        event.kind
            == SupervisorEventKind::Exited(ProcessExit {
                success: false,
                code: Some(9),
            })
    }));
    assert!(
        !terminal
            .events
            .iter()
            .any(|event| { event.kind == SupervisorEventKind::OrphanMissing })
    );
    assert_eq!(first_record(&fleet)?.lifecycle, failed.lifecycle);
    assert!(crate::lease::read_lease(failed.layout.run_root())?.is_none());
    let diagnostic = crate::diagnose_recovery(
        failed.layout.run_root(),
        &crate::RecoveryDiagnosticContext::default(),
    );
    assert!(!diagnostic.recovery_required);
    assert_eq!(
        diagnostic.process_exit_witness_phase.as_deref(),
        Some("completed")
    );
    assert!(diagnostic.process_exit_witness_sha256.is_some());
    let exit_path = failed
        .layout
        .run_root()
        .join("supervisor-observed-exit.json");
    let completed_bytes = std::fs::read(&exit_path)?;
    drop(recovered);
    let (mut reopened, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    assert_eq!(first_record(&fleet)?.lifecycle, failed.lifecycle);
    assert_eq!(std::fs::read(exit_path)?, completed_bytes);
    reopened.start(&fleet.first, command()?, now)?;
    assert_eq!(control.spawn_count(&fleet.first), 2);
    assert_eq!(
        first_record(&fleet)?.lifecycle.generation,
        failed.lifecycle.generation + 1
    );
    Ok(())
}

#[test]
fn bound_owner_cannot_be_reclassified_as_refusal_or_replace_foreign_lease()
-> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (before, lease) = bound_unpublished_owner(&fleet, &control)?;
    let witness = required(
        process_launch_witness::read(before.layout.run_root())?,
        /*what*/ "bound launch",
    )?;
    let launch_path = before
        .layout
        .run_root()
        .join("supervisor-launch-attempt.json");
    let launch_bytes = std::fs::read(&launch_path)?;
    assert!(
        process_launch_witness::record_before_creation(before.layout.run_root(), &witness,)
            .is_err()
    );
    let foreign = ProcessLease {
        identity: ProcessIdentity::new(
            /*system_id*/ 991,
            /*incarnation*/ "foreign-bound-owner",
        )?,
        ..lease
    };
    assert!(
        process_launch_witness::bind_owner(before.layout.run_root(), &witness, &foreign,).is_err()
    );
    crate::lease::write_lease(before.layout.run_root(), &foreign)?;
    let lease_path = before.layout.run_root().join("supervisor-process.json");
    let lease_bytes = std::fs::read(&lease_path)?;
    let (recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(adoption_count(&control)?, 0);
    assert!(
        !required(
            recovered.snapshot(&fleet.first),
            /*what*/ "rejected owner"
        )?
        .active
    );
    assert_eq!(std::fs::read(launch_path)?, launch_bytes);
    assert_eq!(std::fs::read(lease_path)?, lease_bytes);
    assert_eq!(first_record(&fleet)?.lifecycle, before.lifecycle);
    assert_eq!(control.counts(&fleet.first), (0, 0, 0));
    Ok(())
}

#[test]
fn bound_owner_recovery_fence_survives_lease_publication_ack_loss() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (before, lease) = bound_unpublished_owner(&fleet, &control)?;
    let (interrupted, report) = crate::durability::with_qualification_fault(
        /*point*/ "process_lease.directory_sync",
        ErrorKind::Other,
        || Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now),
    )?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(adoption_count(&control)?, 0);
    assert_eq!(
        crate::lease::read_lease(before.layout.run_root())?,
        Some(lease.clone())
    );
    let witness = required(
        process_launch_witness::read(before.layout.run_root())?,
        /*what*/ "recovering owner",
    )?;
    assert_eq!(witness.phase_label(), "recovering_owner");
    assert_eq!(first_record(&fleet)?.lifecycle, before.lifecycle);
    drop(interrupted);
    let (recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    let snapshot = required(
        recovered.snapshot(&fleet.first),
        /*what*/ "recovered same owner",
    )?;
    assert!(snapshot.active && snapshot.runtime_fenced && !snapshot.healthy);
    assert_eq!(snapshot.process_system_id, Some(lease.identity.system_id()));
    assert_eq!(control.counts(&fleet.first), (0, 0, 1));
    assert_eq!(control.spawn_count(&fleet.first), 1);
    Ok(())
}

#[test]
fn exact_missing_observation_survives_unlink_and_does_not_repeat_adoption()
-> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let before = missing_published_owner(&fleet, &control, now)?;
    let interrupted = crate::durability::with_qualification_fault(
        /*point*/ "process_lease.directory_sync",
        ErrorKind::Other,
        || Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now),
    );
    assert!(interrupted.is_err());
    assert_eq!(adoption_count(&control)?, 1);
    assert!(crate::lease::read_lease(before.layout.run_root())?.is_none());
    assert_eq!(first_record(&fleet)?.lifecycle, before.lifecycle);
    let pending = required(
        process_absence_witness::read(before.layout.run_root())?,
        /*what*/ "durable missing observation",
    )?;
    assert!(!pending.completed());
    let diagnostic = crate::diagnose_recovery(
        before.layout.run_root(),
        &crate::RecoveryDiagnosticContext::default(),
    );
    assert!(diagnostic.recovery_required);
    assert_eq!(
        diagnostic.process_absence_witness_phase.as_deref(),
        Some("observed")
    );
    assert!(diagnostic.process_absence_witness_sha256.is_some());

    let (recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    let after = first_record(&fleet)?;
    assert_eq!(after.lifecycle.lifecycle, AgentLifecycle::Failed);
    assert_eq!(after.lifecycle.generation, before.lifecycle.generation + 1);
    assert_eq!(adoption_count(&control)?, 1);
    let snapshot = required(
        recovered.snapshot(&fleet.first),
        /*what*/ "missing owner settled",
    )?;
    assert!(!snapshot.active);
    assert!(
        snapshot
            .events
            .iter()
            .any(|event| event.kind == SupervisorEventKind::OrphanMissing)
    );
    assert!(
        !snapshot
            .events
            .iter()
            .any(|event| matches!(event.kind, SupervisorEventKind::Exited(_)))
    );
    let completed = required(
        process_absence_witness::read(after.layout.run_root())?,
        /*what*/ "completed missing observation",
    )?;
    assert!(completed.completed());
    assert_eq!(completed.expected, pending.expected);
    assert_eq!(completed.settled, pending.settled);
    drop(recovered);
    let (_, report) = Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    assert_eq!(first_record(&fleet)?.lifecycle, after.lifecycle);
    assert_eq!(adoption_count(&control)?, 1);
    Ok(())
}

#[test]
fn pending_missing_observation_rejects_a_foreign_lease_or_lifecycle() -> Result<(), SupervisorError>
{
    for change_lease in [true, false] {
        let fleet = TestFleet::new()?;
        let control = FakeControl::default();
        let now = Instant::now();
        let before = missing_published_owner(&fleet, &control, now)?;
        let interrupted = crate::durability::with_qualification_fault(
            /*point*/ "observed_absence.publication_ack",
            ErrorKind::Other,
            || Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now),
        );
        assert!(interrupted.is_err());
        let original = required(
            crate::lease::read_lease(before.layout.run_root())?,
            /*what*/ "published missing identity",
        )?;
        let observation_path = before
            .layout
            .run_root()
            .join("supervisor-observed-absence.json");
        let observation_bytes = std::fs::read(&observation_path)?;
        if change_lease {
            crate::lease::remove_lease(before.layout.run_root(), &original)?;
            let foreign = ProcessLease {
                identity: ProcessIdentity::new(
                    /*system_id*/ 992,
                    /*incarnation*/ "foreign-missing-owner",
                )?,
                ..original
            };
            crate::lease::write_lease(before.layout.run_root(), &foreign)?;
        } else {
            fleet.registry.compare_and_transition(
                &fleet.first,
                before.lifecycle.generation,
                AgentLifecycle::Running,
            )?;
        }
        let current = first_record(&fleet)?;
        let lease_path = before.layout.run_root().join("supervisor-process.json");
        let lease_bytes = std::fs::read(&lease_path)?;
        assert!(
            Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now,).is_err()
        );
        assert_eq!(adoption_count(&control)?, 1);
        assert_eq!(std::fs::read(observation_path)?, observation_bytes);
        assert_eq!(std::fs::read(lease_path)?, lease_bytes);
        assert_eq!(first_record(&fleet)?.lifecycle, current.lifecycle);
    }
    Ok(())
}

#[test]
fn failed_replacement_before_health_reuses_the_same_durable_claim() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let mut configuration = config();
    configuration.restart_backoff_base = Duration::from_secs(30);
    configuration.restart_window = Duration::from_secs(600);
    let (mut supervisor, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), configuration, now)?;
    assert_eq!(report, TickReport::default());
    supervisor.start(&fleet.first, command()?, now)?;
    control.set_healthy(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    control.set_exit(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    let root = first_record(&fleet)?.layout.run_root().to_path_buf();
    let original_claim = required(
        crate::restart_journal::read_main_restart_budget(&root)?,
        /*what*/ "original restart claim",
    )?;
    assert!(original_claim.pending);
    assert_eq!(original_claim.attempts, 1);
    // Advance the injected clock without sleeping or shortening a real budget.
    let replacement_at = now + Duration::from_secs(30);
    assert_eq!(supervisor.tick(replacement_at), TickReport::default());
    assert_eq!(control.spawn_count(&fleet.first), 2);
    assert_eq!(
        first_record(&fleet)?.lifecycle.lifecycle,
        AgentLifecycle::Starting
    );
    control.update(&fleet.first, |state| {
        state.exit = Some(ProcessExit {
            success: false,
            code: Some(9),
        });
    });
    assert_eq!(supervisor.tick(replacement_at), TickReport::default());
    let pending = required(
        supervisor.snapshot(&fleet.first),
        /*what*/ "replacement retry",
    )?;
    assert!(!pending.active && pending.restart_pending);
    assert_eq!(pending.restart_attempt, 1);
    assert!(pending.events.iter().any(|event| {
        event.kind
            == SupervisorEventKind::Exited(ProcessExit {
                success: false,
                code: Some(9),
            })
    }));
    assert_eq!(
        first_record(&fleet)?.lifecycle.lifecycle,
        AgentLifecycle::Failed
    );
    assert_eq!(
        required(
            crate::restart_journal::read_main_restart_budget(&root)?,
            /*what*/ "same restart claim",
        )?,
        original_claim,
    );
    let retry_at = now + Duration::from_secs(90);
    assert_eq!(supervisor.tick(retry_at), TickReport::default());
    assert_eq!(control.spawn_count(&fleet.first), 3);
    control.set_healthy(&fleet.first);
    assert_eq!(supervisor.tick(retry_at), TickReport::default());
    assert!(
        !required(
            crate::restart_journal::read_main_restart_budget(&root)?,
            /*what*/ "healthy completed claim",
        )?
        .pending
    );
    control.set_exit(&fleet.first);
    assert_eq!(supervisor.tick(retry_at), TickReport::default());
    assert_eq!(
        required(
            supervisor.snapshot(&fleet.first),
            /*what*/ "new running exit"
        )?
        .restart_attempt,
        2,
    );
    Ok(())
}

#[test]
fn witness_diagnostics_reject_corrupt_bytes_without_exposing_them() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let root = first_record(&fleet)?.layout.run_root().to_path_buf();
    let path = root.join("supervisor-observed-absence.json");
    let malformed = b"private malformed absence record";
    std::fs::write(&path, malformed)?;
    let diagnostic = crate::diagnose_recovery(&root, &crate::RecoveryDiagnosticContext::default());
    assert!(diagnostic.recovery_required);
    assert!(diagnostic.blockers.iter().any(|blocker| {
        blocker.kind == crate::RecoveryBlockerKind::DurabilityFailure
            && !blocker.detail.contains("private malformed")
    }));
    assert!(diagnostic.process_absence_witness_phase.is_none());
    assert!(diagnostic.process_absence_witness_sha256.is_none());
    assert_eq!(std::fs::read(path)?, malformed);
    Ok(())
}
