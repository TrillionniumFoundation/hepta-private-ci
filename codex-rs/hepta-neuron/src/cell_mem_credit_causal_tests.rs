use super::ports::Ports;
use super::support::*;
use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::id;

#[test]
fn credit_first_latest_origins_survive_reset_and_settle_exact_parents() {
    let f = Fixture::new();
    let mut owner = f.open();
    let mut ports = Ports::new(&f.clock);
    let mut zero = Parameters::new(0, "zero-parent");
    let mut positive = Parameters::new(Q, "positive-parent");
    let first = checked(ports.write(&mut owner, f.operation("write-zero", 1), &mut zero));
    let latest = checked(ports.write(&mut owner, f.operation("write-positive", 2), &mut positive));
    let a = checked(owner.read(f.request("read-first", 3, 0), &mut ports.memory));
    let b = checked(owner.read(f.request("read-latest", 4, 1), &mut ports.memory));
    assert_eq!((a.value_q24(), b.value_q24()), (0, Q / 4));
    assert_eq!(a.origin(), first.origin());
    assert_eq!(b.origin(), latest.origin());
    assert_eq!(a.origin().advance().state_after().tick(), 1);
    assert_eq!(
        a.origin().advance().state_after().eligibility_q24()[0],
        i64::from(Q / 4)
    );
    checked(owner.reset(f.operation("reset", 5), &mut ports.memory));
    assert!(
        checked(checked(owner.snapshot()).checkpoint.registers())
            .iter()
            .all(|s| !s.present)
    );
    let mut ya = Outcome::new(&a, Q / 4, 10);
    let mut yb = Outcome::new(&b, 0, 10);
    let ca = checked(owner.settle(&mut ya, f.window(1_000_000), &mut ports.trace));
    let cb = checked(owner.settle(&mut yb, f.window(1_000_000), &mut ports.trace));
    assert_eq!(
        (ca.credit_q24(), cb.credit_q24()),
        (-i64::from(Q / 8), i64::from(Q / 8))
    );
    assert_eq!(ca.accepted_cumulative_credit_q24(), -i128::from(Q / 8));
    assert_eq!(cb.accepted_cumulative_credit_q24(), i128::from(Q / 8));
    assert_eq!(
        (
            ca.accepted_unique_use_count(),
            cb.accepted_unique_use_count()
        ),
        (1, 1)
    );
    assert_eq!(ca.parameters(), &zero.value);
    assert_eq!(cb.parameters(), &positive.value);
    assert!(!ca.authority().grants_any());
    assert_eq!(ports.count(), 25);
    let before = observed(&owner);
    let count = ports.count();
    assert_eq!(
        checked(owner.settle(&mut ya, f.window(1_000_000), &mut ports.trace)),
        ca
    );
    assert_eq!(observed(&owner), before);
    assert_eq!(ports.count(), count);
    drop(owner);
    let mut cold = f.open();
    assert_eq!(
        checked(cold.settle(&mut yb, f.window(1_000_000), &mut ports.trace)),
        cb
    );
    assert_eq!(ports.count(), count);
    let mut changed = Outcome::new(&b, 1, 10);
    assert!(matches!(
        cold.settle(&mut changed, f.window(1_000_000), &mut ports.trace),
        Err(CellExecutionError::OperationConflict)
    ));
    assert_eq!(ports.count(), count);
}

#[test]
fn credit_old_duplicate_preserves_new_pending_full_frontier_and_call_count() {
    let f = Fixture::new();
    let mut owner = f.open();
    let mut ports = Ports::new(&f.clock);
    let original = f.operation("old-write", 1);
    let mut a = Parameters::new(0, "a");
    let old = checked(ports.write(&mut owner, original.clone(), &mut a));
    ports.memory.literal.fail_at = Some(6);
    let mut b = Parameters::new(Q, "b");
    assert!(matches!(
        ports.write(&mut owner, f.operation("pending-write", 2), &mut b),
        Err(CellExecutionError::OwnerUnavailable)
    ));
    let before = observed(&owner);
    let count = ports.count();
    a.fail = true;
    assert_eq!(
        checked(ports.write(&mut owner, original.clone(), &mut a)),
        old
    );
    assert_eq!(observed(&owner), before);
    assert_eq!(ports.count(), count);
    drop(owner);
    let mut cold = f.open();
    let recovered = observed(&cold);
    assert_eq!(checked(ports.write(&mut cold, original, &mut a)), old);
    assert_eq!(observed(&cold), recovered);
    assert_eq!(ports.count(), count);
    assert!(checked(cold.has_pending()));
}

#[test]
fn credit_abandon_and_release_preserve_bytes_and_require_all_dependencies_closed() {
    let f = Fixture::new();
    let mut owner = f.open();
    let mut ports = Ports::new(&f.clock);
    let mut p = Parameters::new(0, "parent");
    let origin = checked(ports.write(&mut owner, f.operation("write", 1), &mut p));
    let used = checked(owner.read(f.request("use", 2, 0), &mut ports.memory));
    assert!(matches!(
        owner.release_origin(origin.origin().identity()),
        Err(CellExecutionError::InferencePending)
    ));
    checked(owner.reset(f.operation("reset", 3), &mut ports.memory));
    assert!(matches!(
        owner.release_origin(origin.origin().identity()),
        Err(CellExecutionError::InferencePending)
    ));
    let retained = checked(owner.usage()).material_bytes();
    checked(owner.abandon_use(
        used.use_id(),
        crate::cell_test_support::d("explicit-abandon"),
    ));
    checked(owner.release_origin(origin.origin().identity()));
    assert_eq!(checked(owner.usage()).material_bytes(), retained);
    assert_eq!(
        checked(owner.consumption_counts(p.value.identity())).abandoned(),
        1
    );
    let mut y = Outcome::new(&used, 0, 10);
    let count = ports.count();
    assert!(matches!(
        owner.settle(&mut y, f.window(1_000_000), &mut ports.trace),
        Err(CellExecutionError::OperationConflict)
    ));
    assert_eq!(ports.count(), count);
    assert!(checked(owner.historical_credit(&id("use"))).is_none());
}
