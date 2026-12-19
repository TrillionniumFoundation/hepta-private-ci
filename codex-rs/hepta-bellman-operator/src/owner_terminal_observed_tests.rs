//! Real owner data, partial fit failure, elapsed observation and memory refusal.
use super::*;
use crate::LearnedOperatorError;
use crate::StrictLearnedOperatorError;
use crate::TerminalCellError;
use crate::TerminalCellFitCostErrorV1;
use std::time::Instant;

fn observed_setup() -> (Fixture, LedgerWriter, FrozenTerminalCellV1) {
    let fixture = Fixture::new();
    let mut owner = fixture.writer();
    collect(&mut owner, "observed-r", "read", FixedQ32::ONE.raw());
    collect(&mut owner, "observed-s", "abstain", 0);
    let frozen = freeze(&owner, "observed-dataset", 1);
    (fixture, owner, frozen)
}

#[test]
fn observed_owner_fit_records_success_without_inventing_memory() {
    let (_fixture, owner, frozen) = observed_setup();
    let before = owner.snapshot().unwrap();
    let dataset_digest = frozen.dataset().snapshot.dataset_digest;
    let expected = crate::fit_terminal_cell_from_owner_v1(&owner, frozen.clone(), 50).unwrap();
    let (control, _) = WorkControlV1::new(60_000, 4).unwrap();
    let outer = Instant::now();
    let (outcome, work) = frozen.fit_observed_v3(&owner, 50, &control).into_parts();
    let outer_elapsed = outer.elapsed();
    let actual = outcome.unwrap();
    assert_eq!(actual, expected);
    assert_eq!(work.artifact_id(), &actual.artifact_id);
    assert_eq!(work.dataset_digest(), dataset_digest);
    assert_eq!(work.generation(), actual.generation);
    assert_eq!(work.required_units(), Some(4));
    assert_eq!((work.completed_sample_units(), work.completed_cell_units()), (2, 2));
    assert!(work.elapsed() <= outer_elapsed);
    let rounded = u128::from(work.elapsed_micros_ceil().unwrap()) * 1_000;
    assert!(rounded >= work.elapsed().as_nanos());
    assert!(rounded - work.elapsed().as_nanos() < 1_000);
    assert_eq!(work.require_cell_update_memory(), Err(TerminalCellFitCostErrorV1::MemoryUnobserved));
    assert_eq!(owner.snapshot().unwrap(), before);
    assert!(!actual.authority.grants_any());
}

#[test]
fn observed_owner_fit_retains_partial_units_and_original_missing_cell_error() {
    let fixture = Fixture::new();
    let mut owner = fixture.writer();
    // Canonical abstain precedes the missing read cell.
    collect(&mut owner, "partial-s", "abstain", 0);
    let frozen = freeze(&owner, "partial-dataset", 1);
    let before = owner.snapshot().unwrap();
    let expected = crate::fit_terminal_cell_from_owner_v1(&owner, frozen.clone(), 50).unwrap_err();
    let (control, _) = WorkControlV1::new(60_000, 3).unwrap();
    let (outcome, work) = frozen.fit_observed_v3(&owner, 50, &control).into_parts();
    assert_eq!(format!("{:?}", outcome.as_ref().unwrap_err()), format!("{expected:?}"));
    assert!(matches!(outcome, Err(TerminalCellError::Fit(
        StrictLearnedOperatorError::Learned(LearnedOperatorError::MissingCell {
            sensor, action
        }))) if sensor == "constant-profile-state" && action == "read"));
    assert_eq!(work.required_units(), Some(3));
    assert_eq!((work.completed_sample_units(), work.completed_cell_units()), (1, 1));
    assert_eq!(work.require_cell_update_memory(), Err(TerminalCellFitCostErrorV1::MemoryUnobserved));
    assert_eq!(owner.snapshot().unwrap(), before);
}

#[test]
fn observed_owner_fit_does_not_count_an_unfinished_cell() {
    let (_fixture, owner, _) = observed_setup();
    let frozen = freeze(&owner, "insufficient-dataset", 2);
    let before = owner.snapshot().unwrap();
    let (control, _) = WorkControlV1::new(60_000, 4).unwrap();
    let (outcome, work) = frozen.fit_observed_v3(&owner, 50, &control).into_parts();
    assert!(matches!(outcome, Err(TerminalCellError::Fit(
        StrictLearnedOperatorError::Learned(LearnedOperatorError::InsufficientCellSamples {
            sensor, action
        }))) if sensor == "constant-profile-state" && action == "abstain"));
    assert_eq!((work.completed_sample_units(), work.completed_cell_units()), (2, 0));
    assert_eq!(work.required_units(), Some(4));
    assert_eq!(owner.snapshot().unwrap(), before);
}

#[test]
fn observed_owner_fit_reports_zero_completed_units_for_preflight_failures() {
    let (_fixture, mut owner, frozen) = observed_setup();
    let before = owner.snapshot().unwrap();
    let (short, _) = WorkControlV1::new(60_000, 3).unwrap();
    let (outcome, work) = frozen.clone().fit_observed_v3(&owner, 50, &short).into_parts();
    assert!(matches!(outcome, Err(TerminalCellError::Fit(
        StrictLearnedOperatorError::Learned(LearnedOperatorError::WorkControl(
            WorkControlError::OperationBudgetExceeded))))));
    assert_eq!((work.completed_sample_units(), work.completed_cell_units()), (0, 0));
    let (cancelled, cancel) = WorkControlV1::new(60_000, 4).unwrap();
    cancel.cancel();
    let (outcome, work) = frozen.clone().fit_observed_v3(&owner, 50, &cancelled).into_parts();
    assert!(matches!(outcome, Err(TerminalCellError::Fit(
        StrictLearnedOperatorError::Learned(LearnedOperatorError::WorkControl(
            WorkControlError::Cancelled))))));
    assert_eq!((work.completed_sample_units(), work.completed_cell_units()), (0, 0));
    assert_eq!(owner.snapshot().unwrap(), before);
    append_outcome(&mut owner, observation(
        "observed-correction", "observed-r", 0, Some("observed-r.outcome"),
    ));
    let corrected = owner.snapshot().unwrap();
    let (control, _) = WorkControlV1::new(60_000, 4).unwrap();
    let (outcome, work) = frozen.fit_observed_v3(&owner, 50, &control).into_parts();
    assert!(matches!(outcome, Err(TerminalCellError::Ledger(
        ProductionLedgerError::Binding("dataset source revoked, corrected or unavailable")))));
    assert_eq!((work.completed_sample_units(), work.completed_cell_units()), (0, 0));
    assert_eq!(work.require_cell_update_memory(), Err(TerminalCellFitCostErrorV1::MemoryUnobserved));
    assert_eq!(owner.snapshot().unwrap(), corrected);
}
