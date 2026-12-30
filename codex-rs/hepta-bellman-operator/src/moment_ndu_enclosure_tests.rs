use super::*;
use crate::MomentNduParametersV1;
use crate::WorkControlError;
use crate::evaluate_moment_ndu_controlled_v1;

fn parameters() -> MomentNduParametersV1 {
    MomentNduParametersV1 {
        delta: 0.5,
        rho: 0.5,
        lambda: 0.0,
        beta: 0.0,
        bound: 2.0,
        reward_bound: 0.2,
    }
}
fn control() -> WorkControlV1 {
    WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 100_000,
    )
    .unwrap_or_else(|e| panic!("{e:?}"))
    .0
}

#[test]
fn enclosure_contains_linear_solution_and_bounds_a_wrong_point() {
    let profile =
        MomentNduProfileV1::new_monotone_range_v2(parameters()).unwrap_or_else(|e| panic!("{e:?}"));
    let atoms = [MomentContinuationAtomV1 {
        count: 1,
        value: -0.25,
    }];
    for point in [-0.2, -0.9, 0.0, -2.0] {
        let result = enclose_moment_ndu_at_value_controlled_v1(
            &profile,
            &atoms,
            /*reward*/ 0.0,
            point,
            &control(),
        )
        .unwrap_or_else(|e| panic!("{e:?}"));
        assert!(result.root_interval_f64[0] <= -0.2 && result.root_interval_f64[1] >= -0.2);
        assert!((point + 0.2).abs() <= result.absolute_error_bound_f64);
        assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
        if point == -0.9 {
            assert!(result.absolute_error_bound_f64 > 0.69);
        }
    }
}

#[test]
fn old_profile_is_revalidated_without_relabeling_its_law_identity() {
    let profile = MomentNduProfileV1::new(parameters()).unwrap_or_else(|e| panic!("{e:?}"));
    let atoms = [
        MomentContinuationAtomV1 {
            count: 3,
            value: -0.125,
        },
        MomentContinuationAtomV1 {
            count: 1,
            value: -1.0,
        },
    ];
    let point =
        evaluate_moment_ndu_controlled_v1(&profile, &atoms, /*reward*/ -0.1, &control())
            .unwrap_or_else(|e| panic!("{e:?}"));
    let bound = enclose_moment_ndu_at_value_controlled_v1(
        &profile,
        &atoms,
        /*reward*/ -0.1,
        point.value_f64,
        &control(),
    )
    .unwrap_or_else(|e| panic!("{e:?}"));
    assert_eq!(bound.law_digest, point.law_digest);
    assert_eq!(bound.profile_digest, point.profile_digest);
    assert_ne!(bound.profile_digest, bound.validated_profile_digest);
    assert!(bound.absolute_error_bound_f64 < 1e-10);
    assert_eq!(point.numerical_error_bound, None);
}

#[test]
fn constant_rare_and_subnormal_laws_have_informative_enclosures() {
    let mut p = parameters();
    p.lambda = 0.1;
    p.beta = 0.25;
    p.bound = 4.0;
    let profile = MomentNduProfileV1::new_monotone_range_v2(p).unwrap_or_else(|e| panic!("{e:?}"));
    for atoms in [
        vec![MomentContinuationAtomV1 {
            count: 1,
            value: -4.0,
        }],
        vec![
            MomentContinuationAtomV1 {
                count: 999_999_999,
                value: 0.0,
            },
            MomentContinuationAtomV1 {
                count: 1,
                value: -4.0,
            },
        ],
        vec![MomentContinuationAtomV1 {
            count: 1,
            value: -f64::from_bits(1),
        }],
    ] {
        let point =
            evaluate_moment_ndu_controlled_v1(&profile, &atoms, /*reward*/ 0.0, &control())
                .unwrap_or_else(|e| panic!("{e:?}"));
        let bound = enclose_moment_ndu_at_value_controlled_v1(
            &profile,
            &atoms,
            /*reward*/ 0.0,
            point.value_f64,
            &control(),
        )
        .unwrap_or_else(|e| panic!("{e:?}"));
        assert!(
            bound.absolute_error_bound_f64.is_finite() && bound.absolute_error_bound_f64 < 1e-9
        );
        assert!(
            bound.mean_interval_f64[0] <= point.mean_f64
                && point.mean_f64 <= bound.mean_interval_f64[1]
        );
        assert!(bound.variance_interval_f64[0] >= 0.0);
    }
}

#[test]
fn interval_series_handles_zero_and_rejects_unsupported_argument() {
    let mut operations = 0;
    let zero = interval::log_cosh_enclosure(/*x*/ 0.0, &control(), &mut operations)
        .unwrap_or_else(|e| panic!("{e:?}"));
    assert_eq!(zero.array(), [0.0, 0.0]);
    assert!(interval::log_cosh_enclosure(4.0_f64.next_up(), &control(), &mut operations).is_err());
}

#[test]
fn invalid_zero_mass_values_and_large_domains_are_not_accepted() {
    let profile =
        MomentNduProfileV1::new_monotone_range_v2(parameters()).unwrap_or_else(|e| panic!("{e:?}"));
    let atoms = [
        MomentContinuationAtomV1 {
            count: 1,
            value: -0.25,
        },
        MomentContinuationAtomV1 {
            count: 0,
            value: f64::NAN,
        },
    ];
    assert_eq!(
        enclose_moment_ndu_at_value_controlled_v1(
            &profile,
            &atoms,
            /*reward*/ 0.0,
            /*point*/ 0.0,
            &control()
        ),
        Err(MomentNduError::ContinuationOutsideRange)
    );
    let mut p = parameters();
    p.bound = 5.0;
    let large = MomentNduProfileV1::new_monotone_range_v2(p).unwrap_or_else(|e| panic!("{e:?}"));
    assert_eq!(
        enclose_moment_ndu_at_value_controlled_v1(
            &large,
            &atoms[..1],
            /*reward*/ 0.0,
            /*point*/ 0.0,
            &control()
        ),
        Err(MomentNduError::InvalidProfile)
    );
}

#[test]
fn work_budget_covers_the_series_without_reset() {
    let profile =
        MomentNduProfileV1::new_monotone_range_v2(parameters()).unwrap_or_else(|e| panic!("{e:?}"));
    let atoms = [MomentContinuationAtomV1 {
        count: 1,
        value: -0.25,
    }];
    let control = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 20,
    )
    .unwrap_or_else(|e| panic!("{e:?}"))
    .0;
    assert_eq!(
        enclose_moment_ndu_at_value_controlled_v1(
            &profile, &atoms, /*reward*/ 0.0, /*point*/ -0.2, &control
        ),
        Err(MomentNduError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        ))
    );
}
