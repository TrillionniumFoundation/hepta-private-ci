use super::*;
use crate::WorkControlError;

fn graph(profile: [f64; 6], shape: &str, body: &str) -> Vec<u8> {
    let words = profile.map(|x| format!("{:016x}", x.to_bits())).join("\t");
    format!("HEPTA_PROGRESS_TAIL_NDU_V1\nBIND\t{}\t{}\t{}\t{}\nPROFILE\t{words}\nGRAPH\t{shape}\t10000000000\n{body}",
        "0".repeat(64), "1".repeat(64), "2".repeat(64), "3".repeat(64)).into_bytes()
}
fn linear() -> [f64; 6] {
    [1.0, 1.0, 0.0, 0.0, 4.0, 0.5]
}
fn control() -> WorkControlV1 {
    WorkControlV1::new(
        /*max_duration_millis*/ 2_000, /*max_operations*/ 2_000_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"))
    .0
}
fn solve(bytes: &[u8]) -> ProgressTailNduPlanV1 {
    solve_progress_tail_ndu_tsv_controlled_v1(bytes, &control())
        .unwrap_or_else(|error| panic!("{error:?}"))
}
fn forced_tail(profile: [f64; 6], horizon: usize, loss: u64, fee: u64) -> Vec<u8> {
    let mut body = String::new();
    for layer in 0..horizon {
        body.push_str(&format!(
            "NODE\t{layer}\t{layer}\t0\nTAIL\t{layer}\t-{loss}\t{fee}\n"
        ));
    }
    body.push_str(&format!(
        "NODE\t{horizon}\t{horizon}\t0\nTERMINAL\t{horizon}\t-{loss}\n"
    ));
    graph(
        profile,
        &format!("{}\t{}\t{horizon}\t0", horizon + 1, horizon + 1),
        &body,
    )
}
fn encloses(interval: [f64; 2], exact: f64) {
    assert!(
        interval[0] <= exact && exact <= interval[1],
        "{interval:?} excludes {exact:?}"
    );
}

#[test]
fn macro_contains_exactly_the_declared_number_of_waits() {
    for (horizon, exact) in [(0, -1.0), (1, -0.625), (2, -0.4375)] {
        let result = solve(&forced_tail(
            linear(),
            horizon,
            /*loss*/ 10_000_000_000,
            /*fee*/ 2_500_000_000,
        ));
        encloses(result.optimal_value_intervals_f64[0], exact);
        encloses(result.policy_value_intervals_f64[0], exact);
        assert!(result.root_policy_gap_upper_f64 < 1e-10);
        assert_eq!(result.numeric_stats.center_point_calls, 0);
        assert_eq!(result.numeric_stats.tail_scalar_steps, 0);
        assert_eq!(
            result.choices[0],
            if horizon == 0 {
                ProgressTailNduChoiceV1::Terminal
            } else {
                ProgressTailNduChoiceV1::WaitToDeadline
            }
        );
    }
}

#[test]
fn a_service_then_a_tail_propagates_the_selected_complete_policy() {
    let bytes = graph(
        linear(),
        "3\t3\t3\t0",
        "NODE\t0\t0\t1\nTAIL\t0\t-40000000000\t2500000000\nACTION\t0\t0\t1250000000\t1\nNODE\t1\t1\t0\nTAIL\t1\t-10000000000\t2500000000\nNODE\t2\t2\t0\nTERMINAL\t2\t-10000000000\n",
    );
    let result = solve(&bytes);
    assert_eq!(
        result.choices,
        vec![
            ProgressTailNduChoiceV1::Action(0),
            ProgressTailNduChoiceV1::WaitToDeadline,
            ProgressTailNduChoiceV1::Terminal
        ]
    );
    for (state, exact) in [-0.375, -0.625, -1.0].into_iter().enumerate() {
        encloses(result.optimal_value_intervals_f64[state], exact);
        encloses(result.policy_value_intervals_f64[state], exact);
    }
    assert!(result.tail_pruned_by_service[0]);
    assert_eq!(result.input_digest, Digest32::of_bytes(&bytes));
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
}

#[test]
fn a_strict_service_bound_prunes_a_nonlinear_wait_tail() {
    let bytes = graph(
        [1.0, 1.0, 0.25, 0.1, 4.0, 0.5],
        "2\t2\t2\t0",
        "NODE\t0\t0\t1\nTAIL\t0\t-20000000000\t0\nACTION\t0\t0\t0\t1\nNODE\t1\t1\t0\nTERMINAL\t1\t0\n",
    );
    let result = solve(&bytes);
    assert_eq!(result.choices[0], ProgressTailNduChoiceV1::Action(0));
    assert!(result.tail_pruned_by_service[0]);
    assert!(!result.tail_refined[0]);
    assert_eq!(result.numeric_stats.tail_scalar_steps, 0);
    assert!(result.action_intervals_f64[0][0][0] > result.action_intervals_f64[0][1][1]);
    encloses(result.policy_value_intervals_f64[0], /*exact*/ 0.0);
}

#[test]
fn a_forced_nonlinear_high_negative_tail_uses_bounded_refinement() {
    let bytes = forced_tail(
        [1.0, 0.02, 0.005, 0.1, 4.0, 0.02],
        /*horizon*/ 2,
        /*loss*/ 40_000_000_000,
        /*fee*/ 100_000_000,
    );
    let result = solve(&bytes);
    assert!(result.tail_refined[0]);
    assert!(!result.tail_pruned_by_service[0]);
    assert!(result.numeric_stats.center_point_calls > 0);
    assert!(result.numeric_stats.cosh_terms > 0);
    assert!(result.numeric_stats.log_terms > 0);
    assert!(result.root_gate_met);
    for interval in result.policy_value_intervals_f64 {
        assert!(-4.0 <= interval[0] && interval[0] <= interval[1] && interval[1] <= 0.0);
    }
}

#[test]
fn the_maximum_horizon_linear_tail_matches_its_dyadic_closed_form() {
    let result = solve(&forced_tail(
        linear(),
        /*horizon*/ 39,
        /*loss*/ 10_000_000_000,
        /*fee*/ 2_500_000_000,
    ));
    let exact = -0.25 - 0.75 / ((1_u64 << 39) as f64);
    encloses(result.optimal_value_intervals_f64[0], exact);
    encloses(result.policy_value_intervals_f64[0], exact);
    assert_eq!(result.numeric_stats.center_point_calls, 0);
    assert_eq!(result.numeric_stats.tail_scalar_steps, 0);
    assert!(result.root_gate_met);
}

#[test]
fn exact_tick_admission_and_semantic_shape_are_rejected_before_a_plan() {
    let mut profile = linear();
    profile[5] = 0.25;
    let bytes = forced_tail(
        profile,
        /*horizon*/ 1,
        /*loss*/ 10_000_000_000,
        /*fee*/ 2_500_000_000,
    );
    assert!(solve_progress_tail_ndu_tsv_controlled_v1(&bytes, &control()).is_ok());
    profile[5] = 0.25_f64.next_down();
    let error = solve_progress_tail_ndu_tsv_controlled_v1(
        &forced_tail(
            profile,
            /*horizon*/ 1,
            /*loss*/ 10_000_000_000,
            /*fee*/ 2_500_000_000,
        ),
        &control(),
    )
    .unwrap_err();
    assert_eq!(
        error.kind,
        ErrorKind::InvalidInput("tick outside exact domain")
    );
    let valid = String::from_utf8(bytes).unwrap_or_else(|error| panic!("{error:?}"));
    for bad in [
        valid.replace("TAIL\t0\t-10000000000", "TAIL\t1\t-10000000000"),
        valid.replace("TAIL\t0\t-10000000000", "TAIL\t0\t-0"),
        valid.replace("TAIL\t0\t-10000000000", "TAIL\t0\t10000000000"),
        valid.replace("NODE\t0\t0\t0", "NODE\t0\t0\t16"),
        valid.replace(&"0".repeat(64), &"A".repeat(64)),
    ] {
        assert!(solve_progress_tail_ndu_tsv_controlled_v1(bad.as_bytes(), &control()).is_err());
    }
    let mut other_delta = linear();
    other_delta[0] = 2.0;
    assert!(
        solve_progress_tail_ndu_tsv_controlled_v1(
            &forced_tail(
                other_delta,
                /*horizon*/ 1,
                /*loss*/ 10_000_000_000,
                /*fee*/ 0
            ),
            &control()
        )
        .is_err()
    );
}

#[test]
fn the_shared_counter_cancels_or_exhausts_without_returning_a_policy() {
    let bytes = forced_tail(
        [1.0, 0.02, 0.005, 0.1, 4.0, 0.02],
        /*horizon*/ 2,
        /*loss*/ 40_000_000_000,
        /*fee*/ 100_000_000,
    );
    let count = solve(&bytes).completed_operations;
    let (short, _) = WorkControlV1::new(
        /*max_duration_millis*/ 2_000,
        /*max_operations*/ count - 1,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    let error = solve_progress_tail_ndu_tsv_controlled_v1(&bytes, &short).unwrap_err();
    assert_eq!(
        error.kind,
        ErrorKind::Backup(MomentNduError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        ))
    );
    assert_eq!(error.completed_operations, count);
    let (cancelled, token) = WorkControlV1::new(
        /*max_duration_millis*/ 2_000, /*max_operations*/ 2_000_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    token.cancel();
    let error = solve_progress_tail_ndu_tsv_controlled_v1(&bytes, &cancelled).unwrap_err();
    assert_eq!(
        error.kind,
        ErrorKind::Backup(MomentNduError::WorkControl(WorkControlError::Cancelled))
    );
    assert_eq!(error.completed_operations, 1);
    assert_eq!(error.numeric_stats, NumericStats::default());
}
