//! Fixture selection adapted from c128 sequence_reader_provider_host_tests.rs
//! and cell_sequence_bridge_tests.rs. Uses the actual executable loader,
//! immutable source, parameter file and numerical Reader; no deployed admission.
use super::*;
use codex_hepta_infer_core::sequence_feature_v3::*;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_infer_worker_host::*;
use std::io::Write;
use std::sync::Arc;
use std::sync::OnceLock;

fn runtime_profile() -> SequenceReaderRuntimeV1 {
    static PROFILE: OnceLock<SequenceReaderRuntimeV1> = OnceLock::new();
    PROFILE
        .get_or_init(|| {
            let image = format!("/proc/{}/exe", std::process::id());
            let output = std::process::Command::new("sha256sum")
                .arg(image)
                .output()
                .expect("independent Linux executable selection");
            assert!(output.status.success());
            let text = String::from_utf8(output.stdout).expect("digest output");
            let selected = text
                .split_whitespace()
                .next()
                .expect("digest")
                .parse::<Digest32>()
                .expect("executable identity");
            SequenceReaderRuntimeV1::bootstrap(selected).expect("actual executable profile")
        })
        .clone()
}

pub(super) fn source(expiry: u64) -> (SequenceReaderProviderV1, CellDefinitionV1, Vec<u8>) {
    let identity = FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: id("subject"),
            purpose_id: id("reader"),
            scope_id: id("scope"),
            generation: generation(1),
            authority_epoch: 1,
            encoder_digest: digest("encoder"),
            tokenizer_digest: digest("tokenizer"),
            preprocessor_digest: digest("preprocessor"),
            normalizer_digest: digest("normalizer"),
            quantization_digest: digest("q24"),
            source_frontier_digest: digest("source-frontier"),
            input_digest: digest("complete admitted fixture source"),
        },
        modality: FeatureModalityV3::Text,
        preprocessing_digest: digest("sequence-preprocess"),
        adapter_digest: digest("sequence-adapter"),
    };
    let bytes = serde_json::to_vec(&serde_json::json!({
        "schema":"hepta.sequence-reader.head.v1", "cell_id":"reader",
        "encoder_digest":identity.base.encoder_digest.to_string(),
        "tokenizer_digest":identity.base.tokenizer_digest.to_string(),
        "normalizer_digest":identity.base.normalizer_digest.to_string(),
        "quantization_digest":identity.base.quantization_digest.to_string(),
        "preprocessing_digest":identity.preprocessing_digest.to_string(),
        "adapter_digest":identity.adapter_digest.to_string(),
        "modality":"text", "attention":"causal",
        "query_q24":[Q24,0], "key_q24":[0,Q24],
        "value_q24":[Q24,0], "local_q24":[0,Q24], "bias_q24":0
    }))
    .expect("selected parameter artifact");
    let mut artifact = tempfile::tempfile().expect("artifact");
    artifact.write_all(&bytes).expect("artifact bytes");
    let loaded = LoadedSequenceHeadV1::load(artifact, Digest32::of_bytes(&bytes))
        .expect("loaded original head");
    let sequence = ImmutableFeatureSequenceV3::build(
        identity,
        expiry,
        /*rows*/ 2,
        /*width*/ 2,
        Arc::from(vec![Q24, 0, 0, Q24]),
        Arc::from(vec![1, 1]),
        Arc::from(vec![FeatureCoordinatesV3::default(); 2]),
    )
    .expect("complete immutable source");
    let provider = SequenceReaderProviderV1::bind(
        loaded,
        Arc::new(sequence),
        runtime_profile(),
        SequenceReaderHostConfigV1 {
            model_id: id("reader-model"),
            maximum_attention_pairs: 3,
        },
    )
    .expect("real provider");
    let reader = CellSequenceReaderV1::bind(
        &provider,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0).expect("readout"),
        digest("source-frontier"),
    )
    .expect("real Cell model");
    let definition = definition(&reader);
    let observation = reader.observation_bytes();
    (provider, definition, observation)
}

fn definition(reader: &CellSequenceReaderV1<'_>) -> CellDefinitionV1 {
    let native = SparseConfig {
        model_digest: reader.head_digest(),
        normalization_digest: digest("normalizer"),
        generation: Generation::new(/*value*/ 1).expect("generation"),
        width: reader.output_width(),
        top_k: 1,
        temporal_decay_q24: Q24 / 2,
        inhibition_gain_q24: Q24,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q24 / 8,
        threshold_rate_q24: Q24 / 8,
        threshold_min_q24: -Q24,
        threshold_max_q24: Q24,
        eligibility_decay_q24: Q24 / 2,
    };
    let selected = reader.runtime();
    CellDefinitionV1 {
        cell_id: id("cell"),
        bundle_digest: digest("cell-bundle"),
        state_schema_digest: digest("cell-state"),
        runtime: NeuronRuntimeConfigV1 {
            config_id: id("cell-config"),
            generation: native.generation,
            model_id: selected.model_id.clone(),
            model_manifest_digest: selected.model_manifest_digest,
            encoder_digest: digest("encoder"),
            head_digest: reader.head_digest(),
            weights_digest: selected.weights_digest,
            tokenizer_digest: selected.tokenizer_digest,
            preprocessor_digest: selected.preprocessor_digest,
            quantization_digest: selected.quantization_digest,
            runtime_digest: selected.runtime_digest,
            device_digest: selected.device_digest,
            normalization_digest: native.normalization_digest,
            native_config_digest: native.digest().expect("native"),
            input_feature_dimension: 4,
            state_width: reader.output_width(),
            modulator_dimension: 1,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: digest("fixture calibration"),
                ood_artifact_digest: digest("fixture ood"),
                generation: native.generation,
                valid_from_sequence: 1,
                expires_after_sequence: 32,
                zero_confidence_error_q24: 16 * Q24,
                maximum_in_domain_error_q24: 8 * Q24,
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
                p95_latency_micros: 500_000,
                p99_latency_micros: 1_000_000,
                transient_allocation_bytes: 1_000_000,
                checkpoint_bytes: 8192,
                write_amplification_ppm: 4_000_000,
            },
        },
        native,
        candidates: [
            ("action.read", 0, CellCandidateKindV1::Action),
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
        max_input_bytes: 8192,
        max_queue_age_micros: 100_000,
        max_resident_bytes: 16 * 1024 * 1024 * 1024,
    }
}
