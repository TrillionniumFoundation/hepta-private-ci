use pretty_assertions::assert_eq;

use super::super::tests::digest;
use super::super::tests::fixture_record;
use super::tests::completed;
use super::tests::one;
use super::tests::source;
use super::*;
use codex_hepta_types::FixedQ32;

const Q: i64 = 1_i64 << 32;

#[test]
fn cohort_coordinate_survival_zero_hazard_tick_is_not_removed_or_duplicated() {
    let input = source(
        vec![
            fixture_record("fast", 1, "fast", "public", 0, "hidden-a", 0),
            fixture_record("slow", 3, "slow", "public", 0, "hidden-b", 0),
        ],
        0,
    );
    let (_, mut episode) = completed(&input, &[-Q, -3 * Q], 0, 1_000_000);
    episode.continuous_coordinate_pullback().unwrap();
    let progress = episode.coordinate_credit_progress();
    assert_eq!(
        progress
            .local_attempts()
            .iter()
            .map(|r| r.stage())
            .collect::<Vec<_>>(),
        [
            CohortCreditStageV1::Waiting { age: 0 },
            CohortCreditStageV1::Waiting { age: 1 },
            CohortCreditStageV1::Waiting { age: 2 },
            CohortCreditStageV1::Post { program: 0 },
            CohortCreditStageV1::Post { program: 1 },
        ]
    );
    assert_eq!(progress.logical_numeric_calls(), (5, 4, 2));
    let first_mean = progress.local_attempts()[0].mean_credit().unwrap();
    for original_edge in &progress.edge_attempts()[..2] {
        assert_eq!(original_edge.exact_count_ratio(), (1, 2));
        let contribution = original_edge.contribution().unwrap();
        assert_eq!(
            contribution.lower_raw(),
            first_mean.lower_raw().div_euclid(2)
        );
        assert_eq!(
            contribution.upper_raw(),
            -(-first_mean.upper_raw()).div_euclid(2)
        );
    }
    assert_eq!(
        progress.local_attempts()[1].incoming(),
        progress.edge_attempts()[0].after().unwrap()
    );
    assert_eq!(
        progress.local_attempts()[3].incoming(),
        progress.edge_attempts()[1].after().unwrap()
    );
    let edge = progress
        .edge_attempts()
        .iter()
        .find(|e| e.age_and_ordinal() == (1, 0))
        .unwrap();
    assert_eq!(edge.target(), CohortCreditStageV1::Waiting { age: 2 });
    assert_eq!(edge.exact_count_ratio(), (1, 1));
    assert_eq!(edge.contribution(), Some(edge.mean_credit()));
    assert_eq!(edge.public_boundary(), (2, FixedQ32::from_raw(0)));
}

#[test]
fn cohort_coordinate_hidden_rows_remain_one_public_program_with_equal_unit_credits() {
    let input = source(
        vec![
            fixture_record("a", 1, "same", "public", 0, "hidden-a", -Q),
            fixture_record("b", 1, "same", "public", 0, "hidden-b", Q),
        ],
        0,
    );
    let (_, mut episode) = completed(&input, &[-Q, -3 * Q], 1, 1_000_000);
    episode.continuous_coordinate_pullback().unwrap();
    let progress = episode.coordinate_credit_progress();
    assert_eq!(progress.receipt().unwrap().row_counts(), (2, 1, 1, 1));
    let rows = progress.terminal_attempts();
    assert_ne!(rows[0].evidence(), rows[1].evidence());
    assert_ne!(rows[0].original_terminal().0, rows[1].original_terminal().0);
    assert_eq!(rows[0].row_and_program().1, 0);
    assert_eq!(rows[1].row_and_program().1, 0);
    assert_eq!(rows[0].exact_unit_ratio(), (1, 2));
    assert_eq!(rows[0].gross_credit(), rows[1].gross_credit());
}

#[test]
fn cohort_coordinate_mass_65_uses_exact_count_ratio_not_a_probability_tick() {
    let records = (0..65)
        .map(|i| fixture_record(&format!("row-{i}"), 1, "same", "public", 0, "private", 0))
        .collect();
    let input = source(records, 0);
    let mut gross = vec![-Q; 65];
    gross[0] += 1;
    let (_, mut episode) = completed(&input, &gross, 0, 10_000_000);
    let arithmetic = episode.valuation_progress().done_attempts()[0]
        .arithmetic()
        .unwrap();
    assert_eq!(arithmetic.sample_count, 65);
    assert_eq!(arithmetic.mean_rounding_extra_raw_numerator, 65);
    episode.continuous_coordinate_pullback().unwrap();
    let row = &episode.coordinate_credit_progress().terminal_attempts()[0];
    let mean = row.mean_credit();
    let got = row.gross_credit().unwrap();
    assert_eq!(row.exact_unit_ratio(), (1, 65));
    assert_eq!(got.lower_raw(), mean.lower_raw().div_euclid(65));
    assert_eq!(got.upper_raw(), -(-mean.upper_raw()).div_euclid(65));
    assert_eq!(
        episode.valuation_progress().done_attempts()[0].arithmetic(),
        Some(arithmetic)
    );
}

#[test]
fn cohort_coordinate_retention_counts_all_arrays_rows_and_identity_once() {
    let (_, mut episode) = completed(&one(), &[-Q], 0, 1_000_000);
    let retained = episode.retained_source_references();
    episode.continuous_coordinate_pullback().unwrap();
    // N + 2K + 4G + A + binding = 1 + 2 + 4 + 1 + 1.
    assert_eq!(episode.retained_source_references(), retained + 9);
    let receipt = episode.coordinate_credit_progress().receipt().unwrap();
    assert_eq!(receipt.binding().units(), digest("clock-cost-units"));
    assert_eq!(
        receipt.scope(),
        CohortCoordinateScopeV1::FixedUnitRowsFixedPublicPartitionSmoothRiccati
    );
    assert_eq!(episode.first_error(), None);
}

#[test]
fn cohort_coordinate_full_clock_eleven_is_not_silently_restricted_to_nine() {
    let input = source(
        vec![fixture_record(
            "late", 11, "done", "public", 0, "private", 0,
        )],
        0,
    );
    let (_, mut episode) = completed(&input, &[-Q], 0, 1_000_000);
    episode.continuous_coordinate_pullback().unwrap();
    let progress = episode.coordinate_credit_progress();
    assert_eq!(progress.receipt().unwrap().row_counts(), (1, 1, 11, 11));
    assert_eq!(progress.logical_numeric_calls(), (12, 11, 1));
    assert_eq!(
        progress.local_attempts()[10].stage(),
        CohortCreditStageV1::Waiting { age: 10 }
    );
    assert_eq!(
        progress.local_attempts()[11].stage(),
        CohortCreditStageV1::Post { program: 0 }
    );
}
