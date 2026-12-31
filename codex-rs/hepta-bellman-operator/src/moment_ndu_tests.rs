use super::*;

fn parameters() -> MomentNduParametersV1 {
    MomentNduParametersV1 {
        delta: 0.5,
        rho: 0.5,
        lambda: 0.0,
        beta: 0.25,
        bound: 2.0,
        reward_bound: 0.2,
    }
}

#[test]
fn linear_driver_matches_closed_form_with_zero_mass() {
    let mut p = parameters();
    p.beta = 0.0;
    let profile = MomentNduProfileV1::new(p).unwrap_or_else(|error| panic!("{error:?}"));
    let atoms = [
        MomentContinuationAtomV1 {
            count: 1,
            value: -2.0,
        },
        MomentContinuationAtomV1 {
            count: 3,
            value: 0.0,
        },
        MomentContinuationAtomV1 {
            count: 0,
            value: -1.9,
        },
    ];
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 1_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    let estimate =
        evaluate_moment_ndu_controlled_v1(&profile, &atoms, /*reward*/ -0.1, &control)
            .unwrap_or_else(|error| panic!("{error:?}"));
    assert!((estimate.value_f64 + 0.44).abs() < 2e-15);
    assert!((estimate.mean_f64 + 0.5).abs() < 2e-15);
    assert!((estimate.variance_f64 - 0.75).abs() < 2e-15);
    assert!(estimate.implicit_residual_abs_f64 < 2e-15);
    assert_eq!(estimate.numerical_error_bound, None);
    assert_eq!(estimate.authority, AuthorityPosture::DENY_ALL);
}

#[test]
fn complete_variance_penalty_matches_linear_implicit_root() {
    let p = parameters();
    let profile = MomentNduProfileV1::new(p).unwrap_or_else(|error| panic!("{error:?}"));
    let atoms = [
        MomentContinuationAtomV1 {
            count: 1,
            value: -2.0,
        },
        MomentContinuationAtomV1 {
            count: 1,
            value: 0.0,
        },
    ];
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 1_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    let estimate =
        evaluate_moment_ndu_controlled_v1(&profile, &atoms, /*reward*/ -0.1, &control)
            .unwrap_or_else(|error| panic!("{error:?}"));
    let expected = (-1.05 - 0.125 * (3.0_f64.sqrt() - 1.0)) / 1.25;
    assert!((estimate.value_f64 - expected).abs() < 2e-15);
}

#[test]
fn nonlinear_backup_is_monotone_and_sup_contracting_with_rare_atoms() {
    let mut p = parameters();
    p.lambda = 0.15;
    let profile = MomentNduProfileV1::new(p).unwrap_or_else(|error| panic!("{error:?}"));
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 10_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    let mut atoms = [
        MomentContinuationAtomV1 {
            count: 1,
            value: -1.9,
        },
        MomentContinuationAtomV1 {
            count: 999_999_999,
            value: -0.5,
        },
    ];
    let first = evaluate_moment_ndu_controlled_v1(&profile, &atoms, /*reward*/ -0.2, &control)
        .unwrap_or_else(|error| panic!("{error:?}"));
    atoms[0].value += 0.1;
    atoms[1].value += 0.1;
    let second =
        evaluate_moment_ndu_controlled_v1(&profile, &atoms, /*reward*/ -0.2, &control)
            .unwrap_or_else(|error| panic!("{error:?}"));
    let difference = second.value_f64 - first.value_f64;
    assert!(difference >= 0.0);
    assert!(difference <= profile.contraction_f64() * 0.1 + 2e-15);
    assert_ne!(first.law_digest, second.law_digest);
}

#[test]
fn cancellation_and_operation_budget_prevent_success() {
    let profile = MomentNduProfileV1::new(parameters()).unwrap_or_else(|error| panic!("{error:?}"));
    let atoms = [MomentContinuationAtomV1 {
        count: 1,
        value: -1.0,
    }];
    let (control, cancellation) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 1,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    assert_eq!(
        evaluate_moment_ndu_controlled_v1(&profile, &atoms, /*reward*/ 0.0, &control),
        Err(MomentNduError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        ))
    );
    cancellation.cancel();
    assert_eq!(
        evaluate_moment_ndu_controlled_v1(&profile, &atoms, /*reward*/ 0.0, &control),
        Err(MomentNduError::WorkControl(WorkControlError::Cancelled))
    );
}

#[test]
fn domain_admission_rejects_nonmonotone_and_noninvariant_profiles() {
    let mut p = parameters();
    p.beta = -1.0;
    assert_eq!(
        MomentNduProfileV1::new(p),
        Err(MomentNduError::InvalidProfile)
    );
    p.beta = 0.51;
    assert_eq!(
        MomentNduProfileV1::new(p),
        Err(MomentNduError::InvalidProfile)
    );
    p.beta = 0.25;
    p.reward_bound = 1.0;
    assert_eq!(
        MomentNduProfileV1::new(p),
        Err(MomentNduError::InvalidProfile)
    );
}

#[test]
fn declared_law_and_reward_are_checked_without_clipping() {
    let profile = MomentNduProfileV1::new(parameters()).unwrap_or_else(|error| panic!("{error:?}"));
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 1_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    let zero = [MomentContinuationAtomV1 {
        count: 0,
        value: -1.0,
    }];
    assert_eq!(
        evaluate_moment_ndu_controlled_v1(&profile, &zero, /*reward*/ 0.0, &control),
        Err(MomentNduError::InvalidLaw)
    );
    let outside = [MomentContinuationAtomV1 {
        count: 1,
        value: -2.1,
    }];
    assert_eq!(
        evaluate_moment_ndu_controlled_v1(&profile, &outside, /*reward*/ 0.0, &control),
        Err(MomentNduError::ContinuationOutsideRange)
    );
    let valid = [MomentContinuationAtomV1 {
        count: 1,
        value: 0.0,
    }];
    assert_eq!(
        evaluate_moment_ndu_controlled_v1(&profile, &valid, /*reward*/ -0.21, &control),
        Err(MomentNduError::RewardOutsideRange)
    );
    let result = evaluate_moment_ndu_controlled_v1(&profile, &valid, /*reward*/ 0.0, &control)
        .unwrap_or_else(|error| panic!("{error:?}"));
    assert_eq!(result.value_f64, 0.0);
}
