use super::*;
use crate::MomentContinuationAtomV1;
use crate::WorkControlV1;
use crate::evaluate_moment_ndu_controlled_v1;

fn parameters() -> MomentNduParametersV1 {
    MomentNduParametersV1 {
        delta: 0.5,
        rho: 0.4,
        lambda: 0.15,
        beta: 0.3,
        bound: 2.0,
        reward_bound: 0.55,
    }
}

#[test]
fn monotone_boundary_accepts_a_rate_excluded_by_the_old_variance_envelope() {
    let p = parameters();
    assert_eq!(
        MomentNduProfileV1::new(p),
        Err(MomentNduError::InvalidProfile)
    );
    let profile =
        MomentNduProfileV1::new_monotone_range_v2(p).unwrap_or_else(|error| panic!("{error:?}"));
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 1_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    let estimate = evaluate_moment_ndu_controlled_v1(
        &profile,
        &[MomentContinuationAtomV1 {
            count: 1,
            value: -2.0,
        }],
        /*reward*/ -0.55,
        &control,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    assert!((-2.0..0.0).contains(&estimate.value_f64));
    assert_eq!(estimate.variance_f64, 0.0);
    assert_eq!(estimate.numerical_error_bound, None);
}

#[test]
fn exact_product_rejects_an_above_one_product_rounded_to_one() {
    let above = f64::from_bits(1.0_f64.to_bits() + 1);
    let below = f64::from_bits(1.0_f64.to_bits() - 1);
    assert_eq!(above * below, 1.0);
    assert!(!exact_product_at_most_one(above, below));
    let mut p = parameters();
    p.rho = 2.0;
    p.bound = below;
    p.beta = above;
    assert_eq!(
        MomentNduProfileV1::new_monotone_range_v2(p),
        Err(MomentNduError::InvalidProfile)
    );
}

#[test]
fn exact_product_preserves_true_equality_zero_and_small_dyadics() {
    assert!(exact_product_at_most_one(
        /*left*/ 0.5, /*right*/ 2.0
    ));
    assert!(exact_product_at_most_one(/*left*/ 0.0, f64::MAX));
    assert!(exact_product_at_most_one(
        f64::from_bits(1),
        f64::from_bits(1)
    ));
    assert!(!exact_product_at_most_one(
        /*left*/ 2.0, /*right*/ 1.0
    ));
    let mut p = parameters();
    p.beta = 0.5;
    assert!(MomentNduProfileV1::new_monotone_range_v2(p).is_ok());
}

#[test]
fn new_constructor_has_a_distinct_identity_and_conservative_contraction() {
    let mut p = parameters();
    p.reward_bound = 0.1;
    let old = MomentNduProfileV1::new(p).unwrap_or_else(|error| panic!("{error:?}"));
    let new =
        MomentNduProfileV1::new_monotone_range_v2(p).unwrap_or_else(|error| panic!("{error:?}"));
    assert_ne!(old.digest(), new.digest());
    assert!(new.contraction_f64() >= old.contraction_f64());
    assert!(new.contraction_f64() < 1.0);
}

#[test]
fn algebraic_capacity_remains_sufficient_and_does_not_claim_exact_admission() {
    let mut p = parameters();
    p.reward_bound = 0.58;
    // This is inside the real exact boundary (~0.60125), but outside this
    // constructor's conservative algebraic lower capacity (<0.575).
    assert_eq!(
        MomentNduProfileV1::new_monotone_range_v2(p),
        Err(MomentNduError::InvalidProfile)
    );
    p.bound = 0.5;
    p.reward_bound = 0.15;
    assert!(MomentNduProfileV1::new_monotone_range_v2(p).is_ok());
}
