use pretty_assertions::assert_eq;

use super::cold_replay_tests::binding;
use super::cold_replay_tests::recover;
use super::cold_replay_tests::start;
use super::*;
use crate::OperationStoreError;
use crate::operation_store::NeuronOperationStore;
use crate::operation_store::OperationRecovery;

#[test]
fn query_keeps_exact_results_and_checkpoint_rejects_modified_receipts() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let first_input = input(/*sequence*/ 1, Digest32::ZERO);
    let mut model = FakeModel::new();
    let mut runtime = start(&fixture, witness);
    let first = checked(runtime.tick(&mut model, first_input.clone()));
    let second_input = input(/*sequence*/ 2, first.tick.checkpoint_after);
    let second = checked(runtime.tick(&mut model, second_input.clone()));
    assert_eq!(
        checked(runtime.query_result(&first_input.tick_id, checked(first_input.semantic_digest()))),
        Some(first)
    );
    assert_eq!(
        checked(runtime.query_result(
            &second_input.tick_id,
            checked(second_input.semantic_digest())
        )),
        Some(second.clone())
    );
    assert_eq!(
        runtime.query_result(
            &second_input.tick_id,
            Digest32::of_bytes(b"different input")
        ),
        Err(NeuronRuntimeError::Operation(OperationStoreError::Conflict))
    );
    assert_eq!(
        checked(runtime.query_result(
            &checked(StableId::new("unknown")),
            Digest32::of_bytes(b"unknown")
        )),
        None
    );
    checked(runtime.canonical_checkpoint(&second.tick, /*expires_unix_ms*/ 1_900_000_000_000));
    for field in ["active", "resource", "calibration", "predecessor"] {
        let mut changed = second.tick.clone();
        match field {
            "active" => changed.active_indices.push(u32::MAX),
            "resource" => changed.resource_receipt.checkpoint_bytes += 1,
            "calibration" => changed.confidence_ppm ^= 1,
            "predecessor" => changed.checkpoint_before = Digest32::of_bytes(b"wrong predecessor"),
            _ => unreachable!(),
        }
        assert!(
            runtime
                .canonical_checkpoint(&changed, /*expires_unix_ms*/ 1_900_000_000_000)
                .is_err()
        );
    }
    let mut conflict = second_input;
    conflict.feature_vector_q24[0] += 1;
    conflict.input_feature_digest =
        canonical_feature_vector_digest_v1(&conflict.feature_vector_q24);
    assert_eq!(
        runtime.tick(&mut model, conflict),
        Err(NeuronRuntimeError::Operation(OperationStoreError::Conflict))
    );
    assert_eq!(model.calls, 2);
}

fn limited_owner(fixture: &Fixture, limit: usize) -> NeuronRuntime<MemoryWitness> {
    let mut runtime = checked(NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        binding(),
        MemoryWitness::default(),
    ));
    let mut operations = checked(NeuronOperationStore::open(
        fixture.named_file("operations"),
        scope(),
        runtime.config.generation,
        checked(runtime.config.semantic_digest()),
        limit,
        OperationRecovery::Bootstrap,
    ));
    checked(operations.finish_recovery());
    runtime.operations = Some(operations);
    runtime
}

#[test]
fn operation_capacity_and_exclusive_lock_precede_model_execution() {
    let fixture = Fixture::new();
    let mut runtime = limited_owner(&fixture, /*limit*/ 1);
    let locked = NeuronOperationStore::open(
        fixture.named_file("operations"),
        scope(),
        runtime.config.generation,
        checked(runtime.config.semantic_digest()),
        /*max_records*/ 1,
        OperationRecovery::Bootstrap,
    );
    assert_eq!(locked.err(), Some(OperationStoreError::Busy));
    let mut model = FakeModel::new();
    let first = checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
    let before = checked(fs::read(fixture.0.join("journal")));
    assert_eq!(
        runtime.tick(
            &mut model,
            input(/*sequence*/ 2, first.tick.checkpoint_after)
        ),
        Err(NeuronRuntimeError::Operation(OperationStoreError::Capacity))
    );
    assert_eq!(model.calls, 1);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), before);
    assert_eq!(
        checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO))),
        first
    );
    assert_eq!(model.calls, 1);
}

#[test]
fn operation_poison_after_real_read_only_io_failure_prevents_model_execution() {
    let fixture = Fixture::new();
    let seed = Fixture::new();
    let mut seed_model = FakeModel::new();
    let mut seed_runtime = start(&seed, MemoryWitness::default());
    checked(seed_runtime.tick(&mut seed_model, input(/*sequence*/ 1, Digest32::ZERO)));
    let record = seed_runtime
        .operations
        .as_ref()
        .expect("operation store")
        .latest()
        .expect("committed operation")
        .clone();
    let header = checked(fs::read(seed.0.join("operations")))[..144].to_vec();
    let mut runtime = checked(NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        binding(),
        MemoryWitness::default(),
    ));
    checked(fs::write(fixture.0.join("operations"), header));
    let mut operations = checked(NeuronOperationStore::open(
        checked(File::open(fixture.0.join("operations"))),
        scope(),
        runtime.config.generation,
        checked(runtime.config.semantic_digest()),
        /*max_records*/ 16,
        OperationRecovery::Bootstrap,
    ));
    let failure = operations
        .finish_recovery()
        .and_then(|()| operations.append(record));
    assert_eq!(failure, Err(OperationStoreError::Indeterminate));
    runtime.operations = Some(operations);
    let mut model = FakeModel::new();
    assert_eq!(
        runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)),
        Err(NeuronRuntimeError::Operation(OperationStoreError::Poisoned))
    );
    assert_eq!(model.calls, 0);
    assert_eq!(checked(runtime.current_anchor()), None);
}

#[test]
fn incomplete_operation_tail_repairs_only_after_exact_result_recovery() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let first_input = input(/*sequence*/ 1, Digest32::ZERO);
    let mut model = FakeModel::new();
    let expected = {
        let mut runtime = start(&fixture, witness.clone());
        checked(runtime.tick(&mut model, first_input.clone()))
    };
    let original = checked(fs::read(fixture.0.join("operations")));
    let mut file = fixture.named_file("operations");
    checked(file.seek(SeekFrom::End(0)));
    checked(file.write_all(&[0, 0, 0]));
    checked(file.sync_all());
    let mut runtime = recover(&fixture, witness);
    assert_eq!(checked(fs::read(fixture.0.join("operations"))), original);
    assert_eq!(
        checked(runtime.query_result(&first_input.tick_id, checked(first_input.semantic_digest()))),
        Some(expected)
    );
    assert_eq!(model.calls, 1);
}

#[test]
fn chain_replay_waits_for_the_independently_witnessed_segment() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut model = FakeModel::new();
    let first_input = input(/*sequence*/ 1, Digest32::ZERO);
    let (first, third, third_input) = {
        let mut runtime = checked(NeuronRuntime::bootstrap_durable_bound_v2(
            fixture.file(),
            fixture.named_file("binding"),
            fixture.named_file("operations"),
            scope(),
            /*max_records*/ 2,
            binding(),
            witness.clone(),
        ));
        let first = checked(runtime.tick(&mut model, first_input.clone()));
        let second = checked(runtime.tick(
            &mut model,
            input(/*sequence*/ 2, first.tick.checkpoint_after),
        ));
        checked(runtime.rollover(fixture.named_file("segment-2"), /*max_records*/ 2));
        // A new segment's seed has no local frame; full receipt reconstruction
        // must still verify the retained tick rather than trusting stored output.
        assert_eq!(
            checked(
                runtime.query_result(&first_input.tick_id, checked(first_input.semantic_digest()))
            ),
            Some(first.clone())
        );
        let third_input = input(/*sequence*/ 3, second.tick.checkpoint_after);
        let third = checked(runtime.tick(&mut model, third_input.clone()));
        (first, third, third_input)
    };
    let mut runtime = checked(NeuronRuntime::recover_durable_bound_chain_root_v2(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("operations"),
        scope(),
        /*max_records*/ 2,
        binding(),
        witness.clone(),
    ));
    assert_eq!(
        runtime.query_result(&first_input.tick_id, checked(first_input.semantic_digest())),
        Err(NeuronRuntimeError::PendingReconciliation)
    );
    assert_eq!(
        runtime.tick(&mut model, third_input.clone()),
        Err(NeuronRuntimeError::PendingReconciliation)
    );
    assert_eq!(model.calls, 3);
    checked(runtime.recover_next_segment(fixture.named_file("segment-2"), /*max_records*/ 2));
    assert_eq!(
        checked(runtime.query_result(&first_input.tick_id, checked(first_input.semantic_digest()))),
        Some(first)
    );
    assert_eq!(checked(runtime.tick(&mut model, third_input)), third);
    assert_eq!(model.calls, 3);
    let fourth = checked(runtime.tick(
        &mut model,
        input(/*sequence*/ 4, third.tick.checkpoint_after),
    ));
    assert_eq!(
        checked(witness.current()),
        Some(JournalAnchor {
            sequence: 4,
            checkpoint_digest: fourth.tick.checkpoint_after
        })
    );
    assert_eq!(model.calls, 4);
}

#[test]
fn durable_recovery_rejects_complete_model_and_calibration_config_drift() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut model = FakeModel::new();
    {
        let mut runtime = start(&fixture, witness.clone());
        checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
    }
    let before = checked(fs::read(fixture.0.join("operations")));
    let anchor = checked(witness.current()).expect("witness");
    for field in [
        "encoder",
        "manifest",
        "weights",
        "tokenizer",
        "calibration",
        "ood",
    ] {
        let native = native_config();
        let mut config = runtime_config(&native);
        let replacement = Digest32::of_bytes(format!("changed-{field}").as_bytes());
        match field {
            "encoder" => config.encoder_digest = replacement,
            "manifest" => config.model_manifest_digest = replacement,
            "weights" => config.weights_digest = replacement,
            "tokenizer" => config.tokenizer_digest = replacement,
            "calibration" => config.calibration.calibration_artifact_digest = replacement,
            "ood" => config.calibration.ood_artifact_digest = replacement,
            _ => unreachable!(),
        }
        let changed = checked(crate::NeuronRuntimeBindingV2::new(native, config));
        assert!(
            NeuronRuntime::recover_durable_bound_v2(
                fixture.file(),
                fixture.named_file("binding"),
                fixture.named_file("operations"),
                scope(),
                /*max_records*/ 16,
                changed,
                anchor,
                witness.clone(),
            )
            .is_err()
        );
        assert_eq!(checked(fs::read(fixture.0.join("operations"))), before);
    }
    assert_eq!(model.calls, 1);
}

#[test]
fn durable_deletion_starts_a_fresh_generation_without_old_results() {
    let fixture = Fixture::new();
    let mut model = FakeModel::new();
    let first_input = input(/*sequence*/ 1, Digest32::ZERO);
    let predecessor = {
        let mut old = start(&fixture, MemoryWitness::default());
        let output = checked(old.tick(&mut model, first_input.clone()));
        JournalAnchor {
            sequence: 1,
            checkpoint_digest: output.tick.checkpoint_after,
        }
    };
    let mut native = native_config();
    native.generation = checked(Generation::new(/*value*/ 2));
    let config = runtime_config(&native);
    let successor = checked(crate::NeuronRuntimeBindingV2::new(native, config));
    let plan = NeuronDeletionRebuildPlanV1 {
        rebuild_id: checked(StableId::new("neuron-rebuild:durable")),
        predecessor_generation: checked(Generation::new(/*value*/ 1)),
        successor_generation: checked(Generation::new(/*value*/ 2)),
        predecessor_checkpoint_digest: predecessor.checkpoint_digest,
        withdrawal_registry_head_digest: Digest32::of_bytes(b"withdrawal-head"),
        withdrawal_event_digest: Digest32::of_bytes(b"withdrawal-event"),
        retained_dataset_set_digest: Digest32::of_bytes(b"retained-datasets"),
        source_event_set_digest: Digest32::of_bytes(b"retained-events"),
        retained_event_count: 10,
        deleted_event_count: 2,
    };
    let (mut runtime, receipt) = checked(NeuronRuntime::bootstrap_durable_bound_after_deletion_v2(
        fixture.named_file("new-journal"),
        fixture.named_file("new-binding"),
        fixture.named_file("new-operations"),
        scope(),
        /*max_records*/ 16,
        successor,
        MemoryWitness::default(),
        predecessor,
        &plan,
    ));
    assert!(!receipt.state_reused);
    assert_eq!(checked(runtime.current_anchor()), None);
    assert_eq!(
        checked(runtime.query_result(&first_input.tick_id, checked(first_input.semantic_digest()))),
        None
    );
    let next = checked(runtime.tick(&mut model, first_input));
    assert_eq!(next.tick.checkpoint_before, Digest32::ZERO);
    assert_ne!(next.tick.checkpoint_after, predecessor.checkpoint_digest);
    assert_eq!(model.calls, 2);
}
