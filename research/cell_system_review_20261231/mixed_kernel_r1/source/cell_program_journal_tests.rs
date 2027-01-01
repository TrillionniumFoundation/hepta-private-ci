//! Existing journal/decision path with a numeric program and an event transport.
//! The fixture transport is not Agentd admission or device-effect qualification.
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
const JOURNAL: &str = "program-journal";
type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, ProgramCellConfigV1>;

fn numeric() -> serde_json::Value {
    serde_json::json!({
        "schema":"hepta.program-cell.numeric.v1", "state_width":2,
        "event_width":3, "output_width":2, "rule_count":3, "initial_state":[0,0],
        "guard_weights":[1,0,0,0,1, 0,0,1,0,0, 0,0,0,0,1],
        "guard_bias":[-1,0,0], "update_weights":[-1,1,0, 1,0,0],
        "output_weights":[1,0,0, 0,0,1]
    })
}

fn program_definition(value: &serde_json::Value) -> CellDefinitionV1<ProgramCellConfigV1> {
    let base = definition();
    let native = checked(ProgramCellConfigV1::parse_numeric(
        &checked(serde_json::to_vec(value)),
        base.native.normalization_digest,
        base.native.generation,
    ));
    let mut runtime = base.runtime;
    runtime.head_digest = native.model_digest();
    runtime.weights_digest = native.model_digest();
    runtime.native_config_digest = native.digest();
    runtime.state_width = native.width();
    runtime.input_feature_dimension = 3;
    // Fixture-only calibration: no claim of measured task or production safety.
    runtime.calibration.minimum_confidence_ppm = 0;
    runtime.calibration.maximum_ood_ppm = 1_000_000;
    runtime.calibration.minimum_active_ppm = 0;
    runtime.calibration.maximum_active_ppm = 1_000_000;
    CellDefinitionV1 {
        cell_id: base.cell_id,
        bundle_digest: d("program-bundle"),
        state_schema_digest: d("program-state-schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("a"),
                activation_index: 2,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("b"),
                activation_index: 3,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 0,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    }
}

fn open(
    fixture: &Fixture,
    definition: CellDefinitionV1<ProgramCellConfigV1>,
) -> Result<Journal, CellExecutionError> {
    CellOwnerJournalV1::open(
        fixture.file(JOURNAL),
        fixture.witness(),
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition,
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    )
}

fn request(operation: &str, time: u64, event: u8) -> CellStepInputV1 {
    let mut request = input("run1");
    request.operation_id = id(operation);
    request.monotonic_micros = time;
    request.deadline_micros = time + 90;
    request.observation = vec![event];
    request.candidates = program_definition(&numeric())
        .candidates
        .iter()
        .map(|candidate| CellCandidateMaskV1 {
            candidate_id: candidate.candidate_id.clone(),
            allowed: true,
        })
        .collect();
    request
}

struct EventEncoder(Cell<usize>);

impl CellInputEncoderV1<ProgramCellConfigV1> for EventEncoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, ProgramCellConfigV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0.set(self.0.get() + 1);
        if request.observation.len() != 1 || request.observation[0] >= 3 {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut feature_vector_q24 = vec![0; 3];
        feature_vector_q24[usize::from(request.observation[0])] = Q;
        // No checkpoint, state bit, rule row, or expected action enters encoding.
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24,
            consumed_bytes: 1,
            truncated_bytes: 0,
        })
    }
}

#[derive(Default)]
struct NumericTransport {
    calls: usize,
    reads: usize,
    receipt: Option<NeuronFeatureReceiptV1>,
}

impl NeuronInferenceControlPort for NumericTransport {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        let mut drive = request.feature_vector_q24.clone();
        drive.resize(/*new_len*/ 4, /*value*/ 0);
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
                drive_q24: drive,
                prediction_q24: vec![0; 4],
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

impl CellInferenceReadbackPortV1 for NumericTransport {
    fn read_feature(
        &mut self,
        _: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.reads += 1;
        Ok(self.receipt.clone())
    }
}

fn commit(
    owner: &mut Journal,
    definition: &CellDefinitionV1<ProgramCellConfigV1>,
    encoder: &EventEncoder,
    transport: &mut NumericTransport,
    input: CellStepInputV1,
) -> CellDecisionReceiptV1 {
    let now = input.monotonic_micros;
    let prepared = checked(prepare_cell_step(definition, owner, encoder, input, now));
    let inferred = checked(infer_cell(prepared, owner, transport, now + 1));
    let proposal = checked(decide_cell(inferred, now + 2));
    checked(commit_cell_step(owner, proposal, now + 3))
}

#[test]
fn exact_program_owner_reopen_matches_continuous_and_deduplicates_operation() {
    let uninterrupted = Fixture::new();
    let restarted = Fixture::new();
    let definition = program_definition(&numeric());
    let encoder = EventEncoder(Cell::new(/*value*/ 0));
    let mut left_transport = NumericTransport::default();
    let mut right_transport = NumericTransport::default();
    let mut left = checked(open(&uninterrupted, definition.clone()));
    let mut right = checked(open(&restarted, definition.clone()));
    let mut first_receipt = None;
    for (operation, time, event) in [("first", 10, 0), ("priority", 20, 2)] {
        let input = request(operation, time, event);
        let receipt = commit(
            &mut left,
            &definition,
            &encoder,
            &mut left_transport,
            input.clone(),
        );
        assert_eq!(
            commit(
                &mut right,
                &definition,
                &encoder,
                &mut right_transport,
                input
            ),
            receipt
        );
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        first_receipt.get_or_insert(receipt);
    }
    let snapshot = checked(right.snapshot(&scope("run1")));
    assert_eq!(checked(left.snapshot(&scope("run1"))), snapshot);
    assert_eq!(
        snapshot
            .checkpoint
            .as_ref()
            .map(ProgramCellCheckpointV1::state_bits),
        Some(&[0, 1][..])
    );
    let bytes = super::journal_bytes(&mut right);
    drop(right);
    let mut right = checked(open(&restarted, definition.clone()));
    assert_eq!(checked(right.snapshot(&scope("run1"))), snapshot);
    assert_eq!(super::journal_bytes(&mut right), bytes);
    let replay = checked(enter_cell_step(
        &definition,
        &right,
        &encoder,
        request("first", /*time*/ 10, /*event*/ 0),
        /*now_micros*/ 25,
    ));
    let CellStepEntryV1::Replayed(replay) = replay else {
        panic!("committed operation dispatched again")
    };
    assert_eq!(Some(*replay), first_receipt);
    assert!(
        enter_cell_step(
            &definition,
            &right,
            &encoder,
            request("first", /*time*/ 10, /*event*/ 2),
            /*now_micros*/ 25
        )
        .is_err()
    );
    assert_eq!(
        (left_transport.calls, right_transport.calls, encoder.0.get()),
        (2, 2, 4)
    );
    for (operation, time, event) in [("fallback", 30, 2), ("unmatched", 40, 1)] {
        let input = request(operation, time, event);
        assert_eq!(
            commit(
                &mut left,
                &definition,
                &encoder,
                &mut left_transport,
                input.clone()
            ),
            commit(
                &mut right,
                &definition,
                &encoder,
                &mut right_transport,
                input
            )
        );
    }
    assert_eq!(
        checked(left.snapshot(&scope("run1"))),
        checked(right.snapshot(&scope("run1")))
    );
    assert_eq!(
        (
            left_transport.calls,
            right_transport.calls,
            left_transport.reads,
            right_transport.reads
        ),
        (4, 4, 0, 0)
    );
}

#[test]
fn edited_numeric_artifact_cannot_relabel_existing_journal() {
    let fixture = Fixture::new();
    let original = program_definition(&numeric());
    let encoder = EventEncoder(Cell::new(/*value*/ 0));
    let mut transport = NumericTransport::default();
    let mut journal = checked(open(&fixture, original.clone()));
    commit(
        &mut journal,
        &original,
        &encoder,
        &mut transport,
        request("first", /*time*/ 10, /*event*/ 0),
    );
    let snapshot = checked(journal.snapshot(&scope("run1")));
    drop(journal);
    let bytes = checked(std::fs::read(fixture.0.join(JOURNAL)));
    let witness = checked(std::fs::read(fixture.0.join("witness")));
    let mut value = numeric();
    value["update_weights"][1] = serde_json::json!(0);
    assert!(matches!(
        open(&fixture, program_definition(&value)),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(std::fs::read(fixture.0.join(JOURNAL))), bytes);
    assert_eq!(checked(std::fs::read(fixture.0.join("witness"))), witness);
    assert_eq!(
        checked(checked(open(&fixture, original)).snapshot(&scope("run1"))),
        snapshot
    );
    assert_eq!((transport.calls, transport.reads), (1, 0));
}

#[test]
fn pending_program_readback_uses_original_output_without_redispatch() {
    let fixture = Fixture::new();
    let definition = program_definition(&numeric());
    let encoder = EventEncoder(Cell::new(/*value*/ 0));
    let mut transport = NumericTransport::default();
    let input = request("pending", /*time*/ 10, /*event*/ 0);
    let mut journal = checked(open(&fixture, definition.clone()));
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
        &mut transport,
        /*now_micros*/ 11,
    ));
    drop(inferred); // Model completed, but the decision was not committed.
    drop(journal);
    let mut journal = checked(open(&fixture, definition.clone()));
    let recovered = checked(recover_cell_inference(
        &definition,
        &journal,
        &encoder,
        input.clone(),
        &mut transport,
        /*now_micros*/ 100,
    ));
    let proposal = checked(decide_cell(recovered, /*now_micros*/ 101));
    let receipt = checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 102,
    ));
    assert_eq!((transport.calls, transport.reads), (1, 1));
    assert_eq!(receipt.selected_candidate, id("abstain"));
    assert!(receipt.deadline_exceeded);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert!(checked(journal.pending_inference(&input.scope)).is_none());
    let snapshot = checked(journal.snapshot(&input.scope));
    assert_eq!(
        snapshot
            .checkpoint
            .as_ref()
            .map(ProgramCellCheckpointV1::state_bits),
        Some(&[1, 0][..])
    );
    drop(journal);
    assert_eq!(
        checked(checked(open(&fixture, definition)).snapshot(&input.scope)),
        snapshot
    );
}

#[path = "cell_program_eligibility_tests.rs"]
mod eligibility;

#[path = "cell_program_mixed_journal_tests.rs"]
mod mixed;
