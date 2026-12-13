//! A stale generation loses serving authority before either fallible signal.
//! Matrix containment remains first, and neither driver's fault hides its peer.

use super::*;
use crate::SupervisorEventKind;
use pretty_assertions::assert_eq;

fn advance_registry_generation(f: &Fixture) -> Result<()> {
    let generation = f.slot.runtime.as_ref().expect("main").generation;
    f.registry
        .compare_and_transition(&f.agent, generation, AgentLifecycle::Draining)?;
    Ok(())
}

fn persist_exact_main_lease(f: &Fixture) -> Result<()> {
    let runtime = f.slot.runtime.as_ref().expect("main");
    let record = f.registry.load_agent(&f.agent)?;
    crate::lease::write_lease(
        record.layout.run_root(),
        &crate::lease::ProcessLease {
            schema_version: crate::lease::PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: f.agent.clone(),
            spawn_generation: runtime.spawn_generation,
            release_id: runtime.release_id.clone(),
            identity: runtime.identity.clone(),
        },
    )?;
    Ok(())
}

#[test]
fn generation_drift_does_not_let_companion_failure_suppress_main_signal_or_poll() -> Result<()> {
    let mut f = Fixture::new()?;
    advance_registry_generation(&f)?;
    f.companion.lock().expect("companion").failure = Failure::Kill;
    assert!(
        f.supervisor
            .tick_slot(&f.agent, &mut f.slot, Instant::now())
            .is_err()
    );
    let runtime = f.slot.runtime.as_ref().expect("retained main");
    assert!(runtime.fenced && !runtime.healthy);
    assert!(matches!(runtime.phase, RuntimePhase::Killing));
    let main = f.main.lock().expect("main");
    assert_eq!((main.kills, main.polls, main.drops), (1, 1, 0));
    assert!(
        main.kill_order
            .lock()
            .expect("order")
            .starts_with(&["matrix", "main"])
    );
    let companion = f.companion.lock().expect("companion");
    assert_eq!(companion.polls, 1);
    assert_eq!(companion.drops, 0);
    assert!(
        f.slot
            .events
            .items
            .iter()
            .any(|event| matches!(event.kind, SupervisorEventKind::GenerationFenced { .. }))
    );
    Ok(())
}

#[test]
fn generation_drift_retains_logical_fence_after_both_signals_and_polls_fail() -> Result<()> {
    let mut f = Fixture::new()?;
    advance_registry_generation(&f)?;
    f.main.lock().expect("main").failure = Failure::KillAndPoll;
    f.companion.lock().expect("companion").failure = Failure::KillAndPoll;
    let fault = f
        .supervisor
        .tick_slot(&f.agent, &mut f.slot, Instant::now())
        .unwrap_err();
    assert!(fault.to_string().contains("main poll failure"));
    let runtime = f.slot.runtime.as_ref().expect("retained main");
    assert!(runtime.fenced && !runtime.healthy);
    assert!(matches!(runtime.phase, RuntimePhase::Running));
    let main = f.main.lock().expect("main");
    assert_eq!((main.kills, main.polls, main.drops), (1, 1, 0));
    drop(main);
    let companion = f.companion.lock().expect("companion");
    assert_eq!(companion.polls, 1);
    assert_eq!(companion.drops, 0);
    drop(companion);
    for expected in [
        "main kill failure",
        "matrix kill failure",
        "matrix poll failure",
    ] {
        assert!(
            f.slot.events.items.iter().any(|event| matches!(
                &event.kind, SupervisorEventKind::DriverFault(message) if message.contains(expected)
            )),
            "{expected}"
        );
    }
    Ok(())
}

#[test]
fn generation_drift_finalizes_exact_main_exit_even_when_both_control_signals_fail() -> Result<()> {
    let mut f = Fixture::new()?;
    persist_exact_main_lease(&f)?;
    advance_registry_generation(&f)?;
    f.main.lock().expect("main").failure = Failure::Kill;
    f.main.lock().expect("main").observation = ProcessState::Exited(ProcessExit {
        success: false,
        code: Some(1),
    });
    f.companion.lock().expect("companion").failure = Failure::Kill;
    assert!(
        f.supervisor
            .tick_slot(&f.agent, &mut f.slot, Instant::now())
            .is_err()
    );
    assert!(f.slot.runtime.is_none());
    assert!(f.slot.matrix.runtime.is_some());
    assert!(!f.slot.restart_pending);
    let record = f.registry.load_agent(&f.agent)?;
    assert!(crate::lease::read_lease(record.layout.run_root())?.is_none());
    assert_eq!(record.lifecycle.lifecycle, AgentLifecycle::Draining);
    let main = f.main.lock().expect("main");
    assert_eq!((main.kills, main.polls, main.drops), (1, 1, 1));
    assert!(
        f.slot
            .events
            .items
            .iter()
            .any(|event| matches!(event.kind, SupervisorEventKind::Exited(_)))
    );
    assert!(f.slot.events.items.iter().any(|event| matches!(
        &event.kind, SupervisorEventKind::DriverFault(message)
            if message.contains("main kill failure")
    )));
    Ok(())
}

#[test]
fn failed_public_generation_fence_retries_owner_containment_without_registry_admission()
-> Result<()> {
    let mut f = Fixture::new()?;
    f.slot.matrix.runtime = None;
    advance_registry_generation(&f)?;
    f.main.lock().expect("main").failure = Failure::Kill;
    assert!(
        f.supervisor
            .stop_runtime_slot(&f.agent, &mut f.slot, Instant::now())
            .is_err()
    );
    assert!(f.slot.runtime.as_ref().expect("retained main").fenced);
    assert!(!f.slot.runtime.as_ref().expect("retained main").healthy);
    assert!(matches!(
        f.slot.runtime.as_ref().expect("main").phase,
        RuntimePhase::Running
    ));
    let layout = f.registry.layout().agent(&f.agent);
    std::fs::rename(
        layout.agent_root().join("agent.toml"),
        layout.agent_root().join("agent.saved"),
    )?;
    f.main.lock().expect("main").failure = Failure::None;
    f.supervisor
        .tick_slot(&f.agent, &mut f.slot, Instant::now())?;
    let main = f.main.lock().expect("main");
    assert_eq!((main.kills, main.polls, main.drops), (2, 1, 0));
    assert!(matches!(
        f.slot.runtime.as_ref().expect("main").phase,
        RuntimePhase::Killing
    ));
    Ok(())
}
