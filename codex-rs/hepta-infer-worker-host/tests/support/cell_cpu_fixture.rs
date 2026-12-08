use codex_hepta_infer_worker_host::LinuxCpuReadoutHostV1;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

pub const Q: i64 = 1 << 24;

pub fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture ID")
}

pub fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

// Only the runtime/device/Q24 profile below is measured. Feature provenance,
// calibration and envelopes are fixture metadata, not product qualifications.
pub fn fixture(host: &LinuxCpuReadoutHostV1, weights: Vec<i64>) -> (CellDefinitionV1, Vec<u8>) {
    let artifact = CellReadoutArtifactV1::new(
        digest("fixture-frozen-features").into_array(),
        (0..5).map(|index| format!("weight-{index}")).collect(),
        weights,
    )
    .expect("canonical artifact");
    let head = artifact.digest().expect("head");
    let generation = Generation::new(artifact.generation).expect("generation");
    let native = SparseConfig {
        model_digest: head,
        normalization_digest: digest("fixture-normalizer"),
        generation,
        width: 5,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: Vec::new(),
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("cpu-readout-config"),
        generation,
        model_id: id("cpu-readout-model"),
        model_manifest_digest: cell_readout_reconstruction_manifest_v1(&artifact)
            .expect("manifest"),
        encoder_digest: Digest32::from_array(artifact.feature_schema),
        head_digest: head,
        weights_digest: head,
        tokenizer_digest: digest("fixture-upstream-tokenizer"),
        preprocessor_digest: digest("fixture-upstream-preprocessor"),
        quantization_digest: LinuxCpuReadoutHostV1::quantization_digest(),
        runtime_digest: host.runtime_digest(),
        device_digest: host.device_digest(),
        normalization_digest: native.normalization_digest,
        native_config_digest: native.digest().expect("native profile"),
        input_feature_dimension: 5,
        state_width: 5,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: digest("fixture-calibration"),
            ood_artifact_digest: digest("fixture-ood"),
            generation,
            valid_from_sequence: 1,
            expires_after_sequence: 32,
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
    let definition = CellDefinitionV1 {
        cell_id: id("cpu-readout-cell"),
        bundle_digest: digest("fixture-bundle"),
        state_schema_digest: digest("fixture-state-schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("action"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 4,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 256,
        max_queue_age_micros: 1000,
        max_resident_bytes: 16384,
    };
    definition.semantic_digest().expect("valid definition");
    (definition, artifact.to_bytes().expect("cold bytes"))
}

pub fn request(definition: &CellDefinitionV1, values: Vec<i64>) -> NeuronModelRequestV1 {
    let runtime = &definition.runtime;
    NeuronModelRequestV1 {
        request_id: id("cpu-readout-request"),
        config_id: runtime.config_id.clone(),
        generation: runtime.generation,
        model_id: runtime.model_id.clone(),
        encoder_digest: runtime.encoder_digest,
        head_digest: runtime.head_digest,
        weights_digest: runtime.weights_digest,
        input_digest: digest("fixture-input"),
        feature_vector_q24: values,
        expected_output_width: 5,
    }
}
