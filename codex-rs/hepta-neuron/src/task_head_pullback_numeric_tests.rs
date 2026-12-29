use super::super::TaskHeadPullbackBranchV1 as Branch;
use super::super::TaskHeadPullbackErrorV1 as Error;
use super::super::TaskHeadPullbackIntervalV1 as Interval;
use super::super::interval;
use super::super::nonlinear;
use super::contains;
use super::must;
use super::point;
use pretty_assertions::assert_eq;

#[test]
fn finite_polynomial_fraction_and_tail_jets_keep_their_declared_branches() {
    let at_zero = must(nonlinear::erf_jet(point(0.0)));
    contains(at_zero.value, 0.0);
    contains(at_zero.derivative, std::f64::consts::FRAC_2_SQRT_PI);
    let at_one = must(nonlinear::erf_jet(point(1.0)));
    // The finite alternating sum for E'(1)/c lies between S7=103/280
    // and S6=53/144. These imply 2/5 < E'(1) < 5/12 independently.
    assert!(at_one.derivative.lower > 2.0 / 5.0);
    assert!(at_one.derivative.upper < 5.0 / 12.0);
    assert!(at_one.value.lower > 2.0 / 3.0 && at_one.value.upper < 1.0);
    let positive = must(nonlinear::erf_jet(point(4.0)));
    let negative = must(nonlinear::erf_jet(point(-4.0)));
    assert_eq!(positive.branch, Branch::ErfFraction64);
    assert_eq!(negative.value, positive.value.neg());
    assert_eq!(negative.derivative, positive.derivative);
    assert!(positive.derivative.lower > 0.0 && positive.derivative.upper < 1.0 / 1000.0);
    for sign in [-1.0, 1.0] {
        let tail = must(nonlinear::erf_jet(point(sign * 7.0)));
        assert_eq!(tail.branch, Branch::ErfConstantTail);
        assert_eq!(tail.value, point(sign));
        assert_eq!(tail.derivative, point(0.0));
    }
    contains(must(nonlinear::gelu(0.0)).derivative, 0.5);
    contains(must(nonlinear::gelu(10.0)).derivative, 1.0);
    contains(must(nonlinear::gelu(-10.0)).derivative, 0.0);
}

#[test]
fn branch_switches_and_crossings_return_unresolved_instead_of_a_fake_derivative() {
    for (lower, upper) in [
        (3.0, 3.0),
        (6.0, 6.0),
        (-3.0, -3.0),
        (-6.0, -6.0),
        (2.5, 3.5),
        (-6.5, -5.5),
        (-4.0, 4.0),
    ] {
        assert!(matches!(
            nonlinear::erf_jet(must(Interval::checked(lower, upper))),
            Err(Error::UnresolvedBranch)
        ));
    }
}

#[test]
fn outward_basic_operations_handle_sign_zero_overflow_and_subnormal_rejection() {
    contains(must(point(-2.0).div(point(3.0))), -2.0 / 3.0);
    contains(must(point(-2.0).mul(point(3.0))), -6.0);
    assert_eq!(must(point(2.0).add(point(-2.0))), point(0.0));
    assert_eq!(point(-0.0).lower.to_bits(), (-0.0_f64).to_bits());
    for value in [
        f64::from_bits(1),
        -f64::from_bits(1),
        f64::INFINITY,
        f64::NAN,
    ] {
        assert_eq!(Interval::point(value), Err(Error::UnresolvedArithmetic));
    }
    assert_eq!(
        point(f64::MAX).mul(point(1.0)),
        Err(Error::UnresolvedArithmetic)
    );
    assert_eq!(
        point(f64::MIN_POSITIVE).mul(point(0.5)),
        Err(Error::UnresolvedArithmetic)
    );
    assert_eq!(
        point(f64::MIN_POSITIVE).mul(point(f64::MIN_POSITIVE)),
        Err(Error::UnresolvedArithmetic)
    );
    assert_eq!(point(1.0).div(point(0.0)), Err(Error::UnresolvedArithmetic));
    assert_eq!(
        point(f64::MAX).div(point(f64::MIN_POSITIVE)),
        Err(Error::UnresolvedArithmetic)
    );
}

#[test]
fn exp_enclosures_use_taylor_bounds_and_sigmoid_uses_real_not_native_anchor() {
    assert_eq!(must(interval::exp_nonpositive(point(0.0))), point(1.0));
    let e_minus_one = must(interval::exp_nonpositive(point(-1.0)));
    // Independent alternating factorial bounds, not std::exp.
    assert!(e_minus_one.lower > 103.0 / 280.0);
    assert!(e_minus_one.upper < 53.0 / 144.0);
    let tail = must(interval::exp_nonpositive(point(-80.0)));
    assert_eq!(tail.lower, 0.0);
    assert_eq!(tail.upper, f64::from_bits(959_u64 << 52));
    let middle = must(nonlinear::sigmoid(0.0));
    assert_eq!((middle.value, middle.derivative), (point(0.5), point(0.25)));
    let saturated_native = must(nonlinear::sigmoid(80.0));
    assert!(saturated_native.derivative.lower <= 0.0);
    assert!(saturated_native.derivative.upper > 0.0 && saturated_native.derivative.upper < 1e-12);
    // The native f32 gate may be 1; replacing sigma'(80) with 1*(1-1)
    // would incorrectly erase the exact real positive derivative.
}
