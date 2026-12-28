//! Actual main-exit cleanup followed by a failing companion cleanup.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn restart_fault_survives_a_later_companion_cleanup_error() -> Result<(), SupervisorError> {
    let (fleet, control, mut supervisor, now) = ready_paired_supervisor("post-exit-two-faults")?;
    let record = fleet.registry.load_agent(&fleet.first)?;
    let config = config();
    for _ in 0..config.restart_max_attempts {
        crate::restart_budget::claim_restart(
            record.layout.run_root(),
            config.restart_max_attempts,
            config.restart_window,
            config.restart_backoff_base,
        )
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
        crate::restart_budget::complete_restart(record.layout.run_root())
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?;
    }
    let budget = crate::restart_journal::read_main_restart_budget(record.layout.run_root())?;
    let matrix_lease = crate::lease::read_matrix_lease(record.layout.matrixd_process_lease())?
        .expect("exact live companion lease");
    crate::lease::remove_matrix_lease(record.layout.matrixd_process_lease(), &matrix_lease)?;
    control.set_exit(&fleet.first);
    control.set_matrix_exit(&fleet.first);

    // Main exit proves exhaustion and completes its exact durable settlement.
    // The later companion phase then sees the deliberately absent real lease.
    let report = supervisor.tick(now);
    let restart_message = SupervisorError::RestartBudgetExhausted(fleet.first.clone()).to_string();
    let companion_message =
        SupervisorError::CorruptLease("active Matrix process lease is missing".to_string())
            .to_string();
    assert_eq!(
        report
            .faults
            .iter()
            .map(|fault| (&fault.agent_id, fault.message.as_str()))
            .collect::<Vec<_>>(),
        vec![
            (&fleet.first, companion_message.as_str()),
            (&fleet.first, restart_message.as_str()),
        ],
    );
    let snapshot = supervisor.snapshot(&fleet.first).expect("retained slot");
    assert!(!snapshot.active);
    assert!(snapshot.matrix.active);
    assert!(!snapshot.restart_pending);
    assert_eq!(control.spawn_count(&fleet.first), 1);
    assert_eq!(
        crate::restart_journal::read_main_restart_budget(record.layout.run_root())?,
        budget,
    );
    assert!(crate::lease::read_lease(record.layout.run_root())?.is_none());
    assert_eq!(
        snapshot
            .events
            .iter()
            .filter(|event| matches!(event.kind, SupervisorEventKind::Exited(_)))
            .count(),
        1,
    );

    // Restore only the same lease to let its original retained owner finish.
    // The main fault has already been delivered and must not be reported again.
    crate::lease::write_matrix_lease(record.layout.matrixd_process_lease(), &matrix_lease)?;
    assert_eq!(supervisor.tick(now), TickReport::default());
    let snapshot = supervisor.snapshot(&fleet.first).expect("settled slot");
    assert!(!snapshot.active && !snapshot.matrix.active);
    assert_eq!(control.spawn_count(&fleet.first), 1);
    assert!(crate::lease::read_matrix_lease(record.layout.matrixd_process_lease())?.is_none());
    assert_eq!(
        snapshot
            .events
            .iter()
            .filter(|event| matches!(event.kind, SupervisorEventKind::Exited(_)))
            .count(),
        1,
    );
    Ok(())
}
