use super::*;
use pretty_assertions::assert_eq;

fn ready(run: &CellPopulationRunV1<FileAnchorWitnessStore>) -> CellPreparedDispatchV1 {
    let CellDeferredPreparationV1::Ready(prepared) =
        checked(run.prepare_deferred_step(&Encoder, request("run", "mem"), /*now_micros*/ 10))
    else {
        panic!("fresh preparation")
    };
    *prepared
}

#[test]
fn staged_real_owner_preserves_exact_sample_and_original_recovery_commit() {
    let fixture = Fixture::new();
    let mut run = checked(fixture.open(specs("run", /*revision*/ 1)));
    let snapshot = checked(run.snapshot(&request("run", "mem").scope));
    let prepared = ready(&run);
    let stale = ready(&run);
    assert_eq!(
        checked(run.snapshot(&request("run", "mem").scope)),
        snapshot
    );
    let pending = checked(run.admit_deferred_step(prepared, /*now_micros*/ 11));
    assert!(matches!(
        run.admit_deferred_step(stale, /*now_micros*/ 12),
        Err(CellExecutionError::InferencePending)
    ));
    let timing = checked(run.sample_deferred_dispatch(&pending, /*now_micros*/ 21));
    let mut control = Control::new();
    checked(control.execute_feature(&pending.feature_request()));
    checked(run.record_deferred_dispatch(&pending, timing));
    assert!(matches!(
        run.sample_deferred_dispatch(&pending, /*now_micros*/ 22),
        Err(CellExecutionError::InferencePending)
    ));
    drop(pending);
    drop(run);
    let mut reopened = checked(fixture.open(specs("run", /*revision*/ 1)));
    let receipt =
        checked(reopened.recover_step(&Encoder, &mut control, request("run", "mem"), || 30));
    assert_eq!(receipt.cost.queue_age_micros, 13); // original host 10 + provider 3
    assert_eq!(
        receipt.representation.drive_q24.as_slice(),
        &[Q, 0, 0, 0, 0]
    );
    let replay = checked(reopened.prepare_deferred_step(
        &Encoder,
        request("run", "mem"),
        /*now_micros*/ 999,
    ));
    let CellDeferredPreparationV1::Replayed(replayed) = replay else {
        panic!("replay")
    };
    assert_eq!(*replayed, receipt);
    assert_eq!((control.executions, control.reads), (1, 1));
}

#[test]
fn dropped_staged_token_keeps_missing_cost_pending_and_blocks_reset_or_new_work() {
    let fixture = Fixture::new();
    let table = specs("run", /*revision*/ 1);
    let mut run = checked(fixture.open(table.clone()));
    let prepared = ready(&run);
    let pending = checked(run.admit_deferred_step(prepared, /*now_micros*/ 11));
    drop(pending);
    let versions = run.version_vector().to_vec();
    assert_eq!(
        run.reset_at_frontier(
            &request("run", "mem").scope,
            d("new-frontier"),
            /*writer_epoch*/ 2
        ),
        Err(CellExecutionError::InferencePending)
    );
    drop(run);
    let mut reopened = checked(fixture.open(table));
    let mut control = Control::new();
    assert_eq!(
        reopened.recover_step(&Encoder, &mut control, request("run", "mem"), || 30),
        Err(CellExecutionError::UnmeasuredQueueCost)
    );
    let mut other = request("run", "mem");
    other.operation_id = id("different-operation");
    assert!(matches!(
        reopened.prepare_deferred_step(&Encoder, other, /*now_micros*/ 30),
        Err(CellExecutionError::InferencePending)
    ));
    assert_eq!(reopened.version_vector(), versions);
    assert_eq!((control.executions, control.reads), (0, 0));
}

#[test]
fn staged_preparation_rejects_changed_cohort_or_frontier_and_expired_dispatch() {
    let fixture = Fixture::new();
    let mut run = checked(fixture.open(specs("run", /*revision*/ 1)));
    let prepared = ready(&run);
    let other_fixture = Fixture::new();
    let mut other = checked(other_fixture.open(specs("run", /*revision*/ 2)));
    assert!(matches!(
        other.admit_deferred_step(prepared, /*now_micros*/ 11),
        Err(CellExecutionError::IncompatibleBundle)
    ));
    let prepared = ready(&run);
    checked(run.reset_at_frontier(
        &request("run", "mem").scope,
        d("new-frontier"),
        /*writer_epoch*/ 2,
    ));
    assert!(matches!(
        run.admit_deferred_step(prepared, /*now_micros*/ 11),
        Err(CellExecutionError::CommitConflict)
    ));
    let fresh_fixture = Fixture::new();
    let mut fresh = checked(fresh_fixture.open(specs("run", /*revision*/ 1)));
    let prepared = ready(&fresh);
    let pending = checked(fresh.admit_deferred_step(prepared, /*now_micros*/ 11));
    assert!(matches!(
        fresh.sample_deferred_dispatch(&pending, /*now_micros*/ 100),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    let mut control = Control::new();
    assert_eq!(
        fresh.recover_step(&Encoder, &mut control, request("run", "mem"), || 101),
        Err(CellExecutionError::UnmeasuredQueueCost)
    );
    assert_eq!((control.executions, control.reads), (0, 0));
}
