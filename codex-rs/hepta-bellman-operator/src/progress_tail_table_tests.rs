//! New invariants, not a rerun of the old macro qualification.
use super::ErrorKind;
use super::NumericStats;
use super::TableStats;
use super::original_numeric;
use super::solve_progress_tail_table_ndu_tsv_controlled_v1;
use super::table_numeric;
use crate::MomentNduError;
use crate::MomentNduParametersV1;
use crate::MomentNduProfileV1;
use crate::WorkControlError;
use crate::WorkControlV1;

fn required_ok<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("expected Ok, received {error:?}"),
    }
}
fn required_error<T, E>(result: Result<T, E>) -> E {
    match result {
        Ok(_) => panic!("expected Err, received Ok"),
        Err(error) => error,
    }
}

fn profile() -> MomentNduProfileV1 {
    required_ok(MomentNduProfileV1::new_monotone_range_v2(
        MomentNduParametersV1 {
            delta: 1.0,
            rho: 0.02,
            lambda: 0.005,
            beta: 0.1,
            bound: 4.0,
            reward_bound: 0.02,
        },
    ))
}
fn reference(p: &MomentNduProfileV1, next: [f64; 2], reward: [f64; 2]) -> ([f64; 2], u64) {
    let (control, _) = required_ok(WorkControlV1::new(30_000, 10_000_000));
    let mut completed = 0;
    let mut stats = NumericStats::default();
    let value = required_ok(
        original_numeric::Numeric {
            control: &control,
            completed: &mut completed,
            stats: &mut stats,
        }
        .backup(p, next, reward),
    );
    (value, completed)
}
fn one_backup_input() -> Vec<u8> {
    let p = profile().parameters;
    let words = [p.delta, p.rho, p.lambda, p.beta, p.bound, p.reward_bound]
        .map(|x| format!("{:016x}", x.to_bits()))
        .join("\t");
    let zero = "0".repeat(64);
    format!("HEPTA_PROGRESS_TAIL_NDU_V1\nBIND\t{zero}\t{zero}\t{zero}\t{zero}\nPROFILE\t{words}\nGRAPH\t2\t2\t1\t0\t10000000000\nNODE\t0\t0\t0\nTAIL\t0\t-10000000000\t0\nNODE\t1\t1\t0\nTERMINAL\t1\t-10000000000\n").into_bytes()
}

#[test]
fn entire_rhs_interval_and_negative_curvature_are_enclosed() {
    let p = profile();
    let (control, _) = required_ok(WorkControlV1::new(30_000, 10_000_000));
    let mut count = 0;
    let mut ns = NumericStats::default();
    let mut ts = TableStats::default();
    let old = original_numeric::Numeric {
        control: &control,
        completed: &mut count,
        stats: &mut ns,
    };
    let mut engine = required_ok(table_numeric::Numeric::new(old, &mut ts, &p, 2.0, 0.02, 39));
    let next = [-1.003, -0.997];
    let reward = [-0.001, -0.0005];
    let result = required_ok(engine.backup(&p, next, reward));
    assert_eq!(engine.table_stats.interpolated_backups, 1);
    let (lower, _) = reference(&p, [next[0], next[0]], [reward[0], reward[0]]);
    let (upper, _) = reference(&p, [next[1], next[1]], [reward[1], reward[1]]);
    assert!(lower[0] >= -2.0 && upper[1] <= 0.0); // Here the entire g(I) is in the graph box.
    assert!(result[0] <= lower[0] && result[1] >= upper[1]);
    let h = 1.0 / 64.0;
    let y0 = reference(&p, [-1.5, -1.5], [0.0, 0.0]).0;
    let y1 = reference(&p, [-1.5 + h, -1.5 + h], [0.0, 0.0]).0;
    let y2 = reference(&p, [-1.5 + 2.0 * h, -1.5 + 2.0 * h], [0.0, 0.0]).0;
    let second_upper = ((y2[1] + y0[1]).next_up() - (2.0 * y1[0]).next_down()).next_up();
    assert!(second_upper < 0.0); // The fixture really has negative interpolation coefficients.
    for x in [-2.0, -2.0 + h, -h, 0.0] {
        let vertex = required_ok(engine.backup(&p, [x, x], [0.0, 0.0]));
        let enclosed = reference(&p, [x, x], [0.0, 0.0]).0;
        assert!(vertex[0] <= enclosed[0] && vertex[1] >= enclosed[1]);
    }
}

#[test]
fn wide_interval_fallback_is_charged_in_the_same_counter() {
    let p = profile();
    let (control, _) = required_ok(WorkControlV1::new(30_000, 10_000_000));
    let mut count = 0;
    let mut ns = NumericStats::default();
    let mut ts = TableStats::default();
    let old = original_numeric::Numeric {
        control: &control,
        completed: &mut count,
        stats: &mut ns,
    };
    let mut engine = required_ok(table_numeric::Numeric::new(old, &mut ts, &p, 2.0, 0.02, 39));
    let before = *engine.original.completed;
    let result = required_ok(engine.backup(&p, [-1.5, -0.5], [0.0, 0.0]));
    let used = *engine.original.completed - before;
    let (old_value, old_used) = reference(&p, [-1.5, -0.5], [0.0, 0.0]);
    assert_eq!(result, old_value);
    assert_eq!(engine.table_stats.window_rejections, 1);
    assert_eq!(engine.table_stats.fallback_backups, 1);
    assert!(used > old_used); // Failed table lookup and validation are not refunded.
}

#[test]
fn a_new_invocation_pays_cold_construction_again() {
    let p = profile();
    let mut observations = Vec::new();
    for _ in 0..2 {
        let (control, _) = required_ok(WorkControlV1::new(30_000, 10_000_000));
        let mut count = 0;
        let mut ns = NumericStats::default();
        let mut ts = TableStats::default();
        let old = original_numeric::Numeric {
            control: &control,
            completed: &mut count,
            stats: &mut ns,
        };
        let mut engine = required_ok(table_numeric::Numeric::new(old, &mut ts, &p, 2.0, 0.02, 39));
        assert!(engine.table_stats.cold_grid_roots > 0);
        let cold = *engine.original.completed;
        let grid = engine.table_stats.cold_grid_roots;
        required_ok(engine.backup(&p, [-1.0, -1.0], [0.0, 0.0]));
        required_ok(engine.backup(&p, [-0.7, -0.7], [0.0, 0.0]));
        assert_eq!(engine.table_stats.cold_grid_roots, grid);
        assert_eq!(engine.table_stats.interpolated_backups, 2);
        observations.push((cold, grid, *engine.original.completed));
    }
    assert_eq!(observations[0], observations[1]);
    assert!(observations[0].0 > observations[0].1);
}

#[test]
fn cold_budget_failure_keeps_attempts_and_no_completed_setup() {
    let (control, _) = required_ok(WorkControlV1::new(30_000, 500));
    let error = required_error(solve_progress_tail_table_ndu_tsv_controlled_v1(
        &one_backup_input(),
        &control,
    ));
    assert!(matches!(
        error.kind,
        ErrorKind::Backup(MomentNduError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        ))
    ));
    assert_eq!(error.completed_operations, 501);
    assert!(error.table_stats.cold_setup_started_at.is_some());
    assert_eq!(error.table_stats.cold_setup_operations, None);
    assert!(error.table_stats.cold_grid_roots > 0);
}

#[test]
fn cancellation_precedes_input_parsing_without_a_partial_plan() {
    let (control, cancel) = required_ok(WorkControlV1::new(30_000, 10_000_000));
    cancel.cancel();
    let error = required_error(solve_progress_tail_table_ndu_tsv_controlled_v1(
        b"", &control,
    ));
    assert!(matches!(
        error.kind,
        ErrorKind::Backup(MomentNduError::WorkControl(WorkControlError::Cancelled))
    ));
    assert_eq!(error.completed_operations, 1);
    assert_eq!(error.table_stats.cold_setup_started_at, None);
    assert_eq!(error.table_stats.cold_setup_operations, None);
}

#[test]
fn graph_box_clip_does_not_enclose_impossible_cartesian_extremes() {
    let p = profile();
    let (control, _) = required_ok(WorkControlV1::new(30_000, 10_000_000));
    let mut count = 0;
    let mut ns = NumericStats::default();
    let mut ts = TableStats::default();
    let old = original_numeric::Numeric {
        control: &control,
        completed: &mut count,
        stats: &mut ns,
    };
    let mut engine = required_ok(table_numeric::Numeric::new(old, &mut ts, &p, 0.5, 0.0, 1));
    // This private arithmetic fixture represents the graph point -0.1; -4 is
    // only an impossible extreme of its deliberately loose Cartesian box.
    let result = required_ok(engine.backup(&p, [-4.0, -0.1], [0.0, 0.0]));
    let impossible = reference(&p, [-4.0, -4.0], [0.0, 0.0]).0;
    let actual = reference(&p, [-0.1, -0.1], [0.0, 0.0]).0;
    assert!(impossible[1] < -0.5);
    assert_eq!(result[0], -0.5);
    assert!(result[0] <= actual[0] && result[1] >= actual[1]);
}
