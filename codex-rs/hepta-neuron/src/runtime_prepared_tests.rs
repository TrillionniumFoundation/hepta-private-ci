//! Actual feature-receipt adapter and journal; the model is a labelled protocol
//! fixture, not a deployed inference worker or learned-capability experiment.

use super::*;
use crate::FileAnchorWitnessStore;
use crate::InferenceControlModelPort;
use crate::NeuronInferenceControlPort;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use pretty_assertions::assert_eq;

#[derive(Default)]
struct FeatureControl {
    calls: usize,
    corrupt: bool,
}

impl NeuronInferenceControlPort for FeatureControl {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        let mut drive = vec![0; request.expected_output_width];
        drive[0] = 4 * request.feature_vector_q24[0];
        let mut receipt = checked(build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: Digest32::of_bytes(b"manifest"),
                weights_digest: request.weights_digest,
                tokenizer_digest: Digest32::of_bytes(b"tokenizer"),
                preprocessor_digest: Digest32::of_bytes(b"preprocessor"),
                quantization_digest: Digest32::of_bytes(b"quantization"),
                runtime_digest: Digest32::of_bytes(b"runtime"),
                device_digest: Digest32::of_bytes(b"device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: drive,
                prediction_q24: vec![0; request.expected_output_width],
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 2048,
                queue_age_micros: 3,
                latency_micros: 17,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        ));
        if self.corrupt {
            receipt.receipt_digest = Digest32::of_bytes(b"corrupt model receipt");
        }
        Ok(receipt)
    }
}

fn start(fixture: &Fixture, witness: MemoryWitness) -> NeuronRuntime<MemoryWitness> {
    let native = native_config();
    checked(NeuronRuntime::bootstrap(
        fixture.file(),
        native.clone(),
        scope(),
        /*max_records*/ 16,
        runtime_config(&native),
        witness,
    ))
}

#[test]
fn prepare_has_no_durable_effect_and_commit_matches_actual_model_preview() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let before = checked(runtime.journal.snapshot_bytes());
    let mut control = FeatureControl::default();
    let prepared = checked(runtime.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        input(/*sequence*/ 1, Digest32::ZERO),
    ));
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before);
    assert_eq!(checked(runtime.current_anchor()), None);
    assert_eq!(checked(witness.current()), None);
    assert_eq!(prepared.input(), &input(/*sequence*/ 1, Digest32::ZERO));
    assert_eq!(prepared.preview().signal.signals_q24, vec![Q, 0, 0, 0, 0]);
    assert!(!prepared.preview().tick.abstain);
    let checkpoint = prepared.checkpoint().clone();
    let mut expected = prepared.preview().clone();
    let output = checked(runtime.commit_prepared(prepared));
    expected.tick.resource_receipt.execution_micros = output.tick.resource_receipt.execution_micros;
    assert_eq!(output, expected);
    assert_eq!(checked(runtime.journal.current()), Some(&checkpoint));
    assert_eq!(
        checked(witness.current()),
        checked(runtime.current_anchor())
    );
    assert_eq!(control.calls, 1);
    assert_ne!(checked(runtime.journal.snapshot_bytes()), before);
}

#[test]
fn dropped_preparation_does_not_publish() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let before = checked(runtime.journal.snapshot_bytes());
    let mut control = FeatureControl::default();
    drop(checked(runtime.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        input(/*sequence*/ 1, Digest32::ZERO),
    )));
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before);
    assert_eq!(
        (
            checked(runtime.current_anchor()),
            checked(witness.current())
        ),
        (None, None)
    );
    assert_eq!(control.calls, 1);
}

#[test]
fn foreign_owner_and_competing_preparation_cannot_advance_state() {
    let first = Fixture::new();
    let second = Fixture::new();
    let mut a = start(&first, MemoryWitness::default());
    let mut b = start(&second, MemoryWitness::default());
    let mut control = FeatureControl::default();
    let foreign = checked(a.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        input(/*sequence*/ 1, Digest32::ZERO),
    ));
    assert_eq!(
        b.commit_prepared(foreign),
        Err(NeuronRuntimeError::CheckpointMismatch)
    );
    assert_eq!(checked(b.current_anchor()), None);
    let pending = checked(a.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        input(/*sequence*/ 1, Digest32::ZERO),
    ));
    let competing = checked(a.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        input(/*sequence*/ 1, Digest32::ZERO),
    ));
    checked(a.commit_prepared(pending));
    let after = checked(a.journal.snapshot_bytes());
    assert_eq!(
        a.commit_prepared(competing),
        Err(NeuronRuntimeError::CheckpointMismatch)
    );
    assert_eq!(checked(a.journal.snapshot_bytes()), after);
    assert_eq!(control.calls, 3);
}

#[test]
fn invalid_request_or_witness_is_rejected_before_inference() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let before = checked(runtime.journal.snapshot_bytes());
    let mut control = FeatureControl::default();
    let bad = input(/*sequence*/ 2, Digest32::ZERO);
    assert!(matches!(
        runtime
            .prepare_with_inference_control(&mut InferenceControlModelPort::new(&mut control), bad),
        Err(NeuronRuntimeError::InvalidInput)
    ));
    witness.fail_current.store(true, Ordering::SeqCst);
    assert!(matches!(
        runtime.prepare_with_inference_control(
            &mut InferenceControlModelPort::new(&mut control),
            input(/*sequence*/ 1, Digest32::ZERO)
        ),
        Err(NeuronRuntimeError::Witness(WitnessStoreError::Unavailable))
    ));
    assert_eq!(control.calls, 0);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before);
}

#[test]
fn bad_model_receipt_or_changed_witness_cannot_publish_preparation() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let before = checked(runtime.journal.snapshot_bytes());
    let mut control = FeatureControl {
        calls: 0,
        corrupt: true,
    };
    assert!(matches!(
        runtime.prepare_with_inference_control(
            &mut InferenceControlModelPort::new(&mut control),
            input(/*sequence*/ 1, Digest32::ZERO)
        ),
        Err(NeuronRuntimeError::Model(NeuronModelError::Rejected))
    ));
    control.corrupt = false;
    let prepared = checked(runtime.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        input(/*sequence*/ 1, Digest32::ZERO),
    ));
    *checked(witness.current.lock()) = Some(JournalAnchor {
        sequence: 1,
        checkpoint_digest: Digest32::of_bytes(b"foreign witness"),
    });
    assert_eq!(
        runtime.commit_prepared(prepared),
        Err(NeuronRuntimeError::Witness(WitnessStoreError::Conflict))
    );
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before);
    assert_eq!(checked(runtime.current_anchor()), None);
    assert_eq!(control.calls, 2);
}

#[test]
fn witness_after_commit_retains_existing_exact_input_reconciliation() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let mut control = FeatureControl::default();
    let tick = input(/*sequence*/ 1, Digest32::ZERO);
    let prepared = checked(runtime.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        tick.clone(),
    ));
    witness.fail_next_compare_and_swap();
    assert!(matches!(
        runtime.commit_prepared(prepared),
        Err(NeuronRuntimeError::WitnessAfterCommit {
            error: WitnessStoreError::Unavailable,
            ..
        })
    ));
    let committed = checked(runtime.current_anchor()).expect("journal already committed");
    assert_eq!(checked(witness.current()), None);
    let bytes = checked(runtime.journal.snapshot_bytes());
    assert!(matches!(
        runtime.prepare_with_inference_control(
            &mut InferenceControlModelPort::new(&mut control),
            input(/*sequence*/ 2, committed.checkpoint_digest)
        ),
        Err(NeuronRuntimeError::PendingReconciliation)
    ));
    let output = checked(
        runtime
            .tick_with_inference_control(&mut InferenceControlModelPort::new(&mut control), tick),
    );
    assert_eq!(output.tick.checkpoint_after, committed.checkpoint_digest);
    assert_eq!(checked(witness.current()), Some(committed));
    assert_eq!(checked(runtime.journal.snapshot_bytes()), bytes);
    assert_eq!(control.calls, 1);
}

#[test]
fn explicit_pending_reconciliation_rejects_changed_input_anchor_and_repeat() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let mut control = FeatureControl::default();
    let tick = input(/*sequence*/ 1, Digest32::ZERO);
    let prepared = checked(runtime.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        tick.clone(),
    ));
    witness.fail_next_compare_and_swap();
    assert!(matches!(
        runtime.commit_prepared(prepared),
        Err(NeuronRuntimeError::WitnessAfterCommit { .. })
    ));
    let anchor = checked(runtime.current_anchor()).unwrap();
    let bytes = checked(runtime.journal.snapshot_bytes());
    let mut changed = tick.clone();
    changed.ndu_snapshot_digest = Digest32::of_bytes(b"other NDU");
    assert_eq!(
        runtime.reconcile_pending_tick(&changed, anchor),
        Err(NeuronRuntimeError::PendingReconciliation)
    );
    assert_eq!(
        runtime.reconcile_pending_tick(
            &tick,
            JournalAnchor {
                sequence: anchor.sequence,
                checkpoint_digest: Digest32::of_bytes(b"other anchor")
            }
        ),
        Err(NeuronRuntimeError::PendingReconciliation)
    );
    assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 1);
    assert_eq!(control.calls, 1);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), bytes);
    witness.fail_next_compare_and_swap();
    assert!(matches!(
        runtime.reconcile_pending_tick(&tick, anchor),
        Err(NeuronRuntimeError::WitnessAfterCommit { .. })
    ));
    assert_eq!(checked(witness.current()), None);
    let output = checked(runtime.reconcile_pending_tick(&tick, anchor));
    assert_eq!(output.tick.checkpoint_after, anchor.checkpoint_digest);
    assert_eq!(checked(witness.current()), Some(anchor));
    assert_eq!(
        runtime.reconcile_pending_tick(&tick, anchor),
        Err(NeuronRuntimeError::PendingReconciliation)
    );
    assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 3);
    assert_eq!(control.calls, 1);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), bytes);
}

#[test]
fn public_preparation_keeps_terminal_publication_and_capacity_checks() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let native = native_config();
    let binding = checked(crate::NeuronRuntimeBindingV2::new(
        native.clone(),
        runtime_config(&native),
    ));
    let mut runtime = checked(NeuronRuntime::bootstrap_terminal_bound_v3(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("terminals"),
        scope(),
        /*max_records*/ 1,
        binding,
        witness.clone(),
    ));
    let before_j = checked(runtime.journal.snapshot_bytes());
    let before_t = checked(
        runtime
            .terminals
            .as_mut()
            .expect("terminal owner")
            .snapshot_bytes(),
    );
    let tick = input(/*sequence*/ 1, Digest32::ZERO);
    let mut control = FeatureControl::default();
    let prepared = checked(runtime.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        tick.clone(),
    ));
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before_j);
    assert_eq!(
        checked(
            runtime
                .terminals
                .as_mut()
                .expect("terminal owner")
                .snapshot_bytes()
        ),
        before_t
    );
    assert_eq!(checked(witness.current()), None);
    let output = checked(runtime.commit_prepared(prepared));
    assert_eq!(
        checked(runtime.query_terminal_result(&tick.tick_id, checked(tick.semantic_digest()))),
        Some(output.clone())
    );
    assert_eq!(checked(witness.current()), checked(runtime.current_anchor()));
    assert_ne!(checked(runtime.journal.snapshot_bytes()), before_j);
    let committed_j = checked(runtime.journal.snapshot_bytes());
    let committed_t = checked(
        runtime
            .terminals
            .as_mut()
            .expect("terminal owner")
            .snapshot_bytes(),
    );
    assert_ne!(committed_t, before_t);
    assert_eq!(
        runtime
            .prepare_with_inference_control(
                &mut InferenceControlModelPort::new(&mut control),
                input(/*sequence*/ 2, output.tick.checkpoint_after),
            )
            .err(),
        Some(NeuronRuntimeError::Terminal(
            crate::NeuronTerminalStoreErrorV1::Capacity
        ))
    );
    assert_eq!(control.calls, 1);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), committed_j);
    assert_eq!(
        checked(
            runtime
                .terminals
                .as_mut()
                .expect("terminal owner")
                .snapshot_bytes()
        ),
        committed_t
    );
}

#[test]
fn public_terminal_commit_keeps_exact_pending_tick_reconciliation() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let native = native_config();
    let binding = checked(crate::NeuronRuntimeBindingV2::new(
        native.clone(),
        runtime_config(&native),
    ));
    let mut runtime = checked(NeuronRuntime::bootstrap_terminal_bound_v3(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("terminals"),
        scope(),
        /*max_records*/ 16,
        binding,
        witness.clone(),
    ));
    let tick = input(/*sequence*/ 1, Digest32::ZERO);
    let mut control = FeatureControl::default();
    let prepared = checked(runtime.prepare_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        tick.clone(),
    ));
    witness.fail_next_compare_and_swap();
    assert!(matches!(
        runtime.commit_prepared(prepared),
        Err(NeuronRuntimeError::WitnessAfterCommit {
            error: WitnessStoreError::Unavailable,
            ..
        })
    ));
    let committed = checked(runtime.current_anchor()).expect("journal already committed");
    assert_eq!(checked(witness.current()), None);
    let committed_j = checked(runtime.journal.snapshot_bytes());
    let committed_t = checked(
        runtime
            .terminals
            .as_mut()
            .expect("terminal owner")
            .snapshot_bytes(),
    );
    assert_eq!(
        runtime
            .prepare_with_inference_control(
                &mut InferenceControlModelPort::new(&mut control),
                input(/*sequence*/ 2, committed.checkpoint_digest),
            )
            .err(),
        Some(NeuronRuntimeError::PendingReconciliation)
    );
    let mut changed = tick.clone();
    changed.ndu_snapshot_digest = Digest32::of_bytes(b"other NDU");
    assert_eq!(
        runtime.tick_with_inference_control(
            &mut InferenceControlModelPort::new(&mut control),
            changed,
        ),
        Err(NeuronRuntimeError::PendingReconciliation)
    );
    let output = checked(runtime.tick_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        tick.clone(),
    ));
    assert_eq!(output.tick.checkpoint_after, committed.checkpoint_digest);
    assert_eq!(checked(witness.current()), Some(committed));
    assert_eq!(
        checked(runtime.query_terminal_result(&tick.tick_id, checked(tick.semantic_digest()))),
        Some(output)
    );
    assert_eq!(checked(runtime.journal.snapshot_bytes()), committed_j);
    assert_eq!(
        checked(
            runtime
                .terminals
                .as_mut()
                .expect("terminal owner")
                .snapshot_bytes()
        ),
        committed_t
    );
    assert_eq!(control.calls, 1);
    assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 2);
}

#[test]
fn full_file_witness_rejects_before_model_and_journal_then_reopens_same_history() {
    let fixture = Fixture::new();
    let native = native_config();
    let witness = checked(FileAnchorWitnessStore::open(
        fixture.named_file("witness"),
        scope(),
        native.generation,
        /*max_records*/ 1,
    ));
    let mut runtime = checked(NeuronRuntime::bootstrap(
        fixture.file(),
        native.clone(),
        scope(),
        /*max_records*/ 16,
        runtime_config(&native),
        witness,
    ));
    let mut control = FeatureControl::default();
    let first = checked(runtime.tick_with_inference_control(
        &mut InferenceControlModelPort::new(&mut control),
        input(1, Digest32::ZERO),
    ));
    let anchor = JournalAnchor {
        sequence: 1,
        checkpoint_digest: first.tick.checkpoint_after,
    };
    let before = (
        checked(runtime.journal.snapshot_bytes()),
        checked(runtime.witness.snapshot_bytes()),
        checked(runtime.current_anchor()),
        checked(runtime.witness.current()),
        control.calls,
    );
    let next = input(2, anchor.checkpoint_digest);
    assert!(matches!(
        runtime.prepare_with_inference_control(
            &mut InferenceControlModelPort::new(&mut control),
            next.clone(),
        ),
        Err(NeuronRuntimeError::Witness(WitnessStoreError::Capacity))
    ));
    assert_eq!(
        (
            checked(runtime.journal.snapshot_bytes()),
            checked(runtime.witness.snapshot_bytes()),
            checked(runtime.current_anchor()),
            checked(runtime.witness.current()),
            control.calls,
        ),
        before
    );
    assert!(runtime.pending.is_none());
    drop(runtime);

    // A larger already-supported finite configuration preserves the same
    // generation and original files. This is a fixture reopen, not a process
    // restart or an independently retained production recovery anchor.
    let witness = checked(FileAnchorWitnessStore::open(
        fixture.named_file("witness"),
        scope(),
        native.generation,
        /*max_records*/ 2,
    ));
    let mut reopened = checked(NeuronRuntime::recover(
        fixture.file(),
        native.clone(),
        scope(),
        /*max_records*/ 16,
        runtime_config(&native),
        anchor,
        witness,
    ));
    assert_eq!(
        (
            checked(reopened.journal.snapshot_bytes()),
            checked(reopened.witness.snapshot_bytes()),
            checked(reopened.current_anchor()),
            checked(reopened.witness.current()),
            control.calls,
        ),
        before
    );
    let second = checked(
        reopened
            .tick_with_inference_control(&mut InferenceControlModelPort::new(&mut control), next),
    );
    let next_anchor = JournalAnchor {
        sequence: 2,
        checkpoint_digest: second.tick.checkpoint_after,
    };
    assert_eq!(
        (
            checked(reopened.current_anchor()),
            checked(reopened.witness.current()),
            control.calls,
        ),
        (Some(next_anchor), Some(next_anchor), 2)
    );
    assert!(checked(reopened.witness.snapshot_bytes()).starts_with(&before.1));
}
