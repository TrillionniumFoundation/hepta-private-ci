use super::ports::Ports;
use super::support::*;
use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::id;

#[test]
fn credit_expired_settlement_never_reenters_later_accepted_total() {
    let f = Fixture::new();
    let mut owner = f.open();
    let mut ports = Ports::new(&f.clock);
    let mut p = Parameters::new(Q, "parent");
    checked(ports.write(&mut owner, f.operation("write", 1), &mut p));
    let a = checked(owner.read(f.request("expired-use", 2, 0), &mut ports.memory));
    let b = checked(owner.read(f.request("accepted-use", 3, 0), &mut ports.memory));
    let unused = checked(owner.read(f.request("abandoned-use", 4, 1), &mut ports.memory));
    ports.trace.effect.expire_at = Some((3, 100));
    let mut ya = Outcome::new(&a, 0, 10);
    assert!(matches!(
        owner.settle(&mut ya, f.window(50), &mut ports.trace),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    let expired =
        checked(owner.historical_credit(a.use_id())).expect("retained complete late credit");
    assert_eq!(
        expired.completion(),
        CellMemCreditCompletionV1::CapturedAfterDeadline
    );
    assert_eq!(expired.cumulative_credit_q24(), i128::from(Q / 8));
    assert_eq!(expired.accepted_cumulative_credit_q24(), 0);
    checked(owner.abandon_use(unused.use_id(), d("unused")));
    let mut yb = Outcome::new(&b, 0, 100);
    let accepted = checked(owner.settle(&mut yb, f.window(200), &mut ports.trace));
    assert_eq!(accepted.cumulative_credit_q24(), i128::from(Q / 8));
    assert_eq!(accepted.accepted_cumulative_credit_q24(), i128::from(Q / 8));
    assert_eq!(
        (
            accepted.consumed_unique_use_count(),
            accepted.accepted_unique_use_count(),
            accepted.expired_unique_use_count(),
            accepted.abandoned_at_capture_count()
        ),
        (2, 1, 1, 1)
    );
    assert_eq!(accepted.accepted_keys(), &[accepted.consumption_key()]);
    assert_eq!(accepted.expired_keys(), &[expired.consumption_key()]);
    let count = ports.count();
    assert!(matches!(
        owner.settle(&mut ya, f.window(200), &mut ports.trace),
        Err(CellExecutionError::OperationConflict)
    ));
    assert_eq!(ports.count(), count);
    drop(owner);
    let cold = f.open();
    assert_eq!(
        checked(cold.historical_credit(b.use_id())).as_ref(),
        Some(&accepted)
    );
    let counts = checked(cold.consumption_counts(p.value.identity()));
    assert_eq!(
        (
            counts.accepted(),
            counts.expired(),
            counts.abandoned(),
            counts.open()
        ),
        (1, 1, 1, 0)
    );
    assert_eq!(
        checked(cold.consumed_credits(p.value.identity())).count(),
        2
    );
}

#[test]
fn credit_expired_read_is_retained_but_cannot_start_a_fresh_credit() {
    let f = Fixture::new();
    let mut owner = f.open();
    let mut ports = Ports::new(&f.clock);
    let mut p = Parameters::new(Q, "parent");
    checked(ports.write(&mut owner, f.operation("write", 1), &mut p));
    let mut request = f.request("late-read", 2, 0);
    request.operation = checked(CellMemCreditOperationV1::new(
        id("late-read"),
        2,
        f.window(50),
    ));
    ports.memory.expire_at = Some((7, 100));
    assert!(matches!(
        owner.read(request.clone(), &mut ports.memory),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    let used = owner.state.uses[0].value.clone();
    assert!(!used.captured_within_original_window());
    assert_eq!(checked(owner.snapshot()).revision, 2);
    let count = ports.count();
    let mut outcome = Outcome::new(&used, 0, 100);
    assert!(matches!(
        owner.settle(&mut outcome, f.window(200), &mut ports.trace),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    assert_eq!(ports.count(), count);
    drop(owner);
    let mut cold = f.open();
    assert!(matches!(
        cold.read(request, &mut ports.memory),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    assert_eq!(ports.count(), count);
}

#[test]
fn credit_cold_complete_return_keeps_original_settlement_expiry() {
    let f = Fixture::new();
    let mut owner = f.open();
    let mut ports = Ports::new(&f.clock);
    let mut p = Parameters::new(Q, "parent");
    checked(ports.write(&mut owner, f.operation("write", 1), &mut p));
    let used = checked(owner.read(f.request("use", 2, 0), &mut ports.memory));
    f.fail_credit.set(Some(33)); // complete RETURN persisted; witness rejects it
    let mut outcome = Outcome::new(&used, 0, 10);
    assert!(matches!(
        owner.settle(&mut outcome, f.window(50), &mut ports.trace),
        Err(CellExecutionError::CommitUncertain)
    ));
    let count = ports.count();
    drop(owner);
    f.fail_credit.set(None);
    f.clock.0.set(100);
    let mut cold = f.open();
    assert!(!checked(cold.has_pending()));
    let result =
        checked(cold.historical_credit(used.use_id())).expect("actual retained READ closes once");
    assert_eq!(result.observed_at_micros(), 100);
    assert_eq!(result.settlement_window(), f.window(50));
    assert_eq!(result.accepted_cumulative_credit_q24(), 0);
    assert_eq!(result.outcome(), &outcome.0);
    assert!(matches!(
        cold.settle(&mut outcome, f.window(50), &mut ports.trace),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    assert_eq!(ports.count(), count);
}

#[test]
fn credit_cold_mem_result_completion_preserves_late_read_without_new_dispatch() {
    let f = Fixture::new();
    let mut owner = f.open();
    let mut ports = Ports::new(&f.clock);
    let mut p = Parameters::new(0, "parent");
    checked(ports.write(&mut owner, f.operation("write", 1), &mut p));
    let mut request = f.request("late-read", 2, 0);
    request.operation = checked(CellMemCreditOperationV1::new(
        id("late-read"),
        2,
        f.window(50),
    ));
    f.fail_credit.set(Some(29)); // retained envelope exists before old MEM commit
    assert!(matches!(
        owner.read(request.clone(), &mut ports.memory),
        Err(CellExecutionError::CommitUncertain)
    ));
    let count = ports.count();
    drop(owner);
    f.fail_credit.set(None);
    f.clock.0.set(100);
    let mut cold = f.open();
    assert_eq!(checked(cold.snapshot()).revision, 2);
    assert!(!cold.state.uses[0].value.captured_within_original_window());
    assert!(matches!(
        cold.read(request, &mut ports.memory),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    assert_eq!(ports.count(), count);
}
