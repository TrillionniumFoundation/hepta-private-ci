//! Cross-error boundaries for the current terminal-log and owned-retry contracts.

use pretty_assertions::assert_eq;

use super::*;
use crate::lease::read_matrix_lease;

fn publish_current_lease(fixture: &Fixture) -> Result<std::path::PathBuf> {
    let runtime = fixture.slot.matrix.runtime.as_ref().expect("owned Matrix");
    let lease = MatrixProcessLease {
        schema_version: MATRIX_PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: fixture.agent.clone(),
        attached_agent_generation: runtime.attached_agent_generation,
        release_id: runtime.release_id.clone(),
        binding_revision: runtime.binding_revision,
        binding_digest: runtime.binding_digest.clone(),
        process_incarnation: runtime.process_incarnation.clone(),
        plane_epoch: runtime.plane_epoch,
        identity: runtime.identity.clone(),
    };
    let layout = fixture.registry.layout().agent(&fixture.agent);
    write_matrix_lease(layout.matrixd_process_lease(), &lease)?;
    Ok(layout.matrixd_process_lease().to_path_buf())
}

#[test]
fn terminal_logs_keep_the_exact_owner_and_precede_fenced_signals() -> Result<()> {
    let mut fixture = Fixture::new()?;
    let path = publish_current_lease(&fixture)?;
    let expected = read_matrix_lease(&path)?;
    let now = Instant::now();
    fixture
        .slot
        .matrix
        .runtime
        .as_mut()
        .expect("Matrix owner")
        .fenced = true;
    let exit = ProcessExit {
        success: false,
        code: Some(7),
    };
    {
        let mut state = fixture.companion.lock().expect("state");
        state.failure = Failure::Kill;
        state.observation = ProcessState::ExitedPendingLogs(exit);
    }
    fixture.tick(now)?;
    fixture.tick(now)?;
    fixture.assert_retained();
    assert_eq!(read_matrix_lease(&path)?, expected);
    assert!(fixture.slot.matrix.observed_exit.is_none());
    assert_eq!(fixture.companion.lock().expect("state").kills, 0);
    fixture.companion.lock().expect("state").observation = ProcessState::Exited(exit);
    fixture.tick(now)?;
    assert!(fixture.slot.matrix.runtime.is_none());
    assert!(read_matrix_lease(&path)?.is_none());
    let state = fixture.companion.lock().expect("state");
    assert_eq!((state.kills, state.drops), (0, 1));
    Ok(())
}

#[test]
fn fenced_kill_is_retryable_when_the_same_poll_also_fails() -> Result<()> {
    let mut fixture = Fixture::new()?;
    let now = Instant::now();
    fixture
        .slot
        .matrix
        .runtime
        .as_mut()
        .expect("Matrix owner")
        .fenced = true;
    fixture.companion.lock().expect("state").failure = Failure::PollAndKill;
    assert!(fixture.tick(now).is_err());
    fixture.assert_retained();
    assert!(matches!(
        fixture
            .slot
            .matrix
            .runtime
            .as_ref()
            .expect("Matrix owner")
            .phase,
        MatrixRuntimePhase::Running
    ));
    assert_eq!(fixture.companion.lock().expect("state").kills, 1);
    {
        let mut state = fixture.companion.lock().expect("state");
        state.failure = Failure::None;
        state.observation = ProcessState::Running {
            healthy: true,
            drained: false,
        };
    }
    fixture.tick(now)?;
    fixture.tick(now)?;
    fixture.assert_retained();
    assert!(matches!(
        fixture
            .slot
            .matrix
            .runtime
            .as_ref()
            .expect("Matrix owner")
            .phase,
        MatrixRuntimePhase::Killing
    ));
    assert_eq!(fixture.companion.lock().expect("state").kills, 2);
    Ok(())
}

#[test]
fn an_expired_stop_still_terminates_its_owner_when_polling_fails() -> Result<()> {
    let mut fixture = Fixture::new()?;
    let now = Instant::now();
    fixture
        .slot
        .matrix
        .runtime
        .as_mut()
        .expect("Matrix owner")
        .phase = MatrixRuntimePhase::Stopping { deadline: now };
    fixture.companion.lock().expect("state").failure = Failure::Poll;
    assert!(fixture.tick(now).is_err());
    fixture.assert_retained();
    assert!(matches!(
        fixture
            .slot
            .matrix
            .runtime
            .as_ref()
            .expect("Matrix owner")
            .phase,
        MatrixRuntimePhase::Killing
    ));
    assert_eq!(fixture.companion.lock().expect("state").kills, 1);
    {
        let mut state = fixture.companion.lock().expect("state");
        state.failure = Failure::None;
        state.observation = ProcessState::Running {
            healthy: true,
            drained: false,
        };
    }
    fixture.tick(now)?;
    fixture.assert_retained();
    assert_eq!(fixture.companion.lock().expect("state").kills, 1);
    Ok(())
}
