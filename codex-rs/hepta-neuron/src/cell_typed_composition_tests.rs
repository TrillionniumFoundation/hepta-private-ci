//! Composition regressions for the typed kernel and the current owner gates.
//! These exercise real journals; the bounded worker is an explicit fixture.

use std::fs;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use pretty_assertions::assert_eq;

use super::*;

struct Worker {
    runtime: NeuronModelRuntimeTupleV1,
    calls: Arc<AtomicUsize>,
}

impl NeuronFeatureWorkerV1 for Worker {
    fn runtime_tuple(&self) -> &NeuronModelRuntimeTupleV1 {
        &self.runtime
    }

    fn execute(
        &self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureObservationV1, NeuronModelError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        Ok(NeuronFeatureObservationV1 {
            encoder_digest: request.encoder_digest,
            head_digest: request.head_digest,
            drive_q24: request.feature_vector_q24.clone(),
            prediction_q24: vec![0; request.expected_output_width],
            queue_age_micros: 3,
            latency_micros: 20,
            observed_memory_bytes: 4096,
            transient_allocation_bytes: 4096,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        })
    }
}

fn controlled(
    fixture: &Fixture,
    calls: Arc<AtomicUsize>,
    clock: Arc<dyn Fn() -> u64 + Send + Sync>,
) -> ControlledNeuronFeaturePortV1<Worker, TemporalTraceConfigV1> {
    let definition = temporal_definition();
    let r = &definition.runtime;
    let runtime = NeuronModelRuntimeTupleV1 {
        model_id: r.model_id.clone(),
        model_manifest_digest: r.model_manifest_digest,
        weights_digest: r.weights_digest,
        tokenizer_digest: r.tokenizer_digest,
        preprocessor_digest: r.preprocessor_digest,
        quantization_digest: r.quantization_digest,
        runtime_digest: r.runtime_digest,
        device_digest: r.device_digest,
    };
    checked(ControlledNeuronFeaturePortV1::new(
        checked(DurableInferenceControl::open(
            fixture.0.join("typed-inference"),
            /*capacity*/ 4,
        )),
        definition,
        /*worker_generation*/ 1,
        Worker { runtime, calls },
        clock,
    ))
}

fn bytes(fixture: &Fixture) -> (Vec<u8>, Vec<u8>) {
    (
        checked(fs::read(fixture.0.join("temporal-journal"))),
        checked(fs::read(fixture.0.join("witness"))),
    )
}

#[test]
fn typed_temporal_control_recovery_uses_original_binding_and_durable_receipt() {
    let fixture = Fixture::new();
    let calls = Arc::new(AtomicUsize::new(0));
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let input = request("typed-control", /*time*/ 20, /*observation*/ 0);
    let mut journal = committed_trace(&fixture, &encoder, &mut RecordedModel::default());
    let prepared = checked(prepare_cell_step(
        &temporal_definition(),
        &journal,
        &encoder,
        input.clone(),
        /*now_micros*/ 20,
    ));
    let mut control = controlled(&fixture, Arc::clone(&calls), Arc::new(|| 21));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        &mut control,
        /*now_micros*/ 21,
    ));
    let original_output = inferred.output;
    let pending = checked(journal.pending_inference(&input.scope));
    drop(control);
    drop(journal);
    let original = bytes(&fixture);
    let original_control = checked(fs::read(fixture.0.join("typed-inference")));

    let mut journal = open(&fixture);
    let mut control = controlled(
        &fixture,
        Arc::clone(&calls),
        Arc::new(|| panic!("original readback sampled a dispatch clock")),
    );
    let recovered = checked(recover_cell_inference(
        &temporal_definition(),
        &journal,
        &encoder,
        input.clone(),
        &mut control,
        /*now_micros*/ 200,
    ));
    assert_eq!(recovered.output, original_output);
    assert_eq!(checked(journal.pending_inference(&input.scope)), pending);
    assert_eq!(bytes(&fixture), original);
    assert_eq!(
        checked(fs::read(fixture.0.join("typed-inference"))),
        original_control
    );
    let proposal = checked(decide_cell(recovered, /*now_micros*/ 200));
    let receipt = checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 201,
    ));
    assert!(receipt.deadline_exceeded);
    assert_eq!(receipt.selected_candidate, id("abstain"));
    let snapshot = checked(journal.snapshot(&input.scope));
    drop(journal);
    let committed = bytes(&fixture);
    let readback = checked(CellOwnerJournalReadbackV1::open(
        checked(fs::File::open(fixture.0.join("temporal-journal"))),
        fixture.witness(),
        vec![CellJournalPartitionV1 {
            scope: input.scope.clone(),
            definition: temporal_definition(),
            source_frontier: input.source_frontier,
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    ));
    assert_eq!(checked(readback.snapshot(&input.scope)), snapshot);
    assert_eq!(
        checked(readback.lookup(
            &input.scope,
            &input.operation_id,
            receipt.semantic_request_digest,
        )),
        Some(receipt)
    );
    assert_eq!(bytes(&fixture), committed);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[derive(Default)]
struct RefusingBinding {
    inference: Vec<CellInferenceAdmissionV1<TemporalTraceConfigV1>>,
    readback: Vec<CellInferenceAdmissionV1<TemporalTraceConfigV1>>,
    calls: usize,
}

impl NeuronInferenceControlPort<TemporalTraceConfigV1> for RefusingBinding {
    fn bind_cell_inference(
        &mut self,
        admission: &CellInferenceAdmissionV1<TemporalTraceConfigV1>,
    ) -> Result<(), NeuronModelError> {
        self.inference.push(admission.clone());
        Err(NeuronModelError::Rejected)
    }

    fn execute_feature(
        &mut self,
        _: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        Err(NeuronModelError::Indeterminate)
    }
}

impl CellInferenceReadbackPortV1<TemporalTraceConfigV1> for RefusingBinding {
    fn bind_cell_readback(
        &mut self,
        admission: &CellInferenceAdmissionV1<TemporalTraceConfigV1>,
    ) -> Result<(), NeuronModelError> {
        self.readback.push(admission.clone());
        Err(NeuronModelError::Rejected)
    }

    fn read_feature(
        &mut self,
        _: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.calls += 1;
        Err(NeuronModelError::Indeterminate)
    }
}

#[test]
fn typed_temporal_binding_refusal_preserves_pending_without_dispatch_or_read() {
    for clocked in [false, true] {
        let fixture = Fixture::new();
        let encoder = TraceEncoder(Cell::new(/*value*/ 0));
        let input = request("typed-refused", /*time*/ 10, /*observation*/ 4);
        let mut journal = open(&fixture);
        let prepared = checked(prepare_cell_step(
            &temporal_definition(),
            &journal,
            &encoder,
            input.clone(),
            /*now_micros*/ 10,
        ));
        let mut expected = checked(crate::cell_inference::admission_for_step(
            &prepared, /*now_micros*/ 11,
        ));
        if clocked {
            expected.host_queue_age_micros = None;
        }
        let mut control = RefusingBinding::default();
        let result = if clocked {
            infer_cell_with_clock(prepared, &mut journal, &mut control, || 11)
        } else {
            infer_cell(prepared, &mut journal, &mut control, /*now_micros*/ 11)
        };
        assert!(matches!(
            result,
            Err(CellExecutionError::Backend(NeuronModelError::Rejected))
        ));
        assert_eq!(control.inference, vec![expected.clone()]);
        assert_eq!(control.calls, 0);
        let original = bytes(&fixture);
        drop(journal);
        let journal = open(&fixture);
        assert_eq!(
            checked(journal.pending_inference(&input.scope)),
            Some(expected.clone())
        );
        let recovered = recover_cell_inference(
            &temporal_definition(),
            &journal,
            &encoder,
            input,
            &mut control,
            /*now_micros*/ 12,
        );
        if clocked {
            assert!(matches!(
                recovered,
                Err(CellExecutionError::UnmeasuredQueueCost)
            ));
            assert!(control.readback.is_empty());
        } else {
            assert!(matches!(
                recovered,
                Err(CellExecutionError::Backend(NeuronModelError::Rejected))
            ));
            assert_eq!(control.readback, vec![expected]);
        }
        assert_eq!(control.calls, 0);
        assert_eq!(bytes(&fixture), original);
    }
}

#[test]
fn typed_temporal_transition_rejects_invalid_receipt_before_append() {
    enum InvalidReceipt {
        Confidence,
        Ood,
        Scope,
        CheckpointBytes,
    }
    for invalid in [
        InvalidReceipt::Confidence,
        InvalidReceipt::Ood,
        InvalidReceipt::Scope,
        InvalidReceipt::CheckpointBytes,
    ] {
        let fixture = Fixture::new();
        let encoder = TraceEncoder(Cell::new(/*value*/ 0));
        let mut model = RecordedModel::default();
        let input = request("typed-invalid", /*time*/ 10, /*observation*/ 4);
        let mut journal = open(&fixture);
        let prepared = checked(prepare_cell_step(
            &temporal_definition(),
            &journal,
            &encoder,
            input.clone(),
            /*now_micros*/ 10,
        ));
        let inferred = checked(infer_cell(
            prepared,
            &mut journal,
            &mut model,
            /*now_micros*/ 11,
        ));
        let mut proposal = checked(decide_cell(inferred, /*now_micros*/ 12));
        let snapshot = checked(journal.snapshot(&input.scope));
        let pending = checked(journal.pending_inference(&input.scope));
        let original = bytes(&fixture);
        match invalid {
            InvalidReceipt::Confidence => proposal.receipt.confidence_ppm = 1_000_001,
            InvalidReceipt::Ood => proposal.receipt.ood_ppm = 1_000_001,
            InvalidReceipt::Scope => proposal.receipt.scope = scope("foreign"),
            InvalidReceipt::CheckpointBytes => proposal.receipt.cost.checkpoint_bytes += 1,
        }
        assert_eq!(
            commit_cell_step(&mut journal, proposal, /*now_micros*/ 13),
            Err(CellExecutionError::InvalidInput)
        );
        assert_eq!(checked(journal.snapshot(&input.scope)), snapshot);
        assert_eq!(checked(journal.pending_inference(&input.scope)), pending);
        assert_eq!(bytes(&fixture), original);
        drop(journal);
        let reopened = open(&fixture);
        assert_eq!(checked(reopened.snapshot(&input.scope)), snapshot);
        assert_eq!(checked(reopened.pending_inference(&input.scope)), pending);
        assert_eq!((model.calls, model.reads), (1, 0));
    }
}

// This explicitly supplied CURRENT double tests journal fencing, not a Root
// publication or runtime qualification claim.
struct Current {
    binding: CellGenerationOwnerBindingV1,
    live: AtomicBool,
}

impl CellGenerationCurrentV1 for Current {
    fn check_open(
        &self,
        binding: &CellGenerationOwnerBindingV1,
    ) -> Result<CellGenerationOpenModeV1, CellGenerationErrorV2> {
        self.check_current(binding)?;
        Ok(CellGenerationOpenModeV1::Active)
    }

    fn check_current(
        &self,
        binding: &CellGenerationOwnerBindingV1,
    ) -> Result<(), CellGenerationErrorV2> {
        if self.live.load(Ordering::SeqCst) && binding == &self.binding {
            Ok(())
        } else {
            Err(CellGenerationErrorV2::InvalidBinding)
        }
    }
}

#[test]
fn typed_temporal_current_fences_recovery_repair_and_live_readback() {
    use std::io::Write;

    let fixture = Fixture::new();
    let spec = CellJournalPartitionV1 {
        scope: scope("run1"),
        definition: temporal_definition(),
        source_frontier: d("frontier"),
        writer_epoch: 1,
    };
    let binding: CellGenerationOwnerBindingV1 =
        checked(serde_json::from_value(serde_json::json!({
            "scope": {
                "agent_id": spec.scope.agent_id.to_string(),
                "cell_id": spec.scope.cell_id.to_string(),
                "run_id": spec.scope.run_id.to_string(),
                "principal_digest": spec.scope.principal_digest.into_array(),
            },
            "manifest_digest": d("test-current-manifest").into_array(),
            "task_digest": d("test-current-task").into_array(),
            "source_frontier": spec.source_frontier.into_array(),
            "initial_snapshot_digest": d("test-current-initial").into_array(),
            "generation": 1,
            "writer_epoch": 1,
            "config_digest": d("test-current-config").into_array(),
        })));
    let current = Arc::new(Current {
        binding: binding.clone(),
        live: AtomicBool::new(true),
    });
    let mut journal = checked(CellOwnerJournalV1::open_guarded(
        fixture.file("temporal-journal"),
        fixture.witness(),
        vec![spec.clone()],
        /*max_records*/ 64,
        binding.clone(),
        current.clone(),
    ));
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let input = request("typed-current", /*time*/ 10, /*observation*/ 4);
    let prepared = checked(prepare_cell_step(
        &spec.definition,
        &journal,
        &encoder,
        input,
        /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        &mut RecordedModel::default(),
        /*now_micros*/ 11,
    ));
    let proposal = checked(decide_cell(inferred, /*now_micros*/ 12));
    let receipt = checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 13,
    ));
    let snapshot = checked(journal.snapshot(&spec.scope));
    assert_eq!(
        journal.reset_at_frontier(&spec.scope, d("replacement"), /*writer_epoch*/ 2),
        Err(CellExecutionError::ScopeMismatch)
    );
    let original = bytes(&fixture);
    current.live.store(false, Ordering::SeqCst);
    assert_eq!(
        journal.snapshot(&spec.scope),
        Err(CellExecutionError::OwnerUnavailable)
    );
    assert_eq!(
        journal.pending_inference(&spec.scope),
        Err(CellExecutionError::OwnerUnavailable)
    );
    assert_eq!(journal.recover(), Err(CellExecutionError::OwnerUnavailable));
    assert_eq!(bytes(&fixture), original);
    drop(journal);
    assert!(matches!(
        CellOwnerJournalV1::open(
            fixture.file("temporal-journal"),
            fixture.witness(),
            vec![spec.clone()],
            /*max_records*/ 64,
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(bytes(&fixture), original);
    current.live.store(true, Ordering::SeqCst);
    let readback = checked(CellOwnerJournalReadbackV1::open_guarded(
        checked(fs::File::open(fixture.0.join("temporal-journal"))),
        fixture.witness(),
        vec![spec.clone()],
        /*max_records*/ 64,
        binding.clone(),
        current.clone(),
    ));
    assert_eq!(checked(readback.snapshot(&spec.scope)), snapshot);
    current.live.store(false, Ordering::SeqCst);
    assert_eq!(
        readback.snapshot(&spec.scope),
        Err(CellExecutionError::OwnerUnavailable)
    );
    assert_eq!(
        readback.lookup(
            &spec.scope,
            &receipt.operation_id,
            receipt.semantic_request_digest
        ),
        Err(CellExecutionError::OwnerUnavailable)
    );
    drop(readback);
    let mut tail = checked(
        fs::OpenOptions::new()
            .append(true)
            .open(fixture.0.join("temporal-journal")),
    );
    checked(tail.write_all(&[0, 0]));
    checked(tail.sync_all());
    drop(tail);
    let incomplete = bytes(&fixture);
    assert!(matches!(
        CellOwnerJournalV1::open_guarded(
            fixture.file("temporal-journal"),
            fixture.witness(),
            vec![spec.clone()],
            /*max_records*/ 64,
            binding.clone(),
            current.clone(),
        ),
        Err(CellExecutionError::OwnerUnavailable)
    ));
    assert_eq!(bytes(&fixture), incomplete);
    current.live.store(true, Ordering::SeqCst);
    assert!(matches!(
        CellOwnerJournalReadbackV1::open_guarded(
            checked(fs::File::open(fixture.0.join("temporal-journal"))),
            fixture.witness(),
            vec![spec.clone()],
            /*max_records*/ 64,
            binding.clone(),
            current.clone(),
        ),
        Err(CellExecutionError::AcknowledgedHistoryMissing)
    ));
    assert_eq!(bytes(&fixture), incomplete);
    let journal = checked(CellOwnerJournalV1::open_guarded(
        fixture.file("temporal-journal"),
        fixture.witness(),
        vec![spec],
        /*max_records*/ 64,
        binding,
        current,
    ));
    assert_eq!(checked(journal.snapshot(&receipt.scope)), snapshot);
    assert_eq!(bytes(&fixture), original);
}
