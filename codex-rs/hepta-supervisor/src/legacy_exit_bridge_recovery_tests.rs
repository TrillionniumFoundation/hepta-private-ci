//! Constructed compatibility cuts over the real portable and modern exit journals.

#[path = "legacy_exit_bridge_quarantine_tests.rs"]
mod quarantine_tests;

use super::Driver;
use super::State;
use super::TestFleet;
use super::config;
use super::prepared;
use super::witness;
use crate::ProcessExit;
use crate::Supervisor;
use crate::lease::ProcessLease;
use crate::lease::read_lease;
use crate::lease::write_lease;
use crate::legacy_process_exit_witness::ExitCleanup;
use crate::legacy_process_exit_witness::ProcessExitObservationKind;
use crate::legacy_process_exit_witness::ProcessExitWitnessPhase;
use crate::process_exit_witness;
use crate::process_exit_witness::ExitWitness;
use anyhow::Result;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentRecord;
use pretty_assertions::assert_eq;
use std::io::ErrorKind;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Instant;

fn fixture() -> Result<(TestFleet, AgentRecord, ProcessLease, ExitWitness)> {
    let fleet = TestFleet::new()?;
    let (record, lease) = prepared(&fleet)?;
    let root = record.layout.run_root();
    witness::bind_owner(root, &lease)?;
    write_lease(root, &lease)?;
    witness::mark_lease_published(root, &lease)?;
    let observed = ExitWitness::observed(
        lease.clone(),
        record.lifecycle.generation,
        record.lifecycle.clone(),
        Some(AgentLifecycle::Failed),
        /*already_fenced*/ false,
        ProcessExit {
            success: false,
            code: Some(17),
        },
    )?;
    process_exit_witness::observe(root, &observed)?;
    Ok((fleet, record, lease, observed))
}

fn bridge(record: &AgentRecord, lease: &ProcessLease, observed: &ExitWitness) -> Result<()> {
    witness::observe_bridged(
        record.layout.run_root(),
        lease,
        ProcessExitObservationKind::PolledExit,
        observed.exit(),
        ExitCleanup {
            generation: observed.expected.generation,
            lifecycle: Some(observed.settled.lifecycle),
        },
        observed.bridge(),
    )?;
    Ok(())
}

fn assert_no_process_calls(state: &Arc<Mutex<State>>) {
    let state = state.lock().expect("process state");
    assert_eq!(
        (state.spawns, state.adopts, state.polls, state.kills),
        (0, 0, 0, 0)
    );
}

#[test]
fn portable_owner_imports_only_its_exact_acknowledged_modern_exit() -> Result<()> {
    for removed in [false, true] {
        let (fleet, record, lease, observed) = fixture()?;
        let root = record.layout.run_root();
        if removed {
            let proof = process_exit_witness::acknowledge(root, &observed)?;
            process_exit_witness::remove_observed_lease(&proof)?;
        }
        let state = Arc::new(Mutex::new(State::default()));
        let (_supervisor, report) = Supervisor::recover(
            fleet.registry.clone(),
            Driver(Arc::clone(&state)),
            config(),
            Instant::now(),
        )?;
        assert!(report.faults.is_empty());
        let portable = witness::read(root)?.expect("completed portable exit");
        assert_eq!(portable.phase, ProcessExitWitnessPhase::Completed);
        assert_eq!(portable.lease()?, lease);
        assert_eq!(portable.observed_exit_bridge, Some(observed.bridge()));
        let modern = process_exit_witness::read(root)?.expect("completed modern exit");
        assert!(modern.completed());
        assert_eq!(modern.bridge(), observed.bridge());
        assert_eq!(
            fleet.registry.load()?.agents[&fleet.first].lifecycle,
            observed.settled
        );
        assert!(read_lease(root)?.is_none());
        assert_no_process_calls(&state);
    }
    Ok(())
}

#[test]
fn v3_recovery_retries_real_secondary_acknowledgement_without_process_calls() -> Result<()> {
    for point in ["observed_exit.file_sync", "observed_exit.directory_sync"] {
        let (fleet, record, lease, observed) = fixture()?;
        let root = record.layout.run_root();
        bridge(&record, &lease, &observed)?;
        let before = std::fs::read(root.join(witness::PROCESS_EXIT_WITNESS_FILE))?;
        let state = Arc::new(Mutex::new(State::default()));
        let (_supervisor, report) =
            crate::durability::with_qualification_fault(point, ErrorKind::StorageFull, || {
                Supervisor::recover(
                    fleet.registry.clone(),
                    Driver(Arc::clone(&state)),
                    config(),
                    Instant::now(),
                )
            })?;
        assert_eq!(report.faults.len(), 1);
        assert_eq!(read_lease(root)?, Some(lease));
        assert_eq!(
            fleet.registry.load()?.agents[&fleet.first].lifecycle,
            record.lifecycle
        );
        assert_eq!(
            std::fs::read(root.join(witness::PROCESS_EXIT_WITNESS_FILE))?,
            before
        );
        assert_no_process_calls(&state);
        let (_supervisor, report) = Supervisor::recover(
            fleet.registry.clone(),
            Driver(Arc::clone(&state)),
            config(),
            Instant::now(),
        )?;
        assert!(report.faults.is_empty());
        assert!(read_lease(root)?.is_none());
        assert_eq!(
            fleet.registry.load()?.agents[&fleet.first].lifecycle,
            observed.settled
        );
        assert_no_process_calls(&state);
    }
    Ok(())
}

#[test]
fn v3_recovery_keeps_exact_proof_after_lease_unlink_acknowledgement_failure() -> Result<()> {
    let (fleet, record, lease, observed) = fixture()?;
    let root = record.layout.run_root();
    bridge(&record, &lease, &observed)?;
    let state = Arc::new(Mutex::new(State::default()));
    let (_supervisor, report) = crate::durability::with_qualification_fault(
        "observed_exit_lease.directory_sync",
        ErrorKind::StorageFull,
        || {
            Supervisor::recover(
                fleet.registry.clone(),
                Driver(Arc::clone(&state)),
                config(),
                Instant::now(),
            )
        },
    )?;
    assert_eq!(report.faults.len(), 1);
    assert!(read_lease(root)?.is_none());
    assert_eq!(
        fleet.registry.load()?.agents[&fleet.first].lifecycle,
        record.lifecycle
    );
    assert_eq!(
        witness::read(root)?.expect("retained portable exit").phase,
        ProcessExitWitnessPhase::ExitObserved
    );
    assert!(
        !process_exit_witness::read(root)?
            .expect("retained modern exit")
            .completed()
    );
    let (_supervisor, report) = Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        config(),
        Instant::now(),
    )?;
    assert!(report.faults.is_empty());
    assert_eq!(
        witness::read(root)?.expect("completed portable exit").phase,
        ProcessExitWitnessPhase::Completed
    );
    assert!(
        process_exit_witness::read(root)?
            .expect("completed modern exit")
            .completed()
    );
    assert_eq!(
        fleet.registry.load()?.agents[&fleet.first].lifecycle,
        observed.settled
    );
    assert_no_process_calls(&state);
    Ok(())
}

#[test]
fn v3_missing_or_substituted_secondary_never_falls_back_to_v2_cleanup() -> Result<()> {
    for substituted in [false, true] {
        let (fleet, record, lease, observed) = fixture()?;
        let root = record.layout.run_root();
        bridge(&record, &lease, &observed)?;
        let before = std::fs::read(root.join(witness::PROCESS_EXIT_WITNESS_FILE))?;
        std::fs::remove_file(root.join("supervisor-observed-exit.json"))?;
        if substituted {
            let other = ExitWitness::observed(
                lease.clone(),
                record.lifecycle.generation,
                record.lifecycle.clone(),
                Some(AgentLifecycle::Failed),
                /*already_fenced*/ false,
                ProcessExit {
                    success: false,
                    code: Some(99),
                },
            )?;
            process_exit_witness::observe(root, &other)?;
        }
        let state = Arc::new(Mutex::new(State::default()));
        let (_supervisor, report) = Supervisor::recover(
            fleet.registry.clone(),
            Driver(Arc::clone(&state)),
            config(),
            Instant::now(),
        )?;
        assert_eq!(report.faults.len(), 1);
        assert_eq!(read_lease(root)?, Some(lease));
        assert_eq!(
            fleet.registry.load()?.agents[&fleet.first].lifecycle,
            record.lifecycle
        );
        assert_eq!(
            std::fs::read(root.join(witness::PROCESS_EXIT_WITNESS_FILE))?,
            before
        );
        assert_no_process_calls(&state);
    }
    Ok(())
}

#[test]
fn v3_bridge_cannot_override_a_different_full_lifecycle_successor() -> Result<()> {
    let (fleet, record, lease, observed) = fixture()?;
    let root = record.layout.run_root();
    bridge(&record, &lease, &observed)?;
    let different = fleet.registry.compare_and_transition(
        &fleet.first,
        record.lifecycle.generation,
        AgentLifecycle::Running,
    )?;
    let before = std::fs::read(root.join(witness::PROCESS_EXIT_WITNESS_FILE))?;
    let state = Arc::new(Mutex::new(State::default()));
    let (_supervisor, report) = Supervisor::recover(
        fleet.registry.clone(),
        Driver(Arc::clone(&state)),
        config(),
        Instant::now(),
    )?;
    assert_eq!(report.faults.len(), 1);
    assert_eq!(read_lease(root)?, Some(lease));
    assert_eq!(
        fleet.registry.load()?.agents[&fleet.first].lifecycle,
        different
    );
    assert_eq!(
        std::fs::read(root.join(witness::PROCESS_EXIT_WITNESS_FILE))?,
        before
    );
    assert_no_process_calls(&state);
    Ok(())
}
