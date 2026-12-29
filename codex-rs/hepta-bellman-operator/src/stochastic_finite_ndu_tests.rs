use super::*;
use crate::WorkControlError;

fn graph(p: [f64; 6], shape: &str, body: &str) -> Vec<u8> {
    let words = p.map(|x| format!("{:016x}", x.to_bits())).join("\t");
    format!("HEPTA_STOCHASTIC_FINITE_NDU_V1\nBIND\t{}\t{}\t{}\t{}\nPROFILE\t{words}\nGRAPH\t{shape}\t10000000000\n{body}",
        "0".repeat(64), "1".repeat(64), "2".repeat(64), "3".repeat(64)).into_bytes()
}
fn linear() -> [f64; 6] {
    [1.0, 1.0, 0.0, 0.0, 4.0, 0.5]
}
fn control() -> WorkControlV1 {
    WorkControlV1::new(
        /*max_duration_millis*/ 2_000, /*max_operations*/ 2_000_000,
    )
    .unwrap_or_else(|e| panic!("{e:?}"))
    .0
}
fn solve(bytes: &[u8]) -> StochasticFiniteNduPlanV1 {
    solve_stochastic_finite_ndu_tsv_controlled_v1(bytes, &control())
        .unwrap_or_else(|e| panic!("{e:?}"))
}
fn reversal(beta: f64) -> Vec<u8> {
    graph(
        [1.0, 1.0, 0.25, beta, 4.0, 0.5],
        "2\t4\t2\t3\t0",
        "NODE\t0\t0\t2\nACTION\t0\t0\t0\t1\nOUTCOME\t0\t0\t0\t1\t1\nACTION\t0\t1\t0\t2\nOUTCOME\t0\t1\t0\t1\t2\nOUTCOME\t0\t1\t1\t1\t3\nNODE\t1\t1\t0\nTERMINAL\t1\t-10000000000\nNODE\t2\t1\t0\nTERMINAL\t2\t0\nNODE\t3\t1\t0\nTERMINAL\t3\t-19600000000\n",
    )
}

#[test]
fn actual_positive_variance_changes_the_strict_choice() {
    for (beta, winner) in [(0.0, 1), (0.1, 0)] {
        let result = solve(&reversal(beta));
        assert_eq!(
            result.choices[0],
            StochasticFiniteNduChoiceV1::Action(winner)
        );
        assert!(
            result.action_intervals_f64[0][winner][0]
                > result.action_intervals_f64[0][1 - winner][1]
        );
        assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
        assert!(result.root_policy_gap_upper_f64 < 1e-8);
    }
}

#[test]
fn independent_dyadic_feedback_values_and_full_policy_are_enclosed() {
    let bytes = graph(
        linear(),
        "3\t5\t5\t7\t0",
        "NODE\t0\t0\t2\nACTION\t0\t0\t2500000000\t2\nOUTCOME\t0\t0\t0\t1\t1\nOUTCOME\t0\t0\t1\t1\t2\nACTION\t0\t1\t0\t1\nOUTCOME\t0\t1\t0\t1\t2\nNODE\t1\t1\t2\nACTION\t1\t0\t0\t1\nOUTCOME\t1\t0\t0\t1\t3\nACTION\t1\t1\t2500000000\t1\nOUTCOME\t1\t1\t0\t1\t4\nNODE\t2\t1\t1\nACTION\t2\t0\t0\t2\nOUTCOME\t2\t0\t0\t1\t3\nOUTCOME\t2\t0\t1\t3\t4\nNODE\t3\t2\t0\nTERMINAL\t3\t-10000000000\nNODE\t4\t2\t0\nTERMINAL\t4\t-2500000000\n",
    );
    let result = solve(&bytes);
    assert_eq!(
        result.choices,
        vec![
            StochasticFiniteNduChoiceV1::Action(1),
            StochasticFiniteNduChoiceV1::Action(1),
            StochasticFiniteNduChoiceV1::Action(0),
            StochasticFiniteNduChoiceV1::Terminal,
            StochasticFiniteNduChoiceV1::Terminal
        ]
    );
    for (state, exact) in [-0.109375, -0.25, -0.21875, -1.0, -0.25]
        .into_iter()
        .enumerate()
    {
        for interval in [
            result.optimal_value_intervals_f64[state],
            result.policy_value_intervals_f64[state],
        ] {
            assert!(interval[0] <= exact && exact <= interval[1]);
        }
    }
    assert_eq!(result.input_digest, Digest32::of_bytes(&bytes));
    assert_eq!((result.action_count, result.outcome_count), (5, 7));
}

#[test]
fn zero_count_does_not_excuse_an_illegal_state_and_totals_are_bounded() {
    let text = String::from_utf8(reversal(/*beta*/ 0.1)).unwrap_or_else(|e| panic!("{e:?}"));
    let valid = text
        .replace("GRAPH\t2\t4\t2\t3", "GRAPH\t2\t4\t2\t4")
        .replace("ACTION\t0\t0\t0\t1", "ACTION\t0\t0\t0\t2")
        .replace(
            "OUTCOME\t0\t0\t0\t1\t1\n",
            "OUTCOME\t0\t0\t0\t1\t1\nOUTCOME\t0\t0\t1\t0\t2\n",
        );
    assert_eq!(
        solve(valid.as_bytes()).choices[0],
        StochasticFiniteNduChoiceV1::Action(0)
    );
    for bad in [
        valid.replace("OUTCOME\t0\t0\t1\t0\t2", "OUTCOME\t0\t0\t1\t0\t0"),
        text.replace("OUTCOME\t0\t0\t0\t1\t1", "OUTCOME\t0\t0\t0\t0\t1"),
        text.replace("OUTCOME\t0\t1\t1\t1\t3", "OUTCOME\t0\t1\t1\t1000000000\t3"),
        text.replace("ACTION\t0\t1\t0\t2", "ACTION\t0\t1\t0\t129"),
    ] {
        assert!(solve_stochastic_finite_ndu_tsv_controlled_v1(bad.as_bytes(), &control()).is_err());
    }
}

#[test]
fn terminal_and_reward_tick_admission_use_the_exact_rational_value() {
    let mut p = linear();
    p[5] = 0.25;
    let body = "NODE\t0\t0\t1\nACTION\t0\t0\t2500000000\t1\nOUTCOME\t0\t0\t0\t1\t1\nNODE\t1\t1\t0\nTERMINAL\t1\t-40000000000\n";
    assert!(
        solve_stochastic_finite_ndu_tsv_controlled_v1(&graph(p, "2\t2\t1\t1\t0", body), &control())
            .is_ok()
    );
    p[5] = 0.25_f64.next_down();
    assert_eq!(
        solve_stochastic_finite_ndu_tsv_controlled_v1(&graph(p, "2\t2\t1\t1\t0", body), &control()),
        Err(StochasticFiniteNduErrorV1::InvalidInput(
            "tick value outside admitted domain"
        ))
    );
}

#[test]
fn one_counter_covers_both_endpoints_and_the_independent_policy_pass() {
    let bytes = reversal(/*beta*/ 0.1);
    let count = solve(&bytes).completed_operations;
    let (short, _) = WorkControlV1::new(
        /*max_duration_millis*/ 2_000,
        /*max_operations*/ count - 1,
    )
    .unwrap_or_else(|e| panic!("{e:?}"));
    assert_eq!(
        solve_stochastic_finite_ndu_tsv_controlled_v1(&bytes, &short),
        Err(StochasticFiniteNduErrorV1::Backup(
            MomentNduError::WorkControl(WorkControlError::OperationBudgetExceeded)
        ))
    );
    let (cancelled, token) = WorkControlV1::new(
        /*max_duration_millis*/ 2_000, /*max_operations*/ 2_000_000,
    )
    .unwrap_or_else(|e| panic!("{e:?}"));
    token.cancel();
    assert_eq!(
        solve_stochastic_finite_ndu_tsv_controlled_v1(&bytes, &cancelled),
        Err(StochasticFiniteNduErrorV1::Backup(
            MomentNduError::WorkControl(WorkControlError::Cancelled)
        ))
    );
}
