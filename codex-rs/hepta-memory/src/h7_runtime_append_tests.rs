use super::H7QualificationRuntime;
use super::H7RuntimeError;
use super::H7Trajectory;
use super::H7TrajectoryEvent;
use codex_hepta_contracts::Sha256Digest;

use pretty_assertions::assert_eq;

fn event(trajectory_id: &str, event_seq: u32) -> H7TrajectoryEvent {
    H7TrajectoryEvent::new(
        trajectory_id,
        event_seq,
        "proposal",
        /*reward_bps*/ 6_000,
        /*safety_ok*/ true,
        /*authority_epoch*/ 7,
        /*owner_epoch*/ 11,
        /*generation*/ 1,
        Sha256Digest::for_bytes(b"trajectory-fence"),
    )
    .expect("event")
}

#[test]
fn rejected_first_event_preserves_runtime_and_rehydratable_snapshot() {
    for has_existing_artifact in [false, true] {
        let mut runtime = H7QualificationRuntime::new();
        if has_existing_artifact {
            runtime
                .append_trajectory_event(event("existing", /*event_seq*/ 1))
                .expect("existing trajectory");
            runtime
                .evaluate_trajectory("existing")
                .expect("evaluate existing trajectory");
            runtime
                .propose_artifact("existing-artifact", "existing", /*generation*/ 1)
                .expect("artifact");
            runtime
                .approve_artifact("existing-artifact", "qualification-operator")
                .expect("approval");
            runtime
                .reload("existing-artifact", /*expected_runtime_generation*/ 0)
                .expect("reload");
        }
        let before = runtime.clone();
        let snapshot = runtime.snapshot().expect("snapshot");
        assert_eq!(
            runtime.append_trajectory_event(event("new-trajectory", /*event_seq*/ 2)),
            Err(H7RuntimeError::NonContiguousTrajectory {
                expected: 1,
                actual: 2,
            })
        );
        assert_eq!(runtime, before);
        assert_eq!(
            runtime.snapshot().expect("snapshot after rejection"),
            snapshot
        );
        assert_eq!(runtime.validate(), Ok(()));
        assert_eq!(H7QualificationRuntime::rehydrate(&snapshot), Ok(before));

        let first = event("new-trajectory", /*event_seq*/ 1);
        let digest = runtime
            .append_trajectory_event(first.clone())
            .expect("valid first event after rejection");
        assert_eq!(
            runtime.trajectories.get("new-trajectory"),
            Some(&H7Trajectory {
                trajectory_id: "new-trajectory".to_string(),
                events: vec![first],
                trajectory_sha256: Some(digest),
            })
        );
        assert_eq!(runtime.validate(), Ok(()));
        assert_eq!(
            H7QualificationRuntime::rehydrate(&runtime.snapshot().expect("valid snapshot")),
            Ok(runtime)
        );
    }
}

#[test]
fn existing_trajectory_rejects_duplicate_then_accepts_exact_successor() {
    let mut runtime = H7QualificationRuntime::new();
    let first = event("existing", /*event_seq*/ 1);
    runtime
        .append_trajectory_event(first.clone())
        .expect("first event");
    let before = runtime.clone();
    assert_eq!(
        runtime.append_trajectory_event(first.clone()),
        Err(H7RuntimeError::NonContiguousTrajectory {
            expected: 2,
            actual: 1,
        })
    );
    assert_eq!(runtime, before);
    let second = event("existing", /*event_seq*/ 2);
    let digest = runtime
        .append_trajectory_event(second.clone())
        .expect("exact successor");
    assert_eq!(
        runtime.trajectories.get("existing"),
        Some(&H7Trajectory {
            trajectory_id: "existing".to_string(),
            events: vec![first, second],
            trajectory_sha256: Some(digest),
        })
    );
    assert_eq!(runtime.validate(), Ok(()));
}
