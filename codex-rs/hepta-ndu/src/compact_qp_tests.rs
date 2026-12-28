use codex_hepta_bellman_operator::WorkControlV1;
use pretty_assertions::assert_eq;

use super::*;

pub(super) fn account() -> EpisodeWorkAccountV1 {
    let (control, _) = WorkControlV1::new(10_000, 200_000_000).unwrap();
    EpisodeWorkAccountV1::new(control)
}
pub(super) fn fraction(numerator: i128, denominator: i128) -> CompactQpFractionInputV1 {
    CompactQpFractionInputV1 {
        numerator,
        denominator,
    }
}
fn integer(value: i128) -> CompactQpFractionInputV1 {
    CompactQpFractionInputV1::integer(value)
}
fn blank(n: u8, m: u8) -> CompactQpInputV1 {
    CompactQpInputV1 {
        variables: n,
        constraints: m,
        linear: [CompactQpFractionInputV1::ZERO; 4],
        curvature: [[CompactQpFractionInputV1::ZERO; 4]; 4],
        normals: [[CompactQpFractionInputV1::ZERO; 4]; 7],
        bounds: [CompactQpFractionInputV1::ZERO; 7],
        feasible: [CompactQpFractionInputV1::ZERO; 4],
        box_evidence: Some(CompactQpBoxEvidenceV1 {
            lower: [CompactQpFractionInputV1::ZERO; 4],
            upper: [CompactQpFractionInputV1::ZERO; 4],
            lower_combinations: [[CompactQpFractionInputV1::ZERO; 7]; 4],
            upper_combinations: [[CompactQpFractionInputV1::ZERO; 7]; 4],
        }),
    }
}
pub(super) fn interval(
    linear: CompactQpFractionInputV1,
    curvature: CompactQpFractionInputV1,
    upper: i128,
) -> CompactQpInputV1 {
    let mut input = blank(1, 2);
    input.linear[0] = linear;
    input.curvature[0][0] = curvature;
    input.normals[0][0] = CompactQpFractionInputV1::integer(-1);
    input.normals[1][0] = CompactQpFractionInputV1::integer(1);
    input.bounds[1] = CompactQpFractionInputV1::integer(upper);
    let evidence = input.box_evidence.as_mut().unwrap();
    evidence.upper[0] = CompactQpFractionInputV1::integer(upper);
    evidence.lower_combinations[0][0] = CompactQpFractionInputV1::integer(1);
    evidence.upper_combinations[0][1] = CompactQpFractionInputV1::integer(1);
    input
}
fn simplex() -> CompactQpInputV1 {
    let mut input = blank(4, 5);
    for i in 0..4 {
        input.normals[i][i] = integer(-1);
        input.normals[4][i] = integer(1);
    }
    input.bounds[4] = integer(1);
    let evidence = input.box_evidence.as_mut().unwrap();
    for i in 0..4 {
        evidence.upper[i] = integer(1);
        evidence.lower_combinations[i][i] = integer(1);
        evidence.upper_combinations[i][4] = integer(1);
        for j in 0..4 {
            if j != i {
                evidence.upper_combinations[i][j] = integer(1);
            }
        }
    }
    input
}
pub(super) fn pair(value: Rat) -> (i128, i128) {
    (value.numerator(), value.denominator())
}
fn counts(progress: &CompactQpProgressV1) -> (u16, u16, u16, u16, u16, usize, usize) {
    let m = progress.metrics();
    (
        m.subset_requests,
        m.rank_requests,
        m.kkt_requests,
        m.singular_returns,
        m.unique_returns,
        progress
            .subsets()
            .filter(|r| r.disposition() == CompactQpSubsetDispositionV1::Accepted)
            .count(),
        progress
            .subsets()
            .filter(|r| r.disposition() == CompactQpSubsetDispositionV1::DependentNormals)
            .count(),
    )
}
fn completed(progress: &CompactQpProgressV1, expected: (i128, i128)) {
    assert!(progress.complete());
    assert!(!progress.in_flight());
    assert_eq!(progress.first_error(), None);
    assert_eq!(progress.stage(), CompactQpStageV1::Complete);
    assert_eq!(pair(progress.incumbent().unwrap().value()), expected);
    assert_eq!(pair(progress.upper().unwrap()), expected);
}

/// Constants and multiplicities come from the independent four-case hand
/// analysis in ff2d4c82, not from a second invocation of this solver.
#[test]
fn flat_simplex_keeps_initial_tie_and_all_zero_multiplier_extensions() {
    let account = account();
    let mut attempt = EpisodeCompactQpV1::new(&account).unwrap();
    let progress = attempt.solve(&simplex()).unwrap();
    completed(progress, (0, 1));
    assert_eq!(counts(progress), (31, 31, 31, 26, 5, 5, 0));
    assert_eq!(progress.incumbent().unwrap().subset_mask(), None);
    assert_eq!(progress.incumbent().unwrap().point().map(pair), [(0, 1); 4]);
    assert_eq!(pair(progress.coarse_upper().unwrap()), (0, 1));
    let vertex = progress.subsets().find(|r| r.mask() == 15).unwrap();
    assert_eq!(vertex.kkt_dimension(), 8);
    assert_eq!(vertex.multipliers().unwrap().map(pair), [(0, 1); 7]);
    assert_eq!(
        account.snapshot().spent_units,
        progress.metrics().charged_work_units
    );
}

#[test]
fn nonconcave_stationary_minimum_is_compared_by_true_value() {
    let input = interval(integer(-1), integer(-2), 1);
    let mut attempt = EpisodeCompactQpV1::new(&account()).unwrap();
    let progress = attempt.solve(&input).unwrap();
    completed(progress, (0, 1));
    assert_eq!(counts(progress), (3, 3, 3, 0, 3, 3, 0));
    assert_eq!(progress.incumbent().unwrap().subset_mask(), None);
    assert_eq!(pair(progress.coarse_upper().unwrap()), (2, 1));
    let stationary = progress.subsets().find(|r| r.mask() == 0).unwrap();
    assert_eq!(
        stationary.disposition(),
        CompactQpSubsetDispositionV1::Accepted
    );
    assert_eq!(pair(stationary.point().unwrap()[0]), (1, 2));
    assert_eq!(pair(stationary.value().unwrap()), (-1, 4));
}

#[test]
fn lower_dimensional_domain_retains_dependent_and_singular_records() {
    let mut input = blank(2, 4);
    input.linear[1] = integer(1);
    input.curvature[1][1] = integer(2);
    for i in 0..2 {
        input.normals[i][i] = integer(-1);
        input.normals[i + 2][i] = integer(1);
        let evidence = input.box_evidence.as_mut().unwrap();
        evidence.lower_combinations[i][i] = integer(1);
        evidence.upper_combinations[i][i + 2] = integer(1);
    }
    input.bounds[3] = integer(1);
    input.box_evidence.as_mut().unwrap().upper[1] = integer(1);
    let mut attempt = EpisodeCompactQpV1::new(&account()).unwrap();
    let progress = attempt.solve(&input).unwrap();
    completed(progress, (1, 4));
    assert_eq!(counts(progress), (11, 11, 9, 3, 6, 2, 2));
    assert_eq!(
        progress.incumbent().unwrap().point().map(pair),
        [(0, 1), (1, 2), (0, 1), (0, 1)]
    );
    assert_eq!(progress.incumbent().unwrap().subset_mask(), Some(1));
    assert_eq!(pair(progress.coarse_upper().unwrap()), (2, 1));
}

#[test]
fn four_output_indefinite_case_has_distinct_feasible_kkt_values() {
    let mut input = simplex();
    input.linear[0] = integer(-1);
    input.linear[1] = integer(1);
    for i in 0..4 {
        input.curvature[i][i] = integer(if i == 0 { -2 } else { 2 });
    }
    let mut attempt = EpisodeCompactQpV1::new(&account()).unwrap();
    let progress = attempt.solve(&input).unwrap();
    completed(progress, (1, 4));
    assert_eq!(counts(progress), (31, 31, 31, 3, 28, 12, 0));
    assert_eq!(
        progress.incumbent().unwrap().point().map(pair),
        [(0, 1), (1, 2), (0, 1), (0, 1)]
    );
    assert_eq!(progress.incumbent().unwrap().subset_mask(), Some(1));
    assert_eq!(pair(progress.coarse_upper().unwrap()), (6, 1));
    let interior = progress.subsets().find(|r| r.mask() == 0).unwrap();
    assert_eq!(pair(interior.value().unwrap()), (0, 1));
    let global_count = progress
        .subsets()
        .filter(|r| r.value().map(pair) == Some((1, 4)))
        .count();
    assert_eq!(global_count, 4);
    let extended = progress.subsets().find(|r| r.mask() == 13).unwrap();
    assert_eq!(
        extended.disposition(),
        CompactQpSubsetDispositionV1::Accepted
    );
    assert_eq!(
        extended.multipliers().unwrap().map(pair),
        [(1, 1), (0, 1), (0, 1), (0, 1), (0, 1), (0, 1), (0, 1)]
    );
}

#[test]
fn full_four_by_seven_domain_completes_all_ninety_nine_subsets() {
    // Alternating rows of v(t)=(1,t,t^2,t^3), t=-3,...,3.
    // The positive sixth-difference weights (1,6,15,20,15,6,1)
    // annihilate every column, and the first four rows have full rank.
    let mut input = blank(4, 7);
    input.normals = [
        [1, -3, 9, -27],
        [-1, 2, -4, 8],
        [1, -1, 1, -1],
        [-1, 0, 0, 0],
        [1, 1, 1, 1],
        [-1, -2, -4, -8],
        [1, 3, 9, 27],
    ]
    .map(|row| row.map(integer));
    for i in 0..4 {
        input.curvature[i][i] = integer(1);
    }
    let negative_axes = [
        [(0, 1), (0, 1), (0, 1), (1, 1), (0, 1), (0, 1), (0, 1)],
        [(1, 3), (3, 2), (3, 1), (11, 6), (0, 1), (0, 1), (0, 1)],
        [(1, 2), (2, 1), (5, 2), (1, 1), (0, 1), (0, 1), (0, 1)],
        [(1, 6), (1, 2), (1, 2), (1, 6), (0, 1), (0, 1), (0, 1)],
    ];
    let positive_axes = [
        [(1, 1), (6, 1), (15, 1), (19, 1), (15, 1), (6, 1), (1, 1)],
        [(2, 3), (9, 2), (12, 1), (109, 6), (15, 1), (6, 1), (1, 1)],
        [(1, 2), (4, 1), (25, 2), (19, 1), (15, 1), (6, 1), (1, 1)],
        [(5, 6), (11, 2), (29, 2), (119, 6), (15, 1), (6, 1), (1, 1)],
    ];
    let evidence = input.box_evidence.as_mut().unwrap();
    evidence.lower_combinations = negative_axes.map(|row| row.map(|(n, d)| fraction(n, d)));
    evidence.upper_combinations = positive_axes.map(|row| row.map(|(n, d)| fraction(n, d)));
    let account = account();
    let mut attempt = EpisodeCompactQpV1::new(&account).unwrap();
    let progress = attempt.solve(&input).unwrap();
    completed(progress, (0, 1));
    assert_eq!(counts(progress), (99, 99, 99, 0, 99, 99, 0));
    assert_eq!(progress.incumbent().unwrap().subset_mask(), None);
    assert_eq!(progress.incumbent().unwrap().point().map(pair), [(0, 1); 4]);
    for record in progress.subsets() {
        assert_eq!(record.point().unwrap().map(pair), [(0, 1); 4]);
        assert_eq!(record.multipliers().unwrap().map(pair), [(0, 1); 7]);
        assert_eq!(pair(record.value().unwrap()), (0, 1));
    }
    let metrics = progress.metrics();
    assert_eq!(metrics.rational_requests, 72_265);
    assert_eq!(metrics.rational_returns, 72_265);
    assert!(metrics.structure_units <= 863_772);
    assert!(metrics.rational_comparisons <= 6_275);
    assert!(metrics.gcd_steps <= 18_355_310);
    assert!(metrics.integer_operations <= 18_873_715);
    assert!(metrics.integer_comparisons <= 18_578_380);
    assert!(metrics.maximum_observed_magnitude_bits <= 109);
    assert!(metrics.maximum_preflight_magnitude_bits <= 109);
    assert_eq!(account.snapshot().spent_units, metrics.charged_work_units);
    println!("compact_qp_full_4x7 metrics={metrics:?}");
}
