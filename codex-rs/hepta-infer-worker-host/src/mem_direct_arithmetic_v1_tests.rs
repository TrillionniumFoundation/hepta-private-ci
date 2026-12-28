use super::MemDirectArithmeticErrorV1;
use super::bias_quarter_candidate_q24;

#[test]
fn signed_rounding_projection_and_zero_step_follow_the_declared_update() {
    let q = 1_i64 << 24;
    let cases = [
        (0, 2, q, 0),
        (0, 6, q, -8),
        (0, -2, q, 0),
        (0, -6, q, 8),
        (0, 4, q, -4),
        (0, 3, q / 2, 0),
        (0, 5, q / 2, 0),
        (0, 7, q / 2, -4),
        (q, -i128::from(q / 4), q, q),
        (-q, i128::from(q / 4), q, -q),
        (q, i128::from(q / 4), q, 3 * q / 4),
        (4, i128::MAX, 0, 4),
        (0, i128::MIN, 1, q),
    ];
    for (theta, credit, step, expected) in cases {
        assert_eq!(
            bias_quarter_candidate_q24(theta, credit, step),
            Ok(expected)
        );
    }
}

#[test]
fn invalid_parent_grid_step_and_arithmetic_overflow_produce_no_candidate() {
    let q = 1_i64 << 24;
    for (theta, step) in [(1, q), (q + 4, q), (-q - 4, q), (0, -1), (0, q + 1)] {
        assert_eq!(
            bias_quarter_candidate_q24(theta, 1, step),
            Err(MemDirectArithmeticErrorV1::Domain)
        );
    }
    assert_eq!(
        bias_quarter_candidate_q24(0, i128::MAX, q),
        Err(MemDirectArithmeticErrorV1::Overflow)
    );
}

#[test]
fn sequentially_committed_credit_is_accumulated_before_one_parent_projection() {
    let q = 1_i64 << 24;
    let committed = [q / 8, -q / 16, q / 32];
    let sum = committed.into_iter().map(i128::from).sum();
    assert_eq!(bias_quarter_candidate_q24(q / 2, sum, q), Ok(13 * q / 32));
}
