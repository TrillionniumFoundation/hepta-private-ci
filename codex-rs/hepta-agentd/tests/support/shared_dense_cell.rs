//! Native Cell fixtures reuse the production constructors and shared source owners.
#![allow(
    clippy::unwrap_used,
    reason = "qualification fixture construction must fail immediately"
)]

use super::ledger_support::digest;
use super::ledger_support::id;
use super::source_support::Q;
use super::source_support::receiver_id;
use codex_hepta_agentd::SharedDenseUpdateAdmissionV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

pub(super) fn admission() -> SharedDenseUpdateAdmissionV1 {
    let generation = Generation::new(/*value*/ 1).unwrap();
    let weights = vec![0; 4];
    let bias = vec![0, 0, 0, Q / 2];
    let head_digest = canonical_cell_head_digest_v1(
        &id("cell"),
        generation,
        digest("encoder"),
        /*input_width*/ 1,
        /*action_width*/ 2,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q,
    );
    let parent = CellHeadArtifactV1::from_head(
        CellHeadV1::new(
            id("cell"),
            generation,
            digest("encoder"),
            head_digest,
            /*input_width*/ 1,
            /*action_width*/ 2,
            weights,
            bias,
            /*abstain_threshold_q24*/ Q,
        )
        .unwrap(),
    );
    let native = SparseConfig {
        model_digest: head_digest,
        normalization_digest: digest("normalizer"),
        generation,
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
        config_id: id("config"),
        generation,
        model_id: id("model"),
        model_manifest_digest: digest("manifest"),
        encoder_digest: digest("encoder"),
        head_digest,
        weights_digest: Digest32::of_bytes(&parent.to_bytes().unwrap()),
        tokenizer_digest: digest("tokenizer"),
        preprocessor_digest: digest("preprocessor"),
        quantization_digest: digest("quantization"),
        runtime_digest: digest("runtime"),
        device_digest: digest("device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: native.digest().unwrap(),
        input_feature_dimension: 1,
        state_width: 5,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: digest("calibration"),
            ood_artifact_digest: digest("ood"),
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
            p95_latency_micros: 1000,
            p99_latency_micros: 2000,
            transient_allocation_bytes: 16384,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    let mut admission = SharedDenseUpdateAdmissionV1 {
        proposal_id: id("dense.proposal"),
        candidate_id: id("dense.candidate"),
        parent_artifact_id: id("dense.parent"),
        scope: CellScopeV1 {
            agent_id: id(receiver_id().as_str()),
            cell_id: id("cell"),
            run_id: id("dense.receiver.run"),
            principal_digest: digest("receiver-principal"),
        },
        definition: CellDefinitionV1 {
            cell_id: id("cell"),
            bundle_digest: digest("bundle"),
            state_schema_digest: digest("schema"),
            runtime,
            native,
            candidates: vec![
                CellCandidateV1 {
                    candidate_id: id("abstain"),
                    activation_index: 4,
                    kind: CellCandidateKindV1::Abstain,
                },
                CellCandidateV1 {
                    candidate_id: id("read"),
                    activation_index: 0,
                    kind: CellCandidateKindV1::Action,
                },
            ],
            max_input_bytes: 64,
            max_queue_age_micros: 1000,
            max_resident_bytes: 16384,
        },
        parent,
        optimizer: CellHeadUpdatePlanV1 {
            objective: CellHeadUpdateObjectiveV1::Ridge,
            ridge: CellHeadRidgePlanV1 {
                ridge: 1e-6,
                maximum_parameter_delta_q24: 8 * Q,
                maximum_solver_payload_bytes: 1_048_576,
                maximum_solver_multiply_adds: 1_000_000,
            },
            maximum_retention_error_increase_q48: 0,
            maximum_retention_output_delta_q24: 8 * Q as u64,
        },
        update_budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: 1_048_576,
            maximum_steps: 1_000_000,
            maximum_elapsed_micros: 5_000_000,
            maximum_working_bytes: 8_388_608,
        },
        maximum_encoder_forwards: 16,
        maximum_host_elapsed_micros: 10_000_000,
    };
    let space = canonical_shared_encoder_space_digest_v1(&admission.definition.runtime).unwrap();
    let head = admission.parent.head();
    let head_digest = canonical_cell_head_digest_v1(
        head.cell_id(),
        head.generation(),
        space,
        head.input_width(),
        head.action_width(),
        head.weights_q24(),
        head.bias_q24(),
        head.abstain_threshold_q24(),
    );
    admission.parent = CellHeadArtifactV1::from_head(
        CellHeadV1::new(
            head.cell_id().clone(),
            head.generation(),
            space,
            head_digest,
            head.input_width(),
            head.action_width(),
            head.weights_q24().to_vec(),
            head.bias_q24().to_vec(),
            head.abstain_threshold_q24(),
        )
        .unwrap(),
    );
    admission.definition.native.model_digest = head_digest;
    admission.definition.runtime.head_digest = head_digest;
    admission.definition.runtime.weights_digest =
        Digest32::of_bytes(&admission.parent.to_bytes().unwrap());
    admission.definition.runtime.native_config_digest =
        admission.definition.native.digest().unwrap();
    admission
}

pub(super) fn registry(admission: &SharedDenseUpdateAdmissionV1) -> ArtifactRegistry {
    let bytes = admission.parent.to_bytes().unwrap();
    let mut registry = ArtifactRegistry::new();
    registry
        .append(ArtifactEvent::Register {
            event_id: id("register.dense.parent"),
            manifest: ArtifactManifest {
                artifact_id: admission.parent_artifact_id.clone(),
                kind: ArtifactKind::Policy,
                generation: admission.parent.head().generation(),
                predecessor_id: None,
                content_digest: Digest32::of_bytes(&bytes),
                objective_digest: digest("objective"),
                support_digest: digest("fixture-parent-support"),
                producer_id: id(receiver_id().as_str()),
                compatibility_digest: digest("fixture-parent-compatibility"),
                encoded_size_bytes: bytes.len() as u64,
            },
        })
        .unwrap();
    registry
}

pub(super) fn owner(admission: &SharedDenseUpdateAdmissionV1) -> CellPartitionOwnerV1 {
    let mut owner = CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 2,
    )
    .unwrap();
    owner
        .admit(
            admission.scope.clone(),
            &admission.definition,
            digest("dense-owner-frontier"),
            /*writer_epoch*/ 1,
        )
        .unwrap();
    owner
}

pub(super) struct CountingEncoder(pub(super) Arc<AtomicUsize>);
impl SharedEncoderDriver for CountingEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.0.fetch_add(1, Ordering::SeqCst);
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

pub(super) fn encoders(
    admission: &SharedDenseUpdateAdmissionV1,
    calls: &Arc<AtomicUsize>,
) -> (
    SharedEncoderOwnerV1<CountingEncoder>,
    SharedEncoderOwnerV1<CountingEncoder>,
) {
    let head = admission.parent.head();
    (
        SharedEncoderOwnerV1::new(
            head.encoder_digest(),
            head.generation(),
            CountingEncoder(Arc::clone(calls)),
        )
        .unwrap(),
        SharedEncoderOwnerV1::new(
            head.encoder_digest(),
            head.generation().next().unwrap(),
            CountingEncoder(Arc::clone(calls)),
        )
        .unwrap(),
    )
}
