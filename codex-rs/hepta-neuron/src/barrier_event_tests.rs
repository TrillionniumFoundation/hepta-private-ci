use super::*;
use pretty_assertions::assert_eq;

#[test]
fn exact_dyadic_path_simplex_is_complete_on_eighths() {
    let mut checked = 0;
    for n in 0..=8 {
        for u in 0..=8 - n {
            for d in 0..=8 - n - u {
                for x in 0..=8 - n - u - d {
                    let paths = [n, u, d, x, 8 - n - u - d - x].map(|value| f64::from(value) / 8.0);
                    let [none, up, down, up_first, down_first] = paths;
                    let result = validate_joint_barrier_events_v1(
                        [none, up + up_first, down + down_first],
                        [none, up, down, up_first + down_first],
                        [up + up_first + down_first, down + up_first + down_first],
                        BarrierToleranceV1::ExactDyadic,
                    );
                    assert_eq!(
                        result,
                        Ok(BarrierEventLawV1 {
                            rounded_masses: paths,
                            projection_residual: 0.0
                        })
                    );
                    checked += 1;
                }
            }
        }
    }
    assert_eq!(checked, 495);
}

#[test]
fn individually_valid_heads_can_be_jointly_impossible() {
    assert_eq!(
        validate_joint_barrier_events_v1(
            [0.75, 0.125, 0.125],
            [0.0, 1.0, 0.0, 0.0],
            [1.0, 0.0],
            BarrierToleranceV1::ExactDyadic,
        ),
        Err(BarrierEventErrorV1::Survival),
    );
    for (first, error) in [
        ([0.0, 0.25, 0.75], BarrierEventErrorV1::FirstUp),
        ([0.0, 0.75, 0.25], BarrierEventErrorV1::FirstDown),
    ] {
        assert_eq!(
            validate_joint_barrier_events_v1(
                first,
                [0.0, 0.5, 0.5, 0.0],
                [0.5, 0.5],
                BarrierToleranceV1::ExactDyadic,
            ),
            Err(error)
        );
    }
    assert_eq!(
        validate_joint_barrier_events_v1(
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
            [1.0, 0.0],
            BarrierToleranceV1::ExactDyadic,
        ),
        Err(BarrierEventErrorV1::EverDown)
    );
}

#[test]
fn exact_sum_detects_subnormal_mass_lost_by_float_addition() {
    let tiny = f64::from_bits(1);
    assert_eq!(1.0 + tiny, 1.0);
    assert_eq!(
        validate_joint_barrier_events_v1(
            [1.0, tiny, 0.0],
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 0.0],
            BarrierToleranceV1::ExactDyadic,
        ),
        Err(BarrierEventErrorV1::Normalization)
    );
}

#[test]
fn tolerance_boundary_is_compared_without_float_rounding() {
    let tolerance = 2.0_f64.powi(-40);
    let check = |value| {
        validate_joint_barrier_events_v1(
            [1.0, 0.0, 0.0],
            [1.0, 0.0, 0.0, 0.0],
            [value, 0.0],
            BarrierToleranceV1::AbsoluteResidual(tolerance),
        )
    };
    assert_eq!(
        check(tolerance),
        Ok(BarrierEventLawV1 {
            rounded_masses: [1.0, 0.0, 0.0, 0.0, 0.0],
            projection_residual: tolerance,
        })
    );
    assert_eq!(check(tolerance.next_up()), Err(BarrierEventErrorV1::EverUp));
}

#[test]
fn individual_residuals_do_not_replace_the_constructed_witness_check() {
    assert_eq!(
        validate_joint_barrier_events_v1(
            [0.0, 0.25, 0.7500000075],
            [0.0, 0.0, 0.1249999925, 0.875],
            [0.8749999925, 1.0],
            BarrierToleranceV1::AbsoluteResidual(1e-8),
        ),
        Err(BarrierEventErrorV1::Witness)
    );
}

#[test]
fn nonfinite_and_out_of_range_values_never_enter_integer_arithmetic() {
    for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        assert_eq!(
            validate_joint_barrier_events_v1(
                [1.0, 0.0, 0.0],
                [1.0, 0.0, 0.0, 0.0],
                [value, 0.0],
                BarrierToleranceV1::ExactDyadic,
            ),
            Err(BarrierEventErrorV1::NonFinite)
        );
    }
    for value in [-f64::from_bits(1), 1.0_f64.next_up()] {
        assert_eq!(
            validate_joint_barrier_events_v1(
                [1.0, 0.0, 0.0],
                [1.0, 0.0, 0.0, 0.0],
                [value, 0.0],
                BarrierToleranceV1::AbsoluteResidual(1e-8),
            ),
            Err(BarrierEventErrorV1::Range)
        );
    }
    for value in [-1.0, 0.0, 1e-8_f64.next_up(), f64::NAN, f64::INFINITY] {
        assert_eq!(
            validate_joint_barrier_events_v1(
                [1.0, 0.0, 0.0],
                [1.0, 0.0, 0.0, 0.0],
                [0.0, 0.0],
                BarrierToleranceV1::AbsoluteResidual(value),
            ),
            Err(BarrierEventErrorV1::Tolerance)
        );
    }
}
