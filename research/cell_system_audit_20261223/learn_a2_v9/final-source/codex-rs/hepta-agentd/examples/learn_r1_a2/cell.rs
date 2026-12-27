//! Fixed Sparse readout and one legitimate generation-one parameter owner.
use super::canonical::Fixture;
use super::contract::Invocation;
use super::contract::MAX_RSS;
use super::contract::PAIRS;
use super::contract::Q;
use super::contract::SharedProfile;
use super::features;
use super::publication::Published;
use super::scorer::Scorer;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_agentd::*;
use codex_hepta_infer_worker_host::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::*;
use std::sync::Arc;
use std::sync::Mutex;

fn id(s: &str) -> StableId {
    StableId::new(s).expect("fixed research ID")
}
fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
pub fn config() -> SequenceReaderHostConfigV1 {
    SequenceReaderHostConfigV1 {
        model_id: id("research.har.reader"),
        maximum_attention_pairs: PAIRS,
    }
}
pub fn scope(input: &Invocation, profile: &SharedProfile, value: &Fixture) -> Result<CellScopeV1> {
    Ok(CellScopeV1 {
        agent_id: id("research.har.agent"),
        cell_id: StableId::new(profile.logical_cell_id.clone())?,
        run_id: StableId::new(input.run_id.clone())?,
        principal_digest: value.inputs.objective_profile.principal_scope_digest,
    })
}
pub fn definition(
    input: &Invocation,
    profile: &SharedProfile,
    value: &Fixture,
    provider: &SequenceReaderProviderV1,
) -> Result<CellDefinitionV1> {
    let readout = CellSequenceReadoutV1::new(5, 0)?;
    let reader = CellSequenceReaderV1::bind(
        provider,
        readout,
        features::source_frontier(input, profile)?,
    )?;
    let r = reader.runtime();
    let mut native = value.inputs.neural_config.clone();
    native.model_digest = reader.head_digest();
    ensure!(
        native.width == 5
            && native.top_k == 1
            && native.generation.get() == 1
            && native.temporal_decay_q24 == 0
            && native.activity_decay_q24 == 0
            && native.target_activity_q24 == 0
            && native.threshold_rate_q24 == 0
            && native.threshold_min_q24 == 0
            && native.threshold_max_q24 == 0
            && native.inhibition.is_empty()
            && native.inhibition_gain_q24 == 0
            && native.eligibility_decay_q24 == 0,
        "fixed memoryless Sparse configuration"
    );
    Ok(CellDefinitionV1 {
        cell_id: StableId::new(profile.logical_cell_id.clone())?,
        bundle_digest: d("temporary host definition before original owner binding"),
        state_schema_digest: d("hepta.research.har.sparse-five-axis.v1"),
        runtime: NeuronRuntimeConfigV1 {
            config_id: id("research.har.cell-config"),
            generation: Generation::new(1)?,
            model_id: r.model_id.clone(),
            model_manifest_digest: r.model_manifest_digest,
            encoder_digest: profile.encodings.encoder.digest()?,
            head_digest: reader.head_digest(),
            weights_digest: r.weights_digest,
            tokenizer_digest: r.tokenizer_digest,
            preprocessor_digest: r.preprocessor_digest,
            quantization_digest: r.quantization_digest,
            runtime_digest: r.runtime_digest,
            device_digest: r.device_digest,
            normalization_digest: native.normalization_digest,
            native_config_digest: native.digest()?,
            input_feature_dimension: 16 * 12,
            state_width: 5,
            modulator_dimension: 1,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: d("research.fixture.cell-calibration"),
                ood_artifact_digest: d("research.fixture.cell-ood"),
                generation: Generation::new(1)?,
                valid_from_sequence: 1,
                expires_after_sequence: 64,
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
                p95_latency_micros: 1_000_000,
                p99_latency_micros: 2_000_000,
                transient_allocation_bytes: 65_536,
                checkpoint_bytes: 8192,
                write_amplification_ppm: 4_000_000,
            },
        },
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("action.read"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 4,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 8192,
        max_queue_age_micros: 10_000_000,
        max_resident_bytes: MAX_RSS,
    })
}
pub struct Parameters {
    pub owner: Arc<Mutex<CellParameterBundleOwnerV1>>,
    pub receipt: CellParameterBundleReceiptV1,
    pub definition: CellDefinitionV1,
    pub compatibility: CellCompatibilityBundleV1,
    pub scope: CellScopeV1,
}
impl Parameters {
    pub fn bind(
        published: &Published,
        scope: CellScopeV1,
        mut definition: CellDefinitionV1,
        profile: &SharedProfile,
        now: u64,
    ) -> Result<Self> {
        let mut refs = Vec::new();
        for m in &published.manifests {
            refs.push(CasArtifactRefV1 {
                artifact_id: m.artifact_id.clone(),
                content_digest: m.bytes_digest,
                manifest_digest: validate_artifact_manifest_v2(m.clone(), now)?.manifest_digest,
                compatibility_digest: m.compatibility_digest,
                encoded_size_bytes: m.encoded_size_bytes,
            });
        }
        let component = |i: usize| CellComponentRefV1 {
            component_id: id(if i == 1 { "adapter" } else { "head" }),
            mode: CellComponentModeV1::Reinitialized,
            artifact: refs[i].clone(),
            source_artifact_digest: None,
            compatibility_digest: refs[i].compatibility_digest,
        };
        let mut bundle = CellParameterBundleV1 {
            bundle_id: id("research.har.bundle.genesis"),
            identity: CellIdentityV1 {
                cell_id: definition.cell_id.clone(),
                child_id: id("research.har.logical-head"),
                generation: Generation::new(1)?,
                scope_digest: scope.digest(),
                lineage_digest: Digest32::ZERO,
            },
            parent_predecessor: None,
            shared_base: refs[0].clone(),
            adapter: component(1),
            head: component(2),
            state_schema_digest: definition.state_schema_digest,
            optimizer_lineage_digest: d(
                "research isolated scope genesis; no production trained successor",
            ),
            artifact_manifest: CellArtifactManifestV1::from_entries(
                id("research.har.three-parameters"),
                refs,
            )?,
            rollback_target: None,
            bundle_digest: Digest32::ZERO,
        };
        bundle.seal()?;
        let mut owner = CellParameterBundleOwnerV1::new(scope.digest())?;
        let receipt = owner.append(owner.head_digest(), bundle.clone())?;
        let schema = d("hepta.research.har.scalar-axis-zero-output.v1");
        let layout = AgentdSequenceParameterLayoutV1 {
            weights_digest: definition.runtime.weights_digest,
            input_width: 12,
            output_width: 5,
            drive_index: 0,
            source_encodings: profile.encodings.digests()?,
        };
        let compatibility = CellCompatibilityBundleV1 {
            artifact_id: bundle.bundle_id.clone(),
            generation: Generation::new(1)?,
            components: CellBundleComponentsV1 {
                base: bundle.shared_base.content_digest,
                organ_adapter: None,
                cell_adapter: Some(bundle.adapter.artifact.content_digest),
                heads: definition.runtime.head_digest,
                composition: layout.composition_digest(
                    &bundle,
                    schema,
                    definition.state_schema_digest,
                )?,
                encoder: profile.encodings.encoder.digest()?,
                tokenizer: profile.encodings.tokenizer.digest()?,
                normalizer: profile.encodings.normalizer.digest()?,
                calibration: definition.runtime.calibration.calibration_artifact_digest,
                numeric_profile: profile.encodings.quantization.digest()?,
                output_schema: schema,
                state_schema: definition.state_schema_digest,
                state_semantics: definition.native.digest()?,
            },
            training_lineage: None,
            rollback_predecessor: None,
        };
        definition.bundle_digest = compatibility.digest()?;
        Ok(Self {
            owner: Arc::new(Mutex::new(owner)),
            receipt,
            definition,
            compatibility,
            scope,
        })
    }
    pub fn selection(&self) -> AgentdCellParameterSelectionV1 {
        AgentdCellParameterSelectionV1 {
            receipt: self.receipt.clone(),
            scope: self.scope.clone(),
            definition: self.definition.clone(),
            compatibility: self.compatibility.clone(),
            output_schema_digest: self.compatibility.components.output_schema,
        }
    }
}
pub type Stage =
    AgentdSequenceCellStageV1<FileAnchorWitnessStore, Box<dyn FnMut() -> u64 + Send>, Scorer>;
