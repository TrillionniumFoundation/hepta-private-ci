use super::*;
use crate::WorkControlError;

fn graph(p: [f64; 6], shape: &str, body: &str) -> Vec<u8> {
    let words = p.map(|x| format!("{:016x}", x.to_bits())).join("\t");
    format!("HEPTA_FINITE_NDU_DAG_V1\nBIND\t{}\t{}\t{}\t{}\nPROFILE\t{words}\nGRAPH\t{shape}\t10000000000\n{body}",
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
fn small() -> Vec<u8> {
    graph(
        linear(),
        "3\t5\t5\t0",
        "NODE\t0\t0\t2\nACTION\t0\t0\t2500000000\t1\nACTION\t0\t1\t0\t2\nNODE\t1\t1\t2\nACTION\t1\t0\t0\t3\nACTION\t1\t1\t2500000000\t4\nNODE\t2\t1\t1\nACTION\t2\t0\t1250000000\t3\nNODE\t3\t2\t0\nTERMINAL\t3\t-10000000000\nNODE\t4\t2\t0\nTERMINAL\t4\t-2500000000\n",
    )
}
fn solve(bytes: &[u8]) -> FiniteMomentNduPlanV1 {
    solve_finite_moment_ndu_tsv_controlled_v1(bytes, &control()).unwrap_or_else(|e| panic!("{e:?}"))
}

#[test]
fn independent_dyadic_backward_values_and_policy_are_enclosed() {
    let bytes = small();
    let result = solve(&bytes);
    assert_eq!(
        result.choices,
        vec![
            FiniteMomentNduChoiceV1::Action(0),
            FiniteMomentNduChoiceV1::Action(1),
            FiniteMomentNduChoiceV1::Action(0),
            FiniteMomentNduChoiceV1::Terminal,
            FiniteMomentNduChoiceV1::Terminal
        ]
    );
    for (state, exact) in [-0.25, -0.25, -0.5625, -1.0, -0.25].into_iter().enumerate() {
        for interval in [
            result.optimal_value_intervals_f64[state],
            result.policy_value_intervals_f64[state],
        ] {
            assert!(interval[0] <= exact && exact <= interval[1]);
        }
    }
    assert_eq!(result.input_digest, Digest32::of_bytes(&bytes));
    assert_eq!(result.binding_digests[3].to_string(), "3".repeat(64));
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
    assert!(result.root_policy_gap_upper_f64 < 1e-10);
}

#[test]
fn identical_actions_keep_the_first_local_order() {
    let bytes = graph(
        linear(),
        "2\t2\t2\t0",
        "NODE\t0\t0\t2\nACTION\t0\t0\t0\t1\nACTION\t0\t1\t0\t1\nNODE\t1\t1\t0\nTERMINAL\t1\t-2500000000\n",
    );
    let result = solve(&bytes);
    assert_eq!(
        result.action_intervals_f64[0][0],
        result.action_intervals_f64[0][1]
    );
    assert_eq!(result.choices[0], FiniteMomentNduChoiceV1::Action(0));
}

#[test]
fn exact_tick_admission_rejects_one_float_below_the_true_fee() {
    let body = "NODE\t0\t0\t1\nACTION\t0\t0\t2500000000\t1\nNODE\t1\t1\t0\nTERMINAL\t1\t0\n";
    let mut p = linear();
    p[5] = 0.25;
    assert!(
        solve_finite_moment_ndu_tsv_controlled_v1(&graph(p, "2\t2\t1\t0", body), &control())
            .is_ok()
    );
    p[5] = 0.25_f64.next_down();
    assert!(matches!(
        solve_finite_moment_ndu_tsv_controlled_v1(&graph(p, "2\t2\t1\t0", body), &control()),
        Err(FiniteMomentNduErrorV1::InvalidInput(
            "tick value outside admitted domain"
        ))
    ));
    p[5] = f64::from_bits(1);
    assert!(
        solve_finite_moment_ndu_tsv_controlled_v1(
            &graph(p, "2\t2\t1\t0", &body.replace("2500000000", "1")),
            &control()
        )
        .is_err()
    );
}

#[test]
fn terminal_extremes_and_exact_zero_stay_inside_the_range() {
    let bytes = graph(
        linear(),
        "1\t2\t0\t0",
        "NODE\t0\t0\t0\nTERMINAL\t0\t-40000000000\nNODE\t1\t0\t0\nTERMINAL\t1\t0\n",
    );
    let result = solve(&bytes);
    assert_eq!(result.optimal_value_intervals_f64[0][0], -4.0);
    assert_eq!(result.optimal_value_intervals_f64[1], [0.0, 0.0]);
    assert_eq!(
        result.policy_value_intervals_f64,
        result.optimal_value_intervals_f64
    );
}

#[test]
fn malformed_or_noncausal_graphs_return_no_plan() {
    let text = String::from_utf8(small()).unwrap_or_else(|e| panic!("{e:?}"));
    for bad in [
        text.replace("GRAPH\t3", "GRAPH\t03"),
        text.replace('\n', "\r\n"),
        format!("{text}\n"),
        text.replace("ACTION\t0\t0\t2500000000\t1", "ACTION\t0\t0\t2500000000\t0"),
        text.replace("ACTION\t0\t0\t2500000000\t1", "ACTION\t0\t0\t2500000000\t4"),
        text.replace("NODE\t0\t0\t2", "NODE\t0\t0\t17"),
        text.replace("GRAPH\t3\t5", "GRAPH\t3\t4097"),
        text.replace("TERMINAL\t4\t-2500000000", "TERMINAL\t4\t-0"),
        text.trim_end().to_owned(),
    ] {
        assert!(solve_finite_moment_ndu_tsv_controlled_v1(bad.as_bytes(), &control()).is_err());
    }
}

#[test]
fn the_single_counter_covers_parse_and_all_endpoint_calls() {
    let bytes = small();
    let count = solve(&bytes).completed_operations;
    let (short, _) = WorkControlV1::new(/*max_duration_millis*/ 2_000, count - 1)
        .unwrap_or_else(|e| panic!("{e:?}"));
    assert_eq!(
        solve_finite_moment_ndu_tsv_controlled_v1(&bytes, &short),
        Err(FiniteMomentNduErrorV1::Backup(MomentNduError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        )))
    );
    let (cancelled, token) = WorkControlV1::new(
        /*max_duration_millis*/ 2_000, /*max_operations*/ 2_000_000,
    )
    .unwrap_or_else(|e| panic!("{e:?}"));
    token.cancel();
    assert_eq!(
        solve_finite_moment_ndu_tsv_controlled_v1(&bytes, &cancelled),
        Err(FiniteMomentNduErrorV1::Backup(MomentNduError::WorkControl(
            WorkControlError::Cancelled
        )))
    );
}
