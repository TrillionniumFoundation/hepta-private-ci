//! Local simulation only. Calibration and resource fields are fixture constants.
//! The read-only port supplies no history. The Neuron owns all recurrent state.
#![forbid(unsafe_code)]

use actual_owner::AgentdNeuronOwner;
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

fn configuration() -> (SparseConfig, NeuronRuntimeConfigV1) {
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
            p95_latency_micros: 1_000_000,
            p99_latency_micros: 2_000_000,
            transient_allocation_bytes: 16384,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    (native, runtime)
}

struct Control;
impl NeuronInferenceControlPort for Control {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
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
struct Input {
    generation: String,
    sequence: u64,
    checkpoint: [u8; 32],
    command: String,
}

fn main() {
    let mut raw = Vec::new();
    checked(std::io::stdin().take(513).read_to_end(&mut raw));
    assert!(raw.len() <= 512);
    let input: Input = checked(serde_json::from_slice(&raw));
    assert!(
        input.generation.len() == 64 && input.generation.bytes().all(|v| v.is_ascii_hexdigit())
    );
    let subject = id("public-simulation");
    // Subject framing used by hepta-neuron/src/runtime_types.rs.
    let mut bytes = b"hepta.neuron.subject-scope.v1".to_vec();
    let name = subject.as_str().as_bytes();
    bytes.extend_from_slice(&checked(u32::try_from(name.len())).to_be_bytes());
    bytes.extend_from_slice(name);
    let objective = d(&input.generation);
    let scope = JournalScope {
        scope_digest: Digest32::of_bytes(&bytes),
        objective_digest: objective,
    };
    let dir = PathBuf::from(std::env::args_os().nth(1).expect("directory"));
    let new = input.sequence == 0;
    assert!(!new || input.command == "?");
    let file = |name: &str| {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(new)
                .open(dir.join(name)),
        )
    };
    let witness = checked(FileAnchorWitnessStore::open(
        file("witness"),
        scope,
        checked(Generation::new(1)),
        64,
    ));
    let (native, runtime) = configuration();
    let journal = file("journal");
    let mut previous = Digest32::ZERO;
    let state = if new {
        assert_eq!(input.checkpoint, [0; 32]);
        checked(NeuronRuntime::bootstrap(
            journal, native, scope, 64, runtime, witness,
        ))
    } else {
        let anchor = checked(witness.current()).expect("missing witness");
        assert_eq!(anchor.sequence, input.sequence);
        assert_eq!(*anchor.checkpoint_digest.as_array(), input.checkpoint);
        previous = anchor.checkpoint_digest;
        let recovered = checked(NeuronRuntime::recover(
            journal, native, scope, 64, runtime, anchor, witness,
        ));
        assert_eq!(checked(recovered.current_anchor()), Some(anchor));
        recovered
    };
    let mut owner = AgentdNeuronOwner::new(state, Control);
    let decision = if input.command == "read" {
        None
    } else {
        let value = Q / 64;
        let features = match input.command.as_str() {
            "S" => vec![value, 0],
            "D" => vec![0, value],
            "?" => vec![value, value],
            _ => panic!("unsupported symbol"),
        };
        let sequence = input.sequence + 1;
        let tick = NeuronTickInputV1 {
            tick_id: id(&format!("tick-{sequence}")),
            subject_id: subject,
            logical_sequence: sequence,
            monotonic_time_micros: sequence * 1000,
            checkpoint_digest: previous,
            input_feature_digest: canonical_feature_vector_digest_v1(&features),
            feature_vector_q24: features,
            objective_digest: objective,
            ndu_snapshot_digest: d("no-external-effect"),
            body_generation: Some(1),
            modulator_digest: None,
        };
        let output = checked(owner.tick(tick));
        assert_eq!(output.signal.authority, AuthorityPosture::DENY_ALL);
        assert!(!output.signal.abstain && !output.tick.abstain);
        assert_eq!(output.tick.checkpoint_before, previous);
        assert_ne!(output.tick.checkpoint_after, previous);
        previous = output.tick.checkpoint_after;
        Some(match output.tick.active_indices.as_slice() {
            [0] => "S",
            [1] => "D",
            _ => panic!("unexpected active set"),
        })
    };
    let current = checked(owner.runtime().current_anchor()).expect("active");
    assert_eq!(current.checkpoint_digest, previous);
    assert_eq!(
        current.sequence,
        input.sequence + u64::from(decision.is_some())
    );
    checked(serde_json::to_writer(
        std::io::stdout(),
        &serde_json::json!({
            "decision":decision, "checkpoint":previous.as_array(), "sequence":current.sequence
        }),
    ));
}
