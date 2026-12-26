//! Local simulation only. Calibration and resource fields are fixture constants.
//! The read-only port supplies no history. The Cell owns all recurrent state.
#![forbid(unsafe_code)]

use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use std::fs::OpenOptions;
use std::io::Read;
use std::path::PathBuf;

// Adapted from hepta-neuron/src/cell_test_support.rs. Fixed five-channel config.
const Q: i64 = 1 << 24;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    checked(StableId::new(value))
}

fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn definition() -> CellDefinitionV1 {
    let native = SparseConfig {
        model_digest: d("head"),
        normalization_digest: d("normalizer"),
        generation: checked(Generation::new(/*value*/ 1)),
        width: 5,
        top_k: 1,
        temporal_decay_q24: Q,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: 0,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: 0,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("config"),
        generation: native.generation,
        model_id: id("fixed-vote-encoder"),
        model_manifest_digest: d("manifest"),
        encoder_digest: d("encoder"),
        head_digest: native.model_digest,
        weights_digest: d("q24-expand-two-to-five"),
        tokenizer_digest: d("tokenizer"),
        preprocessor_digest: d("preprocessor"),
        quantization_digest: d("quantization"),
        runtime_digest: d("runtime"),
        device_digest: d("device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: checked(native.digest()),
        input_feature_dimension: 2,
        state_width: 5,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("calibration"),
            ood_artifact_digest: d("ood"),
            generation: native.generation,
            valid_from_sequence: 1,
            expires_after_sequence: 64,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 1000,
            maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1000,
            p99_latency_micros: 2000,
            transient_allocation_bytes: 16384,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    CellDefinitionV1 {
        cell_id: id("cell"),
        bundle_digest: d("public-local-first-choice-v1"),
        state_schema_digest: d("schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("same"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("different"),
                activation_index: 1,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 4,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 64,
        max_queue_age_micros: 1000,
        max_resident_bytes: 16384,
    }
}

fn scope(run: &str) -> CellScopeV1 {
    CellScopeV1 {
        agent_id: id("agent"),
        cell_id: id("cell"),
        run_id: id(run),
        principal_digest: d("principal"),
    }
}

struct Encoder;
impl CellInputEncoderV1 for Encoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let u = Q / 64;
        let feature_vector_q24 = match request.observation {
            b"S" => vec![u, 0],
            b"D" => vec![0, u],
            b"?" => vec![u, u],
            _ => return Err(CellExecutionError::InvalidInput),
        };
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24,
            consumed_bytes: 1,
            truncated_bytes: 0,
        })
    }
}

#[derive(Deserialize)]
enum Mode {
    Advance,
    ReplayOnly,
    StopAfterAdmission,
}

struct Control {
    calls: usize,
    mode: Mode,
}

impl NeuronInferenceControlPort for Control {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        if !matches!(self.mode, Mode::Advance) {
            return Err(NeuronModelError::Rejected);
        }
        self.calls += 1;
        let mut drive = request.feature_vector_q24.clone();
        assert_eq!(drive.len(), 2);
        drive.resize(5, 0);
        Ok(checked(build_neuron_feature_receipt_v1(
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
                prediction_q24: vec![0; 5],
                queue_age_micros: 3,
                latency_micros: 20,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )))
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Packet {
    votes: String,
    generation: String,
    mode: Mode,
}

fn main() {
    let mut raw = Vec::new();
    checked(std::io::stdin().take(513).read_to_end(&mut raw));
    assert!(raw.len() <= 512);
    let data: Packet = checked(serde_json::from_slice(&raw));
    assert!(data.votes.len() <= 16 && data.votes.bytes().all(|v| v == b'S' || v == b'D'));
    assert!(data.generation.len() == 64 && data.generation.bytes().all(|v| v.is_ascii_hexdigit()));
    let directory = PathBuf::from(std::env::args_os().nth(1).expect("local directory"));
    let file = |name: &str| {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(!matches!(data.mode, Mode::ReplayOnly))
                .truncate(false)
                .open(directory.join(name)),
        )
    };
    let definition = definition();
    let scope = scope("public");
    let frontier = d(&data.generation);
    let witness = checked(FileAnchorWitnessStore::open(
        file("witness"),
        JournalScope {
            scope_digest: frontier,
            objective_digest: d("approval-journal-v1"),
        },
        checked(Generation::new(1)),
        128,
    ));
    let partition = CellJournalPartitionV1 {
        scope: scope.clone(),
        definition: definition.clone(),
        source_frontier: frontier,
        writer_epoch: 1,
    };
    let mut journal = checked(CellOwnerJournalV1::open(
        file("journal"),
        witness,
        vec![partition],
        128,
    ));
    let before = checked(journal.snapshot(&scope)).revision;
    let operations = 1 + 2 * data.votes.len();
    assert!(before <= operations as u64);
    if matches!(data.mode, Mode::ReplayOnly) {
        assert_eq!(before, operations as u64);
    }
    assert!(
        checked(journal.pending_inference(&scope)).is_none(),
        "pending request"
    );
    let mut port = Control {
        calls: 0,
        mode: data.mode,
    };
    let mut previous = Digest32::ZERO;
    let mut decision = None;
    let mut hits = 0;
    for i in 0..operations {
        let observation = if i % 2 == 0 {
            b'?'
        } else {
            data.votes.as_bytes()[i / 2]
        };
        let now = 10 + 100 * (i as u64);
        let input = CellStepInputV1 {
            operation_id: id(&format!("step-{i}")),
            scope: scope.clone(),
            source_frontier: frontier,
            objective_digest: d("minimize-simulated-reads"),
            ndu_snapshot_digest: d("no-effect-rights"),
            monotonic_micros: now,
            deadline_micros: now + 90,
            observation: vec![observation],
            candidates: definition
                .candidates
                .iter()
                .map(|c| CellCandidateMaskV1 {
                    candidate_id: c.candidate_id.clone(),
                    allowed: true,
                })
                .collect(),
        };
        let receipt = match checked(enter_cell_step(&definition, &journal, &Encoder, input, now)) {
            CellStepEntryV1::Replayed(old) => {
                hits += 1;
                *old
            }
            CellStepEntryV1::Ready(fresh) => {
                assert!(i as u64 >= before);
                let inferred = checked(infer_cell(*fresh, &mut journal, &mut port, now + 1));
                let proposal = checked(decide_cell(inferred, now + 2));
                checked(commit_cell_step(&mut journal, proposal, now + 3))
            }
        };
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(receipt.source_frontier, frontier);
        assert_eq!(receipt.checkpoint_before, previous);
        assert_ne!(receipt.checkpoint_after, previous);
        previous = receipt.checkpoint_after;
        if observation == b'?' {
            assert_eq!(
                receipt.representation.drive_q24,
                vec![Q / 64, Q / 64, 0, 0, 0]
            );
            decision = Some(if receipt.selected_candidate == id("same") {
                "S"
            } else if receipt.selected_candidate == id("different") {
                "D"
            } else {
                panic!("Cell abstained")
            });
        }
    }
    let after = checked(journal.snapshot(&scope));
    assert_eq!(after.revision, operations as u64);
    assert_eq!(
        after.checkpoint.expect("actual checkpoint").digest(),
        previous
    );
    assert_eq!(hits, before);
    assert_eq!(hits + port.calls as u64, after.revision);
    checked(serde_json::to_writer(
        std::io::stdout(),
        &serde_json::json!({
            "decision":decision.expect("probe"),"calls":port.calls,"replayed":hits,"revision":after.revision,
            "checkpoint":previous.as_array()
        }),
    ));
}
