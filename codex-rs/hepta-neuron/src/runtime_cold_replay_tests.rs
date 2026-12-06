use pretty_assertions::assert_eq;

use super::*;

pub(super) fn binding() -> crate::NeuronRuntimeBindingV2 {
    let native = native_config();
    checked(crate::NeuronRuntimeBindingV2::new(
        native.clone(),
        runtime_config(&native),
    ))
}

pub(super) fn start<W: AnchorWitnessStore>(fixture: &Fixture, witness: W) -> NeuronRuntime<W> {
    checked(NeuronRuntime::bootstrap_durable_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("operations"),
        scope(),
        /*max_records*/ 16,
        binding(),
        witness,
    ))
}

pub(super) fn recover<W: AnchorWitnessStore>(fixture: &Fixture, witness: W) -> NeuronRuntime<W> {
    let anchor = checked(witness.current()).expect("independent witness");
    checked(NeuronRuntime::recover_durable_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("operations"),
        scope(),
        /*max_records*/ 16,
        binding(),
        anchor,
        witness,
    ))
}

pub(super) fn recover_first<W: AnchorWitnessStore>(
    fixture: &Fixture,
    witness: W,
    expected_first: JournalAnchor,
) -> NeuronRuntime<W> {
    checked(NeuronRuntime::recover_durable_bound_bootstrap_anchored_v2(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("operations"),
        scope(),
        /*max_records*/ 16,
        binding(),
        expected_first,
        witness,
    ))
}

#[test]
fn cold_successful_retry_returns_the_exact_complete_result() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let first_input = input(/*sequence*/ 1, Digest32::ZERO);
    let mut model = FakeModel::new();
    let (first, second, second_input) = {
        let mut runtime = start(&fixture, witness.clone());
        let first = checked(runtime.tick(&mut model, first_input.clone()));
        let second_input = input(/*sequence*/ 2, first.tick.checkpoint_after);
        let second = checked(runtime.tick(&mut model, second_input.clone()));
        (first, second, second_input)
    };
    assert_eq!(model.calls, 2);
    let mut recovered = recover(&fixture, witness);
    assert_eq!(checked(recovered.tick(&mut model, first_input)), first);
    assert_eq!(checked(recovered.tick(&mut model, second_input)), second);
    assert_eq!(model.calls, 2);
}

#[test]
fn cold_first_publication_retry_uses_independent_anchor_without_reexecution() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let first_input = input(/*sequence*/ 1, Digest32::ZERO);
    let mut model = FakeModel::new();
    let expected_first = {
        let mut runtime = start(&fixture, witness.clone());
        witness.fail_next_compare_and_swap();
        let error = runtime
            .tick(&mut model, first_input.clone())
            .expect_err("publication interrupted");
        let NeuronRuntimeError::WitnessAfterCommit { anchor, .. } = error else {
            panic!("expected committed checkpoint, got {error:?}");
        };
        assert_eq!(checked(witness.current()), None);
        anchor
    };
    // The host retained the anchor returned by the live owner, not one read
    // from either recovery file. It independently knows publication is pending.
    let mut recovered = recover_first(&fixture, witness.clone(), expected_first);
    let output = checked(recovered.tick(&mut model, first_input));
    assert_eq!(
        output.tick.checkpoint_after,
        expected_first.checkpoint_digest
    );
    assert_eq!(checked(witness.current()), Some(expected_first));
    assert_eq!(model.calls, 1);
}
