use super::*;
use crate::research_count_confidence::ResearchCountConfidenceKindV1 as Kind;

fn ok<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value { Ok(value) => value, Err(error) => panic!("unexpected rejection: {error:?}") }
}

fn scope() -> ResearchDriftScopeV1 {
    ResearchDriftScopeV1 {
        task: [1, 2, 3, 4], row_schema: [5, 6, 7, 8],
        outcome_and_score: [9, 10, 11, 12], sampling_contract: [13, 14, 15, 16],
    }
}

fn spec(id: u64, outcomes: u8, bits: u8) -> ResearchDriftRowSpecV1 {
    ResearchDriftRowSpecV1 { row_id: id, outcomes, failure_bits: bits }
}

// Private test-only seeding. This is not a public restoration or observation API.
// Fixed seeds obey counts sum=N and 0<=units<=NQ; they are synthetic math fixtures.
fn seeded(rows: &[(u64, u8, u64, u64)], radius_bits: u8) -> ResearchDriftLedgerV1 {
    let specs: Vec<_> = rows.iter().map(|(id, width, _, _)| spec(*id, *width, 8)).collect();
    let created = ok(research_drift_ledger_new_v1(scope(), 7, radius_bits, 1, &specs));
    assert_eq!(created.work.failure_allocation_calls, 1);
    assert_eq!(created.work.time_uniform_calls, 0);
    let mut ledger = created.ledger;
    for (row, (_, _, n, u)) in ledger.rows.iter_mut().zip(rows) {
        row.counts[0] = *n as u32;
        row.samples = *n;
        row.units = *u;
    }
    ledger
}

fn bounds(ledger: &ResearchDriftLedgerV1, numerator: Option<u64>) -> Vec<ResearchDriftBoundV1> {
    ledger.rows.iter().map(|row| ResearchDriftBoundV1 {
        row_id: row.spec.row_id, radius_bits: ledger.radius_bits, numerator,
    }).collect()
}

fn visit(ledger: &ResearchDriftLedgerV1, row_id: u64) -> ResearchDriftVisitV1 {
    ResearchDriftVisitV1 { row_id, outcome_index: 0, generated_under: ledger.binding }
}

fn query(ledger: &ResearchDriftLedgerV1, row_id: u64, candidate: Option<u64>, proxy: Option<u64>)
    -> Result<ResearchDriftRadiusV1, ResearchDriftErrorV1>
{
    research_drift_radius_v1(ledger, ledger.binding, row_id, ResearchDriftComparisonV1 {
        radius_bits: ledger.radius_bits, candidate, proxy,
    })
}

#[test]
fn paper_update_uses_new_count() {
    let old = seeded(&[(10, 2, 10, 16)], 3);
    let saved = old.clone();
    let step = ok(research_drift_advance_v1(&old, old.binding, Some(visit(&old, 10)),
                                           &bounds(&old, Some(1))));
    assert_eq!((step.ledger.rows[0].samples, step.ledger.rows[0].units), (11, 27));
    assert_eq!(step.ledger.rows[0].counts(), &[11, 0]);
    assert_eq!(step.ledger.binding.revision, 1);
    assert_eq!(step.unknown_rows_mask, 0);
    let result = ok(query(&step.ledger, 10, Some(0), Some(0)));
    assert_eq!(result.ledger_ratio_denominator, Some(88));
    assert_eq!(result.drift_ceiling_units, 3);
    assert_eq!(result.statistic.bound.numerator, 7);
    assert_eq!((result.numerator, result.denominator), (8, 8));
    assert_eq!(result.work.time_uniform_calls, 1);
    assert_eq!(result.physical_cost_ticks, None);
    assert_eq!(result.execution_authority, ResearchDriftAuthorityV1::DenyAll);
    assert_eq!(old, saved);
}

#[test]
fn saturated_ledger_dilutes_with_new_zero_drift_samples() {
    let old = seeded(&[(10, 2, 10, 80)], 3);
    let first = ok(research_drift_advance_v1(&old, old.binding, Some(visit(&old, 10)),
                                            &bounds(&old, Some(0)))).ledger;
    let a = ok(query(&first, 10, Some(0), Some(0)));
    assert_eq!((a.ledger_units, a.ledger_ratio_denominator), (80, Some(88)));
    assert_eq!(a.drift_ceiling_units, 8);
    let second = ok(research_drift_advance_v1(&first, first.binding, Some(visit(&first, 10)),
                                             &bounds(&first, Some(0)))).ledger;
    let b = ok(query(&second, 10, Some(0), Some(0)));
    assert_eq!((b.ledger_units, b.ledger_ratio_denominator), (80, Some(96)));
    assert_eq!(b.drift_ceiling_units, 7);
}

#[test]
fn unvisited_rows_are_updated_in_the_same_inventory() {
    let old = seeded(&[(10, 2, 3, 0), (20, 2, 5, 0)], 3);
    let mut drifts = bounds(&old, Some(0));
    drifts[1].numerator = Some(2);
    let next = ok(research_drift_advance_v1(&old, old.binding, Some(visit(&old, 10)),
                                           &drifts)).ledger;
    assert_eq!((next.rows[0].samples, next.rows[0].units), (4, 0));
    assert_eq!((next.rows[1].samples, next.rows[1].units), (5, 10));
    assert_eq!(next.rows[1].counts(), &[5, 0]);
    let radius = ok(query(&next, 20, Some(0), Some(0)));
    assert_eq!((radius.ledger_ratio_denominator, radius.drift_ceiling_units), (Some(40), 2));
}

#[test]
fn unknown_drift_is_charged_and_not_silently_zeroed() {
    let old = seeded(&[(10, 2, 5, 1)], 3);
    let unknown = ok(research_drift_advance_v1(&old, old.binding, None, &bounds(&old, None)));
    assert_eq!(unknown.unknown_rows_mask, 1);
    assert_eq!(unknown.ledger.rows[0].units, 40);
    let radius = ok(query(&unknown.ledger, 10, None, Some(0)));
    assert!(radius.unknown_candidate);
    assert_eq!((radius.numerator, radius.denominator), (8, 8));
    let zero = ok(research_drift_advance_v1(&old, old.binding, None, &bounds(&old, Some(0))));
    assert_eq!((zero.unknown_rows_mask, zero.ledger.rows[0].units), (0, 1));
    assert_eq!(old.rows[0].units, 1);
}

#[test]
fn zero_samples_and_singletons_are_distinct() {
    let old = seeded(&[(10, 2, 0, 0), (20, 1, 0, 0)], 3);
    let next = ok(research_drift_advance_v1(&old, old.binding, None, &bounds(&old, None)));
    assert_eq!(next.unknown_rows_mask, 3);
    let multi = ok(query(&next.ledger, 10, None, None));
    assert_eq!((multi.numerator, multi.denominator), (8, 8));
    assert_eq!(multi.kind, ResearchDriftRadiusKindV1::NoSamples);
    assert_eq!(multi.statistic.bound.kind, Kind::NoSamples);
    assert_eq!(multi.ledger_ratio_denominator, None);
    let single = ok(query(&next.ledger, 20, None, None));
    assert_eq!(single.numerator, 0);
    assert_eq!(single.kind, ResearchDriftRadiusKindV1::Singleton);
    assert_eq!(single.statistic.bound.kind, Kind::Singleton);
    assert_eq!(single.ledger_ratio_denominator, None);
}

#[test]
fn denominators_and_oversized_bounds_are_rejected_before_statistics() {
    use ResearchDriftErrorV1 as Error;
    let old = seeded(&[(10, 2, 0, 0)], 3);
    let mut drifts = bounds(&old, Some(0));
    drifts[0].radius_bits = 2;
    assert_eq!(research_drift_advance_v1(&old, old.binding, None, &drifts),
               Err(Error::DriftDenominator));
    drifts[0].radius_bits = 3;
    drifts[0].numerator = Some(9);
    assert_eq!(research_drift_advance_v1(&old, old.binding, None, &drifts),
               Err(Error::DriftNumerator));
    assert_eq!(research_drift_radius_v1(&old, old.binding, 10, ResearchDriftComparisonV1 {
        radius_bits: 2, candidate: None, proxy: None,
    }), Err(Error::ComparisonDenominator));
    assert_eq!(query(&old, 10, Some(9), Some(0)), Err(Error::ComparisonNumerator));
}

#[test]
fn all_scope_and_version_words_are_bound() {
    use ResearchDriftErrorV1 as Error;
    let old = seeded(&[(10, 2, 0, 0)], 3);
    let saved = old.clone();
    let mut stale = old.binding;
    stale.epoch += 1;
    assert_eq!(research_drift_advance_v1(&old, stale, None, &bounds(&old, Some(0))),
               Err(Error::BindingMismatch));
    let mut wrong_scope = old.binding;
    wrong_scope.scope.outcome_and_score[3] += 1;
    assert_eq!(research_drift_advance_v1(&old, wrong_scope, None, &bounds(&old, Some(0))),
               Err(Error::BindingMismatch));
    let mut wrong_visit = visit(&old, 10);
    wrong_visit.generated_under.revision += 1;
    assert_eq!(research_drift_advance_v1(&old, old.binding, Some(wrong_visit),
                                        &bounds(&old, Some(0))), Err(Error::VisitBinding));
    assert_eq!(research_drift_radius_v1(&old, stale, 10, ResearchDriftComparisonV1 {
        radius_bits: 3, candidate: Some(0), proxy: Some(0),
    }), Err(Error::BindingMismatch));
    assert_eq!(old, saved);
}

#[test]
fn inventory_and_observation_admission_is_complete() {
    use ResearchDriftErrorV1 as Error;
    let old = seeded(&[(10, 2, 0, 0), (20, 2, 0, 0)], 3);
    let drifts = bounds(&old, Some(0));
    assert_eq!(research_drift_advance_v1(&old, old.binding, None, &drifts[..1]),
               Err(Error::DriftCoverage));
    let mut reordered = drifts.clone();
    reordered.reverse();
    assert_eq!(research_drift_advance_v1(&old, old.binding, None, &reordered),
               Err(Error::DriftCoverage));
    let mut duplicated = drifts.clone();
    duplicated[1].row_id = 10;
    assert_eq!(research_drift_advance_v1(&old, old.binding, None, &duplicated),
               Err(Error::DriftCoverage));
    assert_eq!(research_drift_advance_v1(&old, old.binding, Some(visit(&old, 99)), &drifts),
               Err(Error::VisitRow));
    let mut bad_outcome = visit(&old, 10);
    bad_outcome.outcome_index = 2;
    assert_eq!(research_drift_advance_v1(&old, old.binding, Some(bad_outcome), &drifts),
               Err(Error::VisitOutcome));
}

#[test]
fn initial_domain_and_failure_budget_are_fixed() {
    use ResearchDriftErrorV1 as Error;
    let new = |bits, total, specs: &[ResearchDriftRowSpecV1]|
        research_drift_ledger_new_v1(scope(), 7, bits, total, specs);
    assert_eq!(new(3, 1, &[]), Err(Error::RowCount));
    let too_many: Vec<_> = (1..=65).map(|id| spec(id, 2, 8)).collect();
    assert_eq!(new(3, 1, &too_many), Err(Error::RowCount));
    assert_eq!(new(3, 1, &[spec(10, 0, 8)]), Err(Error::OutcomeWidth));
    assert_eq!(new(3, 1, &[spec(10, 17, 8)]), Err(Error::OutcomeWidth));
    assert_eq!(new(21, 1, &[spec(10, 2, 8)]), Err(Error::RadiusBits));
    assert_eq!(new(3, 1, &[spec(10, 2, 8), spec(10, 2, 8)]), Err(Error::RowOrder));
    assert_eq!(new(3, 63, &[spec(10, 2, 1), spec(20, 2, 64)]),
               Err(Error::Confidence(ResearchCountConfidenceErrorV1::FailureBits)));
    assert_eq!(new(3, 1, &[spec(10, 2, 1), spec(20, 2, 1)]), Err(Error::BudgetExceeded));
}

#[test]
fn candidate_and_proxy_terms_are_temporary() {
    let old = seeded(&[(10, 2, 1_000_000_000, 0)], 20);
    let saved = old.clone();
    let priced = ok(query(&old, 10, Some(1), Some(2)));
    assert_eq!(priced.statistic.bound.numerator, 120);
    assert_eq!(priced.numerator, 123);
    let current = ok(query(&old, 10, Some(0), Some(0)));
    assert_eq!(current.numerator, 120);
    let unknown = ok(query(&old, 10, None, Some(0)));
    assert_eq!(unknown.numerator, 1 << 20);
    assert_eq!(old, saved);
}

#[test]
fn maximum_inventory_and_integer_endpoints_remain_bounded() {
    let q = 1_u64 << 20;
    let seeds: Vec<_> = (1..=64).map(|id| (id, 16, 1_000_000_000, 1_000_000_000 * q)).collect();
    let old = seeded(&seeds, 20);
    let next = ok(research_drift_advance_v1(&old, old.binding, None, &bounds(&old, None)));
    assert_eq!(next.unknown_rows_mask, u64::MAX);
    assert!(next.ledger.rows.iter().all(|row| row.units == 1_000_000_000 * q));
    let radius = ok(query(&next.ledger, 64, Some(0), Some(0)));
    assert_eq!(radius.statistic.bound.numerator, 156);
    assert_eq!((radius.numerator, radius.denominator), (q, q));
    assert_eq!(research_drift_advance_v1(&old, old.binding, Some(visit(&old, 1)),
                                        &bounds(&old, Some(0))), Err(ResearchDriftErrorV1::SampleCap));
}

#[test]
fn radius_bit_zero_budget_boundary_and_revision_end() {
    let created = ok(research_drift_ledger_new_v1(
        scope(), 7, 0, 1, &[spec(10, 2, 2), spec(20, 2, 2)],
    ));
    assert_eq!(created.ledger.total_failure_bits(), 1);
    assert!(created.ledger.rows().iter().all(|row| row.counts() == [0, 0]));
    let old = created.ledger;
    let next = ok(research_drift_advance_v1(&old, old.binding, Some(visit(&old, 10)),
                                           &bounds(&old, Some(1)))).ledger;
    let radius = ok(query(&next, 10, Some(0), Some(0)));
    assert_eq!((radius.numerator, radius.denominator, radius.drift_ceiling_units), (1, 1, 1));
    // Test-only simulation of a reachable terminal revision; no restore API.
    let mut terminal_revision = next;
    terminal_revision.binding.revision = u64::MAX;
    assert_eq!(research_drift_advance_v1(
        &terminal_revision, terminal_revision.binding, None, &bounds(&terminal_revision, Some(0)),
    ), Err(ResearchDriftErrorV1::RevisionExhausted));
}
