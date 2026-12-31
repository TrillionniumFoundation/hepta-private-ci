use super::*;
use pretty_assertions::assert_eq;

#[test]
fn action_binding_keeps_original_eligibility_after_later_actions_and_cold_reopen() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let first = commit(&mut owner, input("run1"));
    let (first_query, _) = capture(&owner, &first);
    let original = checked(owner.witnessed_plasticity_action(&first_query));
    assert_eq!(original.objective_digest(), input("run1").objective_digest);
    assert_eq!(
        original.weights_digest(),
        definition().runtime.weights_digest
    );
    assert_eq!(original.generation(), definition().runtime.generation);
    assert_eq!(
        original.eligibility().checkpoint_digest(),
        first.checkpoint_after
    );

    let mut later = input("run1");
    later.operation_id = id("later-action");
    later.monotonic_micros = 20;
    let later = commit(&mut owner, later);
    let (later_query, _) = capture(&owner, &later);
    commit(&mut owner, input("run2"));
    let before = (journal_bytes(&mut owner), checked(owner.witness.current()));
    let observed = checked(owner.witnessed_plasticity_action(&first_query));
    let other = checked(owner.witnessed_plasticity_action(&later_query));
    assert_eq!(
        observed.action_subject_digest(),
        original.action_subject_digest()
    );
    assert_eq!(observed.eligibility_digest(), original.eligibility_digest());
    assert_eq!(observed.eligibility(), original.eligibility());
    assert_ne!(
        observed.observed_current_head(),
        original.observed_current_head()
    );
    assert_ne!(
        other.action_subject_digest(),
        observed.action_subject_digest()
    );
    assert_ne!(other.eligibility(), observed.eligibility());
    assert_eq!(
        (journal_bytes(&mut owner), checked(owner.witness.current())),
        before
    );
    drop(owner);
    let mut reopened = fixture.open();
    assert_eq!(
        checked(reopened.witnessed_plasticity_action(&first_query)),
        observed
    );
}

#[test]
fn old_action_cannot_supply_current_plasticity_after_owner_reset() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let receipt = commit(&mut owner, input("run1"));
    let (query, _) = capture(&owner, &receipt);
    checked(owner.witnessed_plasticity_action(&query));
    checked(owner.reset_at_frontier(&query.scope, d("new-frontier"), /*writer_epoch*/ 2));
    let before = (journal_bytes(&mut owner), checked(owner.witness.current()));
    // Forensic history remains readable; it is not current candidate lineage.
    checked(owner.witnessed_sparse_eligibility_history(std::slice::from_ref(&query)));
    assert_eq!(
        owner.witnessed_plasticity_action(&query),
        Err(CellExecutionError::StaleSource)
    );
    assert_eq!(
        (journal_bytes(&mut owner), checked(owner.witness.current())),
        before
    );
}

#[test]
fn temporal_trace_cannot_enter_the_plasticity_action_source() {
    let fixture = Fixture::new();
    let sparse = definition().native;
    let native = TemporalTraceConfigV2 {
        model_digest: sparse.model_digest,
        normalization_digest: sparse.normalization_digest,
        generation: sparse.generation,
        width: sparse.width,
        time_constant_micros: 10,
    };
    let definition = with_native(native.clone(), checked(native.digest()));
    let mut owner = checked(CellOwnerJournalV1::open(
        fixture.file(FILE),
        fixture.witness(),
        table(definition.clone()),
        /*max_records*/ 64,
    ));
    let encoder = FeatureEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedControl::new();
    let receipt = commit_typed(&mut owner, &definition, &encoder, &mut model, input("run1"));
    let (query, _) = capture_typed(&owner, &receipt);
    let before = (
        checked(fs::read(fixture.0.join(FILE))),
        checked(owner.witness.current()),
    );
    assert_eq!(
        owner.witnessed_plasticity_action(&query),
        Err(CellExecutionError::IncompatibleBundle)
    );
    assert_eq!(
        (
            checked(fs::read(fixture.0.join(FILE))),
            checked(owner.witness.current())
        ),
        before
    );
    assert_eq!((encoder.0.get(), model.executions, model.reads), (1, 1, 0));
}
