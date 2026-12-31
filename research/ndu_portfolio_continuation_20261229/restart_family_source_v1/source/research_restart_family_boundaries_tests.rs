use super::*;
use ResearchRestartErrorV1 as Error;

#[test]
fn creation_rejects_invalid_reserves_before_sampling() {
    assert_eq!(research_restart_family_new_v1(config(3), &[]), Err(Error::RowCount));
    assert_eq!(research_restart_family_new_v1(config(3), &[SPECS[0]; 65]), Err(Error::RowCount));
    assert_eq!(research_restart_family_new_v1(config(21), &SPECS), Err(Error::RadiusBits));
    for outcomes in [0, 17] {
        let bad = ResearchRestartRowSpecV1 { outcomes, ..SPECS[0] };
        assert_eq!(research_restart_family_new_v1(config(3), &[bad]), Err(Error::OutcomeWidth));
    }
    assert_eq!(research_restart_family_new_v1(config(3), &[SPECS[1], SPECS[0]]), Err(Error::RowOrder));
    let bad = ResearchRestartRowSpecV1 { base_failure_bits: 0, ..SPECS[0] };
    assert_eq!(research_restart_family_new_v1(config(3), &[bad]), Err(Error::Confidence(ResearchCountConfidenceErrorV1::FailureBits)));
    let cfg = ResearchRestartConfigV1 { total_failure_bits: 0, ..config(3) };
    assert_eq!(research_restart_family_new_v1(cfg, &SPECS), Err(Error::Confidence(ResearchCountConfidenceErrorV1::FailureBits)));
    let over = [ResearchRestartRowSpecV1 { base_failure_bits: 1, ..SPECS[0] }, SPECS[1]];
    assert_eq!(research_restart_family_new_v1(config(3), &over), Err(Error::BudgetExceeded));
    let spent = ResearchRestartRowSpecV1 { outcomes: 1, base_failure_bits: 63, ..SPECS[0] };
    assert_eq!(research_restart_family_new_v1(config(3), &[spent]), Err(Error::BudgetExhausted));
}

#[test]
fn restart_requires_current_epoch_strict_time_and_order() {
    let empty = created();
    assert_eq!(research_restart_batch_v1(&empty, empty.binding, &[empty.rows[0].key()]), Err(Error::RestartClock));
    let old = ok(advance(&empty, ResearchRestartObservationV1::NoVisit, Some(0))).family;
    let first = old.rows[0].key(); let second = old.rows[1].key();
    assert_eq!(research_restart_batch_v1(&old, old.binding, &[]), Err(Error::RestartCount));
    assert_eq!(research_restart_batch_v1(&old, old.binding, &[first, first]), Err(Error::RestartOrder));
    assert_eq!(research_restart_batch_v1(&old, old.binding, &[second, first]), Err(Error::RestartOrder));
    assert_eq!(research_restart_batch_v1(&old, old.binding, &[ResearchRestartRowKeyV1 { row_id: 999, ..first }]), Err(Error::RestartRow));
    assert_eq!(research_restart_batch_v1(&old, old.binding, &[ResearchRestartRowKeyV1 { epoch_index: 1, ..first }]), Err(Error::EpochMismatch));
    let restarted = ok(research_restart_batch_v1(&old, old.binding, &[first])).family;
    assert_eq!(research_restart_batch_v1(&restarted, restarted.binding, &[restarted.rows[0].key()]), Err(Error::RestartClock));
}

#[test]
fn every_scope_component_and_version_is_checked() {
    let family = created();
    let mut wrong = [family.binding; 6];
    wrong[0].scope.task[3] += 1; wrong[1].scope.row_schema[2] += 1;
    wrong[2].scope.outcome_and_score[1] += 1; wrong[3].scope.sampling_contract[0] += 1;
    wrong[4].epoch += 1; wrong[5].revision += 1;
    for expected in wrong {
        assert_eq!(research_restart_advance_v1(&family, expected, ResearchRestartObservationV1::NoVisit, &bounds(&family, Some(0))), Err(Error::BindingMismatch));
        assert_eq!(research_restart_batch_v1(&family, expected, &[family.rows[0].key()]), Err(Error::BindingMismatch));
        assert_eq!(research_restart_radius_v1(&family, expected, family.rows[0].key(), ResearchDriftComparisonV1 {
            radius_bits: 3, candidate: Some(0), proxy: Some(0),
        }), Err(Error::BindingMismatch));
    }
}

#[test]
fn visit_and_full_drift_coverage_are_admitted_atomically() {
    let family = created(); let saved = family.clone();
    let original = visit(&family, /*index*/ 0);
    let mut bad = original; bad.generated_under.scope.task[0] = 0;
    assert_eq!(advance(&family, ResearchRestartObservationV1::Complete(bad), Some(0)), Err(Error::VisitBinding));
    let bad = ResearchRestartVisitV1 { generated_step: 0, ..original };
    assert_eq!(advance(&family, ResearchRestartObservationV1::Complete(bad), Some(0)), Err(Error::VisitStep));
    let bad = ResearchRestartVisitV1 { row: ResearchRestartRowKeyV1 { row_id: 999, ..original.row }, ..original };
    assert_eq!(advance(&family, ResearchRestartObservationV1::Complete(bad), Some(0)), Err(Error::VisitRow));
    let bad = ResearchRestartVisitV1 { row: ResearchRestartRowKeyV1 { epoch_index: 1, ..original.row }, ..original };
    assert_eq!(advance(&family, ResearchRestartObservationV1::Complete(bad), Some(0)), Err(Error::EpochMismatch));
    let bad = ResearchRestartVisitV1 { outcome_index: 2, ..original };
    assert_eq!(advance(&family, ResearchRestartObservationV1::Complete(bad), Some(0)), Err(Error::VisitOutcome));
    let changes = bounds(&family, Some(0));
    assert_eq!(research_restart_advance_v1(&family, family.binding, ResearchRestartObservationV1::NoVisit, &changes[..1]), Err(Error::DriftCoverage));
    let mut changes = changes.clone(); changes[0].row_id = 20;
    assert_eq!(research_restart_advance_v1(&family, family.binding, ResearchRestartObservationV1::NoVisit, &changes), Err(Error::DriftCoverage));
    let mut changes = bounds(&family, Some(0)); changes[1].radius_bits = 4;
    assert_eq!(research_restart_advance_v1(&family, family.binding, ResearchRestartObservationV1::NoVisit, &changes), Err(Error::DriftDenominator));
    let mut changes = bounds(&family, Some(0)); changes[1].numerator = Some(9);
    assert_eq!(research_restart_advance_v1(&family, family.binding, ResearchRestartObservationV1::NoVisit, &changes), Err(Error::DriftNumerator));
    assert_eq!(family, saved);
}

#[test]
fn revision_clock_and_sample_caps_do_not_wrap() {
    // The revision seed is private; no production restore API accepts it.
    let mut exhausted = created(); exhausted.binding.revision = u64::MAX;
    assert_eq!(advance(&exhausted, ResearchRestartObservationV1::NoVisit, Some(0)), Err(Error::RevisionOverflow));
    assert_eq!(research_restart_batch_v1(&exhausted, exhausted.binding, &[exhausted.rows[0].key()]), Err(Error::RevisionOverflow));
    let cfg = ResearchRestartConfigV1 { start_after_step: u64::MAX, ..config(3) };
    let last = ok(research_restart_family_new_v1(cfg, &SPECS)).family;
    assert_eq!(advance(&last, ResearchRestartObservationV1::NoVisit, Some(0)), Err(Error::ClockOverflow));
    // A complete synthetic capped row also exercises the largest Q and u+N*a.
    let mut capped = ok(research_restart_family_new_v1(config(20), &SPECS)).family;
    capped.rows[0].counts[0] = 1_000_000_000;
    capped.rows[0].samples = 1_000_000_000;
    capped.rows[0].drift_units = 1_000_000_000_u64 << 20;
    let saved = capped.clone();
    assert_eq!(advance(&capped, ResearchRestartObservationV1::Complete(visit(&capped, /*index*/ 0)), Some(0)), Err(Error::SampleCap));
    let step = ok(advance(&capped, ResearchRestartObservationV1::NoVisit, Some(1_u64 << 20)));
    assert_eq!((step.family.rows[0].samples, step.family.rows[0].drift_units), (1_000_000_000, 1_000_000_000_u64 << 20));
    assert_eq!(capped, saved);
}

#[test]
fn zero_samples_singletons_and_comparison_validation() {
    let specs = [SPECS[0], ResearchRestartRowSpecV1 { outcomes: 1, ..SPECS[1] }];
    let family = ok(research_restart_family_new_v1(config(3), &specs)).family;
    let zero = ok(query(&family, /*index*/ 0, Some(0), Some(0)));
    let singleton = ok(query(&family, /*index*/ 1, /*candidate*/ None, /*proxy*/ None));
    assert_eq!((zero.result.numerator, zero.result.denominator, zero.result.ledger_ratio_denominator, zero.result.statistic.bound.kind), (8, 8, None, Kind::NoSamples));
    assert_eq!((singleton.result.numerator, singleton.result.statistic.bound.kind), (0, Kind::Singleton));
    let extra = ResearchDriftComparisonV1 { radius_bits: 4, candidate: Some(0), proxy: Some(0) };
    assert_eq!(research_restart_radius_v1(&family, family.binding, family.rows[1].key(), extra), Err(Error::ComparisonDenominator));
    let extra = ResearchDriftComparisonV1 { radius_bits: 3, candidate: Some(9), proxy: Some(0) };
    assert_eq!(research_restart_radius_v1(&family, family.binding, family.rows[1].key(), extra), Err(Error::ComparisonNumerator));
    let extra = ResearchDriftComparisonV1 { candidate: Some(0), ..extra };
    let key = ResearchRestartRowKeyV1 { row_id: 999, epoch_index: 0 };
    assert_eq!(research_restart_radius_v1(&family, family.binding, key, extra), Err(Error::QueryRow));
    let key = ResearchRestartRowKeyV1 { row_id: 10, epoch_index: 1 };
    assert_eq!(research_restart_radius_v1(&family, family.binding, key, extra), Err(Error::EpochMismatch));
}

#[test]
fn schedule_checks_add_mul_and_exponent_limits() {
    assert_eq!(allocation(/*base*/ 1, /*index*/ 0), Ok(Allocation { bits: 2, units: 1_u64 << 61 }));
    assert_eq!(allocation(/*base*/ 3, /*index*/ 1), Ok(Allocation { bits: 6, units: 1_u64 << 57 }));
    assert_eq!(allocation(/*base*/ 60, /*index*/ 1), Ok(Allocation { bits: 63, units: 1 }));
    assert_eq!(allocation(/*base*/ 1, (1_u64 << 31) - 2), Ok(Allocation { bits: 63, units: 1 }));
    assert_eq!(allocation(/*base*/ 63, /*index*/ 0), Err(Error::BudgetExhausted));
    assert_eq!(allocation(/*base*/ 1, (1_u64 << 31) - 1), Err(Error::BudgetExhausted));
    assert_eq!(allocation(/*base*/ 1, u64::MAX), Err(Error::IndexOverflow));
    assert_eq!(allocation(/*base*/ 1, u64::MAX - 1), Err(Error::IndexOverflow));
    assert_eq!(allocation(/*base*/ 1, (1_u64 << 32) - 1), Err(Error::IndexOverflow));
    assert_eq!(allocation(/*base*/ 0, /*index*/ 0), Err(Error::Confidence(ResearchCountConfidenceErrorV1::FailureBits)));
}
