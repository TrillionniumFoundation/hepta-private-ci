use super::*;
use pretty_assertions::assert_eq;

#[test]
fn original_input_resolves_original_frame_after_other_cell_and_cold_reopen() {
    let fixture = Fixture::new();
    let original = specs("run", /*revision*/ 1);
    let mut run = checked(fixture.open(original.clone()));
    let mut control = Control::new();
    let first_input = request("run", "mem");
    let receipt = checked(run.step(&Encoder, &mut control, first_input.clone(), clock()));
    let first = checked(run.witnessed_step_history(&first_input));
    assert_eq!(
        checked(run.frozen_candidate_kind(&first_input.scope, &id("a"))),
        CellCandidateKindV1::Action
    );
    assert_eq!(
        checked(run.frozen_candidate_kind(&first_input.scope, &id("abstain"))),
        CellCandidateKindV1::Abstain
    );
    assert_eq!(
        run.frozen_candidate_kind(&first_input.scope, &id("missing")),
        Err(CellExecutionError::IncompleteCandidates)
    );
    let _other = checked(run.step(&Encoder, &mut control, request("run", "pred"), clock()));
    let later = checked(run.witnessed_step_history(&first_input));
    assert_ne!(first.observed_current_head, later.observed_current_head);
    assert_eq!(first.checkpoints, later.checkpoints);
    assert_eq!(later.checkpoints[0].receipt, receipt);
    let mut changed = first_input.clone();
    changed.objective_digest = d("different-objective");
    assert_eq!(
        run.witnessed_step_history(&changed),
        Err(CellExecutionError::OperationConflict)
    );
    drop(run);
    assert!(fixture.open(specs("run", /*revision*/ 2)).is_err());
    let mut reopened = checked(fixture.open(original));
    assert_eq!(
        checked(reopened.witnessed_step_history(&first_input)),
        later
    );
    assert_eq!((control.executions, control.reads), (2, 0));
}
