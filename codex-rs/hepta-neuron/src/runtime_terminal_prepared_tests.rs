//! Current public preparation remains inside the restored physical terminal owner.

use super::*;
use crate::NeuronRuntimeBindingErrorV2;
use crate::NeuronRuntimeBindingV2;
use crate::NeuronTerminalStoreErrorV1;
use pretty_assertions::assert_eq;

fn terminal_binding() -> NeuronRuntimeBindingV2 {
    let native = native_config();
    checked(NeuronRuntimeBindingV2::new(
        native.clone(),
        runtime_config(&native),
    ))
}

fn terminal_runtime(
    fixture: &Fixture,
    witness: MemoryWitness,
    max_records: usize,
) -> NeuronRuntime<MemoryWitness> {
    checked(NeuronRuntime::bootstrap_terminal_bound_v3(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("terminals"),
        scope(),
        max_records,
        terminal_binding(),
        witness,
    ))
}

#[test]
fn public_prepared_terminal_commit_is_queryable_after_cold_reopen() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = terminal_runtime(&fixture, witness.clone(), /*max_records*/ 4);
    let request = input(/*sequence*/ 1, Digest32::ZERO);
    let mut control = FeatureControl::default();
    let before_journal = checked(runtime.journal.snapshot_bytes());
    let before_terminal = checked(fs::read(fixture.0.join("terminals")));
    let prepared = checked(runtime.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        request.clone(),
    ));
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before_journal);
    assert_eq!(
        checked(fs::read(fixture.0.join("terminals"))),
        before_terminal
    );
    assert_eq!(
        checked(
            runtime.query_terminal_result(&request.tick_id, checked(request.semantic_digest()))
        ),
        None
    );
    let result = checked(runtime.commit_prepared(prepared));
    assert_eq!(control.calls, 1);
    assert_eq!(
        checked(
            runtime.query_terminal_result(&request.tick_id, checked(request.semantic_digest()))
        ),
        Some(result.clone())
    );
    let anchor = checked(witness.current()).expect("independent terminal acknowledgement");
    let journal = checked(runtime.journal.snapshot_bytes());
    let terminal = checked(fs::read(fixture.0.join("terminals")));
    drop(runtime);
    let mut recovered = checked(NeuronRuntime::recover_terminal_bound_v3(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("terminals"),
        scope(),
        /*max_records*/ 4,
        terminal_binding(),
        anchor,
        witness.clone(),
    ));
    assert_eq!(
        checked(
            recovered.query_terminal_result(&request.tick_id, checked(request.semantic_digest()))
        ),
        Some(result)
    );
    assert_eq!(checked(recovered.journal.snapshot_bytes()), journal);
    assert_eq!(checked(fs::read(fixture.0.join("terminals"))), terminal);
    assert_eq!(checked(witness.current()), Some(anchor));
    assert_eq!(control.calls, 1);
}

#[test]
fn terminal_public_preparation_checks_capacity_and_physical_bytes_before_model() {
    let fixture = Fixture::new();
    let mut runtime = terminal_runtime(&fixture, MemoryWitness::default(), /*max_records*/ 1);
    let mut control = FeatureControl::default();
    let prepared = checked(runtime.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        input(/*sequence*/ 1, Digest32::ZERO),
    ));
    let first = checked(runtime.commit_prepared(prepared));
    let before_journal = checked(runtime.journal.snapshot_bytes());
    let before_terminal = checked(fs::read(fixture.0.join("terminals")));
    assert_eq!(
        runtime
            .prepare_with_inference_control(
                &mut InferenceControlModelPort::new(&mut control),
                input(/*sequence*/ 2, first.tick.checkpoint_after),
            )
            .map(|_| ()),
        Err(NeuronRuntimeError::Terminal(
            NeuronTerminalStoreErrorV1::Capacity
        ))
    );
    assert_eq!(control.calls, 1);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before_journal);
    assert_eq!(
        checked(fs::read(fixture.0.join("terminals"))),
        before_terminal
    );

    let fixture = Fixture::new();
    let mut runtime = terminal_runtime(&fixture, MemoryWitness::default(), /*max_records*/ 2);
    let mut control = FeatureControl::default();
    let before_journal = checked(runtime.journal.snapshot_bytes());
    let mut changed = fixture.named_file("terminals");
    checked(changed.seek(SeekFrom::End(/*offset*/ 0)));
    checked(changed.write_all(&[0]));
    checked(changed.sync_all());
    assert_eq!(
        runtime
            .prepare_with_inference_control(
                &mut InferenceControlModelPort::new(&mut control),
                input(/*sequence*/ 1, Digest32::ZERO),
            )
            .map(|_| ()),
        Err(NeuronRuntimeError::Terminal(
            NeuronTerminalStoreErrorV1::Corrupt
        ))
    );
    assert_eq!(control.calls, 0);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before_journal);
    assert_eq!(checked(runtime.current_anchor()), None);
}

#[test]
fn terminal_direct_pending_reconciliation_checks_the_original_file_before_cas() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = terminal_runtime(&fixture, witness.clone(), /*max_records*/ 4);
    let request = input(/*sequence*/ 1, Digest32::ZERO);
    let mut control = FeatureControl::default();
    let prepared = checked(runtime.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        request.clone(),
    ));
    witness.fail_next_compare_and_swap();
    assert!(matches!(
        runtime.commit_prepared(prepared),
        Err(NeuronRuntimeError::WitnessAfterCommit { .. })
    ));
    let anchor = checked(runtime.current_anchor()).expect("actual journal commit");
    let journal = checked(runtime.journal.snapshot_bytes());
    assert_eq!(
        runtime.read_local_checkpoint_binding_v1(),
        Err(NeuronRuntimeError::PendingReconciliation)
    );
    assert_eq!(
        runtime
            .prepare_with_inference_control(
                &mut InferenceControlModelPort::new(&mut control),
                request.clone(),
            )
            .map(|_| ()),
        Err(NeuronRuntimeError::PendingReconciliation)
    );
    let changed = fixture.named_file("terminals");
    let length = checked(changed.metadata()).len();
    checked(changed.set_len(length - 1));
    checked(changed.sync_all());
    assert_eq!(
        runtime.reconcile_pending_tick(&request, anchor),
        Err(NeuronRuntimeError::Terminal(
            NeuronTerminalStoreErrorV1::Corrupt
        ))
    );
    assert!(runtime.pending.is_some());
    assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 1);
    assert_eq!(checked(witness.current()), None);
    assert_eq!(control.calls, 1);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), journal);
}

#[test]
fn local_checkpoint_binding_is_descriptive_and_requires_the_bound_current_witness() {
    let legacy_fixture = Fixture::new();
    let legacy = start(&legacy_fixture, MemoryWitness::default());
    assert_eq!(
        legacy.read_local_checkpoint_binding_v1(),
        Err(NeuronRuntimeError::Binding(
            NeuronRuntimeBindingErrorV2::Missing
        ))
    );
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = terminal_runtime(&fixture, witness.clone(), /*max_records*/ 4);
    let mut control = FeatureControl::default();
    let prepared = checked(runtime.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        input(/*sequence*/ 1, Digest32::ZERO),
    ));
    checked(runtime.commit_prepared(prepared));
    let binding = checked(runtime.read_local_checkpoint_binding_v1());
    assert!(binding.validate_integrity());
    assert_eq!(binding.config, terminal_binding().config);
    assert_eq!(binding.scope, scope());
    assert_eq!(Some(binding.anchor), checked(witness.current()));
    assert_eq!(
        binding.authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let mut changed = binding.clone();
    changed.config.resource_envelope.checkpoint_bytes += 1;
    assert!(!changed.validate_integrity());
    *checked(witness.current.lock()) = Some(JournalAnchor {
        sequence: binding.anchor.sequence,
        checkpoint_digest: Digest32::of_bytes(b"different acknowledged checkpoint"),
    });
    assert_eq!(
        runtime.read_local_checkpoint_binding_v1(),
        Err(NeuronRuntimeError::RecoveryWitnessMismatch)
    );
    assert_eq!(control.calls, 1);
}
