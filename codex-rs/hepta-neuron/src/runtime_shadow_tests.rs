use super::*;

use pretty_assertions::assert_eq;

use crate::NeuronShadowConfigV1;

#[test]
fn shadow_advances_actual_journal_and_recovers_without_calibrated_publication() {
    let fixture = Fixture::new();
    let native = native_config();
    let profile = NeuronShadowConfigV1::from(&runtime_config(&native));
    let witness = MemoryWitness::default();
    let mut runtime = checked(NeuronRuntime::bootstrap_shadow(
        fixture.file(),
        native.clone(),
        scope(),
        /*max_records*/ 4,
        profile.clone(),
        witness.clone(),
    ));
    assert_eq!(runtime.shadow_profile(), &profile);
    let mut model = FakeModel::new();
    let first_input = input(/*sequence*/ 1, Digest32::ZERO);
    let request = checked(runtime.model_request(&first_input));
    let first = checked(runtime.tick_shadow(&mut model, first_input.clone()));
    assert!(first.abstain);
    assert_eq!(
        first.authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(first.input_digest, checked(first_input.semantic_digest()));
    assert_eq!(first.input_digest, request.input_digest);
    assert_eq!(model.calls, 1);
    let anchor = checked(runtime.current_anchor()).expect("committed shadow anchor");
    assert_eq!(checked(witness.current()), Some(anchor));
    drop(runtime);

    let mut recovered = checked(NeuronRuntime::recover_shadow(
        fixture.file(),
        native,
        scope(),
        /*max_records*/ 4,
        profile.clone(),
        anchor,
        witness.clone(),
    ));
    assert_eq!(recovered.shadow_profile(), &profile);
    let second =
        checked(recovered.tick_shadow(&mut model, input(/*sequence*/ 2, anchor.checkpoint_digest)));
    assert_eq!(second.checkpoint_before, first.checkpoint_after);
    assert_eq!(model.calls, 2);
    assert!(second.abstain);
    assert_eq!(
        second.authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(
        checked(witness.current()),
        checked(recovered.current_anchor())
    );
}
