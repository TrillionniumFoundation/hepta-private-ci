use super::*;
use pretty_assertions::assert_eq;

#[test]
fn committed_population_observation_reads_original_writer_without_execution() {
    let fixture = Fixture::new();
    let original = specs("run", /*revision*/ 1);
    let mut run = checked(fixture.open(original.clone()));
    let mut control = Control::new();
    let input = request("run", "mem");
    let receipt = checked(run.step(&Encoder, &mut control, input.clone(), clock()));
    let bytes = checked(fs::read(fixture.0.join("journal")));
    let witness_bytes = checked(fs::read(fixture.0.join("witness")));
    let observed = checked(run.observe_current_commit(&input));
    assert_eq!(observed.input(), &input);
    assert_eq!(&observed.witnessed().receipt, &receipt);
    assert_eq!(
        observed.witnessed().partition_snapshot,
        checked(run.snapshot(&input.scope)),
    );
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), bytes);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness_bytes);
    drop(run);
    let reopened = checked(fixture.open(original));
    let again = checked(reopened.observe_current_commit(&input));
    assert_eq!(again.input(), observed.input());
    assert_eq!(again.witnessed(), observed.witnessed());
    assert_eq!((control.executions, control.reads), (1, 0));
}

#[test]
fn committed_population_observation_rejects_old_or_changed_or_pending_state() {
    let fixture = Fixture::new();
    let mut run = checked(fixture.open(specs("run", /*revision*/ 1)));
    let mut control = Control::new();
    let first = request("run", "mem");
    checked(run.step(&Encoder, &mut control, first.clone(), clock()));
    let mut second = first.clone();
    second.operation_id = id("operation:second");
    second.monotonic_micros = 30;
    checked(run.step(&Encoder, &mut control, second.clone(), || 35));
    assert!(matches!(
        run.observe_current_commit(&first),
        Err(CellExecutionError::CommitConflict),
    ));
    let mut changed = second.clone();
    changed.ndu_snapshot_digest = d("substituted-ndu");
    assert!(matches!(
        run.observe_current_commit(&changed),
        Err(CellExecutionError::OperationConflict),
    ));
    let mut next = second.clone();
    next.operation_id = id("operation:pending");
    next.monotonic_micros = 50;
    let ready = checked(run.prepare_deferred_step(&Encoder, next, /*now_micros*/ 50));
    let CellDeferredPreparationV1::Ready(ready) = ready else {
        panic!("new operation");
    };
    checked(run.admit_deferred_step(*ready, /*now_micros*/ 51));
    assert!(matches!(
        run.observe_current_commit(&second),
        Err(CellExecutionError::InferencePending),
    ));
    assert_eq!((control.executions, control.reads), (2, 0));
}
