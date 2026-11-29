//! Actual small matrix files for the public native feature execution path.
//! Source/adoption/calibration labels below are synthetic admission fixtures,
//! never evidence of trained-model quality or production authorization.

use std::fs;
use std::fs::File;
use std::path::Path;

use codex_hepta_agentd::CellQ24GenerationWorkerV1;
use codex_hepta_agentd::CellQ24ModelFilesV1;
use codex_hepta_agentd::LoadedCellQ24ModelV1;
use codex_hepta_learning_artifacts::CellCompatibilityBundleV1;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

pub(super) const Q: i64 = 1 << 24;

fn d(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

fn matrix(rows: u16, cols: u16, values: &[i64]) -> Vec<u8> {
    let mut bytes = b"HQ24M001".to_vec();
    bytes.extend_from_slice(&rows.to_le_bytes());
    bytes.extend_from_slice(&cols.to_le_bytes());
    for value in values {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    bytes
}

fn adapter(down: &[i64], up: &[i64]) -> Vec<u8> {
    let down = matrix(/*rows*/ 1, /*cols*/ 2, down);
    let mut bytes = b"HQ24A001".to_vec();
    bytes.extend_from_slice(&(down.len() as u16).to_le_bytes());
    bytes.extend_from_slice(&[0, 0]);
    bytes.extend(down);
    bytes.extend(matrix(/*rows*/ 2, /*cols*/ 1, up));
    bytes
}

pub(super) fn load(root: &Path, factor: i64) -> anyhow::Result<LoadedCellQ24ModelV1> {
    let file = |name, bytes| -> anyhow::Result<File> {
        let path = root.join(name);
        fs::write(&path, bytes)?;
        Ok(File::open(path)?)
    };
    Ok(LoadedCellQ24ModelV1::open_files(CellQ24ModelFilesV1 {
        base: file("base", matrix(/*rows*/ 2, /*cols*/ 2, &[Q, 0, 0, 2 * Q]))?,
        encoder: file("encoder", matrix(/*rows*/ 2, /*cols*/ 2, &[Q, 0, 0, Q]))?,
        // The original SparseConfig requires at least five state channels.
        // Three actual zero rows retain that production contract; the two
        // active channels still depend on the real base/adapter matrices.
        heads: file(
            "heads",
            matrix(
                /*rows*/ 10,
                /*cols*/ 2,
                &[Q, 0, 0, Q, 0, 0, 0, 0, 0, 0, -Q, 0, 0, -Q, 0, 0, 0, 0, 0, 0],
            ),
        )?,
        organ_adapter: Some(file("organ", adapter(&[Q, 0], &[Q, 0]))?),
        cell_adapter: Some(file("cell", adapter(&[0, Q], &[0, factor * Q]))?),
    })?)
}

pub(super) fn bundle(model: &LoadedCellQ24ModelV1) -> anyhow::Result<CellCompatibilityBundleV1> {
    Ok(CellCompatibilityBundleV1 {
        artifact_id: StableId::new("q24-baseline")?,
        generation: Generation::new(/*value*/ 1)?,
        components: model.components().clone(),
        rollback_predecessor: None,
        training_lineage: None,
    })
}

pub(super) fn manifest(
    model: &LoadedCellQ24ModelV1,
    bundle: &CellCompatibilityBundleV1,
) -> anyhow::Result<CellBackendManifestV2> {
    Ok(CellBackendManifestV2 {
        profile: CellQ24GenerationWorkerV1::PROFILE.into(),
        source_digest: d("synthetic public numerical source").into_array(),
        bundle_digest: bundle.digest()?.into_array(),
        encoder: Some(bundle.components.encoder.into_array()),
        head: Some(bundle.components.heads.into_array()),
        memory: None,
        world_model: None,
        decoder: None,
        runtime_digest: d("synthetic host runtime admission").into_array(),
        device_digest: d("synthetic host device admission").into_array(),
        input_schema: CellQ24GenerationWorkerV1::input_schema_digest(),
        state_schema: bundle.components.state_schema.into_array(),
        output_schema: bundle.components.output_schema.into_array(),
        learning: CellLearningBindingV2::Frozen {
            weights: model.effective_weights_digest().into_array(),
        },
        evolution: CellEvolutionBindingV2 {
            structure: d("synthetic structure").into_array(),
            lineage: d("synthetic lineage").into_array(),
            source_dependencies: d("synthetic dependencies").into_array(),
            adoption_receipt: d("synthetic reference, not adoption evidence").into_array(),
        },
        max_input_bytes: (10 + 8 * model.input_width()) as u32,
        max_state_bytes: 1,
        max_delta_bytes: (10 + 16 * model.output_width()) as u32,
        max_prefix_bytes: (10 + 16 * model.output_width()) as u32,
        max_step_cost_entries: 8,
        max_ack_cost_entries: 1,
    })
}

pub(super) fn definition() -> anyhow::Result<CellDefinitionV1> {
    let native = SparseConfig {
        model_digest: d("head"),
        normalization_digest: d("normalizer"),
        generation: Generation::new(/*value*/ 1)?,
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
    let runtime = NeuronRuntimeConfigV1 {
        config_id: StableId::new("config")?,
        generation: native.generation,
        model_id: StableId::new("model")?,
        model_manifest_digest: d("manifest"),
        encoder_digest: d("encoder"),
        head_digest: native.model_digest,
        weights_digest: d("weights"),
        tokenizer_digest: d("tokenizer"),
        preprocessor_digest: d("preprocessor"),
        quantization_digest: d("quantization"),
        runtime_digest: d("runtime"),
        device_digest: d("device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: native.digest()?,
        input_feature_dimension: 2,
        state_width: 5,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("synthetic calibration"),
            ood_artifact_digest: d("synthetic ood"),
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
    Ok(CellDefinitionV1 {
        cell_id: StableId::new("cell")?,
        bundle_digest: d("bundle"),
        state_schema_digest: d("schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: StableId::new("a")?,
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: StableId::new("b")?,
                activation_index: 1,
                kind: CellCandidateKindV1::SlowPath,
            },
            CellCandidateV1 {
                candidate_id: StableId::new("abstain")?,
                activation_index: 4,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 65_536,
        max_queue_age_micros: 1000,
        max_resident_bytes: 16384,
    })
}

pub(super) fn scope(run: &str) -> anyhow::Result<CellScopeV1> {
    Ok(CellScopeV1 {
        agent_id: StableId::new("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
        cell_id: StableId::new("cell")?,
        run_id: StableId::new(run)?,
        principal_digest: d("principal"),
    })
}
