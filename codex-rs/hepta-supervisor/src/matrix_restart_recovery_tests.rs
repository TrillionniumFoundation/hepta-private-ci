use super::*;

use pretty_assertions::assert_eq;

use crate::restart_journal::DurableRestartWindow;
use crate::restart_journal::RestartBudgetJournal;
use crate::restart_journal::unix_millis_now;
use crate::restart_journal::write_restart_journal;

use crate::restart_journal::read_main_restart_budget;
use crate::restart_journal::read_restart_journal;
use crate::restart_policy::RESTART_ATTEMPT_BUDGET;

#[test]
fn exhausted_matrix_budget_survives_daemon_recovery_without_replenishing_main()
-> Result<(), SupervisorError> {
    let (fleet, control, mut supervisor, mut now) =
        ready_paired_supervisor("paired-exhausted-recovery")?;

    // Exhaust the real retry path: one initial process and three replacements.
    for attempt in 0..=RESTART_ATTEMPT_BUDGET {
        control.set_matrix_exit(&fleet.first);
        assert_eq!(supervisor.tick(now), TickReport::default());
        if attempt < RESTART_ATTEMPT_BUDGET {
            now += Duration::from_secs(/*secs*/ 2);
            assert_eq!(supervisor.tick(now), TickReport::default());
            control.set_matrix_healthy(&fleet.first);
            assert_eq!(supervisor.tick(now), TickReport::default());
        }
    }
    let matrix_spawns = control.matrix_spawn_count(&fleet.first);
    assert_eq!(matrix_spawns, (RESTART_ATTEMPT_BUDGET + 1) as usize);
    assert!(
        supervisor
            .slots
            .get(&fleet.first)
            .expect("exhausted agent slot")
            .matrix
            .restart_exhausted
    );

    let record = fleet
        .registry
        .load()?
        .agent(&fleet.first)
        .cloned()
        .expect("registered agent");
    crate::restart_budget::claim_restart(
        record.layout.run_root(),
        config().restart_max_attempts,
        config().restart_window,
        config().restart_backoff_base,
    )
    .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
    let main_before = read_main_restart_budget(record.layout.run_root())?;
    assert!(main_before.as_ref().is_some_and(|budget| budget.pending));
    drop(supervisor);

    let (mut recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    let matrix = recovered
        .snapshot(&fleet.first)
        .expect("recovered snapshot")
        .matrix;
    assert_eq!(matrix.restart_attempt, RESTART_ATTEMPT_BUDGET);
    assert!(matrix.configured);
    assert!(matrix.degraded);
    assert_eq!(
        matrix.last_error.as_deref(),
        Some("Matrix restart budget exhausted during recovery")
    );
    assert_eq!(
        read_main_restart_budget(record.layout.run_root())?,
        main_before
    );
    assert_eq!(
        recovered.tick(now + Duration::from_secs(/*secs*/ 2)),
        TickReport::default()
    );
    assert_eq!(control.matrix_spawn_count(&fleet.first), matrix_spawns);
    assert_eq!(control.matrix_spawn_count(&fleet.second), 1);
    assert_eq!(control.spawn_count(&fleet.first), 1);
    assert_eq!(control.spawn_count(&fleet.second), 1);
    Ok(())
}

#[test]
fn recovered_window_does_not_configure_a_release_without_matrix() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let release_id = ReleaseId::parse("plain-release-recovery")?;
    let (mut supervisor, _) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    supervisor.start_release(
        &fleet.first,
        admitted_release(&fleet, &fleet.first, release_id.as_str())?,
        now,
    )?;
    control.set_healthy(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    let record = fleet
        .registry
        .load()?
        .agent(&fleet.first)
        .cloned()
        .expect("registered agent");
    let journal = RestartBudgetJournal::new(
        fleet.first.clone(),
        release_id,
        DurableRestartWindow::empty(),
        DurableRestartWindow {
            attempts: RESTART_ATTEMPT_BUDGET,
            window_started_unix_millis: Some(unix_millis_now()?),
        },
    )?;
    write_restart_journal(record.layout.run_root(), &journal)?;
    drop(supervisor);

    let (recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    let matrix = recovered
        .snapshot(&fleet.first)
        .expect("recovered snapshot")
        .matrix;
    assert_eq!(
        (matrix.configured, matrix.degraded, matrix.last_error),
        (false, false, None)
    );
    assert_eq!(control.matrix_spawn_count(&fleet.first), 0);
    Ok(())
}

#[test]
fn adopted_matrix_keeps_its_budget_without_reporting_a_stale_exhaustion()
-> Result<(), SupervisorError> {
    let (fleet, control, mut supervisor, mut now) =
        ready_paired_supervisor("paired-live-window-recovery")?;
    for _ in 0..RESTART_ATTEMPT_BUDGET {
        control.set_matrix_exit(&fleet.first);
        assert_eq!(supervisor.tick(now), TickReport::default());
        now += Duration::from_secs(/*secs*/ 2);
        assert_eq!(supervisor.tick(now), TickReport::default());
        control.set_matrix_healthy(&fleet.first);
        assert_eq!(supervisor.tick(now), TickReport::default());
    }
    let matrix_spawns = control.matrix_spawn_count(&fleet.first);
    drop(supervisor);

    let (mut recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    let matrix = recovered
        .snapshot(&fleet.first)
        .expect("recovered snapshot")
        .matrix;
    assert_eq!(matrix.restart_attempt, RESTART_ATTEMPT_BUDGET);
    assert_eq!(
        (matrix.configured, matrix.degraded, matrix.last_error),
        (true, false, None)
    );
    assert_eq!(recovered.tick(now), TickReport::default());
    assert!(recovered.snapshot(&fleet.first).unwrap().matrix.healthy);
    assert_eq!(control.matrix_spawn_count(&fleet.first), matrix_spawns);
    assert_eq!(control.spawn_count(&fleet.first), 1);
    Ok(())
}

#[test]
fn missing_matrix_orphan_consumes_the_restored_budget_before_persisting()
-> Result<(), SupervisorError> {
    let (fleet, control, mut supervisor, mut now) =
        ready_paired_supervisor("paired-missing-recovery")?;
    for _ in 0..2 {
        control.set_matrix_exit(&fleet.first);
        assert_eq!(supervisor.tick(now), TickReport::default());
        now += Duration::from_secs(/*secs*/ 2);
        assert_eq!(supervisor.tick(now), TickReport::default());
        control.set_matrix_healthy(&fleet.first);
        assert_eq!(supervisor.tick(now), TickReport::default());
    }
    let record = fleet
        .registry
        .load()?
        .agent(&fleet.first)
        .cloned()
        .expect("registered agent");
    let journal_before =
        read_restart_journal(record.layout.run_root())?.expect("persisted Matrix restart window");
    assert_eq!(journal_before.matrix.attempts, 2);

    // Crash before polling the third exit: the persisted lease remains, so
    // recovery itself must charge the missing orphan against the old window.
    control.set_matrix_exit(&fleet.first);
    drop(supervisor);
    let (recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    assert_eq!(
        recovered
            .snapshot(&fleet.first)
            .expect("recovered snapshot")
            .matrix
            .restart_attempt,
        RESTART_ATTEMPT_BUDGET
    );
    let journal_after =
        read_restart_journal(record.layout.run_root())?.expect("recovered Matrix restart window");
    assert_eq!(journal_after.matrix.attempts, RESTART_ATTEMPT_BUDGET);
    assert_eq!(
        journal_after.matrix.window_started_unix_millis,
        journal_before.matrix.window_started_unix_millis
    );
    assert_eq!(control.matrix_spawn_count(&fleet.first), 3);
    assert_eq!(control.spawn_count(&fleet.first), 1);
    assert_eq!(control.matrix_spawn_count(&fleet.second), 1);
    Ok(())
}

#[cfg(unix)]
#[test]
fn empty_matrix_projection_requires_full_ack_before_skipping_repeat_requests()
-> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (mut supervisor, _) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    let release = admitted_release(&fleet, &fleet.first, "empty-matrix-ack")?;
    let mut slot = crate::runtime::AgentSlot::new(&config());
    slot.active_release = Some(release.clone());
    let record = supervisor.record(&fleet.first)?;
    crate::restart_budget::claim_restart(
        record.layout.run_root(),
        config().restart_max_attempts,
        config().restart_window,
        config().restart_backoff_base,
    )
    .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
    let main_before = read_main_restart_budget(record.layout.run_root())?;
    assert!(main_before.as_ref().is_some_and(|budget| budget.pending));

    crate::durability::with_qualification_fault(
        "restart_journal.directory_sync",
        std::io::ErrorKind::Other,
        || {
            supervisor.start_matrix_companion(&fleet.first, &mut slot, now);
            assert!(
                crate::durability::check("restart_journal", "directory_sync").is_ok(),
                "the initial publication must reach the injected directory ACK failure"
            );
        },
    );
    let empty = RestartBudgetJournal::new(
        fleet.first.clone(),
        release.release_id().clone(),
        DurableRestartWindow::empty(),
        DurableRestartWindow::empty(),
    )?;
    assert_eq!(read_restart_journal(record.layout.run_root())?, Some(empty));
    let path = record
        .layout
        .run_root()
        .join(crate::restart_journal::RESTART_JOURNAL_FILE);
    let visible = std::fs::read(&path)?;

    // Identical visible bytes still require BOTH existing synchronization
    // boundaries until one complete request has returned success.
    for operation in ["file_sync", "directory_sync"] {
        crate::durability::with_qualification_fault(
            format!("restart_journal.{operation}"),
            std::io::ErrorKind::Other,
            || {
                supervisor.start_matrix_companion(&fleet.first, &mut slot, now);
                assert!(
                    crate::durability::check("restart_journal", operation).is_ok(),
                    "a failed ACK must leave the unchanged projection retryable"
                );
            },
        );
        assert_eq!(std::fs::read(&path)?, visible);
        assert_eq!(
            read_main_restart_budget(record.layout.run_root())?,
            main_before
        );
    }

    supervisor.start_matrix_companion(&fleet.first, &mut slot, now);
    for operation in ["file_sync", "directory_sync"] {
        crate::durability::with_qualification_fault(
            format!("restart_journal.{operation}"),
            std::io::ErrorKind::Other,
            || {
                supervisor.start_matrix_companion(&fleet.first, &mut slot, now);
                assert!(
                    crate::durability::check("restart_journal", operation).is_err(),
                    "an acknowledged unchanged empty projection must not issue another write"
                );
            },
        );
    }
    assert_eq!(std::fs::read(&path)?, visible);
    assert_eq!(
        read_main_restart_budget(record.layout.run_root())?,
        main_before
    );
    assert!(!slot.matrix.configured);
    assert_eq!(control.matrix_spawn_count(&fleet.first), 0);
    Ok(())
}

#[cfg(unix)]
#[test]
fn empty_matrix_projection_ack_is_scoped_to_release_and_configuration()
-> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (mut supervisor, _) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    let first = admitted_release(&fleet, &fleet.first, "empty-matrix-release-a")?;
    let second = admitted_release(&fleet, &fleet.first, "empty-matrix-release-b")?;
    let mut slot = crate::runtime::AgentSlot::new(&config());
    slot.active_release = Some(first);
    supervisor.start_matrix_companion(&fleet.first, &mut slot, now);
    slot.active_release = Some(second.clone());

    crate::durability::with_qualification_fault(
        "restart_journal.directory_sync",
        std::io::ErrorKind::Other,
        || {
            supervisor.start_matrix_companion(&fleet.first, &mut slot, now);
            assert!(
                crate::durability::check("restart_journal", "directory_sync").is_ok(),
                "a different release must obtain its own projection ACK"
            );
        },
    );
    let record = supervisor.record(&fleet.first)?;
    assert_eq!(
        read_restart_journal(record.layout.run_root())?
            .expect("visible second release projection")
            .release_id,
        second.release_id().clone()
    );
    supervisor.start_matrix_companion(&fleet.first, &mut slot, now);

    // A configured companion invalidates the empty projection ACK even when
    // no main runtime exists yet, so this private entry cannot spawn Matrixd.
    slot.active_release = Some(AgentRelease::with_matrixd(
        "configured-matrix-release",
        command()?,
        AgentCommand::new(fake_program("matrixd"), Vec::new())?,
    )?);
    supervisor.start_matrix_companion(&fleet.first, &mut slot, now);
    assert!(slot.matrix.configured);
    slot.active_release = Some(second.clone());
    crate::durability::with_qualification_fault(
        "restart_journal.file_sync",
        std::io::ErrorKind::Other,
        || {
            supervisor.start_matrix_companion(&fleet.first, &mut slot, now);
            assert!(
                crate::durability::check("restart_journal", "file_sync").is_ok(),
                "returning from a configured companion must re-ACK empty bytes"
            );
        },
    );
    supervisor.start_matrix_companion(&fleet.first, &mut slot, now);

    slot.active_release = None;
    supervisor.start_matrix_companion(&fleet.first, &mut slot, now);
    slot.active_release = Some(second);
    crate::durability::with_qualification_fault(
        "restart_journal.directory_sync",
        std::io::ErrorKind::Other,
        || {
            supervisor.start_matrix_companion(&fleet.first, &mut slot, now);
            assert!(
                crate::durability::check("restart_journal", "directory_sync").is_ok(),
                "an absent active release must not retain a previous projection ACK"
            );
        },
    );
    assert_eq!(control.matrix_spawn_count(&fleet.first), 0);
    Ok(())
}

#[cfg(unix)]
#[test]
fn recovered_empty_matrix_projection_requires_a_new_owner_ack() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (mut supervisor, _) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    supervisor.start_release(
        &fleet.first,
        admitted_release(&fleet, &fleet.first, "empty-matrix-owner-recovery")?,
        now,
    )?;
    control.set_healthy(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    let record = supervisor.record(&fleet.first)?;
    let path = record
        .layout
        .run_root()
        .join(crate::restart_journal::RESTART_JOURNAL_FILE);
    let before = std::fs::read(&path)?;
    let main_before = read_main_restart_budget(record.layout.run_root())?;
    drop(supervisor);

    let (mut recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    for operation in ["file_sync", "directory_sync"] {
        crate::durability::with_qualification_fault(
            format!("restart_journal.{operation}"),
            std::io::ErrorKind::Other,
            || {
                assert_eq!(recovered.tick(now), TickReport::default());
                assert!(
                    crate::durability::check("restart_journal", operation).is_ok(),
                    "recovery must not infer a successful ACK from an old visible record"
                );
            },
        );
    }
    assert_eq!(recovered.tick(now), TickReport::default());
    crate::durability::with_qualification_fault(
        "restart_journal.directory_sync",
        std::io::ErrorKind::Other,
        || {
            assert_eq!(recovered.tick(now), TickReport::default());
            assert!(
                crate::durability::check("restart_journal", "directory_sync").is_err(),
                "the recovered owner can stop redundant requests after its own complete ACK"
            );
        },
    );
    assert_eq!(std::fs::read(&path)?, before);
    assert_eq!(
        read_main_restart_budget(record.layout.run_root())?,
        main_before
    );
    assert_eq!(control.spawn_count(&fleet.first), 1);
    assert_eq!(control.matrix_spawn_count(&fleet.first), 0);
    Ok(())
}

#[test]
fn matrix_budget_restore_preserves_main_pending_claim() -> Result<(), SupervisorError> {
    let (fleet, control, mut supervisor, now) = ready_paired_supervisor("matrix-main-isolation")?;
    control.set_matrix_exit(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    let record = fleet
        .registry
        .load()?
        .agent(&fleet.first)
        .cloned()
        .expect("agent");
    crate::restart_budget::claim_restart(
        record.layout.run_root(),
        /*maximum_attempts*/ 3,
        Duration::from_secs(/*secs*/ 300),
        Duration::from_millis(/*millis*/ 250),
    )
    .expect("independent main claim");
    let before = crate::restart_journal::read_main_restart_budget(record.layout.run_root())?;
    drop(supervisor);

    let (recovered, report) = Supervisor::recover(fleet.registry, control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    let state = recovered.snapshot(&fleet.first).expect("recovered");
    assert_eq!(state.restart_attempt, 1);
    assert!(!state.restart_pending);
    assert_eq!(state.matrix.restart_attempt, 1);
    assert_eq!(
        crate::restart_journal::read_main_restart_budget(record.layout.run_root())?,
        before
    );
    Ok(())
}

use super::TestFleet;
use super::config;
use super::ready_paired_supervisor;
use crate::Supervisor;
use crate::SupervisorError;
use crate::TickReport;
use crate::restart_budget::RestartBudgetState;
use crate::restart_journal::write_main_restart_budget;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_fleet::ReleaseId;
use std::time::Duration;

fn seed_budgets(
    fleet: &TestFleet,
    matrix: DurableRestartWindow,
) -> Result<(AgentRecord, RestartBudgetState), SupervisorError> {
    let record = fleet
        .registry
        .load()?
        .agent(&fleet.first)
        .cloned()
        .ok_or_else(|| SupervisorError::Invalid("fixture agent is missing".into()))?;
    let release_id = record
        .release_state
        .current
        .clone()
        .ok_or_else(|| SupervisorError::Invalid("fixture active release is missing".into()))?;
    let wall = unix_millis_now()?;
    let main = RestartBudgetState {
        schema_version: 1,
        window_started_unix_ms: wall,
        attempts: 2,
        pending: true,
        next_eligible_unix_ms: wall + 60_000,
    };
    write_main_restart_budget(record.layout.run_root(), &main)?;
    write_restart_journal(
        record.layout.run_root(),
        &RestartBudgetJournal::new(
            fleet.first.clone(),
            release_id,
            DurableRestartWindow::empty(),
            matrix,
        )?,
    )?;
    Ok((record, main))
}

#[test]
fn exhausted_matrix_window_survives_two_recoveries_without_new_spawns()
-> Result<(), SupervisorError> {
    let (fleet, control, supervisor, now) = ready_paired_supervisor("matrix-recovery-exhausted")?;
    let peer_before = supervisor.snapshot(&fleet.second).expect("peer");
    let (record, _) = seed_budgets(
        &fleet,
        DurableRestartWindow {
            attempts: RESTART_ATTEMPT_BUDGET,
            window_started_unix_millis: Some(unix_millis_now()?),
        },
    )?;
    control.set_matrix_exit(&fleet.first);
    drop(supervisor);
    for _ in 0..2 {
        let main_before = read_main_restart_budget(record.layout.run_root())?;
        let (mut recovered, report) =
            Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
        assert_eq!(report, TickReport::default());
        assert_eq!(
            read_main_restart_budget(record.layout.run_root())?,
            main_before
        );
        let snapshot = recovered.snapshot(&fleet.first).expect("target");
        assert_eq!(snapshot.matrix.restart_attempt, RESTART_ATTEMPT_BUDGET);
        assert!(!snapshot.matrix.active);
        assert_eq!(recovered.tick(now), TickReport::default());
        assert_eq!(control.spawn_count(&fleet.first), 1);
        assert_eq!(control.matrix_spawn_count(&fleet.first), 1);
        let peer = recovered.snapshot(&fleet.second).expect("peer");
        assert_eq!(peer.process_system_id, peer_before.process_system_id);
        assert_eq!(
            peer.matrix.process_system_id,
            peer_before.matrix.process_system_id
        );
        assert!(peer.healthy && peer.matrix.healthy);
        assert_eq!(control.spawn_count(&fleet.second), 1);
        assert_eq!(control.matrix_spawn_count(&fleet.second), 1);
        assert_eq!(control.counts(&fleet.second), (0, 0, 0));
        assert_eq!(control.matrix_counts(&fleet.second), (0, 0, 0));
        drop(recovered);
    }
    assert_eq!(
        read_restart_journal(record.layout.run_root())?
            .expect("retained companion")
            .matrix
            .attempts,
        RESTART_ATTEMPT_BUDGET
    );
    Ok(())
}

#[test]
fn missing_matrix_orphan_spends_restored_budget_after_main_lease_resolves_release()
-> Result<(), SupervisorError> {
    let (fleet, control, supervisor, now) = ready_paired_supervisor("matrix-recovery-orphan")?;
    let (record, main) = seed_budgets(
        &fleet,
        DurableRestartWindow {
            attempts: 2,
            window_started_unix_millis: Some(unix_millis_now()?),
        },
    )?;
    fleet.registry.compare_and_set_release_state(
        &fleet.first,
        record.release_state.generation,
        None,
        None,
    )?;
    control.set_matrix_exit(&fleet.first);
    drop(supervisor);
    let (recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    let snapshot = recovered.snapshot(&fleet.first).expect("target");
    assert_eq!(snapshot.restart_attempt, main.attempts);
    assert_eq!(snapshot.matrix.restart_attempt, 3);
    assert!(!snapshot.matrix.active);
    assert_eq!(
        snapshot.active_release.as_deref(),
        record.release_state.current.as_ref().map(ReleaseId::as_str)
    );
    let restored = read_restart_journal(record.layout.run_root())?.expect("companion");
    assert_eq!(restored.main, DurableRestartWindow::empty());
    assert_eq!(restored.matrix.attempts, 3);
    assert_eq!(
        read_main_restart_budget(record.layout.run_root())?,
        Some(main)
    );
    assert_eq!(control.matrix_spawn_count(&fleet.first), 1);
    Ok(())
}

#[test]
fn matrix_window_normalization_preserves_the_complete_canonical_main_budget()
-> Result<(), SupervisorError> {
    enum Boundary {
        ClockRollback,
        ExpiredWindow,
        OtherRelease,
    }
    for boundary in [
        Boundary::ClockRollback,
        Boundary::ExpiredWindow,
        Boundary::OtherRelease,
    ] {
        let (fleet, control, supervisor, now) =
            ready_paired_supervisor("matrix-recovery-boundary")?;
        let wall = unix_millis_now()?;
        let started = match boundary {
            Boundary::ClockRollback => wall + 60_000,
            Boundary::ExpiredWindow => 1,
            Boundary::OtherRelease => wall,
        };
        let (record, main) = seed_budgets(
            &fleet,
            DurableRestartWindow {
                attempts: 2,
                window_started_unix_millis: Some(started),
            },
        )?;
        if matches!(boundary, Boundary::OtherRelease) {
            let original = read_restart_journal(record.layout.run_root())?.expect("companion");
            write_restart_journal(
                record.layout.run_root(),
                &RestartBudgetJournal::new(
                    original.agent_id,
                    ReleaseId::parse("prior-matrix-release")?,
                    DurableRestartWindow::empty(),
                    original.matrix,
                )?,
            )?;
        }
        drop(supervisor);
        let (mut recovered, report) =
            Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
        assert_eq!(report, TickReport::default());
        assert_eq!(
            read_main_restart_budget(record.layout.run_root())?,
            Some(main)
        );
        let restored = read_restart_journal(record.layout.run_root())?.expect("companion");
        assert_eq!(restored.main, DurableRestartWindow::empty());
        assert_eq!(
            Some(&restored.release_id),
            record.release_state.current.as_ref()
        );
        match boundary {
            Boundary::ClockRollback => {
                assert_eq!(restored.matrix.attempts, RESTART_ATTEMPT_BUDGET);
                let normalized_wall = restored.matrix.window_started_unix_millis.expect("window");
                assert!(wall <= normalized_wall && normalized_wall <= unix_millis_now()?);
                control.set_matrix_exit(&fleet.first);
                assert_eq!(recovered.tick(now), TickReport::default());
                assert_eq!(control.matrix_spawn_count(&fleet.first), 1);
            }
            Boundary::ExpiredWindow | Boundary::OtherRelease => {
                assert_eq!(restored.matrix, DurableRestartWindow::empty());
                assert_eq!(
                    recovered
                        .snapshot(&fleet.first)
                        .expect("target")
                        .matrix
                        .restart_attempt,
                    0
                );
            }
        }
    }
    Ok(())
}

#[test]
fn companion_identity_failure_is_fatal_even_when_main_adoption_has_a_fault()
-> Result<(), SupervisorError> {
    let (fleet, control, supervisor, now) = ready_paired_supervisor("matrix-recovery-main-fault")?;
    let (record, main) = seed_budgets(
        &fleet,
        DurableRestartWindow {
            attempts: 2,
            window_started_unix_millis: Some(unix_millis_now()?),
        },
    )?;
    let release = record
        .release_state
        .current
        .as_ref()
        .expect("active release");
    fleet.registry.revoke_release(&fleet.first, release)?;
    drop(supervisor);
    let (recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(report.faults[0].agent_id, fleet.first);
    assert_eq!(control.counts(&fleet.first).2, 1);
    assert_eq!(control.matrix_counts(&fleet.first), (0, 0, 0));
    assert_eq!(
        read_main_restart_budget(record.layout.run_root())?,
        Some(main.clone())
    );
    drop(recovered);
    let original = read_restart_journal(record.layout.run_root())?.expect("companion");
    write_restart_journal(
        record.layout.run_root(),
        &RestartBudgetJournal::new(
            fleet.second.clone(),
            original.release_id,
            DurableRestartWindow::empty(),
            original.matrix,
        )?,
    )?;
    assert!(
        matches ! (Supervisor :: recover (fleet . registry . clone () , control . driver () , config () , now) , Err (SupervisorError :: CorruptLease (message)) if message . contains ("restart budget journal belongs"))
    );
    assert_eq!(
        read_main_restart_budget(record.layout.run_root())?,
        Some(main)
    );
    assert_eq!(control.matrix_counts(&fleet.first), (0, 0, 0));
    Ok(())
}

#[test]
fn recovered_matrix_retry_waits_for_full_backoff_without_changing_main_budget()
-> Result<(), SupervisorError> {
    let (fleet, control, mut supervisor, now) =
        ready_paired_supervisor("matrix-recovery-retry-boundary")?;
    let record = fleet
        .registry
        .load()?
        .agent(&fleet.first)
        .cloned()
        .expect("agent");
    let main_before = read_main_restart_budget(record.layout.run_root())?;
    let main_attempt_before = supervisor
        .snapshot(&fleet.first)
        .expect("target")
        .restart_attempt;
    control.set_matrix_exit(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert!(crate::lease::read_matrix_lease(record.layout.matrixd_process_lease())?.is_none());
    assert_eq!(
        read_restart_journal(record.layout.run_root())?
            .expect("companion after observed exit")
            .matrix
            .attempts,
        1
    );
    assert_eq!(
        read_main_restart_budget(record.layout.run_root())?,
        main_before
    );
    let record_path = record
        .layout
        .run_root()
        .join(crate::restart_journal::RESTART_JOURNAL_FILE);
    let record_before_recovery = std::fs::read(&record_path)?;
    drop(supervisor);
    let (mut recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    let restored = recovered.snapshot(&fleet.first).expect("recovered");
    assert_eq!(restored.restart_attempt, main_attempt_before);
    assert_eq!(restored.matrix.restart_attempt, 1);
    assert!(!restored.matrix.active);
    assert_eq!(std::fs::read(&record_path)?, record_before_recovery);
    assert_eq!(
        recovered.tick(now + Duration::from_millis(249)),
        TickReport::default()
    );
    assert_eq!(control.matrix_spawn_count(&fleet.first), 1);
    assert!(crate::lease::read_matrix_lease(record.layout.matrixd_process_lease())?.is_none());
    assert_eq!(
        read_main_restart_budget(record.layout.run_root())?,
        main_before
    );
    assert_eq!(std::fs::read(&record_path)?, record_before_recovery);
    assert_eq!(
        recovered.tick(now + Duration::from_millis(250)),
        TickReport::default()
    );
    assert_eq!(control.matrix_spawn_count(&fleet.first), 2);
    assert!(crate::lease::read_matrix_lease(record.layout.matrixd_process_lease())?.is_some());
    assert_eq!(control.spawn_count(&fleet.first), 1);
    assert_eq!(
        recovered
            .snapshot(&fleet.first)
            .expect("target")
            .restart_attempt,
        main_attempt_before
    );
    assert_eq!(
        read_main_restart_budget(record.layout.run_root())?,
        main_before
    );
    assert_eq!(std::fs::read(&record_path)?, record_before_recovery);
    Ok(())
}

#[test]
fn exhausted_matrix_window_recovers_degraded_without_an_orphan_lease() -> Result<(), SupervisorError>
{
    let (fleet, control, mut supervisor, now) =
        ready_paired_supervisor("matrix-recovery-exhausted-no-lease")?;
    let record = fleet
        .registry
        .load()?
        .agent(&fleet.first)
        .cloned()
        .expect("agent");
    let main_before = read_main_restart_budget(record.layout.run_root())?;
    let main_attempt_before = supervisor
        .snapshot(&fleet.first)
        .expect("target")
        .restart_attempt;
    control.set_matrix_exit(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    assert!(crate::lease::read_matrix_lease(record.layout.matrixd_process_lease())?.is_none());
    let original = read_restart_journal(record.layout.run_root())?.expect("companion after exit");
    assert_eq!(original.matrix.attempts, 1);
    let exhausted = RestartBudgetJournal::new(
        original.agent_id,
        original.release_id,
        original.main,
        DurableRestartWindow {
            attempts: RESTART_ATTEMPT_BUDGET,
            window_started_unix_millis: original.matrix.window_started_unix_millis,
        },
    )?;
    write_restart_journal(record.layout.run_root(), &exhausted)?;
    assert_eq!(
        read_restart_journal(record.layout.run_root())?,
        Some(exhausted)
    );
    assert_eq!(
        read_main_restart_budget(record.layout.run_root())?,
        main_before
    );
    let record_path = record
        .layout
        .run_root()
        .join(crate::restart_journal::RESTART_JOURNAL_FILE);
    let record_before_recovery = std::fs::read(&record_path)?;
    drop(supervisor);
    let (mut recovered, report) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(report, TickReport::default());
    assert!(crate::lease::read_matrix_lease(record.layout.matrixd_process_lease())?.is_none());
    let restored = recovered.snapshot(&fleet.first).expect("recovered");
    assert_eq!(restored.restart_attempt, main_attempt_before);
    assert_eq!(restored.matrix.restart_attempt, RESTART_ATTEMPT_BUDGET);
    assert!(!restored.matrix.active);
    assert!(restored.matrix.degraded);
    assert_eq!(std::fs::read(&record_path)?, record_before_recovery);
    assert_eq!(
        recovered.tick(now + Duration::from_secs(1)),
        TickReport::default()
    );
    assert_eq!(control.matrix_spawn_count(&fleet.first), 1);
    assert_eq!(control.spawn_count(&fleet.first), 1);
    assert!(crate::lease::read_matrix_lease(record.layout.matrixd_process_lease())?.is_none());
    assert_eq!(
        recovered
            .snapshot(&fleet.first)
            .expect("target")
            .restart_attempt,
        main_attempt_before
    );
    assert_eq!(
        read_main_restart_budget(record.layout.run_root())?,
        main_before
    );
    assert_eq!(std::fs::read(&record_path)?, record_before_recovery);
    Ok(())
}
