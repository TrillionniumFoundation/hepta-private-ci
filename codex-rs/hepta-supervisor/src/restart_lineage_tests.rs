use pretty_assertions::assert_eq;

use super::*;

fn agent() -> AgentId {
    AgentId::parse("00000000-0000-4000-8000-000000000001").expect("agent")
}

fn witness(generation: u64, incarnation: &str) -> RestartProcessWitness {
    RestartProcessWitness::new(
        generation,
        ProcessIdentity::new(generation, incarnation).expect("identity"),
        ReleaseId::parse("release-a").expect("release"),
    )
    .expect("witness")
}

#[test]
fn predecessor_cannot_be_completed_as_the_replacement() {
    let directory = tempfile::tempdir().expect("tempdir");
    let predecessor = witness(11, "predecessor");
    begin(
        directory.path(),
        &agent(),
        100,
        1,
        Some(predecessor.clone()),
    )
    .expect("begin");
    assert_eq!(
        reconcile_pending(directory.path(), &agent(), 100, 1, Some(&predecessor), true,)
            .expect("recover"),
        RestartRecoveryRole::PredecessorOwned
    );
    assert!(complete(directory.path(), &agent(), &predecessor).is_err());
}

#[test]
fn exact_exit_and_fresh_replacement_close_lineage_idempotently() {
    let directory = tempfile::tempdir().expect("tempdir");
    let predecessor = witness(11, "predecessor");
    let replacement = witness(12, "replacement");
    begin(
        directory.path(),
        &agent(),
        100,
        1,
        Some(predecessor.clone()),
    )
    .expect("begin");
    mark_predecessor_exited(directory.path(), &agent(), &predecessor).expect("predecessor exit");
    mark_predecessor_exited(directory.path(), &agent(), &predecessor)
        .expect("replayed predecessor exit");
    bind_replacement(directory.path(), &agent(), 100, 1, replacement.clone()).expect("replacement");
    bind_replacement(directory.path(), &agent(), 100, 1, replacement.clone())
        .expect("replayed replacement");
    complete(directory.path(), &agent(), &replacement).expect("complete");
    complete(directory.path(), &agent(), &replacement).expect("replayed complete");
    assert_eq!(
        reconcile_pending(directory.path(), &agent(), 100, 1, Some(&replacement), true,)
            .expect("recover"),
        RestartRecoveryRole::Completed
    );
}

#[test]
fn missing_sidecar_reconstructs_conservatively_from_owned_process() {
    let directory = tempfile::tempdir().expect("tempdir");
    let predecessor = witness(11, "predecessor");
    assert_eq!(
        reconcile_pending(directory.path(), &agent(), 100, 1, Some(&predecessor), true,)
            .expect("reconstruct"),
        RestartRecoveryRole::PredecessorOwned
    );
}

#[test]
fn changed_live_identity_is_rejected() {
    let directory = tempfile::tempdir().expect("tempdir");
    let predecessor = witness(11, "predecessor");
    begin(directory.path(), &agent(), 100, 1, Some(predecessor)).expect("begin");
    assert!(
        reconcile_pending(
            directory.path(),
            &agent(),
            100,
            1,
            Some(&witness(12, "unrelated")),
            true,
        )
        .is_err()
    );
}

#[test]
fn exact_exit_replay_consumes_a_replacement_that_never_became_healthy() {
    let directory = tempfile::tempdir().expect("tempdir");
    let predecessor = witness(11, "predecessor");
    let replacement = witness(12, "replacement");
    begin(
        directory.path(),
        &agent(),
        /*window_started_unix_ms*/ 100,
        /*attempt*/ 1,
        Some(predecessor.clone()),
    )
    .expect("begin");
    assert_eq!(
        observe_exact_process_exit(
            directory.path(),
            &agent(),
            /*window_started_unix_ms*/ 100,
            /*attempt*/ 1,
            &predecessor,
        )
        .expect("actual predecessor exit"),
        RestartExitRole::PredecessorExited,
    );
    let pending_bytes =
        std::fs::read(directory.path().join(RESTART_LINEAGE_FILE)).expect("pending bytes");
    assert_eq!(
        observe_exact_process_exit(
            directory.path(),
            &agent(),
            /*window_started_unix_ms*/ 100,
            /*attempt*/ 1,
            &predecessor,
        )
        .expect("replay visible predecessor publication"),
        RestartExitRole::PredecessorExited,
    );
    assert_eq!(
        std::fs::read(directory.path().join(RESTART_LINEAGE_FILE)).expect("replayed bytes"),
        pending_bytes,
    );
    assert_eq!(
        observe_exact_process_exit(
            directory.path(),
            &agent(),
            /*window_started_unix_ms*/ 100,
            /*attempt*/ 1,
            &replacement,
        )
        .expect("actual returned replacement exit before health or binding ACK"),
        RestartExitRole::ReplacementExited,
    );
    let completed_bytes =
        std::fs::read(directory.path().join(RESTART_LINEAGE_FILE)).expect("completed bytes");
    assert_eq!(
        observe_exact_process_exit(
            directory.path(),
            &agent(),
            /*window_started_unix_ms*/ 100,
            /*attempt*/ 1,
            &replacement,
        )
        .expect("replay replacement exit"),
        RestartExitRole::ReplacementExited,
    );
    assert_eq!(
        std::fs::read(directory.path().join(RESTART_LINEAGE_FILE)).expect("replayed complete"),
        completed_bytes,
    );
    assert_eq!(
        reconcile_pending(
            directory.path(),
            &agent(),
            /*window_started_unix_ms*/ 100,
            /*attempt*/ 1,
            Some(&replacement),
            /*process_lease_present*/ false,
        )
        .expect("completed lineage"),
        RestartRecoveryRole::Completed,
    );
}

#[test]
fn exact_exit_rejects_a_different_operation_or_owner_without_rewriting() {
    let directory = tempfile::tempdir().expect("tempdir");
    let predecessor = witness(11, "predecessor");
    begin(
        directory.path(),
        &agent(),
        /*window_started_unix_ms*/ 100,
        /*attempt*/ 1,
        Some(predecessor.clone()),
    )
    .expect("begin");
    let before = std::fs::read(directory.path().join(RESTART_LINEAGE_FILE)).expect("before");
    for (window_started_unix_ms, attempt, process) in [
        (101, 1, predecessor.clone()),
        (100, 2, predecessor.clone()),
        (100, 1, witness(11, "different-incarnation")),
        (100, 1, witness(12, "unrelated")),
    ] {
        assert!(
            observe_exact_process_exit(
                directory.path(),
                &agent(),
                window_started_unix_ms,
                attempt,
                &process,
            )
            .is_err(),
        );
        assert_eq!(
            std::fs::read(directory.path().join(RESTART_LINEAGE_FILE)).expect("after rejection"),
            before,
        );
    }
}
