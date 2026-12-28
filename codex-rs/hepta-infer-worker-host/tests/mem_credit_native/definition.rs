//! Declared two-head fixture policy; no Sequence forward or scorer is executed.
use super::CELL;
use super::Q;
use super::Result;
use super::digest;
use super::generation;
use super::id;
use codex_hepta_agentd::AgentdSequenceParameterLayoutV1;
use codex_hepta_learning_artifacts::CellBundleComponentsV1;
use codex_hepta_learning_artifacts::CellCompatibilityBundleV1;
use codex_hepta_learning_artifacts::CellParameterBundleV1;
use codex_hepta_neuron::CellCandidateKindV1;
use codex_hepta_neuron::CellCandidateV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::NeuronCalibrationProfileV1;
use codex_hepta_neuron::NeuronResourceEnvelopeV1;
use codex_hepta_neuron::NeuronRuntimeConfigV1;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

pub fn external_payloads() -> [Vec<u8>; 2] {
    [
        [Q, 0, Q, 0]
            .into_iter()
            .flat_map(i64::to_be_bytes)
            .collect(),
        [Q, 0, 0, Q]
            .into_iter()
            .flat_map(i64::to_be_bytes)
            .collect(),
    ]
}

pub fn head(bias: i64) -> Value {
    let [base, adapter] = external_payloads();
    json!({
        "schema": "hepta.sequence-reader.head.v1",
        "cell_id": CELL,
        "encoder_digest": Digest32::of_bytes(&base).to_string(),
        "tokenizer_digest": digest("fixture-tokenizer").to_string(),
        "normalizer_digest": digest("fixture-normalizer").to_string(),
        "quantization_digest": digest("fixture-q24").to_string(),
        "preprocessing_digest": digest("fixture-sequence-preprocess").to_string(),
        "adapter_digest": Digest32::of_bytes(&adapter).to_string(),
        "modality": "text", "attention": "causal",
        "query_q24": [Q / 2, -Q / 4],
        "key_q24": [-Q / 8, Q / 16],
        "value_q24": [Q / 3, -Q / 5],
        "local_q24": [-Q / 7, Q / 8],
        "bias_q24": bias,
    })
}

pub fn definition(
    semantic_head: Digest32,
    n: u64,
    base: &[u8],
    manifest_digest: Digest32,
) -> Result<CellDefinitionV1> {
    if !(1..=2).contains(&n) {
        return Err("exact two parameter generations".into());
    }
    let native = SparseConfig {
        model_digest: semantic_head,
        normalization_digest: digest("fixture-normalizer"),
        generation: generation(n),
        width: 5,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    // Valid declaration fixture adapted from cell_sequence_bridge_tests.
    // None of its calibration/resource declarations is a measured forward.
    let definition = CellDefinitionV1 {
        cell_id: id(CELL),
        bundle_digest: digest("pending fixture compatibility"),
        state_schema_digest: digest("fixture-state"),
        runtime: NeuronRuntimeConfigV1 {
            config_id: id("fixture-config"),
            generation: native.generation,
            model_id: id("fixture-model"),
            model_manifest_digest: manifest_digest,
            encoder_digest: Digest32::of_bytes(base),
            head_digest: semantic_head,
            weights_digest: semantic_head,
            tokenizer_digest: digest("fixture-tokenizer"),
            preprocessor_digest: digest("fixture-sequence-preprocess"),
            quantization_digest: digest("fixture-q24"),
            runtime_digest: digest("fixture-runtime"),
            device_digest: digest("fixture-device"),
            normalization_digest: native.normalization_digest,
            native_config_digest: native.digest().expect("fixture native definition"),
            input_feature_dimension: 4,
            state_width: 5,
            modulator_dimension: 1,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: digest("fixture-calibration"),
                ood_artifact_digest: digest("fixture-ood"),
                generation: native.generation,
                valid_from_sequence: 1,
                expires_after_sequence: 32,
                zero_confidence_error_q24: 16 * Q,
                maximum_in_domain_error_q24: 8 * Q,
                minimum_confidence_ppm: 500_000,
                maximum_ood_ppm: 500_000,
                minimum_active_ppm: 100_000,
                maximum_active_ppm: 300_000,
                maximum_projection_count: 8,
                measured_ece_ppm: 1_000,
                maximum_ece_ppm: 50_000,
                measured_false_acceptance_ppm: 1_000,
                maximum_false_acceptance_ppm: 20_000,
            },
            resource_envelope: NeuronResourceEnvelopeV1 {
                p95_latency_micros: 500_000,
                p99_latency_micros: 1_000_000,
                transient_allocation_bytes: 1_000_000,
                checkpoint_bytes: 8_192,
                write_amplification_ppm: 4_000_000,
            },
        },
        native,
        candidates: [
            ("action", 0, CellCandidateKindV1::Action),
            ("slow", 1, CellCandidateKindV1::SlowPath),
            ("abstain", 4, CellCandidateKindV1::Abstain),
        ]
        .into_iter()
        .map(|(name, activation_index, kind)| CellCandidateV1 {
            candidate_id: id(name),
            activation_index,
            kind,
        })
        .collect(),
        max_input_bytes: 8_192,
        max_queue_age_micros: 100_000,
        max_resident_bytes: 16 * 1024 * 1024 * 1024,
    };

    Ok(definition)
}
pub fn bind(
    definition: &mut CellDefinitionV1,
    bundle: &CellParameterBundleV1,
    base: &[u8],
    adapter: &[u8],
) -> Result<CellCompatibilityBundleV1> {
    let semantic_head = definition.runtime.head_digest;
    let output_schema = digest("fixture-scalar-output");
    let layout = AgentdSequenceParameterLayoutV1 {
        weights_digest: semantic_head,
        input_width: 2,
        output_width: 5,
        drive_index: 0,
        source_encodings: [
            Digest32::of_bytes(base),
            digest("fixture-tokenizer"),
            digest("fixture-normalizer"),
            digest("fixture-q24"),
            digest("fixture-sequence-preprocess"),
            Digest32::of_bytes(adapter),
        ],
    };
    let compatibility = CellCompatibilityBundleV1 {
        artifact_id: bundle.bundle_id.clone(),
        generation: definition.runtime.generation,
        components: CellBundleComponentsV1 {
            base: bundle.shared_base.content_digest,
            organ_adapter: None,
            cell_adapter: Some(bundle.adapter.artifact.content_digest),
            heads: definition.runtime.head_digest,
            composition: layout
                .composition_digest(bundle, output_schema, definition.state_schema_digest)
                .expect("original composition recipe"),
            encoder: Digest32::of_bytes(base),
            tokenizer: digest("fixture-tokenizer"),
            normalizer: digest("fixture-normalizer"),
            calibration: definition.runtime.calibration.calibration_artifact_digest,
            numeric_profile: digest("fixture-q24"),
            output_schema,
            state_schema: definition.state_schema_digest,
            state_semantics: definition.native.digest().expect("literal state policy"),
        },
        training_lineage: None,
        rollback_predecessor: None,
    };
    definition.bundle_digest = compatibility.digest().expect("full compatibility binding");
    definition
        .semantic_digest()
        .expect("valid complete definition");
    Ok(compatibility)
}
