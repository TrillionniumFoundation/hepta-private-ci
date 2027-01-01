//! Real typed journal/witness with a fixture observation transport. This is not
//! daemon admission, empirical calibration, or device-effect qualification.
use super::Fixture;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use crate::cell_test_support::input;
use crate::cell_test_support::scope;
use crate::*;
use codex_hepta_infer_core::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;
use pretty_assertions::assert_eq;
use std::cell::Cell;

const Q: i64 = 1 << 24;
const JOURNAL: &str = "phase-belief";
const NUMERIC: &[u8] = include_bytes!("../fixtures/phase_belief_numeric_v1.json");
type Kernel = CellRoleKernelV1<PhaseBeliefConfigV1>;
type Definition = CellDefinitionV1<Kernel>;
type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, Kernel>;

#[path = "cell_phase_belief_clone_tests.rs"]
mod warm_clone;

#[path = "cell_phase_mixed_journal_tests.rs"]
mod mixed;

fn phase_base_definition(bytes: &[u8]) -> CellDefinitionV1<PhaseBeliefConfigV1> {
    let base = definition();
    let native = checked(PhaseBeliefConfigV1::parse_numeric(
        bytes,
        base.native.normalization_digest,
        base.native.generation,
        d("runtime"),
        d("clock-epoch"),
    ));
    let mut runtime = base.runtime;
    runtime.head_digest = native.model_digest();
    runtime.weights_digest = native.model_digest();
    runtime.native_config_digest = native.digest();
    runtime.state_width = 4;
    // Fixture calibration only; no measured task-risk claim.
    runtime.calibration.minimum_confidence_ppm = 0;
    runtime.calibration.maximum_ood_ppm = 1_000_000;
    runtime.calibration.minimum_active_ppm = 0;
    runtime.calibration.maximum_active_ppm = 1_000_000;
    let mut candidates = base.candidates;
    candidates[2].activation_index = 2;
    CellDefinitionV1 {
        cell_id: base.cell_id,
        bundle_digest: d("phase-bundle"),
        state_schema_digest: d("phase-f64bits-schema"),
        runtime,
        native,
        candidates,
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    }
}
fn phase_definition(bytes: &[u8]) -> Definition {
    let config = phase_base_definition(bytes);
    let (mut role, metrics) = super::roles::describe(&config, CellRoleV1::Predictor);
    role.capability_profile.update_mode = CellUpdateModeV1::InferenceOnly;
    checked(config.bind_role(CellFamilyV1::Prediction, &scope("run1"), role, metrics))
}
fn open(fixture: &Fixture, definition: Definition) -> Result<Journal, CellExecutionError> {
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
fn request(operation: &str, time: u64, observations: [u8; 2]) -> CellStepInputV1 {
    let mut request = input("run1");
    request.operation_id = id(operation);
    request.monotonic_micros = time;
    request.deadline_micros = time + 90;
    request.observation = observations.to_vec();
    request
}
struct Encoder(Cell<usize>);
impl CellInputEncoderV1<PhaseBeliefConfigV1> for Encoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, PhaseBeliefConfigV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0.set(self.0.get() + 1);
        if request.observation.len() != 2 || request.observation.iter().any(|&v| v > 2) {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: request
                .observation
                .iter()
                .map(|&v| (i64::from(v) - 1) * Q)
                .collect(),
            consumed_bytes: 2,
            truncated_bytes: 0,
        })
    }
}
#[derive(Default)]
struct Transport {
    calls: usize,
}
impl NeuronInferenceControlPort for Transport {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        let mut drive = request.feature_vector_q24.clone();
        drive.resize(/*new_len*/ 4, /*value*/ 0);
        build_neuron_feature_receipt_v1(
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
        .map_err(|_| NeuronModelError::Rejected)
    }
}
fn commit(
    owner: &mut Journal,
    definition: &Definition,
    encoder: &Encoder,
    transport: &mut Transport,
    request: CellStepInputV1,
) -> CellDecisionReceiptV1 {
    let now = request.monotonic_micros;
    let adapter = CellRoleEncoderV1(encoder);
    let prepared = checked(prepare_cell_step(definition, owner, &adapter, request, now));
    let inferred = checked(infer_cell(prepared, owner, transport, now + 1));
    let proposal = checked(decide_cell(inferred, now + 2));
    checked(commit_cell_step(owner, proposal, now + 3))
}

#[test]
fn phase_belief_role_journal_reopens_full_state_and_replays_without_contact() {
    let uninterrupted = Fixture::new();
    let restarted = Fixture::new();
    let definition = phase_definition(NUMERIC);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut a = Transport::default();
    let mut b = Transport::default();
    let mut left = checked(open(&uninterrupted, definition.clone()));
    let mut right = checked(open(&restarted, definition.clone()));
    let first = request("first", /*time*/ 10, [2, 1]);
    let receipt = commit(&mut left, &definition, &encoder, &mut a, first.clone());
    assert_eq!(
        commit(&mut right, &definition, &encoder, &mut b, first.clone()),
        receipt
    );
    let second = request("second", /*time*/ 400010, [1, 0]);
    assert_eq!(
        commit(&mut left, &definition, &encoder, &mut a, second.clone()),
        commit(&mut right, &definition, &encoder, &mut b, second)
    );
    let saved = checked(right.snapshot(&scope("run1")));
    let state = saved
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing phase state"));
    assert_ne!(state.probability_bits()[0], state.probability_bits()[1]);
    assert!(
        state
            .probabilities()
            .iter()
            .any(|p| (p * Q as f64).fract() != 0.0)
    );
    let bytes = checked(std::fs::read(restarted.0.join(JOURNAL)));
    drop(right);
    let mut right = checked(open(&restarted, definition.clone()));
    assert_eq!(checked(right.snapshot(&scope("run1"))), saved);
    assert_eq!(checked(std::fs::read(restarted.0.join(JOURNAL))), bytes);
    let third = request("third", /*time*/ 900010, [1, 1]);
    assert_eq!(
        commit(&mut left, &definition, &encoder, &mut a, third.clone()),
        commit(&mut right, &definition, &encoder, &mut b, third)
    );
    assert_eq!(
        checked(left.snapshot(&scope("run1"))),
        checked(right.snapshot(&scope("run1")))
    );
    let adapter = CellRoleEncoderV1(&encoder);
    let replay = checked(enter_cell_step(
        &definition,
        &right,
        &adapter,
        first,
        /*now_micros*/ 900020,
    ));
    let CellStepEntryV1::Replayed(replay) = replay else {
        panic!("re-dispatched committed phase observation")
    };
    assert_eq!(*replay, receipt);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!((a.calls, b.calls, encoder.0.get()), (3, 3, 6));
}

#[test]
fn phase_belief_wrong_weights_cannot_relabel_or_mutate_original_journal() {
    let fixture = Fixture::new();
    let original = phase_definition(NUMERIC);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut journal = checked(open(&fixture, original.clone()));
    commit(
        &mut journal,
        &original,
        &encoder,
        &mut transport,
        request("first", /*time*/ 10, [2, 1]),
    );
    let saved = checked(journal.snapshot(&scope("run1")));
    drop(journal);
    let before = checked(std::fs::read(fixture.0.join(JOURNAL)));
    let witness = checked(std::fs::read(fixture.0.join("witness")));
    let mut edited: serde_json::Value = checked(serde_json::from_slice(NUMERIC));
    edited["rate_bits"] = serde_json::json!(2.0_f32.to_bits());
    let edited = checked(serde_json::to_vec(&edited));
    assert!(matches!(
        open(&fixture, phase_definition(&edited)),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(std::fs::read(fixture.0.join(JOURNAL))), before);
    assert_eq!(checked(std::fs::read(fixture.0.join("witness"))), witness);
    assert_eq!(
        checked(checked(open(&fixture, original)).snapshot(&scope("run1"))),
        saved
    );
    assert_eq!(transport.calls, 1);
}
