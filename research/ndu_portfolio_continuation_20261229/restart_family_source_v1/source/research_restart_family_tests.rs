use super::*;
use crate::research_drift_ledger::{ResearchDriftBoundV1, ResearchDriftComparisonV1};
use crate::research_count_confidence::ResearchCountConfidenceKindV1 as Kind;

#[path = "research_restart_family_boundaries_tests.rs"]
mod boundaries;

const SPECS: [ResearchRestartRowSpecV1; 2] = [
    ResearchRestartRowSpecV1 { row_id: 10, outcomes: 2, base_failure_bits: 3 },
    ResearchRestartRowSpecV1 { row_id: 20, outcomes: 2, base_failure_bits: 4 },
];

fn ok<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result { Ok(value) => value, Err(error) => panic!("unexpected rejection: {error:?}") }
}

fn config(radius_bits: u8) -> ResearchRestartConfigV1 {
    ResearchRestartConfigV1 {
        scope: ResearchDriftScopeV1 {
            task: [1, 2, 3, 4], row_schema: [5, 6, 7, 8],
            outcome_and_score: [9, 10, 11, 12], sampling_contract: [13, 14, 15, 16],
        },
        family_epoch: 7, start_after_step: 0, radius_bits, total_failure_bits: 2,
    }
}

fn created() -> ResearchRestartFamilyV1 { ok(research_restart_family_new_v1(config(3), &SPECS)).family }

// Fixture vectors are bounded by the private family's <=64-row inventory.
fn bounds(family: &ResearchRestartFamilyV1, numerator: Option<u64>) -> Vec<ResearchDriftBoundV1> {
    family.rows().iter().map(|row| ResearchDriftBoundV1 {
        row_id: row.spec.row_id, radius_bits: family.radius_bits, numerator,
    }).collect()
}

fn visit(family: &ResearchRestartFamilyV1, index: usize) -> ResearchRestartVisitV1 {
    ResearchRestartVisitV1 {
        row: family.rows[index].key(), outcome_index: 1,
        generated_under: family.binding, generated_step: family.physical_step + 1,
    }
}

fn advance(family: &ResearchRestartFamilyV1, observation: ResearchRestartObservationV1, numerator: Option<u64>)
    -> Result<ResearchRestartTransitionV1, ResearchRestartErrorV1>
{
    research_restart_advance_v1(family, family.binding, observation, &bounds(family, numerator))
}

fn query(family: &ResearchRestartFamilyV1, index: usize, candidate: Option<u64>, proxy: Option<u64>)
    -> Result<ResearchRestartRadiusV1, ResearchRestartErrorV1>
{
    research_restart_radius_v1(family, family.binding, family.rows[index].key(), ResearchDriftComparisonV1 {
        radius_bits: family.radius_bits, candidate, proxy,
    })
}

#[test]
fn initialization_reserves_and_opens_half_budget() {
    let result = ok(research_restart_family_new_v1(config(3), &SPECS));
    assert_eq!(result.kind, ResearchRestartTransitionKindV1::Created);
    assert_eq!((result.family.reserved_units, result.family.allocated_units), (3_u64 << 59, 3_u64 << 58));
    assert_eq!((result.family.rows[0].epoch_failure_bits, result.family.rows[1].epoch_failure_bits), (4, 5));
    assert_eq!(result.family.rows[0].counts(), &[0, 0]);
    assert_eq!(result.family.rows[1].counts(), &[0, 0]);
    assert_eq!(result.family.archive(), &[]);
    assert_eq!(result.work, ResearchDriftWorkV1 {
        failure_allocation_calls: 1, time_uniform_calls: 0, source_integer_operations_upper_bound: WORK_BOUND,
    });
    assert_eq!((result.physical_cost_ticks, result.execution_authority), (None, ResearchDriftAuthorityV1::DenyAll));
}

#[test]
fn advance_updates_unvisited_rows_and_unknown_drift() {
    let old = created();
    let first = ok(advance(&old, ResearchRestartObservationV1::Complete(visit(&old, /*index*/ 0)), Some(1))).family;
    let mut changes = bounds(&first, Some(2));
    changes[1].numerator = Some(3);
    let second = ok(research_restart_advance_v1(&first, first.binding,
        ResearchRestartObservationV1::Complete(visit(&first, /*index*/ 1)), &changes)).family;
    let mut changes = bounds(&second, Some(1));
    changes[0].numerator = None;
    let third = ok(research_restart_advance_v1(&second, second.binding, ResearchRestartObservationV1::NoVisit, &changes));
    assert_eq!((second.rows[0].samples, second.rows[0].drift_units, second.rows[1].samples, second.rows[1].drift_units), (1, 3, 1, 3));
    assert_eq!((third.family.rows[0].drift_units, third.family.rows[1].drift_units), (8, 4));
    assert_eq!((third.family.physical_step, third.family.binding.revision, third.unknown_rows_mask), (3, 3, 1));
    assert_eq!(third.family.allocated_units, old.allocated_units);
    assert_eq!(third.family.archive(), &[]);
    assert_eq!((old.physical_step, old.rows[0].samples, old.rows[1].samples), (0, 0, 0));
}

#[test]
fn restart_retains_old_sample_and_rejects_its_replay() {
    let empty = created();
    let old_visit = visit(&empty, /*index*/ 0);
    let old = ok(advance(&empty, ResearchRestartObservationV1::Complete(old_visit), Some(1))).family;
    let result = ok(research_restart_batch_v1(&old, old.binding, &[old.rows[0].key()]));
    let new = result.family;
    assert_eq!(new.archive[0], ResearchRestartArchiveV1 { row: old.rows[0], closed_after_step: 1, closed_at_revision: 1 });
    assert_eq!((new.physical_step, new.binding.revision, new.rows[0].epoch_index, new.rows[0].epoch_failure_bits), (1, 2, 1, 6));
    assert_eq!((new.rows[0].samples, new.rows[0].drift_units, new.rows[0].allocated_units), (0, 0, 5_u64 << 57));
    assert_eq!(new.rows[1], old.rows[1]);
    assert_eq!(result.archived_segments, 1);
    assert_eq!(advance(&new, ResearchRestartObservationV1::Complete(old_visit), Some(0)), Err(ResearchRestartErrorV1::VisitBinding));
    let advanced = ok(advance(&new, ResearchRestartObservationV1::Complete(visit(&new, /*index*/ 0)), Some(0))).family;
    assert_eq!((advanced.rows[0].samples, advanced.rows[0].opened_after_step, advanced.rows[0].opened_at_revision), (1, 1, 2));
    assert_eq!(advanced.archive(), new.archive());
}

#[test]
fn batch_failure_is_atomic_before_any_debit() {
    let empty = created();
    let old = ok(advance(&empty, ResearchRestartObservationV1::NoVisit, Some(0))).family;
    let saved = old.clone();
    let mut requests = [old.rows[0].key(), old.rows[1].key()];
    requests[1].epoch_index = 1;
    assert_eq!(research_restart_batch_v1(&old, old.binding, &requests), Err(ResearchRestartErrorV1::EpochMismatch));
    assert_eq!(old, saved);
    requests[1].epoch_index = 0;
    let result = ok(research_restart_batch_v1(&old, old.binding, &requests));
    assert_eq!(result.family.archive_count, 2);
    assert_eq!(result.family.allocated_units, old.allocated_units + (1_u64 << 57) + (1_u64 << 56));
    assert_eq!(result.family.rows[0].samples, 0);
    assert_eq!(result.family.rows[1].samples, 0);
    assert_eq!(old, saved);
}

#[test]
fn finite_restart_budget_exhaustion_preserves_history() {
    let spec = ResearchRestartRowSpecV1 { base_failure_bits: 60, ..SPECS[0] };
    let empty = ok(research_restart_family_new_v1(config(3), &[spec])).family;
    let old = ok(advance(&empty, ResearchRestartObservationV1::NoVisit, Some(0))).family;
    let restarted = ok(research_restart_batch_v1(&old, old.binding, &[old.rows[0].key()])).family;
    assert_eq!((restarted.rows[0].epoch_failure_bits, restarted.rows[0].allocated_units, restarted.rows[0].reserved_units()), (63, 5, 8));
    let next = ok(advance(&restarted, ResearchRestartObservationV1::NoVisit, Some(0))).family;
    let saved = next.clone();
    assert_eq!(research_restart_batch_v1(&next, next.binding, &[next.rows[0].key()]), Err(ResearchRestartErrorV1::BudgetExhausted));
    assert_eq!(next, saved);
}

#[test]
fn fixed_archive_capacity_keeps_all_old_epochs() {
    let specs: Vec<_> = (0..64).map(|row_id| ResearchRestartRowSpecV1 {
        row_id, outcomes: 2, base_failure_bits: 10,
    }).collect();
    let mut family = ok(research_restart_family_new_v1(config(3), &specs)).family;
    for _ in 0..2 {
        family = ok(advance(&family, ResearchRestartObservationV1::NoVisit, Some(0))).family;
        let requests: Vec<_> = family.rows().iter().map(ResearchRestartRowV1::key).collect();
        family = ok(research_restart_batch_v1(&family, family.binding, &requests)).family;
    }
    assert_eq!(family.archive_count, 128);
    assert_eq!((family.archive[0].row.epoch_index, family.archive[63].row.epoch_index, family.archive[64].row.epoch_index, family.archive[127].row.epoch_index), (0, 0, 1, 1));
    family = ok(advance(&family, ResearchRestartObservationV1::NoVisit, Some(0))).family;
    let saved = family.clone();
    assert_eq!(research_restart_batch_v1(&family, family.binding, &[family.rows[0].key()]), Err(ResearchRestartErrorV1::ArchiveCapacity));
    assert_eq!(family, saved);
}

#[test]
fn composed_radius_uses_epoch_budget_and_exact_ceilings() {
    // Private synthetic seeds only: the public API cannot import old counts.
    let mut family = ok(research_restart_family_new_v1(config(8), &SPECS)).family;
    family.rows[0].counts = [0; 16];
    family.rows[0].counts[0] = 512; family.rows[0].counts[1] = 512;
    family.rows[0].samples = 1024; family.rows[0].drift_units = 1025;
    let saved = family.clone();
    let radius = ok(query(&family, /*index*/ 0, Some(2), Some(3)));
    assert_eq!((radius.result.statistic.bound.failure_bits, radius.result.statistic.bound.numerator,
        radius.result.drift_ceiling_units, radius.result.numerator, radius.result.denominator), (4, 18, 2, 25, 256));
    assert_eq!(radius.result.ledger_ratio_denominator, Some(262144));
    assert_eq!(radius.result.statistic.bound.kind, Kind::Statistical);
    assert_eq!(radius.result.statistic.bound.search_steps, 8);
    let unknown = ok(query(&family, /*index*/ 0, /*candidate*/ None, Some(0)));
    assert_eq!((unknown.result.numerator, unknown.result.unknown_candidate), (256, true));
    assert_eq!(family, saved);
    let mut coarse = ok(research_restart_family_new_v1(config(1), &SPECS)).family;
    coarse.rows[0].counts[0] = 8; coarse.rows[0].samples = 8;
    let rounded = ok(query(&coarse, /*index*/ 0, Some(0), Some(0)));
    assert_eq!((rounded.result.statistic.bound.kind, rounded.result.numerator, rounded.result.denominator), (Kind::Statistical, 2, 2));
}
