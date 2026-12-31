//! Real in-process Cell partition owner with an explicitly admitted definition.
//! Numeric runtime/calibration pins are fixture declarations, not model readiness.
use codex_hepta_agentd::*;
use codex_hepta_infer_worker_host::native_app_server::native_cell_request_bytes_profile_v1;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_learning_artifacts::CellParameterBundleV1;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;

use crate::TestResult;
use crate::artifact_support::{NativeCellArtifacts, Q};
use crate::cell_support::{digest, id};

pub const PARAMETER_SCOPE: &str = "native-cell.action-head.fixture";

pub struct NativeCellState {
    pub definition: CellDefinitionV1,
    pub scope: CellScopeV1,
    pub owner: CellPartitionOwnerV1,
    pub source_frontier: Digest32,
}

impl NativeCellState {
    pub fn new(artifacts: &NativeCellArtifacts, consumer: &FederationConsumerAccess) -> TestResult<Self> {
        let head = artifacts.candidate.head();
        let bundle = artifacts.bundles.current().ok_or("missing current parameter bundle")?;
        Self::from_current(head, bundle,
            artifacts.candidate.declaration().contract.normalization_digest, consumer)
    }

    /// Both Native fixtures admit the same real owner from their actual loaded
    /// head/bundle relation. This does not substitute a model-ready declaration.
    pub fn from_current(
        head: &CellHeadV1,
        bundle: &CellParameterBundleV1,
        normalization_digest: Digest32,
        consumer: &FederationConsumerAccess,
    ) -> TestResult<Self> {
        let native = SparseConfig {
            model_digest: head.head_digest(),
            normalization_digest,
            generation: head.generation(), width: 5, top_k: 1,
            temporal_decay_q24: Q / 2, inhibition_gain_q24: Q, inhibition: vec![],
            activity_decay_q24: 0, target_activity_q24: Q / 8, threshold_rate_q24: Q / 8,
            threshold_min_q24: -Q, threshold_max_q24: Q, eligibility_decay_q24: Q / 2,
        };
        let runtime = NeuronRuntimeConfigV1 {
            config_id: id("fixture:native-cell-runtime"), generation: head.generation(),
            model_id: id("fixture:native-cell-model"), model_manifest_digest: bundle.head.artifact.manifest_digest,
            encoder_digest: head.encoder_digest(), head_digest: head.head_digest(), weights_digest: head.head_digest(),
            tokenizer_digest: native_cell_request_bytes_profile_v1(), preprocessor_digest: native_cell_request_bytes_profile_v1(),
            quantization_digest: digest("fixture:q24"), runtime_digest: digest("fixture:numeric-runtime"),
            device_digest: digest("fixture:cpu"), normalization_digest: native.normalization_digest,
            native_config_digest: native.digest()?, input_feature_dimension: head.input_width(),
            state_width: native.width, modulator_dimension: 1,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: digest("fixture:calibration"), ood_artifact_digest: digest("fixture:ood"),
                generation: head.generation(), valid_from_sequence: 1, expires_after_sequence: 32,
                zero_confidence_error_q24: 16 * Q, maximum_in_domain_error_q24: 8 * Q,
                minimum_confidence_ppm: 500_000, maximum_ood_ppm: 500_000,
                minimum_active_ppm: 100_000, maximum_active_ppm: 500_000,
                maximum_projection_count: 8, measured_ece_ppm: 1000, maximum_ece_ppm: 50_000,
                measured_false_acceptance_ppm: 1000, maximum_false_acceptance_ppm: 20_000,
            },
            resource_envelope: NeuronResourceEnvelopeV1 {
                p95_latency_micros: 1000, p99_latency_micros: 2000,
                transient_allocation_bytes: 16384, checkpoint_bytes: 8192, write_amplification_ppm: 4_000_000,
            },
        };
        let definition = CellDefinitionV1 {
            cell_id: head.cell_id().clone(), bundle_digest: bundle.bundle_digest,
            state_schema_digest: bundle.state_schema_digest, runtime, native,
            // Deliberately different from the declared ridge row order. This
            // owner path must never use activation_index as a target row.
            candidates: vec![
                CellCandidateV1 { candidate_id: id("left"), activation_index: 1, kind: CellCandidateKindV1::Action },
                CellCandidateV1 { candidate_id: id("right"), activation_index: 0, kind: CellCandidateKindV1::Action },
                CellCandidateV1 { candidate_id: id("abstain"), activation_index: 3, kind: CellCandidateKindV1::Abstain },
            ],
            max_input_bytes: 4096, max_queue_age_micros: 1000, max_resident_bytes: 2_000_000,
        };
        let scope = CellScopeV1 {
            agent_id: id(consumer.agent_id().as_str()), cell_id: head.cell_id().clone(),
            run_id: id("fixture:native-cell-learning-run"), principal_digest: digest("fixture:admitted-principal"),
        };
        let source_frontier = digest("fixture:actual-source-frontier");
        let mut owner = CellPartitionOwnerV1::new(/*max_partitions*/ 1, /*max_receipts_per_partition*/ 4)?;
        owner.admit(scope.clone(), &definition, source_frontier, /*writer_epoch*/ 1)?;
        Ok(Self { definition, scope, owner, source_frontier })
    }

    pub fn config(&self, consumer: &FederationConsumerAccess) -> CellHeadObservationHostConfigV1 {
        CellHeadObservationHostConfigV1 {
            scope: self.scope.clone(), consumer: consumer.clone(), replay_parameter_scope: PARAMETER_SCOPE.into(),
            encoder_input_profile_digest: native_cell_request_bytes_profile_v1(),
            credit_profile_digest: digest("fixture:credit-profile"),
            action_rows: vec![
                CellHeadActionRowV1 { action_id: id("left"), parameter_id: id("row:left") },
                CellHeadActionRowV1 { action_id: id("right"), parameter_id: id("row:right") },
            ],
            solver: CellHeadUpdateSolverV1 { lambda_q24: Q, maximum_delta_l2_q24: 8 * Q as u64 },
        }
    }

    pub fn request(&self, dataset: Digest32, bytes: u64) -> TestResult<CellUpdateRequestV1> {
        let parameters = vec![id("row:left"), id("row:right")];
        let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
        for parameter in &parameters {
            mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
            mask.extend_from_slice(parameter.as_str().as_bytes());
        }
        Ok(CellUpdateRequestV1 {
            proposal_id: id("fixture:actual-native-proposal"), scope: self.scope.clone(),
            base_bundle_digest: self.definition.bundle_digest, source_frontier: self.source_frontier,
            dataset_digest: dataset, dataset_bytes: bytes, credit_profile_digest: digest("fixture:credit-profile"),
            trainable_mask_digest: Digest32::of_bytes(&mask), trainable_parameters: parameters,
            from_generation: self.definition.runtime.generation,
            candidate_generation: self.definition.runtime.generation.next()?,
            budget: CellUpdateBudgetV1 {
                maximum_dataset_bytes: bytes, maximum_steps: 1,
                maximum_elapsed_micros: 10_000_000, maximum_working_bytes: 2_000_000,
            },
        })
    }
}
