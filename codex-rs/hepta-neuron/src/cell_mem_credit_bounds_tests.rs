use super::ports::Ports;
use super::support::*;
use super::*;
use crate::cell_test_support::checked;

#[test]
fn credit_origin_and_open_use_caps_refuse_before_any_extra_dispatch() {
    let f = Fixture::new();
    let mut owner = f.open();
    let mut ports = Ports::new(&f.clock);
    for i in 0..8_u64 {
        let mut p = Parameters::new((i * 4) as i32, &format!("parent-{i}"));
        checked(ports.write(
            &mut owner,
            f.operation(&format!("write-{i}"), i + 1),
            &mut p,
        ));
    }
    let before = observed(&owner);
    let count = ports.count();
    let mut ninth = Parameters::new(32, "parent-8");
    assert!(matches!(
        ports.write(&mut owner, f.operation("write-8", 9), &mut ninth),
        Err(CellExecutionError::CapacityExceeded)
    ));
    assert_eq!(ports.count(), count);
    assert_eq!(observed(&owner), before);
    for i in 0..8_u64 {
        checked(owner.read(f.request(&format!("read-{i}"), 9 + i, 0), &mut ports.memory));
    }
    let before = observed(&owner);
    let count = ports.count();
    assert!(matches!(
        owner.read(f.request("read-8", 17, 0), &mut ports.memory),
        Err(CellExecutionError::CapacityExceeded)
    ));
    assert_eq!(ports.count(), count);
    assert_eq!(observed(&owner), before);
}

#[test]
fn credit_log_material_and_native_reservations_refuse_before_dispatch() {
    for limit in 0..3 {
        let mut f = Fixture::new();
        f.budget = checked(CellMemCreditBudgetV1::new(
            if limit == 0 { 1000 } else { 64 * 1024 * 1024 },
            if limit == 1 { 40 } else { 64 * 1024 * 1024 },
            4096,
            if limit == 2 { 7 } else { 4096 },
        ));
        let mut owner = f.open();
        let mut ports = Ports::new(&f.clock);
        let before = observed(&owner);
        let mut p = Parameters::new(0, "parent");
        assert!(matches!(
            ports.write(&mut owner, f.operation("write", 1), &mut p),
            Err(CellExecutionError::CapacityExceeded)
        ));
        assert_eq!(ports.count(), 0);
        assert_eq!(observed(&owner), before);
        // Measured parameter orphans, if created before a later admission
        // refusal, remain charged. No claim that every rejection performs zero IO.
        assert!(checked(owner.usage()).material_bytes() >= 40);
    }
}

#[test]
fn credit_current_parameter_failure_prevents_first_attempt() {
    let f = Fixture::new();
    let mut owner = f.open();
    let mut ports = Ports::new(&f.clock);
    let before = observed(&owner);
    let mut p = Parameters::new(0, "parent");
    p.fail = true;
    assert!(matches!(
        ports.write(&mut owner, f.operation("write", 1), &mut p),
        Err(CellExecutionError::ModelBindingMismatch)
    ));
    assert_eq!(ports.count(), 0);
    assert_eq!(observed(&owner), before);
}

#[test]
fn credit_clock_regression_cannot_refresh_a_new_operation_window() {
    let f = Fixture::new();
    let mut owner = f.open();
    let mut ports = Ports::new(&f.clock);
    let mut p = Parameters::new(0, "parent");
    checked(ports.write(&mut owner, f.operation("write", 1), &mut p));
    f.clock.0.set(9);
    let before = observed(&owner);
    let count = ports.count();
    assert!(matches!(
        owner.read(f.request("read", 2, 0), &mut ports.memory),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    assert_eq!(ports.count(), count);
    assert_eq!(observed(&owner), before);
}
