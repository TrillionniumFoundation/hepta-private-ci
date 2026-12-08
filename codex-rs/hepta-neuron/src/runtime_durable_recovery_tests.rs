use pretty_assertions::assert_eq;

use super::cold_replay_tests::binding;
use super::cold_replay_tests::recover_first;
use super::cold_replay_tests::start;
use super::*;
use crate::OperationStoreError;

fn snapshots(fixture: &Fixture) -> [Vec<u8>; 3] {
    ["journal", "binding", "operations"].map(|name| checked(fs::read(fixture.0.join(name))))
}

fn prepare_first(
    fixture: &Fixture,
    model: &mut FakeModel,
) -> (MemoryWitness, JournalAnchor, NeuronRuntimeOutputV1) {
    let witness = MemoryWitness::default();
    let mut runtime = start(fixture, witness.clone());
    witness.fail_next_compare_and_swap();
    let error = runtime
        .tick(model, input(/*sequence*/ 1, Digest32::ZERO))
        .expect_err("first publication interrupted");
    let NeuronRuntimeError::WitnessAfterCommit { anchor, .. } = error else {
        panic!("unexpected failure: {error:?}");
    };
    // The anchor is retained from the live API response independently. Reading
    // the output here supplies only an equality oracle for exact retained data.
    let output = runtime
        .operations
        .as_ref()
        .expect("operations")
        .latest()
        .expect("prepared")
        .output
        .clone();
    assert_eq!(checked(witness.current()), None);
    (witness, anchor, output)
}

fn partial_first_journal(fixture: &Fixture) {
    let original = checked(fs::read(fixture.0.join("journal")));
    checked(fs::write(fixture.0.join("journal"), &original[..136 + 9]));
    checked(fixture.file().sync_all());
}

fn append_operation_tail(fixture: &Fixture) {
    let mut file = fixture.named_file("operations");
    checked(file.seek(SeekFrom::End(0)));
    checked(file.write_all(&[0, 0, 0]));
    checked(file.sync_all());
}

#[test]
fn independently_retained_first_anchor_recovers_prepared_before_complete_journal() {
    let fixture = Fixture::new();
    let mut model = FakeModel::new();
    let (witness, expected_first, expected_output) = prepare_first(&fixture, &mut model);
    let complete_operations = checked(fs::read(fixture.0.join("operations")));
    partial_first_journal(&fixture);
    append_operation_tail(&fixture);
    let mut recovered = recover_first(&fixture, witness.clone(), expected_first);
    let first_input = input(/*sequence*/ 1, Digest32::ZERO);
    assert_eq!(
        checked(
            recovered.query_result(&first_input.tick_id, checked(first_input.semantic_digest()))
        ),
        Some(expected_output.clone())
    );
    assert_eq!(
        checked(recovered.tick(&mut model, first_input)),
        expected_output
    );
    assert_eq!(
        checked(fs::read(fixture.0.join("operations"))),
        complete_operations
    );
    assert_eq!(checked(recovered.current_anchor()), Some(expected_first));
    assert_eq!(checked(witness.current()), Some(expected_first));
    assert_eq!(model.calls, 1);
}

#[test]
fn absent_or_mismatched_independent_first_witness_never_authorizes_repair() {
    let fixture = Fixture::new();
    let mut model = FakeModel::new();
    let (witness, expected_first, _) = prepare_first(&fixture, &mut model);
    partial_first_journal(&fixture);
    append_operation_tail(&fixture);
    let before = snapshots(&fixture);
    assert_eq!(
        NeuronRuntime::recover_durable_bound_v2(
            fixture.file(),
            fixture.named_file("binding"),
            fixture.named_file("operations"),
            scope(),
            /*max_records*/ 16,
            binding(),
            expected_first,
            witness.clone(),
        )
        .err(),
        Some(NeuronRuntimeError::RecoveryWitnessMismatch)
    );
    for wrong in [
        JournalAnchor {
            sequence: 1,
            checkpoint_digest: Digest32::ZERO,
        },
        JournalAnchor {
            sequence: 1,
            checkpoint_digest: Digest32::of_bytes(b"unrelated initialization"),
        },
    ] {
        assert!(
            NeuronRuntime::recover_durable_bound_bootstrap_anchored_v2(
                fixture.file(),
                fixture.named_file("binding"),
                fixture.named_file("operations"),
                scope(),
                /*max_records*/ 16,
                binding(),
                wrong,
                witness.clone(),
            )
            .is_err()
        );
        assert_eq!(snapshots(&fixture), before);
    }
    assert_eq!(checked(witness.current()), None);
    assert_eq!(model.calls, 1);
}

#[test]
fn operation_store_never_reconstructs_acknowledged_missing_journal_history() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut model = FakeModel::new();
    {
        let mut runtime = start(&fixture, witness.clone());
        checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
    }
    let anchor = checked(witness.current()).expect("published anchor");
    partial_first_journal(&fixture);
    append_operation_tail(&fixture);
    let before = snapshots(&fixture);
    assert_eq!(
        NeuronRuntime::recover_durable_bound_v2(
            fixture.file(),
            fixture.named_file("binding"),
            fixture.named_file("operations"),
            scope(),
            /*max_records*/ 16,
            binding(),
            anchor,
            witness.clone(),
        )
        .err(),
        Some(NeuronRuntimeError::Journal(
            JournalError::AcknowledgedHistoryMissing
        ))
    );
    assert!(
        NeuronRuntime::recover_durable_bound_bootstrap_anchored_v2(
            fixture.file(),
            fixture.named_file("binding"),
            fixture.named_file("operations"),
            scope(),
            /*max_records*/ 16,
            binding(),
            anchor,
            witness.clone(),
        )
        .is_err()
    );
    assert_eq!(snapshots(&fixture), before);
    assert_eq!(checked(witness.current()), Some(anchor));
    assert_eq!(model.calls, 1);
}

#[test]
fn missing_acknowledged_operation_record_rejects_before_tail_repair() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut model = FakeModel::new();
    {
        let mut runtime = start(&fixture, witness.clone());
        checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
    }
    let anchor = checked(witness.current()).expect("published anchor");
    let original = checked(fs::read(fixture.0.join("operations")));
    checked(fs::write(
        fixture.0.join("operations"),
        &original[..144 + 3],
    ));
    checked(fixture.named_file("operations").sync_all());
    let before = snapshots(&fixture);
    assert_eq!(
        NeuronRuntime::recover_durable_bound_v2(
            fixture.file(),
            fixture.named_file("binding"),
            fixture.named_file("operations"),
            scope(),
            /*max_records*/ 16,
            binding(),
            anchor,
            witness.clone(),
        )
        .err(),
        Some(NeuronRuntimeError::Operation(OperationStoreError::Conflict))
    );
    assert_eq!(snapshots(&fixture), before);
    assert_eq!(checked(witness.current()), Some(anchor));
    assert_eq!(model.calls, 1);
}

fn change_first_result(fixture: &Fixture, field: &str) {
    let original = checked(fs::read(fixture.0.join("operations")));
    let length = u32::from_be_bytes(original[144..148].try_into().expect("length")) as usize;
    let mut record: serde_json::Value =
        checked(serde_json::from_slice(&original[148..148 + length]));
    match field {
        "active" => record["output"]["tick"]["activeIndices"] = serde_json::json!([9999]),
        "confidence" => {
            let value = record["output"]["tick"]["confidencePpm"]
                .as_u64()
                .expect("confidence");
            record["output"]["tick"]["confidencePpm"] = serde_json::json!(value ^ 1);
        }
        "sparsity" => {
            let value = record["output"]["signal"]["activationSparsityPpm"]
                .as_u64()
                .expect("sparsity");
            record["output"]["signal"]["activationSparsityPpm"] = serde_json::json!(value ^ 1);
        }
        "checkpoint" | "amplification" => {
            let name = if field == "checkpoint" {
                "checkpointBytes"
            } else {
                "writeAmplificationPpm"
            };
            let value = record["output"]["tick"]["resourceReceipt"][name]
                .as_u64()
                .expect("resource");
            record["output"]["tick"]["resourceReceipt"][name] = serde_json::json!(value + 1);
        }
        "model" => {
            record["output"]["modelRuntime"]["weightsDigest"] =
                serde_json::json!(Digest32::of_bytes(b"other weights").to_string())
        }
        _ => unreachable!(),
    }
    let payload = checked(serde_json::to_vec(&record));
    let mut changed = original[..144].to_vec();
    changed.extend_from_slice(&checked(u32::try_from(payload.len())).to_be_bytes());
    changed.extend_from_slice(&payload);
    changed.extend_from_slice(Digest32::of_bytes(&payload).as_array());
    changed.extend_from_slice(&original[148 + length + 32..]);
    changed.extend_from_slice(&[0, 0, 0]);
    checked(fs::write(fixture.0.join("operations"), changed));
    checked(fixture.named_file("operations").sync_all());
}

#[test]
fn rechecks_all_derived_result_fields_before_pending_first_repair() {
    for field in ["active", "sparsity", "checkpoint", "amplification", "model"] {
        let fixture = Fixture::new();
        let mut model = FakeModel::new();
        let (witness, expected_first, _) = prepare_first(&fixture, &mut model);
        partial_first_journal(&fixture);
        change_first_result(&fixture, field);
        let before = snapshots(&fixture);
        assert!(
            NeuronRuntime::recover_durable_bound_bootstrap_anchored_v2(
                fixture.file(),
                fixture.named_file("binding"),
                fixture.named_file("operations"),
                scope(),
                /*max_records*/ 16,
                binding(),
                expected_first,
                witness.clone(),
            )
            .is_err(),
            "changed {field}"
        );
        assert_eq!(snapshots(&fixture), before, "changed {field}");
        assert_eq!(checked(witness.current()), None);
        assert_eq!(model.calls, 1);
    }
}

#[test]
fn older_complete_result_is_verified_even_when_latest_record_is_unchanged() {
    for field in [
        "active",
        "confidence",
        "sparsity",
        "checkpoint",
        "amplification",
        "model",
    ] {
        let fixture = Fixture::new();
        let witness = MemoryWitness::default();
        let mut model = FakeModel::new();
        {
            let mut runtime = start(&fixture, witness.clone());
            let first = checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
            checked(runtime.tick(
                &mut model,
                input(/*sequence*/ 2, first.tick.checkpoint_after),
            ));
        }
        let anchor = checked(witness.current()).expect("latest independent anchor");
        change_first_result(&fixture, field);
        let before = snapshots(&fixture);
        assert!(
            NeuronRuntime::recover_durable_bound_v2(
                fixture.file(),
                fixture.named_file("binding"),
                fixture.named_file("operations"),
                scope(),
                /*max_records*/ 16,
                binding(),
                anchor,
                witness.clone(),
            )
            .is_err(),
            "changed historical {field}"
        );
        assert_eq!(snapshots(&fixture), before, "changed historical {field}");
        assert_eq!(checked(witness.current()), Some(anchor));
        assert_eq!(model.calls, 2);
    }
}

struct WitnessDriftModel {
    model: FakeModel,
    witness: MemoryWitness,
}

impl NeuronModelPort for WitnessDriftModel {
    fn execute(
        &mut self,
        request: &NeuronModelRequestV1,
    ) -> Result<NeuronModelOutputV1, NeuronModelError> {
        let output = self.model.execute(request)?;
        *self.witness.current.lock().expect("witness lock") = Some(JournalAnchor {
            sequence: 7,
            checkpoint_digest: Digest32::of_bytes(b"changed independent frontier"),
        });
        Ok(output)
    }
}

#[test]
fn witness_drift_after_model_execution_rejects_before_journal_append() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let before = checked(fs::read(fixture.0.join("journal")));
    let mut model = WitnessDriftModel {
        model: FakeModel::new(),
        witness,
    };
    assert_eq!(
        runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)),
        Err(NeuronRuntimeError::RecoveryWitnessMismatch)
    );
    assert_eq!(checked(runtime.current_anchor()), None);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), before);
    assert_eq!(model.model.calls, 1);
    assert_eq!(
        runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)),
        Err(NeuronRuntimeError::RecoveryWitnessMismatch)
    );
    assert_eq!(model.model.calls, 1);
}

#[test]
fn acknowledged_root_and_intermediate_damage_never_repairs_any_chain_file() {
    for mode in ["legacy", "bound", "durable"] {
        for damaged in ["journal", "segment-2"] {
            let fixture = Fixture::new();
            let witness = MemoryWitness::default();
            let native = native_config();
            let config = runtime_config(&native);
            let retained_binding = binding();
            let mut model = FakeModel::new();
            {
                let mut runtime = if mode == "legacy" {
                    checked(NeuronRuntime::bootstrap(
                        fixture.file(),
                        native.clone(),
                        scope(),
                        /*max_records*/ 1,
                        config.clone(),
                        witness.clone(),
                    ))
                } else {
                    checked(NeuronRuntime::bootstrap_durable_bound_v2(
                        fixture.file(),
                        fixture.named_file("binding"),
                        fixture.named_file("operations"),
                        scope(),
                        /*max_records*/ 1,
                        retained_binding.clone(),
                        witness.clone(),
                    ))
                };
                let first =
                    checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
                checked(runtime.rollover(fixture.named_file("segment-2"), /*max_records*/ 1));
                let second = checked(runtime.tick(
                    &mut model,
                    input(/*sequence*/ 2, first.tick.checkpoint_after),
                ));
                checked(runtime.rollover(fixture.named_file("segment-3"), /*max_records*/ 1));
                checked(runtime.tick(
                    &mut model,
                    input(/*sequence*/ 3, second.tick.checkpoint_after),
                ));
            }
            if mode != "legacy" {
                append_operation_tail(&fixture);
            }
            let damaged_file = fixture.named_file(damaged);
            let length = checked(damaged_file.metadata()).len();
            checked(damaged_file.set_len(length - 1));
            checked(damaged_file.sync_all());
            let before = ["journal", "segment-2", "segment-3", "binding", "operations"]
                .into_iter()
                .filter(|name| fixture.0.join(name).exists())
                .map(|name| (name, checked(fs::read(fixture.0.join(name)))))
                .collect::<Vec<_>>();
            let recovered = match mode {
                "legacy" => NeuronRuntime::recover_chain_root(
                    fixture.file(),
                    native,
                    scope(),
                    /*max_records*/ 1,
                    config,
                    witness.clone(),
                ),
                "bound" => NeuronRuntime::recover_bound_chain_root_v2(
                    fixture.file(),
                    fixture.named_file("binding"),
                    scope(),
                    /*max_records*/ 1,
                    retained_binding,
                    witness.clone(),
                ),
                "durable" => NeuronRuntime::recover_durable_bound_chain_root_v2(
                    fixture.file(),
                    fixture.named_file("binding"),
                    fixture.named_file("operations"),
                    scope(),
                    /*max_records*/ 1,
                    retained_binding,
                    witness.clone(),
                ),
                _ => unreachable!(),
            };
            if damaged == "journal" {
                assert_eq!(
                    recovered.err(),
                    Some(NeuronRuntimeError::Journal(
                        JournalError::AcknowledgedHistoryMissing
                    ))
                );
            } else {
                let mut runtime = checked(recovered);
                assert_eq!(
                    runtime.recover_next_segment(
                        fixture.named_file("segment-2"),
                        /*max_records*/ 1
                    ),
                    Err(NeuronRuntimeError::Journal(
                        JournalError::AcknowledgedHistoryMissing
                    ))
                );
            }
            for (name, bytes) in before {
                assert_eq!(
                    checked(fs::read(fixture.0.join(name))),
                    bytes,
                    "{mode} {damaged} {name}"
                );
            }
            assert_eq!(
                checked(witness.current()).expect("latest witness").sequence,
                3
            );
            assert_eq!(model.calls, 3);
        }
    }
}
