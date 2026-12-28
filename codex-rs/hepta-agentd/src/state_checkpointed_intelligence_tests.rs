//! Real current-owner changes during the final coordinator wait.

use std::sync::Arc;
use std::sync::TryLockError;
use std::sync::mpsc;
use std::time::Duration;

use pretty_assertions::assert_eq;

use super::*;

fn after_runs_wait(
    fixture: &crate::state::TestCurrentObjectiveFixture,
    change_owner: impl FnOnce(),
) -> Result<u64, AgentdError> {
    std::thread::scope(|scope| {
        // Keep this guard inside the scope closure so an assertion or owner
        // update panic releases it before scoped-thread cleanup joins.
        let runs = fixture
            .state
            .runs
            .lock()
            .expect("hold original coordinator");
        let (waiting, received) = mpsc::sync_channel(/*bound*/ 1);
        let state = Arc::clone(&fixture.state);
        let record = fixture.record.clone();
        let worker = scope.spawn(move || {
            let runtime = state.runtime.lock().map_err(poisoned_state)?;
            assert!(matches!(
                state.runs.try_lock(),
                Err(TryLockError::WouldBlock)
            ));
            waiting.send(()).expect("report coordinator wait");
            let _runs = state.runs.lock().map_err(poisoned_state)?;
            state.require_checkpointed_current_after_wait(&record, &runtime)
        });
        received
            .recv_timeout(Duration::from_secs(/*secs*/ 5))
            .expect("validator reached the held coordinator");
        change_owner();
        drop(runs);
        worker.join().expect("final currentness worker")
    })
}

#[tokio::test]
async fn final_currentness_rejects_trust_revocation_during_runs_wait() {
    let fixture =
        crate::state::test_current_objective_fixture(crate::state::TestObjectiveClockCase::Current)
            .await
            .expect("real current owner fixture");
    let before = fixture
        .state
        .runs
        .lock()
        .expect("coordinator")
        .run_observation(fixture.record.snapshot.run_id.as_str())
        .expect("original run observation");
    assert!(after_runs_wait(&fixture, || {}).is_ok());

    let result = after_runs_wait(&fixture, || {
        fixture
            .trust(/*epoch*/ 1, /*revoked*/ true)
            .expect("revoke actual current trust");
    });
    assert!(matches!(
        result,
        Err(AgentdError::Invalid(message))
            if message.contains("checkpointed final authentication is not current")
    ));
    assert_eq!(
        fixture
            .state
            .runs
            .lock()
            .expect("coordinator")
            .run_observation(fixture.record.snapshot.run_id.as_str())
            .expect("original run observation"),
        before
    );
}

#[tokio::test]
async fn final_currentness_rejects_fleet_drain_during_runs_wait_without_refresh() {
    let fixture =
        crate::state::test_current_objective_fixture(crate::state::TestObjectiveClockCase::Current)
            .await
            .expect("real current owner fixture");
    let before = fixture
        .state
        .runs
        .lock()
        .expect("coordinator")
        .run_observation(fixture.record.snapshot.run_id.as_str())
        .expect("original run observation");
    let generation = fixture
        .state
        .runtime
        .lock()
        .expect("runtime")
        .current_generation;
    assert!(after_runs_wait(&fixture, || {}).is_ok());

    let result = after_runs_wait(&fixture, || {
        fixture
            .registry
            .compare_and_transition(
                &fixture.state.identity.agent_id,
                generation,
                AgentLifecycle::Draining,
            )
            .expect("change actual Fleet lifecycle during coordinator wait");
    });
    assert!(matches!(result, Err(AgentdError::GenerationFenced(_))));
    assert_eq!(
        fixture
            .state
            .runtime
            .lock()
            .expect("runtime")
            .current_generation,
        generation
    );
    assert_eq!(
        fixture
            .state
            .runs
            .lock()
            .expect("coordinator")
            .run_observation(fixture.record.snapshot.run_id.as_str())
            .expect("original run observation"),
        before
    );
}
