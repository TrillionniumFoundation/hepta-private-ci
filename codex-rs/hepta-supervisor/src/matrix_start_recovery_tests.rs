//! Spawn/adoption failures retain exact Matrix ownership until terminal cleanup.

use anyhow::Result;
use pretty_assertions::assert_eq;

use crate::ProcessExit;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::lease::read_matrix_lease;
use crate::lease::remove_matrix_lease;
use crate::lease::write_matrix_lease;
use crate::runtime::MatrixRuntimePhase;

use super::Fixture;

#[test]
fn matrix_failed_publication_retains_owner_until_terminal_cleanup() -> Result<()> {
    for point in [
        "matrix_process_lease.file_write",
        "matrix_process_lease.file_sync",
        "matrix_process_lease.hard_link",
        #[cfg(unix)]
        "matrix_process_lease.directory_sync",
    ] {
        let mut fixture = Fixture::new()?;
        fixture.prepare_companion_creation()?;
        fixture.fail_publication_with_rejected_kill(point);
        fixture.assert_owned();
        let owner = fixture.slot.matrix.runtime.as_ref().expect("owner");
        assert!(owner.fenced);
        assert!(!matches!(owner.phase, MatrixRuntimePhase::Killing));
        assert!(fixture.slot.matrix.degraded);
        assert!(fixture.slot.matrix.exit_lease_removal.is_some());
        assert_eq!(fixture.supervisor.driver.matrix_spawns, 1);
        assert_eq!(fixture.calls.lock().expect("calls").kills, 1);
        let layout = fixture.registry.layout().agent(&fixture.agent);
        let lease = fixture.owned_lease();
        assert_eq!(
            read_matrix_lease(layout.matrixd_process_lease())?,
            if point.ends_with("directory_sync") {
                Some(lease)
            } else {
                None
            }
        );
        // A still-owned failed start cannot spawn a competing incarnation.
        fixture
            .supervisor
            .start_matrix_companion(&fixture.agent, &mut fixture.slot, fixture.now);
        assert_eq!(fixture.supervisor.driver.matrix_spawns, 1);
        let exit = ProcessExit {
            success: false,
            code: Some(19),
        };
        fixture.calls.lock().expect("calls").exit = Some(exit);
        fixture.tick(fixture.now)?;
        assert!(fixture.slot.matrix.runtime.is_none());
        assert!(fixture.slot.matrix.observed_exit.is_none());
        assert!(fixture.slot.matrix.exit_lease_removal.is_none());
        assert_eq!(read_matrix_lease(layout.matrixd_process_lease())?, None);
        let calls = fixture.calls.lock().expect("calls");
        assert_eq!((calls.kills, calls.polls, calls.drops), (2, 1, 1));
        assert_eq!(
            fixture
                .slot
                .events
                .items
                .iter()
                .filter(|event| {
                    matches!(event.kind, SupervisorEventKind::MatrixExited(value) if value == exit)
                })
                .count(),
            1
        );
    }
    Ok(())
}

#[test]
fn matrix_failed_publication_refuses_foreign_lease_before_cleanup() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.prepare_companion_creation()?;
    fixture.fail_publication_with_rejected_kill("matrix_process_lease.file_write");
    fixture.assert_owned();
    let layout = fixture.registry.layout().agent(&fixture.agent);
    let path = layout.matrixd_process_lease();
    let mut foreign = fixture.owned_lease();
    foreign.plane_epoch = if foreign.plane_epoch == u64::MAX {
        1
    } else {
        foreign.plane_epoch + 1
    };
    write_matrix_lease(path, &foreign)?;
    let exit = ProcessExit {
        success: false,
        code: Some(21),
    };
    fixture.calls.lock().expect("calls").exit = Some(exit);
    assert!(fixture.tick(fixture.now).is_err());
    fixture.assert_owned();
    assert_eq!(fixture.slot.matrix.observed_exit, Some(exit));
    assert_eq!(read_matrix_lease(path)?, Some(foreign.clone()));
    {
        let calls = fixture.calls.lock().expect("calls");
        assert_eq!((calls.kills, calls.polls, calls.drops), (2, 1, 0));
    }
    // Explicit fixture repair removes only the known foreign test lease.
    remove_matrix_lease(path, &foreign)?;
    fixture.tick(fixture.now)?;
    assert!(fixture.slot.matrix.runtime.is_none());
    assert_eq!(read_matrix_lease(path)?, None);
    let calls = fixture.calls.lock().expect("calls");
    assert_eq!((calls.kills, calls.polls, calls.drops), (2, 1, 1));
    Ok(())
}

#[cfg(unix)]
#[test]
fn matrix_failed_publication_remembers_absence_after_failed_directory_sync() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.prepare_companion_creation()?;
    fixture.fail_publication_with_rejected_kill("matrix_process_lease.file_write");
    fixture.assert_owned();
    let lease = fixture.owned_lease();
    let layout = fixture.registry.layout().agent(&fixture.agent);
    let path = layout.matrixd_process_lease();
    let exit = ProcessExit {
        success: false,
        code: Some(22),
    };
    fixture.calls.lock().expect("calls").exit = Some(exit);
    crate::durability::with_qualification_fault(
        "matrix_process_lease.directory_sync",
        std::io::ErrorKind::Other,
        || assert!(fixture.tick(fixture.now).is_err()),
    );
    fixture.assert_owned();
    assert_eq!(fixture.slot.matrix.observed_exit, Some(exit));
    assert_eq!(read_matrix_lease(path)?, None);
    write_matrix_lease(path, &lease)?;
    assert!(fixture.tick(fixture.now).is_err());
    fixture.assert_owned();
    assert_eq!(read_matrix_lease(path)?, Some(lease.clone()));
    remove_matrix_lease(path, &lease)?;
    fixture.tick(fixture.now)?;
    assert!(fixture.slot.matrix.runtime.is_none());
    let calls = fixture.calls.lock().expect("calls");
    assert_eq!((calls.kills, calls.polls, calls.drops), (2, 1, 1));
    Ok(())
}

#[test]
fn matrix_rejected_adoption_retains_owner_and_lease_until_terminal_poll() -> Result<()> {
    for kill_failures in [0, 1] {
        let mut fixture = Fixture::new()?;
        fixture.prepare_companion_creation()?;
        let layout = fixture.registry.layout().agent(&fixture.agent);
        let path = layout.matrixd_process_lease();
        write_matrix_lease(path, &fixture.lease)?;
        fixture.slot.runtime.as_mut().expect("parent").generation += 1;
        fixture.calls.lock().expect("calls").kill_failures = kill_failures;
        let record = fixture.supervisor.record(&fixture.agent)?;
        let result = fixture.supervisor.recover_matrix_companion(
            &fixture.agent,
            &mut fixture.slot,
            &record,
            fixture.now,
        );
        assert_eq!(result.is_err(), kill_failures != 0);
        if kill_failures != 0 {
            assert!(matches!(result, Err(SupervisorError::Driver { .. })));
        }
        fixture.assert_owned();
        assert!(fixture.slot.matrix.runtime.as_ref().expect("owner").fenced);
        assert_eq!(fixture.supervisor.driver.matrix_adoptions, 1);
        assert_eq!(fixture.calls.lock().expect("calls").kills, 1);
        assert_eq!(read_matrix_lease(path)?, Some(fixture.lease.clone()));

        // The parent can become exact again, but this rejected incarnation
        // remains fenced and retains its lease after a successful kill request.
        fixture.slot.runtime.as_mut().expect("parent").generation = record.lifecycle.generation;
        fixture.tick(fixture.now)?;
        fixture.assert_owned();
        assert_eq!(read_matrix_lease(path)?, Some(fixture.lease.clone()));
        assert!(matches!(
            fixture.slot.matrix.runtime.as_ref().expect("owner").phase,
            MatrixRuntimePhase::Killing
        ));
        let exit = ProcessExit {
            success: false,
            code: Some(23),
        };
        fixture.calls.lock().expect("calls").exit = Some(exit);
        fixture.tick(fixture.now)?;
        assert!(fixture.slot.matrix.runtime.is_none());
        assert_eq!(read_matrix_lease(path)?, None);
        let calls = fixture.calls.lock().expect("calls");
        assert_eq!(
            (calls.kills, calls.polls, calls.drops),
            (1 + kill_failures, 2, 1)
        );
    }
    Ok(())
}

#[test]
fn matrix_deadline_overflow_precedes_spawn_and_exact_adoption() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.prepare_companion_creation()?;
    fixture.supervisor.config.health_timeout = std::time::Duration::MAX;
    assert!(
        crate::runtime::deadline(fixture.now, fixture.supervisor.config.health_timeout).is_err()
    );
    fixture
        .supervisor
        .start_matrix_companion(&fixture.agent, &mut fixture.slot, fixture.now);
    assert!(fixture.slot.matrix.runtime.is_none());
    assert_eq!(fixture.supervisor.driver.matrix_spawns, 0);
    let layout = fixture.registry.layout().agent(&fixture.agent);
    let path = layout.matrixd_process_lease();
    assert_eq!(read_matrix_lease(path)?, None);
    write_matrix_lease(path, &fixture.lease)?;
    let record = fixture.supervisor.record(&fixture.agent)?;
    assert!(matches!(
        fixture.supervisor.recover_matrix_companion(
            &fixture.agent,
            &mut fixture.slot,
            &record,
            fixture.now,
        ),
        Err(SupervisorError::Invalid(_))
    ));
    assert!(fixture.slot.matrix.runtime.is_none());
    assert_eq!(fixture.supervisor.driver.matrix_adoptions, 0);
    assert_eq!(read_matrix_lease(path)?, Some(fixture.lease.clone()));
    let calls = fixture.calls.lock().expect("calls");
    assert_eq!((calls.kills, calls.polls, calls.drops), (0, 0, 0));
    Ok(())
}

#[test]
fn matrix_failed_termination_still_observes_terminal_process() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.slot.runtime.as_mut().expect("parent").healthy = false;
    let exit = ProcessExit {
        success: false,
        code: Some(24),
    };
    {
        let mut calls = fixture.calls.lock().expect("calls");
        calls.kill_failures = 1;
        calls.exit = Some(exit);
    }
    fixture.tick(fixture.now)?;
    assert!(fixture.slot.matrix.runtime.is_none());
    assert!(fixture.slot.matrix.observed_exit.is_none());
    let layout = fixture.registry.layout().agent(&fixture.agent);
    assert_eq!(read_matrix_lease(layout.matrixd_process_lease())?, None);
    let calls = fixture.calls.lock().expect("calls");
    assert_eq!((calls.kills, calls.polls, calls.drops), (1, 1, 1));
    assert_eq!(
        fixture
            .slot
            .events
            .items
            .iter()
            .filter(|event| {
                matches!(event.kind, SupervisorEventKind::MatrixExited(value) if value == exit)
            })
            .count(),
        1
    );
    Ok(())
}

#[test]
fn matrix_pending_terminal_logs_prevent_further_signals_after_failed_kill() -> Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.slot.runtime.as_mut().expect("parent").healthy = false;
    let exit = ProcessExit {
        success: false,
        code: Some(25),
    };
    {
        let mut calls = fixture.calls.lock().expect("calls");
        calls.kill_failures = 1;
        calls.exit = Some(exit);
        calls.pending_exit_logs = 2;
    }
    fixture.tick(fixture.now)?;
    fixture.assert_owned();
    assert!(matches!(
        fixture.slot.matrix.runtime.as_ref().expect("owner").phase,
        MatrixRuntimePhase::Killing
    ));
    fixture
        .supervisor
        .kill_matrix_now(&fixture.agent, &mut fixture.slot)?;
    fixture.tick(fixture.now)?;
    fixture.assert_owned();
    {
        let calls = fixture.calls.lock().expect("calls");
        assert_eq!((calls.kills, calls.polls, calls.drops), (1, 2, 0));
    }
    fixture.tick(fixture.now)?;
    assert!(fixture.slot.matrix.runtime.is_none());
    let layout = fixture.registry.layout().agent(&fixture.agent);
    assert_eq!(read_matrix_lease(layout.matrixd_process_lease())?, None);
    let calls = fixture.calls.lock().expect("calls");
    assert_eq!((calls.kills, calls.polls, calls.drops), (1, 3, 1));
    Ok(())
}
