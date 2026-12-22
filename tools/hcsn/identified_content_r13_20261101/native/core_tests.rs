use super::observe_row;
use super::probability_mass;
use super::propagate_row;
use super::Failure;

#[test]
fn overflowing_finite_probability_mass_is_rejected() {
    let prior = [f64::MAX; 3];

    assert!(matches!(
        probability_mass(&prior),
        Err(Failure::Normalization)
    ));
}

#[test]
fn zero_time_propagation_rejects_overflowing_probability_mass() {
    let prior = [f64::MAX; 3];
    let generator = [0.0; 9];
    let dt = 0.0;

    assert!(matches!(
        propagate_row(prior.len(), &generator, dt, &prior),
        Err(Failure::Normalization)
    ));
}

#[test]
fn observation_rejects_overflowing_probability_mass() {
    let prior = [f64::MAX; 3];
    let likelihood = [1.0; 3];

    assert!(matches!(
        observe_row(&prior, &likelihood),
        Err(Failure::Normalization)
    ));
}

#[test]
fn normalized_probability_rows_keep_their_existing_behavior() {
    let prior = [0.125, 0.375, 0.5];
    let generator = [0.0; 9];
    let dt = 0.0;
    let likelihood = [2.0; 3];

    let propagated = propagate_row(prior.len(), &generator, dt, &prior)
        .expect("zero time preserves a normalized probability row");
    let observed = observe_row(&prior, &likelihood)
        .expect("constant likelihood preserves a normalized probability row");
    assert_eq!(propagated, prior.to_vec());
    assert_eq!(observed, prior.to_vec());
}
