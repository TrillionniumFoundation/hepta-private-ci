use super::allocate;
use super::AllocationError;

#[test]
fn exhaustive_global_optima_including_linear_and_congested_channels() {
    let scores = [-2, 0, 1, 3];
    let curvature = [0, 1, 2];
    let mut checked = 0;
    for &h0 in &scores {
        for &h1 in &scores {
            for &h2 in &scores {
                for &e0 in &curvature {
                    for &e1 in &curvature {
                        for &e2 in &curvature {
                            for capacity in 0..=6 {
                                let h = [h0, h1, h2];
                                let eta = [e0, e1, e2];
                                let result =
                                    allocate(&h, &eta, capacity).expect("valid bounded input");
                                let mut optimum = 0_i128;
                                for a in 0..=capacity {
                                    for b in 0..=capacity - a {
                                        for c in 0..=capacity - a - b {
                                            let values = [a, b, c];
                                            let mut objective = 0_i128;
                                            for index in 0..3 {
                                                let n = i128::from(values[index]);
                                                objective += 2 * i128::from(h[index]) * n
                                                    - i128::from(eta[index]) * n * n;
                                            }
                                            optimum = optimum.max(objective);
                                        }
                                    }
                                }
                                assert_eq!(result.objective_twice, optimum);
                                assert_eq!(result.used_capacity, result.units.iter().sum());
                                assert!(result.used_capacity <= capacity);
                                checked += 1;
                            }
                        }
                    }
                }
            }
        }
    }
    assert_eq!(checked, 12_096);
}

#[test]
fn large_budget_is_not_a_unit_by_unit_loop() {
    let result = allocate(
        &[1_000_000_000_000, 1_000_000_000_000, -1],
        &[0, 0, 1],
        1_000_000_000,
    )
    .expect("largest allowed linear input");
    assert_eq!(result.units, vec![1_000_000_000, 0, 0]);
    assert_eq!(result.objective_twice, 2_000_000_000_000_000_000_000);
    assert!(result.threshold_iterations <= 41);
}

#[test]
fn enormous_congestion_uses_only_positive_marginals() {
    let result = allocate(
        &[1_000_000_000_000; 64],
        &[1_000_000_000_000; 64],
        1_000_000_000,
    )
    .expect("bounded positive curvature");
    assert_eq!(result.units, vec![1; 64]);
    assert_eq!(result.used_capacity, 64);
    assert_eq!(result.objective_twice, 64_000_000_000_000);
}

#[test]
fn malformed_inputs_do_not_enter_arithmetic() {
    assert_eq!(
        allocate(&[], &[], 0),
        Err(AllocationError::EmptyOrMismatchedDimensions)
    );
    assert_eq!(
        allocate(&[0], &[], 0),
        Err(AllocationError::EmptyOrMismatchedDimensions)
    );
    assert_eq!(
        allocate(&[0; 65], &[0; 65], 0),
        Err(AllocationError::TooManyChannels)
    );
    assert_eq!(
        allocate(&[i64::MIN], &[0], 1),
        Err(AllocationError::ScoreOutOfRange)
    );
    assert_eq!(
        allocate(&[0], &[u64::MAX], 1),
        Err(AllocationError::CurvatureOutOfRange)
    );
    assert_eq!(
        allocate(&[0], &[0], u64::MAX),
        Err(AllocationError::CapacityOutOfRange)
    );
}
