use super::*;
use pretty_assertions::assert_eq;

#[test]
fn standard_recurrence_solves_two_by_two_from_nonzero_parent_and_keeps_zero_rhs() {
    let matrix = [4.0, 1.0, 1.0, 3.0];
    let rhs = [1.0, 2.0, 0.0, 0.0];
    for method in [Preconditioner::Identity, Preconditioner::Diagonal] {
        let mut state = KrylovState::new(
            &matrix,
            &rhs,
            vec![0.25, -0.5, 0.0, 0.0],
            /* width */ 2,
            method,
        )
        .unwrap();
        state.advance_to(/* target */ 2).unwrap();
        for (actual, expected) in state.theta().iter().zip([1.0 / 11.0, 7.0 / 11.0, 0.0, 0.0]) {
            assert!((actual - expected).abs() < 1e-12);
        }
        assert_eq!(state.rhs_steps(), &[2, 0]);
    }
}

#[test]
fn diagonal_preconditioner_solves_diagonal_system_in_one_active_step() {
    let matrix = [2.0, 0.0, 0.0, 8.0];
    let mut state = KrylovState::new(
        &matrix,
        &[4.0, -8.0],
        vec![1.0, 1.0],
        /* width */ 2,
        Preconditioner::Diagonal,
    )
    .unwrap();
    state.advance_to(/* target */ 16).unwrap();
    assert_eq!(state.theta(), &[2.0, -1.0]);
    assert_eq!(state.rhs_steps(), &[1]);
    assert_eq!(state.recursive_residual(), &[0.0, 0.0]);
}

#[test]
fn numerical_breakdown_is_not_replaced_by_an_oracle_solution() {
    let indefinite = [1.0, 2.0, 2.0, 1.0];
    let mut state = KrylovState::new(
        &indefinite,
        &[1.0, -1.0],
        vec![0.0; 2],
        /* width */ 2,
        Preconditioner::Identity,
    )
    .unwrap();
    assert!(state.advance_to(/* target */ 1).is_err());
    assert_eq!(state.theta(), &[0.0, 0.0]);
    assert!(require_rho(/* rho */ 0.0, &[f64::MIN_POSITIVE]).is_err());
}
