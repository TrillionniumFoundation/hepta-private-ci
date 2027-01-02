use super::*;
use crate::cell_test_support::d;
use crate::cell_test_support::id;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn retained(cursor: u64) -> RetainedGaussianLineageV1 {
    RetainedGaussianLineageV1 {
        root_checkpoint: d("original-seed"),
        checkpoint: d("current"),
        cursor,
        edits: 0,
        origin: GaussianOriginV1::Returned {
            operation: id("original-observation"),
            semantic: d("original-semantic"),
            predecessor: d("original-before"),
        },
    }
}

#[test]
fn edits_are_derived_and_failed_next_prefix_keeps_original_lineage() -> TestResult {
    let mut state = retained(/*cursor*/ 0);
    for index in 1..=2 {
        state = state.after_migration(
            d(&format!("checkpoint-{index}")),
            id(&format!("migration-{index}")),
            d(&format!("proposal-{index}")),
            d(&format!("genesis-{index}")),
        )?;
        assert_eq!(state.edits(), index);
        assert_eq!(state.root_checkpoint(), d("original-seed"));
        assert_eq!(state.cursor, 0);
    }
    let unchanged = state.clone();
    assert_eq!(
        state.after_migration(d("third"), id("third"), d("proposal"), d("genesis")),
        Err(CellExecutionError::StateTransitionRejected),
    );
    assert_eq!(state, unchanged);
    Ok(())
}

#[test]
fn rollback_is_another_origin_and_same_checkpoint_does_not_reset_edits() -> TestResult {
    let old = retained(/*cursor*/ 1);
    let next = old.after_migration(d("new"), id("edit"), d("proposal"), d("genesis"))?;
    let rolled = next.after_migration(
        d("rollback-under-new-definition"),
        id("rollback"),
        d("rollback-proposal"),
        d("rollback-genesis"),
    )?;
    assert_eq!(rolled.edits(), 2);
    assert_eq!(rolled.root_checkpoint(), old.root_checkpoint());
    assert_eq!(rolled.cursor, old.cursor);
    assert!(matches!(rolled.origin, GaussianOriginV1::Migrated { .. }));
    assert_eq!(
        rolled.after_migration(rolled.checkpoint, id("same"), d("proposal"), d("genesis"),),
        Err(CellExecutionError::InvalidInput),
    );
    Ok(())
}

#[test]
fn derived_migration_checks_overflow_without_mutating_retained_state() {
    let state = retained(/*cursor*/ 64);
    let mut altered = state;
    altered.edits = u64::MAX;
    let original = altered.clone();
    assert_eq!(
        altered.after_migration(d("next"), id("next"), d("proposal"), d("genesis")),
        Err(CellExecutionError::CapacityExceeded),
    );
    assert_eq!(altered, original);
}
