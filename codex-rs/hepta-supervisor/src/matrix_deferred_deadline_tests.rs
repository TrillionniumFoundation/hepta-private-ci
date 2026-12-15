//! Main budgets start when the paired action is admitted, including time spent
//! waiting for the exact companion owner and its durable lease cleanup.

use super::*;
use crate::AgentCommand;
use crate::SupervisorEventKind;
use pretty_assertions::assert_eq;
use std::time::Duration;

fn main_counts(f: &Fixture) -> (usize, usize, usize) {
    let state = f.main.lock().expect("main");
    (state.drains, state.stops, state.kills)
}

fn companion_exits(f: &Fixture) {
    f.companion.lock().expect("companion").observation = ProcessState::Exited(ProcessExit {
        success: true,
        code: Some(0),
    });
}

fn paired_fixture() -> Result<Fixture> {
    let f = Fixture::new()?;
    publish_current_matrix_lease(&f)?;
    Ok(f)
}

#[test]
fn late_matrix_exit_cannot_replenish_main_drain_and_stop_budget() -> Result<()> {
    let mut f = paired_fixture()?;
    let now = Instant::now();
    f.supervisor.drain_slot(&f.agent, &mut f.slot, now)?;
    assert_eq!(main_counts(&f), (0, 0, 0));
    companion_exits(&f);
    f.tick(now + f.supervisor.config.drain_timeout + f.supervisor.config.stop_grace)?;
    assert_eq!(main_counts(&f), (0, 0, 1));
    assert!(matches!(
        f.slot.runtime.as_ref().expect("main").phase,
        RuntimePhase::Killing
    ));
    assert_eq!(
        *f.main
            .lock()
            .expect("main")
            .kill_order
            .lock()
            .expect("order"),
        ["matrix", "main"]
    );
    assert!(f.slot.deferred_agent_action.is_none());
    Ok(())
}

#[test]
fn late_matrix_exit_cannot_replenish_main_stop_budget() -> Result<()> {
    let mut f = paired_fixture()?;
    let now = Instant::now();
    f.supervisor.stop_runtime_slot(&f.agent, &mut f.slot, now)?;
    companion_exits(&f);
    f.tick(now + f.supervisor.config.stop_grace)?;
    assert_eq!(main_counts(&f), (0, 0, 1));
    assert!(
        !f.slot
            .events
            .items
            .iter()
            .any(|event| event.kind == SupervisorEventKind::StopRequested)
    );
    Ok(())
}

#[test]
fn repeated_deferred_stop_keeps_the_first_main_deadline() -> Result<()> {
    let mut f = paired_fixture()?;
    let now = Instant::now();
    let limit = now + f.supervisor.config.stop_grace;
    f.supervisor.stop_runtime_slot(&f.agent, &mut f.slot, now)?;
    f.supervisor
        .stop_runtime_slot(&f.agent, &mut f.slot, limit - Duration::from_nanos(1))?;
    companion_exits(&f);
    f.tick(limit)?;
    assert_eq!(main_counts(&f), (0, 0, 1));
    Ok(())
}

#[test]
fn repeated_deferred_drain_uses_only_the_original_remaining_budget() -> Result<()> {
    let mut f = paired_fixture()?;
    let now = Instant::now();
    let drain_limit = now + f.supervisor.config.drain_timeout;
    let stop_limit = drain_limit + f.supervisor.config.stop_grace;
    f.supervisor.drain_slot(&f.agent, &mut f.slot, now)?;
    f.supervisor
        .drain_slot(&f.agent, &mut f.slot, drain_limit - Duration::from_nanos(1))?;
    companion_exits(&f);
    f.tick(drain_limit)?;
    assert_eq!(main_counts(&f), (0, 1, 0));
    assert!(matches!(f.slot.runtime.as_ref().expect("main").phase,
        RuntimePhase::Stopping { deadline } if deadline == stop_limit));
    Ok(())
}

#[test]
fn late_stop_cannot_extend_a_deferred_drain_total_limit() -> Result<()> {
    let mut f = paired_fixture()?;
    let now = Instant::now();
    let limit = now + f.supervisor.config.drain_timeout + f.supervisor.config.stop_grace;
    f.supervisor.drain_slot(&f.agent, &mut f.slot, now)?;
    let late = limit + Duration::from_nanos(1);
    f.supervisor
        .stop_runtime_slot(&f.agent, &mut f.slot, late)?;
    assert_eq!(main_counts(&f), (0, 0, 0));
    companion_exits(&f);
    f.tick(late)?;
    assert_eq!(main_counts(&f), (0, 0, 1));
    Ok(())
}

#[test]
fn later_drain_cannot_downgrade_or_renew_a_deferred_stop() -> Result<()> {
    let mut f = paired_fixture()?;
    let now = Instant::now();
    let limit = now + f.supervisor.config.stop_grace;
    f.supervisor.stop_runtime_slot(&f.agent, &mut f.slot, now)?;
    f.supervisor.drain_slot(&f.agent, &mut f.slot, limit)?;
    companion_exits(&f);
    f.tick(limit)?;
    assert_eq!(main_counts(&f), (0, 0, 1));
    Ok(())
}

#[test]
fn overflow_preserves_existing_deferred_action_and_sends_no_extra_control() -> Result<()> {
    let mut f = paired_fixture()?;
    let now = Instant::now();
    f.supervisor.drain_slot(&f.agent, &mut f.slot, now)?;
    let prior = f.slot.deferred_agent_action;
    let companion_stops = f.companion.lock().expect("companion").stops;
    f.supervisor.config.stop_grace = Duration::MAX;
    assert!(
        f.supervisor
            .stop_runtime_slot(&f.agent, &mut f.slot, now)
            .is_err()
    );
    assert_eq!(f.slot.deferred_agent_action, prior);
    assert_eq!(main_counts(&f), (0, 0, 0));
    assert_eq!(
        f.companion.lock().expect("companion").stops,
        companion_stops
    );
    Ok(())
}

#[test]
fn old_deferred_action_never_controls_a_different_main_generation() -> Result<()> {
    let mut f = paired_fixture()?;
    let now = Instant::now();
    f.supervisor.stop_runtime_slot(&f.agent, &mut f.slot, now)?;
    f.slot.runtime.as_mut().expect("main").spawn_generation += 1;
    companion_exits(&f);
    f.tick(now + f.supervisor.config.stop_grace)?;
    assert_eq!(main_counts(&f), (0, 0, 0));
    assert!(f.slot.deferred_agent_action.is_none());
    Ok(())
}

#[test]
fn early_matrix_exit_resumes_the_remaining_main_drain_budget() -> Result<()> {
    let mut f = paired_fixture()?;
    let now = Instant::now();
    let limit = now + f.supervisor.config.drain_timeout;
    f.supervisor.drain_slot(&f.agent, &mut f.slot, now)?;
    companion_exits(&f);
    f.tick(now + Duration::from_secs(1))?;
    assert_eq!(main_counts(&f), (1, 0, 0));
    assert!(matches!(f.slot.runtime.as_ref().expect("main").phase,
        RuntimePhase::Draining { deadline } if deadline == limit));
    Ok(())
}

#[test]
fn failed_main_signal_after_matrix_cleanup_still_expires_at_the_original_limit() -> Result<()> {
    let mut f = paired_fixture()?;
    let now = Instant::now();
    let limit = now + f.supervisor.config.stop_grace;
    f.supervisor.stop_runtime_slot(&f.agent, &mut f.slot, now)?;
    f.main.lock().expect("main").failure = Failure::Stop;
    companion_exits(&f);
    assert!(f.tick(now + Duration::from_secs(1)).is_err());
    assert!(f.slot.pending_control.is_some());
    f.supervisor.tick_slot(&f.agent, &mut f.slot, limit)?;
    assert_eq!(main_counts(&f), (0, 1, 1));
    assert!(f.slot.deferred_agent_action.is_none());
    Ok(())
}

#[test]
fn late_stop_after_deferred_preparation_error_keeps_the_original_drain_budget() -> Result<()> {
    let mut f = paired_fixture()?;
    let now = Instant::now();
    let grace = f.supervisor.config.stop_grace;
    let limit = now + f.supervisor.config.drain_timeout + grace;
    f.supervisor.drain_slot(&f.agent, &mut f.slot, now)?;
    let prior = f.slot.deferred_agent_action;
    // A checked deadline failure happens after exact Matrix cleanup, before a
    // main control can be staged. The still-deferred budget must survive it.
    f.supervisor.config.stop_grace = Duration::MAX;
    companion_exits(&f);
    assert!(f.tick(now + Duration::from_secs(1)).is_err());
    assert!(f.slot.matrix.runtime.is_none());
    assert!(f.slot.pending_control.is_none());
    assert_eq!(f.slot.deferred_agent_action, prior);
    f.supervisor.config.stop_grace = grace;
    f.supervisor
        .stop_runtime_slot(&f.agent, &mut f.slot, limit + Duration::from_nanos(1))?;
    assert_eq!(main_counts(&f), (0, 0, 1));
    Ok(())
}

#[test]
fn restart_retains_its_claim_when_companion_control_delivery_fails() -> Result<()> {
    let mut f = paired_fixture()?;
    let now = Instant::now();
    f.slot.last_command = Some(AgentCommand::new(
        f._temp.path().join("fake-main"),
        Vec::new(),
    )?);
    f.companion.lock().expect("companion").failure = Failure::Stop;
    assert!(
        f.supervisor
            .restart_slot(&f.agent, &mut f.slot, now)
            .is_err()
    );
    assert!(f.slot.deferred_agent_action.is_some());
    assert!(f.slot.restart_pending);
    let record = f.registry.load_agent(&f.agent)?;
    let budget = crate::restart_budget::recover_restart_budget(
        record.layout.run_root(),
        f.supervisor.config.restart_max_attempts,
    )?
    .expect("admitted durable restart");
    assert_eq!(budget.attempts, 1);
    assert!(budget.pending.is_some());
    f.companion.lock().expect("companion").failure = Failure::None;
    f.tick(now)?;
    assert!(f.slot.restart_pending);
    let same = crate::restart_budget::recover_restart_budget(
        record.layout.run_root(),
        f.supervisor.config.restart_max_attempts,
    )?
    .expect("same durable restart");
    assert_eq!(same.attempts, budget.attempts);
    assert!(same.pending.is_some());
    assert_eq!(main_counts(&f), (0, 0, 0));
    Ok(())
}

fn publish_current_main_lease(f: &Fixture) -> Result<()> {
    let runtime = f.slot.runtime.as_ref().expect("main owner");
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

fn admit_main_action(
    f: &mut Fixture,
    kind: DeferredAgentActionKind,
    now: Instant,
) -> Result<Instant> {
    match kind {
        DeferredAgentActionKind::Drain => {
            f.supervisor.drain_slot(&f.agent, &mut f.slot, now)?;
            Ok(now + f.supervisor.config.drain_timeout + f.supervisor.config.stop_grace)
        }
        DeferredAgentActionKind::Stop => {
            f.supervisor.stop_runtime_slot(&f.agent, &mut f.slot, now)?;
            Ok(now + f.supervisor.config.stop_grace)
        }
    }
}

#[test]
fn main_budget_expires_while_the_companion_owner_still_cannot_exit() -> Result<()> {
    for kind in [
        DeferredAgentActionKind::Drain,
        DeferredAgentActionKind::Stop,
    ] {
        let mut f = paired_fixture()?;
        publish_current_main_lease(&f)?;
        let now = Instant::now();
        let limit = admit_main_action(&mut f, kind, now)?;
        f.companion.lock().expect("companion").failure = Failure::Kill;
        assert!(
            f.supervisor
                .tick_slot(&f.agent, &mut f.slot, limit)
                .is_err()
        );
        assert_eq!(main_counts(&f), (0, 0, 1));
        assert!(f.slot.runtime.is_some() && f.slot.matrix.runtime.is_some());
        let main = f.main.lock().expect("main");
        assert_eq!(main.polls, 1);
        assert_eq!(main.drops, 0);
        assert!(
            main.kill_order
                .lock()
                .expect("order")
                .starts_with(&["matrix", "main"])
        );
        drop(main);
        assert!(matches!(
            f.slot.runtime.as_ref().expect("main").phase,
            RuntimePhase::Killing
        ));
        assert!(!f.slot.runtime.as_ref().expect("main").healthy);
        assert!(f.slot.events.items.iter().any(|event| matches!(
            &event.kind, SupervisorEventKind::DriverFault(message)
                if message.contains("matrix kill failure")
        )));
    }
    Ok(())
}

#[test]
fn exact_matrix_exit_cleanup_failure_cannot_extend_the_main_budget() -> Result<()> {
    for kind in [
        DeferredAgentActionKind::Drain,
        DeferredAgentActionKind::Stop,
    ] {
        let mut f = paired_fixture()?;
        publish_current_main_lease(&f)?;
        let now = Instant::now();
        let limit = admit_main_action(&mut f, kind, now)?;
        let record = f.registry.load_agent(&f.agent)?;
        let path = record.layout.matrixd_process_lease();
        let mut foreign = crate::lease::read_matrix_lease(path)?.expect("owned matrix lease");
        foreign.process_incarnation.push_str("-unresolved");
        std::fs::write(path, serde_json::to_vec(&foreign)?)?;
        companion_exits(&f);
        assert!(f.supervisor.tick_slot(&f.agent, &mut f.slot, now).is_err());
        assert!(f.slot.matrix.observed_exit.is_some());
        assert_eq!(main_counts(&f), (0, 0, 0));
        let prior_matrix_counts = {
            let state = f.companion.lock().expect("companion");
            (state.stops, state.kills, state.polls)
        };
        assert!(
            f.supervisor
                .tick_slot(&f.agent, &mut f.slot, limit)
                .is_err()
        );
        assert_eq!(main_counts(&f), (0, 0, 1));
        assert!(f.slot.runtime.is_some() && f.slot.matrix.runtime.is_some());
        let state = f.companion.lock().expect("companion");
        assert_eq!((state.stops, state.kills, state.polls), prior_matrix_counts);
        assert_eq!(state.drops, 0);
        assert_eq!(crate::lease::read_matrix_lease(path)?, Some(foreign));
    }
    Ok(())
}

#[test]
fn main_exit_during_an_accepted_deferred_control_never_claims_automatic_restart() -> Result<()> {
    for kind in [
        DeferredAgentActionKind::Drain,
        DeferredAgentActionKind::Stop,
    ] {
        let mut f = paired_fixture()?;
        publish_current_main_lease(&f)?;
        let now = Instant::now();
        let _limit = admit_main_action(&mut f, kind, now)?;
        let record = f.registry.load_agent(&f.agent)?;
        assert!(
            crate::restart_journal::read_main_restart_budget(record.layout.run_root())?.is_none()
        );
        f.main.lock().expect("main").observation = ProcessState::Exited(ProcessExit {
            success: false,
            code: Some(1),
        });
        f.supervisor.tick_slot(&f.agent, &mut f.slot, now)?;
        assert!(f.slot.runtime.is_none());
        assert!(f.slot.matrix.runtime.is_some());
        assert!(!f.slot.restart_pending);
        assert!(crate::lease::read_lease(record.layout.run_root())?.is_none());
        assert!(
            crate::restart_journal::read_main_restart_budget(record.layout.run_root())?.is_none()
        );
        assert!(f.slot.events.items.iter().all(|event| !matches!(
            event.kind,
            SupervisorEventKind::RestartQueued | SupervisorEventKind::AutomaticRestartQueued { .. }
        )));
        assert_eq!(f.main.lock().expect("main").drops, 1);
    }
    Ok(())
}

#[test]
fn accepted_main_control_revokes_readiness_through_companion_wait() -> Result<()> {
    for kind in [
        DeferredAgentActionKind::Drain,
        DeferredAgentActionKind::Stop,
    ] {
        let mut f = paired_fixture()?;
        let now = Instant::now();
        let _limit = admit_main_action(&mut f, kind, now)?;
        assert!(!f.slot.runtime.as_ref().expect("main").healthy);
        f.supervisor.tick_slot(&f.agent, &mut f.slot, now)?;
        let main = f.slot.runtime.as_ref().expect("retained main");
        assert!(!main.healthy);
        assert!(matches!(main.phase, RuntimePhase::Running));
        assert!(f.slot.deferred_agent_action.is_some());
        assert!(f.slot.matrix.runtime.is_some());
        assert!(matches!(
            f.slot.matrix.runtime.as_ref().expect("companion").phase,
            MatrixRuntimePhase::Stopping { .. }
        ));
        assert_eq!(f.companion.lock().expect("companion").kills, 0);
        assert_eq!(main_counts(&f), (0, 0, 0));
    }
    Ok(())
}
