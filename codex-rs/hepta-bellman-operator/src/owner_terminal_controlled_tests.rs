//! Exercise the public owner-fit entry using the existing real ledger fixture.
use super::*;
use crate::LearnedOperatorError;
use crate::StrictLearnedOperatorError;
use crate::TerminalCellError;

fn setup_controlled() -> (Fixture, LedgerWriter, FrozenTerminalCellV1) {
    let fixture = Fixture::new();
    let mut owner = fixture.writer();
    collect(&mut owner, "controlled-r", "read", FixedQ32::ONE.raw());
    collect(&mut owner, "controlled-s", "abstain", /*raw*/ 0);
    let frozen = freeze(&owner, "controlled-dataset", /*minimum*/ 1);
    (fixture, owner, frozen)
}

#[test]
fn controlled_owner_fit_preserves_actual_artifact_and_ledger() {
    let (_fixture, owner, frozen) = setup_controlled();
    let before = owner.snapshot().unwrap();
    let expected = crate::fit_terminal_cell_from_owner_v1(&owner, frozen.clone(), 50).unwrap();
    let (control, _) = WorkControlV1::new(60_000, 4).unwrap();
    let actual = frozen.fit_controlled_v2(&owner, 50, &control).unwrap();
    assert_eq!(actual, expected);
    assert_eq!(owner.snapshot().unwrap(), before);
    assert!(!actual.authority.grants_any());
    let read = crate::predict_tabular_operator(&actual, &id("constant-profile-state"), &id("read")).unwrap();
    let stop = crate::predict_tabular_operator(&actual, &id("constant-profile-state"), &id("abstain")).unwrap();
    assert_eq!((read.value, stop.value), (FixedQ32::ONE, FixedQ32::ZERO));
}

#[test]
fn controlled_owner_fit_rejects_short_budget_and_cancelled_control() {
    let (_fixture, owner, frozen) = setup_controlled();
    let before = owner.snapshot().unwrap();
    let (short, _) = WorkControlV1::new(60_000, 3).unwrap();
    assert!(matches!(frozen.clone().fit_controlled_v2(&owner, 50, &short),
        Err(TerminalCellError::Fit(StrictLearnedOperatorError::Learned(
            LearnedOperatorError::WorkControl(WorkControlError::OperationBudgetExceeded))))));
    let (cancelled, cancellation) = WorkControlV1::new(60_000, 4).unwrap();
    cancellation.cancel();
    assert!(matches!(frozen.fit_controlled_v2(&owner, 50, &cancelled),
        Err(TerminalCellError::Fit(StrictLearnedOperatorError::Learned(
            LearnedOperatorError::WorkControl(WorkControlError::Cancelled))))));
    assert_eq!(owner.snapshot().unwrap(), before);
}

#[test]
fn controlled_owner_fit_rejects_changed_owner_evidence_and_old_time() {
    let (_fixture, mut owner, frozen) = setup_controlled();
    let (control, _) = WorkControlV1::new(60_000, 4).unwrap();
    assert!(matches!(frozen.clone().fit_controlled_v2(&owner, 49, &control),
        Err(TerminalCellError::Unsupported("fit predates dataset freeze"))));
    append_outcome(&mut owner, observation(
        "controlled-correction", "controlled-r", 0, Some("controlled-r.outcome"),
    ));
    let corrected = owner.snapshot().unwrap();
    assert!(matches!(frozen.fit_controlled_v2(&owner, 50, &control),
        Err(TerminalCellError::Ledger(ProductionLedgerError::Binding(
            "dataset source revoked, corrected or unavailable")))));
    assert_eq!(owner.snapshot().unwrap(), corrected);
}
