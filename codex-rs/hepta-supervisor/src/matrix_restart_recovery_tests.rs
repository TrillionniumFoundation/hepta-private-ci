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
