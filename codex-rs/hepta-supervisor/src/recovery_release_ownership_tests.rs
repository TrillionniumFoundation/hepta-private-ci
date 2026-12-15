//! Local fake-owner cases exercise the real lease, transaction and tick callers.
//! A cleared main slot alone does not establish that its companion has exited.

use super::*;
use crate::AgentRelease;
use crate::release_transaction::DurableReleaseTransaction;
use crate::release_transaction::ReleaseTransactionKind;
use crate::release_transaction::ReleaseTransactionPhase;
use crate::release_transaction::write_release_transaction;
use crate::runtime::MatrixRuntime;
use crate::runtime::ReleaseChangePhase;

fn active_fixture() -> Result<Fixture> {
    let mut f = Fixture::new()?;
    let source = release(&f, "source")?;
    f.publish_main(source.identity())?;
    f.recover()?;
    f.supervisor.tick_slot(&f.agent, &mut f.slot, f.now)?;
    *f.driver.allow_spawns.lock().expect("spawn permission") = true;
    Ok(f)
}

fn release(f: &Fixture, name: &str) -> Result<AgentRelease> {
    let source = f._temp.path().join(format!("release-{name}"));
    // The injected driver models execution, while real catalog admission uses
    // an installed regular source file and the per-Agent allowlist.
    std::fs::write(&source, b"#!/bin/sh\nexit 0\n")?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&source, std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
    }
    let id = ReleaseId::parse(format!("fixture-{name}"))?;
    f.registry
        .install_release(id.clone(), &source, Vec::new())?;
    f.registry.allow_release(&f.agent, &id)?;
    Ok(AgentRelease::try_from(
        f.registry.resolve_release(&f.agent, &id)?,
    )?)
}

fn retain_companion(f: &mut Fixture) -> Result<()> {
    let attached = f
        .slot
        .runtime
        .as_ref()
        .expect("main owner")
        .spawn_generation;
    retain_companion_for_generation(f, attached)
}

fn retain_companion_for_generation(f: &mut Fixture, attached: u64) -> Result<()> {
    let lease = f.publish_matrix(attached)?;
    // This injected handle represents an independently acquired exact owner.
    // No catalog/binding admission or native adoption is claimed by the fake.
    f.slot.matrix.runtime = Some(MatrixRuntime {
        process: Process(Arc::clone(&f.driver.matrix)),
        identity: lease.identity,
        attached_agent_generation: lease.attached_agent_generation,
        release_id: lease.release_id,
        binding_revision: lease.binding_revision,
        binding_digest: lease.binding_digest,
        process_incarnation: lease.process_incarnation,
        plane_epoch: lease.plane_epoch,
        phase: MatrixRuntimePhase::Killing,
        pending_stop_deadline: None,
        healthy: false,
        fenced: true,
    });
    Ok(())
}

fn upgrade(f: &mut Fixture) -> Result<()> {
    let target = release(f, "target")?;
    f.supervisor.upgrade_slot(
        &f.agent,
        &mut f.slot,
        target,
        f.now,
        /*explicit_rollback*/ false,
        /*authority*/ None,
    )?;
    Ok(())
}

fn tick(f: &mut Fixture) -> Result<()> {
    f.supervisor.tick_slot(&f.agent, &mut f.slot, f.now)?;
    Ok(())
}

fn assert_waiting_for_target(f: &Fixture) {
    f.assert_no_spawn();
    assert!(f.slot.runtime.is_none());
    assert_eq!(
        f.slot
            .release_change
            .as_ref()
            .expect("retained change")
            .phase,
        ReleaseChangePhase::WaitingForTargetExit,
    );
    assert_eq!(
        f.slot
            .release_transaction
            .as_ref()
            .expect("transaction")
            .phase,
        ReleaseTransactionPhase::Draining,
    );
    assert!(!f.slot.events.items.iter().any(|event| matches!(
        event.kind,
        SupervisorEventKind::AutomaticRollbackQueued { .. }
            | SupervisorEventKind::AutomaticRollbackFailed { .. }
    )));
}

#[test]
fn release_waits_for_companion_exit_without_consuming_target_or_rolling_back() -> Result<()> {
    let mut f = active_fixture()?;
    retain_companion(&mut f)?;
    upgrade(&mut f)?;
    f.driver.main.lock().expect("main").exited = true;
    tick(&mut f)?;
    assert_waiting_for_target(&f);
    assert!(f.slot.matrix.runtime.is_some());
    f.driver.matrix.lock().expect("matrix").exited = true;
    tick(&mut f)?;
    assert_waiting_for_target(&f);
    assert!(f.slot.matrix.runtime.is_none());
    tick(&mut f)?;
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 1);
    assert_eq!(
        f.slot.active_release.as_ref().expect("target").identity(),
        "fixture-target"
    );
    assert_eq!(
        f.slot.release_change.as_ref().expect("target change").phase,
        ReleaseChangePhase::TargetStarting,
    );
    Ok(())
}

#[test]
fn unresolved_companion_lease_blocks_release_until_exact_missing_proof() -> Result<()> {
    let mut f = active_fixture()?;
    let attached = f.slot.runtime.as_ref().expect("main").spawn_generation;
    let lease = f.publish_matrix(attached)?;
    upgrade(&mut f)?;
    f.driver.main.lock().expect("main").exited = true;
    tick(&mut f)?;
    assert_waiting_for_target(&f);
    assert_eq!(
        read_matrix_lease(f.record()?.layout.matrixd_process_lease())?,
        Some(lease),
    );
    f.driver.matrix.lock().expect("matrix").adoption = AdoptionResult::Missing;
    let record = f.record()?;
    f.supervisor
        .recover_matrix_companion(&f.agent, &mut f.slot, &record, f.now)?;
    tick(&mut f)?;
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 1);
    assert_eq!(
        f.slot.active_release.as_ref().expect("target").identity(),
        "fixture-target"
    );
    Ok(())
}

#[test]
fn failed_target_waits_for_owned_companion_before_starting_rollback() -> Result<()> {
    let mut f = active_fixture()?;
    upgrade(&mut f)?;
    f.driver.main.lock().expect("main").exited = true;
    tick(&mut f)?;
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 1);
    assert_eq!(
        f.slot.release_change.as_ref().expect("target change").phase,
        ReleaseChangePhase::TargetStarting,
    );
    retain_companion(&mut f)?;
    f.driver.main.lock().expect("target").exited = true;
    tick(&mut f)?;
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 1);
    assert_eq!(
        f.slot
            .release_change
            .as_ref()
            .expect("retained target change")
            .phase,
        ReleaseChangePhase::TargetStarting,
    );
    assert!(!f.slot.events.items.iter().any(|event| matches!(
        event.kind,
        SupervisorEventKind::AutomaticRollbackQueued { .. }
    )));
    f.driver.matrix.lock().expect("matrix").exited = true;
    tick(&mut f)?;
    tick(&mut f)?;
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 2);
    assert_eq!(
        f.slot.active_release.as_ref().expect("rollback").identity(),
        "fixture-source"
    );
    assert_eq!(
        f.slot
            .release_change
            .as_ref()
            .expect("rollback change")
            .phase,
        ReleaseChangePhase::AutomaticRollbackStarting,
    );
    Ok(())
}

#[test]
fn automatic_restart_keeps_the_same_claim_while_companion_is_owned() -> Result<()> {
    let mut f = active_fixture()?;
    retain_companion(&mut f)?;
    f.driver.main.lock().expect("main").exited = true;
    tick(&mut f)?;
    f.now += std::time::Duration::from_secs(1);
    tick(&mut f)?;
    f.assert_no_spawn();
    assert!(f.slot.restart_pending);
    let budget = crate::restart_budget::recover_restart_budget(
        f.record()?.layout.run_root(),
        f.supervisor.config.restart_max_attempts,
    )?
    .expect("same durable restart claim");
    assert_eq!(budget.attempts, 1);
    assert!(budget.pending.is_some());
    f.driver.matrix.lock().expect("matrix").exited = true;
    tick(&mut f)?;
    tick(&mut f)?;
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 1);
    assert!(!f.slot.restart_pending);
    Ok(())
}

fn recovered_release_disk_fixture(
    phase: ReleaseTransactionPhase,
    with_previous: bool,
) -> Result<(Fixture, ProcessLease)> {
    let f = Fixture::new()?;
    let source = release(&f, "source")?;
    let target = release(&f, "target")?;
    let main = f.publish_main(source.identity())?;
    let running = f.record()?;
    f.registry.compare_and_set_release_state(
        &f.agent,
        running.release_state.generation,
        Some(source.release_id().clone()),
        if with_previous {
            Some(target.release_id().clone())
        } else {
            None
        },
    )?;
    let running = f.record()?;
    let mut transaction = DurableReleaseTransaction::new(
        f.agent.to_string(),
        ReleaseTransactionKind::Upgrade,
        source.identity(),
        target.identity(),
        if with_previous {
            Some(target.identity().to_string())
        } else {
            None
        },
        Some(
            f.registry
                .resolve_release_binding(&f.agent, source.release_id())?,
        ),
        Some(
            f.registry
                .resolve_release_binding(&f.agent, target.release_id())?,
        ),
        running.release_state.generation,
        running.lifecycle.generation,
    )?;
    transaction = transaction.with_phase(ReleaseTransactionPhase::Draining)?;
    transaction = transaction.with_phase(ReleaseTransactionPhase::TargetStarting)?;
    if phase == ReleaseTransactionPhase::AutomaticRollbackStarting {
        transaction = transaction.with_phase(phase)?;
    }
    write_release_transaction(running.layout.run_root(), &transaction)?;
    f.driver.main.lock().expect("main").adoption = AdoptionResult::Missing;
    Ok((f, main))
}

fn recovered_release_fixture(phase: ReleaseTransactionPhase) -> Result<Fixture> {
    let (mut f, main) = recovered_release_disk_fixture(phase, /*with_previous*/ false)?;
    f.recover()?;
    assert!(f.slot.runtime.is_none());
    retain_companion_for_generation(&mut f, main.spawn_generation)?;
    let record = f.record()?;
    f.supervisor
        .restore_release_state(&f.agent, &mut f.slot, &record)?;
    *f.driver.allow_spawns.lock().expect("spawn permission") = true;
    f.supervisor
        .recover_release_transaction(&f.agent, &mut f.slot, f.now)?;
    f.assert_no_spawn();
    assert_eq!(
        f.slot
            .release_transaction
            .as_ref()
            .expect("transaction")
            .phase,
        phase
    );
    assert!(f.slot.matrix.runtime.is_some());
    Ok(f)
}

fn recovered_release_waits(phase: ReleaseTransactionPhase) -> Result<()> {
    let mut f = recovered_release_fixture(phase)?;
    f.driver.matrix.lock().expect("matrix").exited = true;
    tick(&mut f)?;
    f.assert_no_spawn();
    tick(&mut f)?;
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 1);
    assert_eq!(
        f.slot.active_release.as_ref().expect("rollback").identity(),
        "fixture-source"
    );
    assert_eq!(
        f.slot
            .release_change
            .as_ref()
            .expect("rollback change")
            .phase,
        ReleaseChangePhase::AutomaticRollbackStarting,
    );
    assert!(!f.slot.events.items.iter().any(|event| matches!(
        event.kind,
        SupervisorEventKind::AutomaticRollbackFailed { .. }
    )));
    Ok(())
}

#[test]
fn recovered_failed_target_retains_rollback_until_companion_cleanup() -> Result<()> {
    recovered_release_waits(ReleaseTransactionPhase::TargetStarting)
}

#[test]
fn recovered_rollback_start_is_not_misread_as_an_observed_rollback_exit() -> Result<()> {
    recovered_release_waits(ReleaseTransactionPhase::AutomaticRollbackStarting)
}

fn ready_recovered_rollback() -> Result<Fixture> {
    let mut f = recovered_release_fixture(ReleaseTransactionPhase::AutomaticRollbackStarting)?;
    f.driver.matrix.lock().expect("matrix").exited = true;
    tick(&mut f)?;
    assert!(f.slot.matrix.runtime.is_none());
    f.assert_no_spawn();
    Ok(f)
}

fn assert_failed_rollback_recorded(f: &Fixture, expected_spawns: usize) -> Result<()> {
    assert!(f.slot.runtime.is_none());
    let failed = f
        .slot
        .release_change
        .as_ref()
        .expect("failure remains fenced");
    assert!(failed.deferred_continuation.is_some());
    let transaction =
        crate::release_transaction::read_release_transaction(f.record()?.layout.run_root())?
            .expect("durable failed rollback");
    assert_eq!(transaction.phase, ReleaseTransactionPhase::RecoveryRequired);
    assert_eq!(transaction.source_release, "fixture-source");
    assert_eq!(transaction.target_release, "fixture-target");
    assert_eq!(f.slot.release_transaction.as_ref(), Some(&transaction));
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), expected_spawns);
    assert_eq!(
        f.slot
            .events
            .items
            .iter()
            .filter(|event| matches!(
                event.kind,
                SupervisorEventKind::AutomaticRollbackFailed { .. }
            ))
            .count(),
        1
    );
    Ok(())
}

fn assert_failed_rollback_retained(f: &Fixture) {
    let change = f
        .slot
        .release_change
        .as_ref()
        .expect("retained failed rollback");
    assert_eq!(change.origin.identity(), "fixture-source");
    assert_eq!(change.target.identity(), "fixture-target");
    assert!(change.deferred_continuation.is_some());
    assert!(format!("{:?}", change.deferred_continuation).contains("unexpected replacement spawn"));
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 1);
}

#[test]
fn recovered_rollback_failure_deadline_records_recovery_without_retrying_start() -> Result<()> {
    let mut f = ready_recovered_rollback()?;
    let timeout = f.supervisor.config.health_timeout;
    f.supervisor.config.health_timeout = std::time::Duration::MAX;
    let error = tick(&mut f).expect_err("checked health deadline fails before spawn");
    assert!(error.to_string().contains("supervisor deadline overflow"));
    assert_failed_rollback_recorded(&f, /*expected_spawns*/ 0)?;
    f.supervisor.config.health_timeout = timeout;
    tick(&mut f)?;
    assert_failed_rollback_recorded(&f, /*expected_spawns*/ 0)?;
    Ok(())
}

#[test]
fn recovered_rollback_failure_driver_records_recovery_without_another_spawn() -> Result<()> {
    let mut f = ready_recovered_rollback()?;
    *f.driver.allow_spawns.lock().expect("spawn permission") = false;
    let error = tick(&mut f).expect_err("driver rejects rollback spawn");
    assert!(error.to_string().contains("unexpected replacement spawn"));
    assert_failed_rollback_recorded(&f, /*expected_spawns*/ 1)?;
    *f.driver.allow_spawns.lock().expect("spawn permission") = true;
    tick(&mut f)?;
    assert_failed_rollback_recorded(&f, /*expected_spawns*/ 1)?;
    assert!(f.slot.events.items.iter().any(|event| matches!(
        &event.kind, SupervisorEventKind::DriverFault(message)
            if message.contains("unexpected replacement spawn")
    )));
    Ok(())
}

#[test]
fn recovered_rollback_failure_lease_publication_never_repeats_an_uncertain_spawn() -> Result<()> {
    let mut f = ready_recovered_rollback()?;
    let error = crate::durability::with_qualification_fault(
        "process_lease.file_sync",
        std::io::ErrorKind::Other,
        || tick(&mut f),
    )
    .expect_err("lease write fails after acquiring the new child");
    assert!(error.to_string().contains("process_lease.file_sync"));
    assert_failed_rollback_recorded(&f, /*expected_spawns*/ 1)?;
    tick(&mut f)?;
    assert_failed_rollback_recorded(&f, /*expected_spawns*/ 1)?;
    Ok(())
}

#[test]
fn recovered_rollback_failure_repeated_journal_errors_retain_cause_without_respawn() -> Result<()> {
    let mut f = ready_recovered_rollback()?;
    *f.driver.allow_spawns.lock().expect("spawn permission") = false;
    let error = crate::durability::with_qualification_fault(
        "release_transaction.file_sync",
        std::io::ErrorKind::Other,
        || tick(&mut f),
    )
    .expect_err("spawn and failure-phase publication fail");
    assert!(error.to_string().contains("unexpected replacement spawn"));
    assert_failed_rollback_retained(&f);
    assert_eq!(
        crate::release_transaction::read_release_transaction(f.record()?.layout.run_root(),)?
            .expect("prior phase")
            .phase,
        ReleaseTransactionPhase::AutomaticRollbackStarting
    );
    *f.driver.allow_spawns.lock().expect("spawn permission") = true;
    let retry = crate::durability::with_qualification_fault(
        "release_transaction.file_sync",
        std::io::ErrorKind::Other,
        || tick(&mut f),
    )
    .expect_err("only failure publication is retried");
    assert!(retry.to_string().contains("release_transaction.file_sync"));
    assert_failed_rollback_retained(&f);
    tick(&mut f)?;
    assert_failed_rollback_recorded(&f, /*expected_spawns*/ 1)?;
    Ok(())
}

#[test]
fn recovered_rollback_failure_pending_publication_is_not_blocked_by_an_unresolved_lease()
-> Result<()> {
    let mut f = ready_recovered_rollback()?;
    *f.driver.allow_spawns.lock().expect("spawn permission") = false;
    assert!(
        crate::durability::with_qualification_fault(
            "release_transaction.file_sync",
            std::io::ErrorKind::Other,
            || tick(&mut f),
        )
        .is_err()
    );
    assert_failed_rollback_retained(&f);
    let record = f.record()?;
    let lease = ProcessLease {
        schema_version: PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: f.agent.clone(),
        spawn_generation: record.lifecycle.generation,
        release_id: ReleaseId::parse("fixture-source")?,
        identity: ProcessIdentity::new(/*system_id*/ 99, "unresolved-child")?,
    };
    write_lease(record.layout.run_root(), &lease)?;
    *f.driver.allow_spawns.lock().expect("spawn permission") = true;
    tick(&mut f)?;
    assert_failed_rollback_recorded(&f, /*expected_spawns*/ 1)?;
    assert_eq!(read_lease(record.layout.run_root())?, Some(lease));
    Ok(())
}

#[cfg(unix)]
#[test]
fn recovered_rollback_failure_renamed_journal_retries_sync_without_another_spawn() -> Result<()> {
    let mut f = ready_recovered_rollback()?;
    *f.driver.allow_spawns.lock().expect("spawn permission") = false;
    assert!(
        crate::durability::with_qualification_fault(
            "release_transaction.directory_sync",
            std::io::ErrorKind::Other,
            || tick(&mut f),
        )
        .is_err()
    );
    assert_failed_rollback_retained(&f);
    assert_eq!(
        crate::release_transaction::read_release_transaction(f.record()?.layout.run_root(),)?
            .expect("renamed failure phase")
            .phase,
        ReleaseTransactionPhase::RecoveryRequired
    );
    *f.driver.allow_spawns.lock().expect("spawn permission") = true;
    tick(&mut f)?;
    assert_failed_rollback_recorded(&f, /*expected_spawns*/ 1)?;
    Ok(())
}

#[test]
fn recovered_rollback_failure_cannot_activate_an_already_admitted_restart_claim() -> Result<()> {
    let mut f = ready_recovered_rollback()?;
    let record = f.record()?;
    let claim = crate::restart_budget::claim_restart(
        record.layout.run_root(),
        f.supervisor.config.restart_max_attempts,
        f.supervisor.config.restart_window,
        f.supervisor.config.restart_backoff_base,
    )?;
    f.slot.restart_pending = true;
    f.slot.restart_not_before = Some(f.now + claim.backoff);
    // A child can exist even though lease publication and its attempted kill
    // both fail. This test does not claim the old failed-spawn owner is fixed.
    f.driver.main.lock().expect("main").fail_kill = true;
    assert!(
        crate::durability::with_qualification_fault(
            "process_lease.file_sync",
            std::io::ErrorKind::Other,
            || tick(&mut f),
        )
        .is_err()
    );
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 1);
    assert_eq!(
        f.slot
            .release_transaction
            .as_ref()
            .expect("failed transaction")
            .phase,
        ReleaseTransactionPhase::RecoveryRequired
    );
    f.now += claim.backoff;
    tick(&mut f)?;
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 1);
    assert!(f.slot.runtime.is_none());
    Ok(())
}

fn ready_recovered_rollback_public()
-> Result<(Fixture, Supervisor<Driver>, AgentRelease, AgentRelease)> {
    let (f, main) = recovered_release_disk_fixture(
        ReleaseTransactionPhase::AutomaticRollbackStarting,
        /*with_previous*/ true,
    )?;
    f.publish_matrix(main.spawn_generation)?;
    let record = f.record()?;
    let source = AgentRelease::try_from(f.registry.resolve_release(
        &f.agent,
        record.release_state.current.as_ref().expect("source"),
    )?)?;
    let target = AgentRelease::try_from(f.registry.resolve_release(
        &f.agent,
        record.release_state.previous.as_ref().expect("previous"),
    )?)?;
    // Public recovery independently acquires the companion. Its deliberately
    // unadmitted binding reports a fault but cannot discard that exact owner.
    let (mut supervisor, report) = Supervisor::recover(
        f.registry.clone(),
        f.driver.clone(),
        f.supervisor.config.clone(),
        f.now,
    )?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(f.driver.matrix.lock().expect("matrix").drops, 0);
    f.assert_no_spawn();
    f.driver.matrix.lock().expect("matrix").exited = true;
    assert!(supervisor.tick(f.now).faults.is_empty());
    assert_eq!(f.driver.matrix.lock().expect("matrix").drops, 1);
    f.assert_no_spawn();
    Ok((f, supervisor, source, target))
}

#[test]
fn recovered_rollback_failure_blocks_all_public_ordinary_launch_entries() -> Result<()> {
    for publication_failed in [false, true] {
        for operation in ["start", "start_release", "restart", "upgrade", "rollback"] {
            let (f, mut supervisor, origin, target) = ready_recovered_rollback_public()?;
            let report = if publication_failed {
                crate::durability::with_qualification_fault(
                    "release_transaction.file_sync",
                    std::io::ErrorKind::Other,
                    || supervisor.tick(f.now),
                )
            } else {
                supervisor.tick(f.now)
            };
            assert_eq!(report.faults.len(), 1);
            let expected_phase = if publication_failed {
                ReleaseTransactionPhase::AutomaticRollbackStarting
            } else {
                ReleaseTransactionPhase::RecoveryRequired
            };
            assert_eq!(
                crate::release_transaction::read_release_transaction(
                    f.record()?.layout.run_root(),
                )?
                .expect("failed transaction")
                .phase,
                expected_phase
            );
            *f.driver.allow_spawns.lock().expect("permission") = true;
            let before = std::fs::read(
                f.record()?
                    .layout
                    .run_root()
                    .join(crate::release_transaction::RELEASE_TRANSACTION_FILE),
            )?;
            let result = match operation {
                "start" => supervisor.start(&f.agent, origin.command().clone(), f.now),
                "start_release" => supervisor.start_release(&f.agent, origin, f.now),
                "restart" => supervisor.restart(&f.agent, f.now),
                "upgrade" => supervisor.upgrade(&f.agent, target, f.now),
                "rollback" => supervisor.rollback(&f.agent, f.now),
                _ => unreachable!("fixed operation set"),
            };
            assert!(
                matches!(result, Err(crate::SupervisorError::ReleaseChangePending(_))),
                "ordinary {operation}, publication_failed={publication_failed}, bypassed the failed release fence: {result:?}"
            );
            assert_eq!(*f.driver.spawns.lock().expect("spawns"), 1);
            assert_eq!(
                std::fs::read(
                    f.record()?
                        .layout
                        .run_root()
                        .join(crate::release_transaction::RELEASE_TRANSACTION_FILE)
                )?,
                before
            );
            assert!(
                crate::restart_budget::recover_restart_budget(
                    f.record()?.layout.run_root(),
                    f.supervisor.config.restart_max_attempts,
                )?
                .is_none()
            );
        }
    }
    Ok(())
}

#[test]
fn recovered_rollback_failure_prestart_binding_rejection_keeps_the_original_continuation()
-> Result<()> {
    let mut f = ready_recovered_rollback()?;
    let original = f.slot.release_transaction.clone().expect("transaction");
    let change = f.slot.release_change.as_ref().expect("change");
    let mut source_binding = f
        .registry
        .resolve_release_binding(&f.agent, change.origin.release_id())?;
    source_binding.manifest_sha256 = "0".repeat(64);
    let target_binding = f
        .registry
        .resolve_release_binding(&f.agent, change.target.release_id())?;
    let stale = DurableReleaseTransaction::new(
        original.agent_id.clone(),
        original.kind,
        original.source_release.clone(),
        original.target_release.clone(),
        /*rollback_predecessor*/ None,
        Some(source_binding),
        Some(target_binding),
        original.expected_release_state_generation,
        original.expected_lifecycle_generation,
    )?
    .with_phase(ReleaseTransactionPhase::AutomaticRollbackStarting)?;
    write_release_transaction(f.record()?.layout.run_root(), &stale)?;
    f.slot.release_transaction = Some(stale);
    let error = tick(&mut f).expect_err("binding rejected before attempting a child");
    assert!(
        error
            .to_string()
            .contains("release admission binding changed")
    );
    f.assert_no_spawn();
    assert_eq!(
        f.slot
            .release_transaction
            .as_ref()
            .expect("unconsumed phase")
            .phase,
        ReleaseTransactionPhase::AutomaticRollbackStarting
    );
    assert!(
        f.slot
            .release_change
            .as_ref()
            .expect("retained change")
            .deferred_continuation
            .is_some()
    );
    write_release_transaction(f.record()?.layout.run_root(), &original)?;
    f.slot.release_transaction = Some(original);
    tick(&mut f)?;
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 1);
    assert!(f.slot.runtime.is_some());
    assert!(!f.slot.events.items.iter().any(|event| matches!(
        event.kind,
        SupervisorEventKind::AutomaticRollbackFailed { .. }
    )));
    Ok(())
}

#[test]
fn recovered_rollback_failure_existing_source_recovery_can_release_the_launch_fence() -> Result<()>
{
    let (f, mut supervisor, source, _) = ready_recovered_rollback_public()?;
    assert_eq!(supervisor.tick(f.now).faults.len(), 1);
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 1);
    assert!(read_lease(f.record()?.layout.run_root())?.is_none());
    // This driver returned no child, and the public recovery ceremony can
    // reconcile the unchanged source state. No arbitrary marker clear occurs.
    drop(supervisor);
    let (mut recovered, report) = Supervisor::recover(
        f.registry.clone(),
        f.driver.clone(),
        f.supervisor.config.clone(),
        f.now,
    )?;
    assert!(report.faults.is_empty());
    assert_eq!(
        crate::release_transaction::read_release_transaction(f.record()?.layout.run_root(),)?
            .expect("resolved transaction")
            .phase,
        ReleaseTransactionPhase::Aborted
    );
    *f.driver.allow_spawns.lock().expect("permission") = true;
    recovered.start_release(&f.agent, source, f.now)?;
    assert_eq!(*f.driver.spawns.lock().expect("spawns"), 2);
    Ok(())
}
