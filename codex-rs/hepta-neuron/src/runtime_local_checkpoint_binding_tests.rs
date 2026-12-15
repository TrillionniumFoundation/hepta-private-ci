use super::*;

use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;

#[test]
fn local_checkpoint_binding_reads_only_the_witnessed_persisted_tuple() {
    let fixture = Fixture::new();
    let mut runtime = start(&fixture);
    assert!(matches!(
        runtime.read_local_checkpoint_binding_v1(),
        Err(NeuronRuntimeError::CheckpointMismatch)
    ));

    let mut model = FakeModel::new();
    checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
    let anchor = checked(runtime.current_anchor()).expect("committed anchor");
    let journal = checked(runtime.journal.snapshot_bytes());
    let record = checked(
        runtime
            .binding
            .as_mut()
            .expect("persisted binding")
            .snapshot_bytes(),
    );
    let witness = checked(runtime.witness.snapshot_bytes());
    let binding = checked(runtime.read_local_checkpoint_binding_v1());
    assert_eq!(binding.config, prepared().config);
    assert_eq!(binding.scope, scope());
    assert_eq!(binding.anchor, anchor);
    assert_eq!(binding.authority, AuthorityPosture::DENY_ALL);
    assert!(binding.validate_integrity());
    assert_eq!(checked(runtime.read_local_checkpoint_binding_v1()), binding);
    assert_eq!(model.calls, 1);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), journal);
    assert_eq!(
        checked(
            runtime
                .binding
                .as_mut()
                .expect("persisted binding")
                .snapshot_bytes(),
        ),
        record
    );
    assert_eq!(checked(runtime.witness.snapshot_bytes()), witness);

    let mut changed = binding;
    changed.scope.objective_digest = Digest32::of_bytes(b"changed diagnostic objective");
    assert!(!changed.validate_integrity());
}

#[test]
fn local_checkpoint_binding_rejects_pending_or_unavailable_or_drifted_witness() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = checked(NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        prepared(),
        witness.clone(),
    ));
    let mut model = FakeModel::new();
    witness.fail_next_compare_and_swap();
    let first = input(/*sequence*/ 1, Digest32::ZERO);
    assert!(matches!(
        runtime.tick(&mut model, first.clone()),
        Err(NeuronRuntimeError::WitnessAfterCommit { .. })
    ));
    let journal = checked(runtime.journal.snapshot_bytes());
    let record = checked(
        runtime
            .binding
            .as_mut()
            .expect("persisted binding")
            .snapshot_bytes(),
    );
    let cas_calls = witness.cas_calls.load(Ordering::SeqCst);
    assert!(matches!(
        runtime.read_local_checkpoint_binding_v1(),
        Err(NeuronRuntimeError::PendingReconciliation)
    ));
    assert_eq!(witness.cas_calls.load(Ordering::SeqCst), cas_calls);
    checked(runtime.tick(&mut model, first));
    let anchor = checked(runtime.current_anchor()).expect("reconciled anchor");
    assert_eq!(model.calls, 1);
    let cas_calls = witness.cas_calls.load(Ordering::SeqCst);
    witness.fail_current.store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        runtime.read_local_checkpoint_binding_v1(),
        Err(NeuronRuntimeError::Witness(WitnessStoreError::Unavailable))
    ));
    let drifted = JournalAnchor {
        sequence: anchor.sequence + 1,
        checkpoint_digest: Digest32::of_bytes(b"independent successor"),
    };
    *checked(witness.current.lock()) = Some(drifted);
    assert!(matches!(
        runtime.read_local_checkpoint_binding_v1(),
        Err(NeuronRuntimeError::RecoveryWitnessMismatch)
    ));
    *checked(witness.current.lock()) = Some(anchor);
    assert_eq!(
        checked(runtime.read_local_checkpoint_binding_v1()).anchor,
        anchor
    );
    assert_eq!(witness.cas_calls.load(Ordering::SeqCst), cas_calls);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), journal);
    assert_eq!(
        checked(
            runtime
                .binding
                .as_mut()
                .expect("persisted binding")
                .snapshot_bytes(),
        ),
        record
    );
    assert_eq!(model.calls, 1);
}

#[test]
fn local_checkpoint_binding_never_relabels_a_legacy_committed_journal() {
    let fixture = Fixture::new();
    let native = native_config();
    let mut runtime = checked(NeuronRuntime::bootstrap(
        fixture.file(),
        native.clone(),
        scope(),
        /*max_records*/ 16,
        runtime_config(&native),
        file_witness(&fixture),
    ));
    let mut model = FakeModel::new();
    checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
    let journal = checked(runtime.journal.snapshot_bytes());
    let witness = checked(runtime.witness.snapshot_bytes());
    assert!(matches!(
        runtime.read_local_checkpoint_binding_v1(),
        Err(NeuronRuntimeError::Binding(
            NeuronRuntimeBindingErrorV2::Missing
        ))
    ));
    assert_eq!(checked(runtime.journal.snapshot_bytes()), journal);
    assert_eq!(checked(runtime.witness.snapshot_bytes()), witness);
    assert_eq!(model.calls, 1);
}
