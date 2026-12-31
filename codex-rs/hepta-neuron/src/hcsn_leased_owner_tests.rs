use super::*;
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
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::path::Path;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

#[path = "hcsn_leased_update_tests.rs"]
mod update;

#[path = "hcsn_leased_readback_tests.rs"]
mod readback;

type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, HcsnLeasedConfigV1>;
static NEXT: AtomicU64 = AtomicU64::new(0);

struct Fixture(PathBuf);
impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root =
            std::env::temp_dir().join(format!("hepta-hcsn-leased-{}-{serial}", std::process::id()));
        checked(fs::create_dir(&root));
        Self(root)
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn leased_definition() -> CellDefinitionV1<HcsnLeasedConfigV1> {
    let base = definition();
    let native = config();
    let mut runtime = base.runtime;
    runtime.native_config_digest = native.digest();
    runtime.weights_digest = native.model().digest();
    runtime.head_digest = native.model().readout_digest();
    runtime.encoder_digest = hcsn_leased_numeric32_encoder_digest_v1();
    runtime.state_width = 32;
    runtime.input_feature_dimension = 32;
    // Test-only policy thresholds; no task-quality or resource qualification.
    runtime.calibration.minimum_confidence_ppm = 0;
    runtime.calibration.maximum_ood_ppm = 1_000_000;
    runtime.calibration.minimum_active_ppm = 0;
    runtime.calibration.maximum_active_ppm = 1_000_000;
    CellDefinitionV1 {
        cell_id: base.cell_id,
        bundle_digest: d("leased-numeric32-bundle"),
        state_schema_digest: d("hcsn-leased-checkpoint-v1"),
        runtime,
        native,
        candidates: base.candidates,
        max_input_bytes: 256,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    }
}

fn file(root: &Path, name: &str) -> File {
    checked(
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(root.join(name)),
    )
}

fn open(root: &Path) -> Journal {
    let witness = checked(FileAnchorWitnessStore::open(
        file(root, "witness"),
        JournalScope {
            scope_digest: d("hcsn-leased-journal"),
            objective_digest: d("owner"),
        },
        checked(Generation::new(/*value*/ 1)),
        /*max_records*/ 64,
    ));
    checked(CellOwnerJournalV1::open(
        file(root, "journal"),
        witness,
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition: leased_definition(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    ))
}

fn request(event: usize, monotonic_micros: u64) -> CellStepInputV1 {
    let mut request = input("run1");
    request.operation_id = id(&format!("leased-event-{event}"));
    request.monotonic_micros = monotonic_micros;
    request.deadline_micros = monotonic_micros + 90;
    request.observation = numeric(event)
        .iter()
        .flat_map(|v| ((v * Q as f64) as i64).to_be_bytes())
        .collect();
    request
}

/// A test control port binds verified numeric ingress into the existing model
/// receipt. It is not a deployed backend or measured production latency claim.
#[derive(Default)]
struct NumericControl {
    calls: usize,
}
impl NeuronInferenceControlPort for NumericControl {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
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
                drive_q24: request.feature_vector_q24.clone(),
                prediction_q24: vec![0; 32],
                queue_age_micros: 0,
                latency_micros: 1,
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
    model: &mut NumericControl,
    input: CellStepInputV1,
) -> CellDecisionReceiptV1 {
    let now = input.monotonic_micros;
    let prepared = checked(prepare_cell_step(
        &leased_definition(),
        owner,
        &HcsnLeasedNumeric32EncoderV1,
        input,
        now,
    ));
    let inferred = checked(infer_cell(prepared, owner, model, now + 1));
    let proposal = checked(decide_cell(inferred, now + 2));
    checked(commit_cell_step(owner, proposal, now + 3))
}

#[test]
fn hcsn_leased_owner_commit_witness_retry_and_cold_replay() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture.0);
    let mut control = NumericControl::default();
    let first = request(/*event*/ 1, /*monotonic_micros*/ 1000);
    let receipt = commit(&mut journal, &mut control, first.clone());
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    let snapshot = checked(journal.snapshot(&scope("run1")));
    let witness = checked(journal.witnessed_checkpoint(
        &first.scope,
        &first.operation_id,
        receipt.semantic_request_digest,
    ));
    assert_eq!(witness.partition_snapshot, snapshot);
    assert_eq!(witness.receipt, receipt);
    drop(journal);
    let mut journal = open(&fixture.0);
    assert_eq!(checked(journal.snapshot(&scope("run1"))), snapshot);
    let entry = checked(enter_cell_step(
        &leased_definition(),
        &journal,
        &HcsnLeasedNumeric32EncoderV1,
        first,
        /*now_micros*/ 1010,
    ));
    let CellStepEntryV1::Replayed(replayed) = entry else {
        panic!("committed event dispatched twice")
    };
    assert_eq!(*replayed, receipt);
    assert_eq!(control.calls, 1);
    let rollback = request(/*event*/ 2, /*monotonic_micros*/ 999);
    assert!(
        prepare_cell_step(
            &leased_definition(),
            &journal,
            &HcsnLeasedNumeric32EncoderV1,
            rollback,
            /*now_micros*/ 1010
        )
        .is_err()
    );
    commit(
        &mut journal,
        &mut control,
        request(/*event*/ 2, /*monotonic_micros*/ 1_001_000),
    );
    let state = checked(
        checked(journal.snapshot(&scope("run1")))
            .checkpoint
            .ok_or("checkpoint"),
    );
    assert_eq!(
        (
            state.sequence(),
            state.origin_micros(),
            state.monotonic_micros()
        ),
        (2, 1000, 1_001_000)
    );
    assert_eq!(state.state().physical_time(), 1.0);
    drop(journal);
    assert_eq!(
        checked(open(&fixture.0).snapshot(&scope("run1"))).checkpoint,
        Some(state)
    );
}

#[test]
fn hcsn_leased_fresh_process_replays_and_continues_all_state_bits() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture.0);
    let mut control = NumericControl::default();
    commit(
        &mut journal,
        &mut control,
        request(/*event*/ 1, /*monotonic_micros*/ 1000),
    );
    commit(
        &mut journal,
        &mut control,
        request(/*event*/ 2, /*monotonic_micros*/ 1_001_000),
    );
    let prefix = checked(
        checked(journal.snapshot(&scope("run1")))
            .checkpoint
            .ok_or("checkpoint"),
    );
    checked(fs::write(fixture.0.join("prefix.bin"), prefix.encode()));
    let prepared = checked(prepare_cell_step(
        &leased_definition(),
        &journal,
        &HcsnLeasedNumeric32EncoderV1,
        request(/*event*/ 3, /*monotonic_micros*/ 1_126_000),
        /*now_micros*/ 1_126_000,
    ));
    let tick = CellKernelTickV1 {
        scope_digest: prepared.input.scope.digest(),
        objective_digest: prepared.input.objective_digest,
        ndu_digest: prepared.input.ndu_snapshot_digest,
        body_digest: prepared.definition.bundle_digest,
        input_digest: prepared.model_request.input_digest,
        sequence: 3,
        monotonic_micros: prepared.input.monotonic_micros,
        drive_q24: prepared.encoded.feature_vector_q24.clone(),
        prediction_q24: vec![0; 32],
    };
    let (expected, _) = checked(prepared.definition.native.step(&tick, Some(&prefix)));
    drop(prepared);
    drop(journal);
    let output = checked(
        std::process::Command::new(checked(std::env::current_exe()))
            .args([
                "--exact",
                "hcsn_leased::tests::owner::hcsn_leased_fresh_process_replay_child",
                "--nocapture",
            ])
            .env("HEPTA_HCSN_LEASED_TEST_CHILD", &fixture.0)
            .output(),
    );
    assert!(
        output.status.success(),
        "child stdout={} stderr={}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );
    assert_eq!(
        checked(fs::read(fixture.0.join("continued.bin"))),
        expected.encode()
    );
    assert_eq!(
        checked(open(&fixture.0).snapshot(&scope("run1"))).checkpoint,
        Some(expected)
    );
}

#[test]
fn hcsn_leased_fresh_process_replay_child() {
    let Some(root) = std::env::var_os("HEPTA_HCSN_LEASED_TEST_CHILD") else {
        return;
    };
    let root = PathBuf::from(root);
    let mut journal = open(&root);
    let expected = checked(HcsnLeasedCheckpointV1::decode(
        &checked(fs::read(root.join("prefix.bin"))),
        &config(),
    ));
    assert_eq!(
        checked(journal.snapshot(&scope("run1"))).checkpoint,
        Some(expected)
    );
    let mut backward = request(/*event*/ 3, /*monotonic_micros*/ 1000);
    // Keep the deadline valid so only the restored clock guard can reject.
    backward.deadline_micros = 1_001_100;
    assert!(matches!(
        prepare_cell_step(
            &leased_definition(),
            &journal,
            &HcsnLeasedNumeric32EncoderV1,
            backward,
            /*now_micros*/ 1_001_010
        ),
        Err(CellExecutionError::StateTransitionRejected)
    ));
    let mut control = NumericControl::default();
    commit(
        &mut journal,
        &mut control,
        request(/*event*/ 3, /*monotonic_micros*/ 1_126_000),
    );
    let state = checked(
        checked(journal.snapshot(&scope("run1")))
            .checkpoint
            .ok_or("checkpoint"),
    );
    assert_eq!(
        (
            control.calls,
            state.state().receipt(),
            state.state().physical_time()
        ),
        (1, (-1, Some(2)), 1.125)
    );
    checked(fs::write(root.join("continued.bin"), state.encode()));
}

#[test]
fn hcsn_leased_definition_and_encoder_bind_exact_numeric_contract() {
    let definition = leased_definition();
    for change in 0..4 {
        let mut bad = definition.clone();
        match change {
            0 => bad.runtime.encoder_digest = d("other-encoder"),
            1 => bad.runtime.weights_digest = d("other-weights"),
            2 => bad.runtime.state_width = 28,
            3 => bad.runtime.input_feature_dimension = 31,
            _ => unreachable!(),
        }
        assert!(bad.semantic_digest().is_err());
    }
    let scope = scope("run1");
    for bytes in [vec![0; 255], vec![0; 257], vec![127; 256]] {
        let input = CellEncodingRequestV1 {
            scope: &scope,
            source_frontier: d("frontier"),
            encoder_digest: definition.runtime.encoder_digest,
            observation: &bytes,
            checkpoint: None,
        };
        assert!(HcsnLeasedNumeric32EncoderV1.encode(&input).is_err());
    }
}
