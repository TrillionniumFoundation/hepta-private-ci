use super::*;
use crate::cell_test_support::FixtureValue;

use pretty_assertions::assert_eq;

use crate::NeuronProtocolError;
use crate::NeuronRuntimeBindingV2;

fn start_bound(fixture: &Fixture, witness: MemoryWitness) -> NeuronRuntime<MemoryWitness> {
    let native = native_config();
    let binding = checked(NeuronRuntimeBindingV2::new(
        native.clone(),
        runtime_config(&native),
    ));
    checked(NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        binding,
        witness,
    ))
}

#[test]
fn legacy_recovery_cannot_publish_relabelled_canonical_state() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let native = native_config();
    let config = runtime_config(&native);
    let mut model = FakeModel::new();
    let (first, anchor) = {
        let mut runtime = checked(NeuronRuntime::bootstrap(
            fixture.file(),
            native.clone(),
            scope(),
            /*max_records*/ 16,
            config.clone(),
            witness.clone(),
        ));
        let first = checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
        let anchor = checked(runtime.current_anchor()).fixture_value("committed anchor");
        (first, anchor)
    };
    let bytes = checked(fs::read(fixture.0.join("journal")));
    let mut relabelled = config;
    relabelled.encoder_digest = Digest32::of_bytes(b"unrelated-encoder");
    let recovered = checked(NeuronRuntime::recover(
        fixture.file(),
        native,
        scope(),
        /*max_records*/ 16,
        relabelled,
        anchor,
        witness.clone(),
    ));
    assert_eq!(
        recovered.canonical_checkpoint(&first.tick, /*expires_unix_ms*/ 10_000),
        Err(NeuronProtocolError::BindingMismatch("runtime binding"))
    );
    drop(recovered);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), bytes);
    assert_eq!(checked(witness.current()), Some(anchor));
    assert_eq!(model.calls, 1);
}

#[test]
fn pending_witness_blocks_export_until_original_tick_reconciles() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start_bound(&fixture, witness.clone());
    let mut model = FakeModel::new();
    let first_input = input(/*sequence*/ 1, Digest32::ZERO);
    witness.fail_next_compare_and_swap();
    assert!(matches!(
        runtime.tick(&mut model, first_input.clone()),
        Err(NeuronRuntimeError::WitnessAfterCommit { .. })
    ));
    let pending_tick = runtime
        .pending
        .as_ref()
        .fixture_value("pending witness")
        .output
        .tick
        .clone();
    let bytes = checked(runtime.journal.snapshot_bytes());
    assert_eq!(
        runtime.canonical_checkpoint(&pending_tick, /*expires_unix_ms*/ 10_000),
        Err(NeuronProtocolError::BindingMismatch("pending witness"))
    );
    assert_eq!(checked(witness.current()), None);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), bytes);
    let reconciled = checked(runtime.tick(&mut model, first_input));
    let exported =
        checked(runtime.canonical_checkpoint(&reconciled.tick, /*expires_unix_ms*/ 10_000));
    assert_eq!(exported.logical_sequence, 1);
    assert_eq!(model.calls, 1);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), bytes);
}

#[test]
fn changed_or_unavailable_witness_blocks_canonical_export() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start_bound(&fixture, witness.clone());
    let mut model = FakeModel::new();
    let first = checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
    let original = checked(runtime.canonical_checkpoint(&first.tick, /*expires_unix_ms*/ 10_000));
    let bytes = checked(runtime.journal.snapshot_bytes());
    let anchor = checked(witness.current());
    *witness.current.lock().fixture_value("witness lock") = Some(JournalAnchor {
        sequence: 2,
        checkpoint_digest: Digest32::of_bytes(b"different-current-checkpoint"),
    });
    assert_eq!(
        runtime.canonical_checkpoint(&first.tick, /*expires_unix_ms*/ 10_000),
        Err(NeuronProtocolError::BindingMismatch("witness"))
    );
    *witness.current.lock().fixture_value("witness lock") = anchor;
    witness.fail_current.store(true, Ordering::SeqCst);
    assert_eq!(
        runtime.canonical_checkpoint(&first.tick, /*expires_unix_ms*/ 10_000),
        Err(NeuronProtocolError::BindingMismatch("witness"))
    );
    assert_eq!(
        checked(runtime.canonical_checkpoint(&first.tick, /*expires_unix_ms*/ 10_000)),
        original
    );
    assert_eq!(checked(runtime.journal.snapshot_bytes()), bytes);
    assert_eq!(model.calls, 1);
}

#[test]
fn canonical_export_rejects_a_forged_nonzero_predecessor() {
    let fixture = Fixture::new();
    let mut runtime = start_bound(&fixture, MemoryWitness::default());
    let mut model = FakeModel::new();
    let first = checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
    let second = checked(runtime.tick(
        &mut model,
        input(/*sequence*/ 2, first.tick.checkpoint_after),
    ));
    let original = checked(runtime.canonical_checkpoint(&second.tick, /*expires_unix_ms*/ 10_000));
    let mut forged = second.tick;
    forged.checkpoint_before = Digest32::of_bytes(b"unrelated-predecessor");
    assert_eq!(
        runtime.canonical_checkpoint(&forged, /*expires_unix_ms*/ 10_000),
        Err(NeuronProtocolError::BindingMismatch("committed identity"))
    );
    assert_eq!(original.logical_sequence, 2);
    assert_eq!(model.calls, 2);
}

#[test]
fn a_previous_valid_tick_cannot_publish_the_current_state() {
    let fixture = Fixture::new();
    let mut runtime = start_bound(&fixture, MemoryWitness::default());
    let mut model = FakeModel::new();
    let first = checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
    let second = checked(runtime.tick(
        &mut model,
        input(/*sequence*/ 2, first.tick.checkpoint_after),
    ));
    assert_eq!(
        runtime.canonical_checkpoint(&first.tick, /*expires_unix_ms*/ 10_000),
        Err(NeuronProtocolError::BindingMismatch("committed identity"))
    );
    assert_eq!(
        checked(runtime.canonical_checkpoint(&second.tick, /*expires_unix_ms*/ 10_000))
            .logical_sequence,
        2
    );
    assert_eq!(model.calls, 2);
}

#[test]
fn saturation_summary_is_retained_across_rollover_and_cold_recovery() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let native = native_config();
    let binding = checked(NeuronRuntimeBindingV2::new(
        native.clone(),
        runtime_config(&native),
    ));
    let mut model = FakeModel::new();
    let (first, original) = {
        let mut runtime = checked(NeuronRuntime::bootstrap_bound_v2(
            fixture.file(),
            fixture.named_file("binding"),
            scope(),
            /*max_records*/ 1,
            binding.clone(),
            witness.clone(),
        ));
        let first = checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
        let original =
            checked(runtime.canonical_checkpoint(&first.tick, /*expires_unix_ms*/ 10_000));
        checked(runtime.rollover(fixture.named_file("successor"), /*max_records*/ 16));
        assert_eq!(
            checked(runtime.canonical_checkpoint(&first.tick, /*expires_unix_ms*/ 10_000)),
            original
        );
        (first, original)
    };
    let bytes = checked(fs::read(fixture.0.join("journal")));
    let successor = checked(fs::read(fixture.0.join("successor")));
    let mut recovered = checked(NeuronRuntime::recover_bound_chain_root_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 1,
        binding,
        witness,
    ));
    checked(recovered.recover_next_segment(fixture.named_file("successor"), /*max_records*/ 16));
    assert_eq!(
        checked(recovered.canonical_checkpoint(&first.tick, /*expires_unix_ms*/ 10_000)),
        original
    );
    let mut forged = first.tick;
    forged.resource_receipt.saturation_count += 1;
    assert_eq!(
        recovered.canonical_checkpoint(&forged, /*expires_unix_ms*/ 10_000),
        Err(NeuronProtocolError::BindingMismatch("committed identity"))
    );
    drop(recovered);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), bytes);
    assert_eq!(checked(fs::read(fixture.0.join("successor"))), successor);
    assert_eq!(model.calls, 1);
}
