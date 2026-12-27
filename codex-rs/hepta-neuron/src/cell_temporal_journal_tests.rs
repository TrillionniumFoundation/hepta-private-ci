use super::Fixture;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use crate::cell_test_support::input;
use crate::cell_test_support::scope;
use crate::*;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;
use std::cell::Cell;

const Q: i64 = 1 << 24;
type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, TemporalTraceConfigV1>;

fn temporal_definition() -> CellDefinitionV1<TemporalTraceConfigV1> {
    let base = definition();
    let native = TemporalTraceConfigV1 {
        model_digest: base.native.model_digest,
        normalization_digest: base.native.normalization_digest,
        generation: base.native.generation,
        width: 2,
        time_constant_micros: 10,
    };
    let mut runtime = base.runtime;
    runtime.native_config_digest = checked(native.digest());
    runtime.state_width = 2;
    // Test-only calibration; this fixture is not runtime qualification evidence.
    runtime.calibration.minimum_confidence_ppm = 0;
    runtime.calibration.maximum_ood_ppm = 1_000_000;
    runtime.calibration.minimum_active_ppm = 0;
    runtime.calibration.maximum_active_ppm = 1_000_000;
    CellDefinitionV1 {
        cell_id: base.cell_id,
        bundle_digest: d("temporal-bundle"),
        state_schema_digest: d("temporal-trace-schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("a"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 1,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    }
}

fn open(fixture: &Fixture) -> Journal {
    checked(CellOwnerJournalV1::open(
        fixture.file("temporal-journal"),
        fixture.witness(),
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition: temporal_definition(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    ))
}

fn request(operation: &str, time: u64, observation: u8) -> CellStepInputV1 {
    let mut request = input("run1");
    request.operation_id = id(operation);
    request.monotonic_micros = time;
    request.deadline_micros = time + 90;
    request.observation = vec![observation];
    request.candidates = temporal_definition()
        .candidates
        .iter()
        .map(|candidate| CellCandidateMaskV1 {
            candidate_id: candidate.candidate_id.clone(),
            allowed: true,
        })
        .collect();
    request
}

struct TraceEncoder(Cell<usize>);

impl CellInputEncoderV1<TemporalTraceConfigV1> for TraceEncoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, TemporalTraceConfigV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0.set(self.0.get() + 1);
        if request.observation.len() != 1 || request.observation[0] > 8 {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: vec![
                i64::from(request.observation[0]) * Q,
                request.checkpoint.map_or(0, |state| state.trace_q24()[0]),
            ],
            consumed_bytes: 1,
            truncated_bytes: 0,
        })
    }
}

#[derive(Default)]
enum FixtureReadout {
    #[default]
    Zero,
    #[cfg(unix)]
    Current,
}

#[derive(Default)]
struct RecordedModel {
    readout: FixtureReadout,
    calls: usize,
    reads: usize,
    receipt: Option<NeuronFeatureReceiptV1>,
    features: Vec<Vec<i64>>,
}

impl NeuronInferenceControlPort for RecordedModel {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        self.features.push(request.feature_vector_q24.clone());
        let receipt = build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: d("manifest"),
                weights_digest: request.weights_digest,
                tokenizer_digest: d("tokenizer"),
                preprocessor_digest: d("preprocessor"),
                quantization_digest: d("quantization"),
                runtime_digest: d("runtime"),
                device_digest: d("device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: request.feature_vector_q24.clone(),
                prediction_q24: match self.readout {
                    FixtureReadout::Zero => vec![0; 2],
                    #[cfg(unix)]
                    FixtureReadout::Current => vec![
                        *request
                            .feature_vector_q24
                            .first()
                            .ok_or(NeuronModelError::Rejected)?,
                        0,
                    ],
                },
                queue_age_micros: 3,
                latency_micros: 20,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)?;
        self.receipt = Some(receipt.clone());
        Ok(receipt)
    }
}

impl CellInferenceReadbackPortV1 for RecordedModel {
    fn read_feature(
        &mut self,
        _: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.reads += 1;
        Ok(self.receipt.clone())
    }
}

#[test]
fn typed_trace_cold_reopen_replays_without_model_and_next_encoder_consumes_state() {
    let fixture = Fixture::new();
    let definition = temporal_definition();
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let first = request("trace-first", /*time*/ 10, /*observation*/ 4);
    let mut journal = open(&fixture);
    let prepared = checked(prepare_cell_step(
        &definition,
        &journal,
        &encoder,
        first.clone(),
        /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        &mut model,
        /*now_micros*/ 11,
    ));
    let proposal = checked(decide_cell(inferred, /*now_micros*/ 12));
    let receipt = checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 13,
    ));
    let snapshot = checked(journal.snapshot(&first.scope));
    assert_eq!(
        checked(snapshot.checkpoint.as_ref().ok_or("missing trace")).trace_q24(),
        &[4 * Q, 0]
    );
    drop(journal);

    let mut journal = open(&fixture);
    assert_eq!(checked(journal.snapshot(&first.scope)), snapshot);
    let replayed = checked(enter_cell_step(
        &definition,
        &journal,
        &encoder,
        first,
        /*now_micros*/ 20,
    ));
    let CellStepEntryV1::Replayed(replayed) = replayed else {
        panic!("committed operation was prepared again")
    };
    assert_eq!(*replayed, receipt);
    assert_eq!((model.calls, model.reads, encoder.0.get()), (1, 0, 1));

    let next = request("trace-next", /*time*/ 20, /*observation*/ 0);
    let prepared = checked(prepare_cell_step(
        &definition,
        &journal,
        &encoder,
        next.clone(),
        /*now_micros*/ 20,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        &mut model,
        /*now_micros*/ 21,
    ));
    let proposal = checked(decide_cell(inferred, /*now_micros*/ 22));
    let receipt = checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 23,
    ));
    assert_eq!(model.features, vec![vec![4 * Q, 0], vec![0, 4 * Q]]);
    assert_eq!((model.calls, model.reads, encoder.0.get()), (2, 0, 2));
    assert_eq!(receipt.representation.drive_q24, vec![0, 4 * Q]);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    let state = checked(
        checked(journal.snapshot(&next.scope))
            .checkpoint
            .ok_or("missing trace"),
    );
    assert_eq!(state.trace_q24(), &[2 * Q, 2 * Q]);
    assert_eq!((state.sequence(), state.monotonic_micros()), (2, 20));
    drop(journal);
    assert_eq!(
        checked(open(&fixture).snapshot(&next.scope)).checkpoint,
        Some(state)
    );
}

#[test]
fn pending_temporal_admission_recovers_original_output_then_abstains_after_deadline() {
    let fixture = Fixture::new();
    let definition = temporal_definition();
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let input = request("trace-pending", /*time*/ 10, /*observation*/ 4);
    let mut journal = open(&fixture);
    let prepared = checked(prepare_cell_step(
        &definition,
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
    drop(inferred); // Crash after model completion, before a decision is committed.
    drop(journal);
    let mut journal = open(&fixture);
    let recovered = checked(recover_cell_inference(
        &definition,
        &journal,
        &encoder,
        input.clone(),
        &mut model,
        /*now_micros*/ 100,
    ));
    let proposal = checked(decide_cell(recovered, /*now_micros*/ 101));
    let receipt = checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 102,
    ));
    assert_eq!((model.calls, model.reads), (1, 1));
    assert_eq!(receipt.selected_candidate, id("abstain"));
    assert!(receipt.deadline_exceeded);
    assert_eq!(receipt.cost.model_latency_micros, 20);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert!(checked(journal.pending_inference(&input.scope)).is_none());
    let state = checked(
        checked(journal.snapshot(&input.scope))
            .checkpoint
            .ok_or("missing trace"),
    );
    assert_eq!(state.trace_q24(), &[4 * Q, 0]);
    drop(journal);
    assert_eq!(
        checked(open(&fixture).snapshot(&input.scope)).checkpoint,
        Some(state)
    );
}

fn committed_trace(
    fixture: &Fixture,
    encoder: &TraceEncoder,
    model: &mut RecordedModel,
) -> Journal {
    let mut journal = open(fixture);
    let prepared = checked(prepare_cell_step(
        &temporal_definition(),
        &journal,
        encoder,
        request("first", /*time*/ 10, /*observation*/ 4),
        /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        model,
        /*now_micros*/ 11,
    ));
    let proposal = checked(decide_cell(inferred, /*now_micros*/ 12));
    checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 13,
    ));
    journal
}

#[test]
fn temporal_reopen_rejects_sparse_kernel_and_changed_time_width_or_head_without_writes() {
    let fixture = Fixture::new();
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    drop(committed_trace(&fixture, &encoder, &mut model));
    let before = checked(std::fs::read(fixture.0.join("temporal-journal")));
    let witness_before = checked(std::fs::read(fixture.0.join("witness")));
    let sparse = CellOwnerJournalV1::open(
        fixture.file("temporal-journal"),
        fixture.witness(),
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition: definition(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    );
    assert!(matches!(sparse, Err(CellExecutionError::JournalCorrupt)));
    let mut changed_time = temporal_definition();
    changed_time.native.time_constant_micros += 1;
    let mut changed_width = temporal_definition();
    changed_width.native.width = 3;
    changed_width.runtime.state_width = 3;
    let mut changed_head = temporal_definition();
    changed_head.native.model_digest = d("other-head");
    changed_head.runtime.head_digest = changed_head.native.model_digest;
    for mut definition in [changed_time, changed_width, changed_head] {
        definition.runtime.native_config_digest = checked(definition.native.digest());
        let result = CellOwnerJournalV1::open(
            fixture.file("temporal-journal"),
            fixture.witness(),
            vec![CellJournalPartitionV1 {
                scope: scope("run1"),
                definition,
                source_frontier: d("frontier"),
                writer_epoch: 1,
            }],
            /*max_records*/ 64,
        );
        assert!(matches!(result, Err(CellExecutionError::JournalCorrupt)));
    }
    assert_eq!(
        checked(std::fs::read(fixture.0.join("temporal-journal"))),
        before
    );
    assert_eq!(
        checked(std::fs::read(fixture.0.join("witness"))),
        witness_before
    );
    assert_eq!((model.calls, model.reads, encoder.0.get()), (1, 0, 1));
    assert_eq!(checked(open(&fixture).snapshot(&scope("run1"))).revision, 1);
}

#[test]
fn temporal_clock_rollback_or_mismatched_model_binding_rejects_before_encoding_and_dispatch() {
    let fixture = Fixture::new();
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let journal = committed_trace(&fixture, &encoder, &mut model);
    let snapshot = checked(journal.snapshot(&scope("run1")));
    let bytes = checked(std::fs::read(fixture.0.join("temporal-journal")));
    let result = prepare_cell_step(
        &temporal_definition(),
        &journal,
        &encoder,
        request("clock-rollback", /*time*/ 9, /*observation*/ 0),
        /*now_micros*/ 20,
    );
    assert!(matches!(
        result,
        Err(CellExecutionError::StateTransitionRejected)
    ));
    let mut mismatched = temporal_definition();
    mismatched.runtime.head_digest = d("unbound-head");
    let result = prepare_cell_step(
        &mismatched,
        &journal,
        &encoder,
        request("head-drift", /*time*/ 20, /*observation*/ 0),
        /*now_micros*/ 20,
    );
    assert!(matches!(result, Err(CellExecutionError::InvalidDefinition)));
    assert_eq!(checked(journal.snapshot(&scope("run1"))), snapshot);
    assert_eq!(
        checked(std::fs::read(fixture.0.join("temporal-journal"))),
        bytes
    );
    assert_eq!((model.calls, model.reads, encoder.0.get()), (1, 0, 1));
}

#[path = "cell_temporal_mem_tests.rs"]
mod memory;

#[path = "cell_shared_temporal_tests.rs"]
mod paired;

#[test]
fn role_bound_trace_retains_the_real_typed_checkpoint_across_reopen() {
    let fixture = Fixture::new();
    let base = temporal_definition();
    let (desc, metrics) = super::roles::describe(&base, codex_hepta_types::CellRoleV1::Predictor);
    let config = checked(base.bind_role(CellFamilyV1::Prediction, &scope("run1"), desc, metrics));
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let adapter = CellRoleEncoderV1(&encoder);
    let mut model = RecordedModel::default();
    let mut previous = Digest32::ZERO;
    for (operation, time, observation) in [("first", 10, 4), ("next", 20, 0)] {
        let mut journal = checked(CellOwnerJournalV1::open(
            fixture.file("typed"),
            fixture.witness(),
            vec![CellJournalPartitionV1 {
                scope: scope("run1"),
                definition: config.clone(),
                source_frontier: d("frontier"),
                writer_epoch: 1,
            }],
            /*max_records*/ 64,
        ));
        let step = request(operation, time, observation);
        let prepared = checked(prepare_cell_step(&config, &journal, &adapter, step, time));
        let inferred = checked(infer_cell(prepared, &mut journal, &mut model, time + 1));
        let proposal = checked(decide_cell(inferred, time + 2));
        let committed = checked(commit_cell_step(&mut journal, proposal, time + 3));
        assert_eq!(committed.checkpoint_before, previous);
        previous = committed.checkpoint_after;
    }
    assert_eq!(model.features, vec![vec![4 * Q, 0], vec![0, 4 * Q]]);
    assert_eq!((model.calls, model.reads, encoder.0.get()), (2, 0, 2));
}

#[path = "cell_mixed_journal_tests.rs"]
mod mixed;
