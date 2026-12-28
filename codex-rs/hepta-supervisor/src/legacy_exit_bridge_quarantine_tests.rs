//! A retained compatibility exit is a recovery obligation, never live authority.

use super::super::command;
use super::Driver;
use super::State;
use super::assert_no_process_calls;
use super::bridge;
use super::config;
use super::fixture;
use super::witness;
use anyhow::Context as _;
use anyhow::Result;
use codex_hepta_fleet::AgentLifecycle;
use pretty_assertions::assert_eq;
use std::io::ErrorKind;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Instant;

#[test]
fn failed_bridge_ack_stays_unready_and_blocks_controls_until_real_cold_recovery() -> Result<()> {
    for point in [
        "observed_exit.file_sync",
        "observed_exit.directory_sync",
        "observed_exit_lease.directory_sync",
    ] {
        let (fleet, record, lease, observed) = fixture()?;
        bridge(&record, &lease, &observed)?;
        let state = Arc::new(Mutex::new(State::default()));
        let now = Instant::now();
        let (mut supervisor, report) =
            crate::durability::with_qualification_fault(point, ErrorKind::StorageFull, || {
                crate::Supervisor::recover(
                    fleet.registry.clone(),
                    Driver(Arc::clone(&state)),
                    config(),
                    now,
                )
            })?;
        assert_eq!(report.faults.len(), 1);
        let before = supervisor
            .snapshot(&fleet.first)
            .context("quarantined slot")?;
        assert!(before.runtime_fenced);
        assert!(!supervisor.health_ownership_state()?.1);
        assert!(supervisor.preflight_start(&fleet.first).is_err());
        assert!(supervisor.preflight_drain(&fleet.first).is_err());
        assert!(supervisor.preflight_stop_or_kill(&fleet.first).is_err());
        assert!(supervisor.preflight_restart(&fleet.first).is_err());
        assert!(supervisor.start(&fleet.first, command()?, now).is_err());
        assert!(supervisor.drain(&fleet.first, now).is_err());
        assert!(supervisor.stop(&fleet.first, now).is_err());
        assert!(supervisor.kill(&fleet.first).is_err());
        assert!(supervisor.restart(&fleet.first, now).is_err());
        assert_eq!(supervisor.tick(now).faults.len(), 1);
        assert_eq!(
            supervisor
                .snapshot(&fleet.first)
                .context("retained slot")?
                .control_revision,
            before.control_revision
        );
        assert_eq!(
            fleet.registry.load_agent(&fleet.first)?.lifecycle,
            record.lifecycle
        );
        assert_no_process_calls(&state);
        drop(supervisor);

        let (reopened, report) = crate::Supervisor::recover(
            fleet.registry.clone(),
            Driver(Arc::clone(&state)),
            config(),
            now,
        )?;
        assert!(report.faults.is_empty());
        assert!(
            !reopened
                .snapshot(&fleet.first)
                .context("settled slot")?
                .runtime_fenced
        );
        assert!(reopened.health_ownership_state()?.1);
        assert_eq!(
            fleet.registry.load_agent(&fleet.first)?.lifecycle,
            observed.settled
        );
        assert_no_process_calls(&state);
    }
    Ok(())
}

#[test]
fn deleting_recovery_files_does_not_release_the_live_quarantine() -> Result<()> {
    let (fleet, record, lease, observed) = fixture()?;
    bridge(&record, &lease, &observed)?;
    let state = Arc::new(Mutex::new(State::default()));
    let now = Instant::now();
    let (mut supervisor, report) = crate::durability::with_qualification_fault(
        "observed_exit_lease.directory_sync",
        ErrorKind::StorageFull,
        || {
            crate::Supervisor::recover(
                fleet.registry.clone(),
                Driver(Arc::clone(&state)),
                config(),
                now,
            )
        },
    )?;
    assert_eq!(report.faults.len(), 1);
    let root = record.layout.run_root();
    assert!(crate::lease::read_lease(root)?.is_none());
    std::fs::remove_file(root.join(witness::PROCESS_EXIT_WITNESS_FILE))?;
    std::fs::remove_file(root.join("supervisor-observed-exit.json"))?;
    let lifecycle = fleet.registry.compare_and_transition(
        &fleet.first,
        record.lifecycle.generation,
        AgentLifecycle::Failed,
    )?;
    assert!(!supervisor.health_ownership_state()?.1);
    assert!(supervisor.preflight_start(&fleet.first).is_err());
    assert!(supervisor.start(&fleet.first, command()?, now).is_err());
    assert_eq!(supervisor.tick(now).faults.len(), 1);
    assert_eq!(
        fleet.registry.load_agent(&fleet.first)?.lifecycle,
        lifecycle
    );
    assert_no_process_calls(&state);
    Ok(())
}

#[test]
fn unbridged_modern_exit_ack_failure_keeps_the_fatal_recovery_gate() -> Result<()> {
    let (fleet, record, lease, _observed) = fixture()?;
    let root = record.layout.run_root();
    std::fs::remove_file(root.join(witness::PROCESS_EXIT_WITNESS_FILE))?;
    let modern = std::fs::read(root.join("supervisor-observed-exit.json"))?;
    let state = Arc::new(Mutex::new(State::default()));
    let result = crate::durability::with_qualification_fault(
        "observed_exit.file_sync",
        ErrorKind::StorageFull,
        || {
            crate::Supervisor::recover(
                fleet.registry.clone(),
                Driver(Arc::clone(&state)),
                config(),
                Instant::now(),
            )
        },
    );
    assert!(result.is_err());
    assert_eq!(
        std::fs::read(root.join("supervisor-observed-exit.json"))?,
        modern
    );
    assert_eq!(crate::lease::read_lease(root)?, Some(lease));
    assert_eq!(
        fleet.registry.load_agent(&fleet.first)?.lifecycle,
        record.lifecycle
    );
    assert_no_process_calls(&state);
    Ok(())
}
