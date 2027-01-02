use super::*;
use crate::cell_test_support::FixtureValue;

use pretty_assertions::assert_eq;

use crate::FileAnchorWitnessStore;
use crate::NeuronRuntimeBindingErrorV2;
use crate::NeuronRuntimeBindingV2;
use crate::runtime_binding::RuntimeBindingRecordV2;

fn prepared() -> NeuronRuntimeBindingV2 {
    let native = native_config();
    checked(NeuronRuntimeBindingV2::new(
        native.clone(),
        runtime_config(&native),
    ))
}

fn file_witness(fixture: &Fixture) -> FileAnchorWitnessStore {
    checked(FileAnchorWitnessStore::open(
        fixture.named_file("witness"),
        scope(),
        native_config().generation,
        /*max_records*/ 16,
    ))
}

fn start(fixture: &Fixture) -> NeuronRuntime<FileAnchorWitnessStore> {
    checked(NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        prepared(),
        file_witness(fixture),
    ))
}

#[test]
fn cold_bound_recovery_rejects_encoder_changes_even_with_a_valid_replacement_record() {
    let fixture = Fixture::new();
    let mut model = FakeModel::new();
    let (first, anchor, published) = {
        let mut runtime = start(&fixture);
        let first = checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
        let anchor = checked(runtime.current_anchor()).fixture_value("committed anchor");
        let published =
            checked(runtime.canonical_checkpoint(&first.tick, /*expires_unix_ms*/ 10_000));
        (first, anchor, published)
    };
    let journal = checked(fs::read(fixture.0.join("journal")));
    let witness = checked(fs::read(fixture.0.join("witness")));
    let original_record = checked(fs::read(fixture.0.join("binding")));
    let native = native_config();
    let mut changed_config = runtime_config(&native);
    changed_config.encoder_digest = Digest32::of_bytes(b"different encoder after cold restart");
    let changed = checked(NeuronRuntimeBindingV2::new(native, changed_config));
    let rejected = NeuronRuntime::recover_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        changed.clone(),
        anchor,
        file_witness(&fixture),
    );
    assert!(matches!(
        rejected,
        Err(NeuronRuntimeError::Binding(
            NeuronRuntimeBindingErrorV2::Mismatch
        ))
    ));
    assert_eq!(
        checked(fs::read(fixture.0.join("binding"))),
        original_record
    );

    let replacement = Fixture::new();
    drop(checked(RuntimeBindingRecordV2::bootstrap(
        replacement.named_file("binding"),
        scope(),
        changed.clone(),
    )));
    let replacement_record = checked(fs::read(replacement.0.join("binding")));
    checked(fs::write(fixture.0.join("binding"), &replacement_record));
    let rejected = NeuronRuntime::recover_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        changed,
        anchor,
        file_witness(&fixture),
    );
    assert!(matches!(
        rejected,
        Err(NeuronRuntimeError::Journal(JournalError::ContextMismatch))
    ));
    assert_eq!(model.calls, 1);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), journal);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness);
    assert_eq!(
        checked(fs::read(fixture.0.join("binding"))),
        replacement_record
    );

    checked(fs::write(fixture.0.join("binding"), original_record));
    let mut recovered = checked(NeuronRuntime::recover_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        prepared(),
        anchor,
        file_witness(&fixture),
    ));
    assert_eq!(
        checked(recovered.canonical_checkpoint(&first.tick, /*expires_unix_ms*/ 10_000)),
        published
    );
    assert_eq!(checked(recovered.current_anchor()), Some(anchor));
    checked(recovered.tick(&mut model, input(/*sequence*/ 2, anchor.checkpoint_digest)));
    assert_eq!(model.calls, 2);
}

#[test]
fn legacy_journal_cannot_be_upgraded_by_bootstrap_or_a_fresh_binding_sidecar() {
    let fixture = Fixture::new();
    let mut model = FakeModel::new();
    let native = native_config();
    let anchor = {
        let mut legacy = checked(NeuronRuntime::bootstrap(
            fixture.file(),
            native.clone(),
            scope(),
            /*max_records*/ 16,
            runtime_config(&native),
            file_witness(&fixture),
        ));
        checked(legacy.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
        checked(legacy.current_anchor()).fixture_value("legacy anchor")
    };
    let journal = checked(fs::read(fixture.0.join("journal")));
    let witness = checked(fs::read(fixture.0.join("witness")));
    let result = NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        prepared(),
        file_witness(&fixture),
    );
    assert!(matches!(
        result,
        Err(NeuronRuntimeError::BootstrapWitnessPresent)
    ));
    let result = NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        prepared(),
        MemoryWitness::default(),
    );
    assert!(matches!(
        result,
        Err(NeuronRuntimeError::BootstrapRequiresEmptyJournal)
    ));
    assert_eq!(
        checked(fs::read(fixture.0.join("binding"))),
        Vec::<u8>::new()
    );
    drop(checked(RuntimeBindingRecordV2::bootstrap(
        fixture.named_file("binding"),
        scope(),
        prepared(),
    )));
    let record = checked(fs::read(fixture.0.join("binding")));
    let result = NeuronRuntime::recover_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        prepared(),
        anchor,
        file_witness(&fixture),
    );
    assert!(matches!(
        result,
        Err(NeuronRuntimeError::Journal(JournalError::ContextMismatch))
    ));
    assert_eq!(model.calls, 1);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), journal);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness);
    assert_eq!(checked(fs::read(fixture.0.join("binding"))), record);
}

#[test]
fn witnessed_native_identity_rejects_replaced_kernel_generation_and_width_bindings() {
    let fixture = Fixture::new();
    let mut model = FakeModel::new();
    let anchor = {
        let mut runtime = start(&fixture);
        checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
        checked(runtime.current_anchor()).fixture_value("committed anchor")
    };
    let journal = checked(fs::read(fixture.0.join("journal")));
    let witness = checked(fs::read(fixture.0.join("witness")));
    type ConfigMutation = (&'static str, fn(&mut SparseConfig));
    let mutations: &[ConfigMutation] = &[
        ("kernel", |n| n.temporal_decay_q24 = Q / 4),
        ("generation", |n| {
            n.generation = checked(Generation::new(/*value*/ 2))
        }),
        ("width", |n| n.width = 10),
    ];
    for (name, mutate) in mutations {
        let mut native = native_config();
        mutate(&mut native);
        let changed = checked(NeuronRuntimeBindingV2::new(
            native.clone(),
            runtime_config(&native),
        ));
        assert_ne!(
            changed.native_config_digest(),
            prepared().native_config_digest()
        );
        if *name == "kernel" {
            assert_eq!(changed.tuple_digest(), prepared().tuple_digest());
        }
        let replacement = Fixture::new();
        drop(checked(RuntimeBindingRecordV2::bootstrap(
            replacement.named_file("binding"),
            scope(),
            changed.clone(),
        )));
        let bytes = checked(fs::read(replacement.0.join("binding")));
        checked(fs::write(fixture.0.join("binding"), &bytes));
        let result = NeuronRuntime::recover_bound_v2(
            fixture.file(),
            fixture.named_file("binding"),
            scope(),
            /*max_records*/ 16,
            changed,
            anchor,
            file_witness(&fixture),
        );
        assert!(
            matches!(
                result,
                Err(NeuronRuntimeError::Journal(JournalError::ContextMismatch))
            ),
            "replaced {name} binding must not reattribute the old journal"
        );
        assert_eq!(model.calls, 1);
        assert_eq!(checked(fs::read(fixture.0.join("journal"))), journal);
        assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness);
        assert_eq!(checked(fs::read(fixture.0.join("binding"))), bytes);
    }
}

#[test]
fn bound_bootstrap_resumes_identified_record_only_while_journal_and_witness_are_empty() {
    let fixture = Fixture::new();
    drop(checked(RuntimeBindingRecordV2::bootstrap(
        fixture.named_file("binding"),
        scope(),
        prepared(),
    )));
    let complete = checked(fs::read(fixture.0.join("binding")));
    let prefix = complete[..60].to_vec();
    checked(fs::write(fixture.0.join("binding"), &prefix));
    let native = native_config();
    let mut other = runtime_config(&native);
    other.weights_digest = Digest32::of_bytes(b"other weights");
    let result = NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        checked(NeuronRuntimeBindingV2::new(native, other)),
        file_witness(&fixture),
    );
    assert!(matches!(
        result,
        Err(NeuronRuntimeError::Binding(
            NeuronRuntimeBindingErrorV2::Mismatch
        ))
    ));
    assert_eq!(
        checked(fs::read(fixture.0.join("journal"))),
        Vec::<u8>::new()
    );
    assert_eq!(checked(fs::read(fixture.0.join("binding"))), prefix);
    drop(start(&fixture));
    let journal = checked(fs::read(fixture.0.join("journal")));
    let witness = checked(fs::read(fixture.0.join("witness")));
    assert!(!journal.is_empty());
    assert_eq!(checked(fs::read(fixture.0.join("binding"))), complete);
    let result = NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        prepared(),
        file_witness(&fixture),
    );
    assert!(matches!(
        result,
        Err(NeuronRuntimeError::BootstrapRequiresEmptyJournal)
    ));
    checked(fs::write(fixture.0.join("binding"), &prefix));
    let result = NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        prepared(),
        file_witness(&fixture),
    );
    assert!(matches!(
        result,
        Err(NeuronRuntimeError::BootstrapRequiresEmptyJournal)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), journal);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness);
    assert_eq!(checked(fs::read(fixture.0.join("binding"))), prefix);
}

#[test]
fn missing_binding_on_cold_recovery_never_creates_a_replacement() {
    let fixture = Fixture::new();
    let mut model = FakeModel::new();
    let anchor = {
        let mut runtime = start(&fixture);
        checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
        checked(runtime.current_anchor()).fixture_value("committed anchor")
    };
    let journal = checked(fs::read(fixture.0.join("journal")));
    let witness = checked(fs::read(fixture.0.join("witness")));
    checked(fs::remove_file(fixture.0.join("binding")));
    let result = NeuronRuntime::recover_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        prepared(),
        anchor,
        file_witness(&fixture),
    );
    assert!(matches!(
        result,
        Err(NeuronRuntimeError::Binding(
            NeuronRuntimeBindingErrorV2::Missing
        ))
    ));
    assert_eq!(model.calls, 1);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), journal);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness);
    assert_eq!(
        checked(fs::read(fixture.0.join("binding"))),
        Vec::<u8>::new()
    );
}

#[test]
fn bootstrap_holds_the_empty_journal_lock_before_binding_record_publication() {
    let fixture = Fixture::new();
    let result = NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.file(),
        scope(),
        /*max_records*/ 16,
        prepared(),
        file_witness(&fixture),
    );
    assert!(matches!(
        result,
        Err(NeuronRuntimeError::Binding(
            NeuronRuntimeBindingErrorV2::Storage(JournalError::Busy)
        ))
    ));
    assert_eq!(
        checked(fs::read(fixture.0.join("journal"))),
        Vec::<u8>::new()
    );
    drop(start(&fixture));
}

#[test]
fn bound_rollover_and_cold_chain_recovery_retain_the_same_runtime_identity() {
    let fixture = Fixture::new();
    let mut model = FakeModel::new();
    let anchor = {
        let mut runtime = checked(NeuronRuntime::bootstrap_bound_v2(
            fixture.file(),
            fixture.named_file("binding"),
            scope(),
            /*max_records*/ 2,
            prepared(),
            file_witness(&fixture),
        ));
        let mut before = Digest32::ZERO;
        for sequence in 1..=4 {
            if sequence == 3 {
                checked(runtime.rollover(fixture.named_file("segment-2"), /*max_records*/ 2));
            }
            let output = checked(runtime.tick(&mut model, input(sequence, before)));
            before = output.tick.checkpoint_after;
        }
        checked(runtime.current_anchor()).fixture_value("fourth checkpoint")
    };
    let binding = checked(fs::read(fixture.0.join("binding")));
    let mut recovered = checked(NeuronRuntime::recover_bound_chain_root_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 2,
        prepared(),
        file_witness(&fixture),
    ));
    let root_anchor = checked(recovered.current_anchor()).fixture_value("root checkpoint");
    assert_eq!(root_anchor.sequence, 2);
    checked(recovered.recover_next_segment(fixture.named_file("segment-2"), /*max_records*/ 2));
    assert_eq!(checked(recovered.current_anchor()), Some(anchor));
    checked(recovered.rollover(fixture.named_file("segment-3"), /*max_records*/ 2));
    let fifth =
        checked(recovered.tick(&mut model, input(/*sequence*/ 5, anchor.checkpoint_digest)));
    assert_eq!(model.calls, 5);
    assert_eq!(
        checked(recovered.current_anchor())
            .fixture_value("fifth checkpoint")
            .sequence,
        5
    );
    assert_eq!(
        checked(recovered.canonical_checkpoint(&fifth.tick, /*expires_unix_ms*/ 10_000))
            .encoder_digest,
        prepared().config.encoder_digest
    );
    drop(recovered);
    assert_eq!(checked(fs::read(fixture.0.join("binding"))), binding);
}

#[test]
fn bound_first_commit_reconciliation_uses_independent_intent_without_reexecuting_model() {
    let fixture = Fixture::new();
    let mut model = FakeModel::new();
    let witness = MemoryWitness::default();
    witness.fail_next_compare_and_swap();
    let anchor = {
        let mut runtime = checked(NeuronRuntime::bootstrap_bound_v2(
            fixture.file(),
            fixture.named_file("binding"),
            scope(),
            /*max_records*/ 16,
            prepared(),
            witness.clone(),
        ));
        match runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)) {
            Err(NeuronRuntimeError::WitnessAfterCommit { anchor, .. }) => anchor,
            result => panic!("expected pending first publication, got {result:?}"),
        }
    };
    let journal = checked(fs::read(fixture.0.join("journal")));
    let record = checked(fs::read(fixture.0.join("binding")));
    let recovered = checked(NeuronRuntime::recover_bound_bootstrap_anchored_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        prepared(),
        anchor,
        witness.clone(),
    ));
    assert_eq!(checked(recovered.current_anchor()), Some(anchor));
    assert_eq!(checked(witness.current()), Some(anchor));
    assert_eq!(model.calls, 1);
    drop(recovered);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), journal);
    assert_eq!(checked(fs::read(fixture.0.join("binding"))), record);
}
