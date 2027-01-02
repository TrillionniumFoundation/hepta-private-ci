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
    // This exact live process predates the pending replacement. Matrix budget
    // recovery must not mistake that predecessor for a completed replacement.
    assert!(state.restart_pending);
    assert_eq!(state.matrix.restart_attempt, 1);
    assert_eq!(
        crate::restart_journal::read_main_restart_budget(record.layout.run_root())?,
        before
    );
    Ok(())
}

#[path = "matrix_restart_recovery_source_tests.rs"]
mod source_recovery_contract_tests;
