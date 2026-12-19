use super::*;
use pretty_assertions::assert_eq;

#[test]
fn exact_objective_uses_declared_sum_units_without_hidden_normalization() {
    let objective = CellEdgeObjectiveV1 {
        ridge_q24: 3 << 23,
        edge_price_q24: 1 << 23,
    };
    assert_eq!(objective.ridge_f64().unwrap(), 1.5);
    let result = objective
        .score(
            3 * Q48,
            2 * Q48,
            /*rows*/ 4,
            /*extra_arithmetic_units_per_row*/ 6,
        )
        .unwrap();
    // 3 + 1.5 * 2 + 0.5 * 4 * 6 = 18, without averaging either sum.
    assert_eq!(
        result,
        CellEdgeScoreV1 {
            squared_error_q48: 3 * Q48,
            parameter_drift_q48: 2 * Q48,
            extra_arithmetic_units: 24,
            objective_q72: 18 * Q24 * Q48,
        }
    );
}

#[test]
fn zero_extra_work_and_declared_coefficient_boundaries_are_exact() {
    let mut objective = CellEdgeObjectiveV1 {
        ridge_q24: 1 << 24,
        edge_price_q24: MAX_COEFFICIENT_Q24,
    };
    assert_eq!(
        objective
            .score(
                Q48, Q48, /*rows*/ 256, /*extra_arithmetic_units_per_row*/ 0
            )
            .unwrap()
            .objective_q72,
        2 * Q24 * Q48
    );
    objective.ridge_q24 = 0;
    assert_eq!(
        objective.ridge_f64(),
        Err(CellEdgeObjectiveError::Coefficient)
    );
    objective.ridge_q24 = MAX_COEFFICIENT_Q24;
    assert_eq!(objective.ridge_f64().unwrap(), 1_000_000.0);
    objective.edge_price_q24 += 1;
    assert_eq!(
        objective.ridge_f64(),
        Err(CellEdgeObjectiveError::Coefficient)
    );
}

#[test]
fn unrepresentable_objective_and_out_of_budget_rows_are_refused() {
    let objective = CellEdgeObjectiveV1 {
        ridge_q24: 1,
        edge_price_q24: 0,
    };
    assert_eq!(
        objective.score(
            u128::MAX,
            /*parameter_drift_q48*/ 0,
            /*rows*/ 1,
            /*extra_arithmetic_units_per_row*/ 0
        ),
        Err(CellEdgeObjectiveError::Overflow)
    );
    for rows in [0, 257] {
        assert_eq!(
            objective.score(
                /*squared_error_q48*/ 0, /*parameter_drift_q48*/ 0, rows,
                /*extra_arithmetic_units_per_row*/ 0
            ),
            Err(CellEdgeObjectiveError::Rows)
        );
    }
}
