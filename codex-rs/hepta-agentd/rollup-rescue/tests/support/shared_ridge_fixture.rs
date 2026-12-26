//! Synthetic numeric observations; all trust, Memory and artifact owners are real.

use super::*;
use codex_hepta_agentd::PreparedSharedRidgeInputV1;
use codex_hepta_agentd::SharedRidgeFitPlanV1;
use codex_hepta_neuron::*;
use codex_hepta_types::Generation;

pub(super) const Q: i64 = 1 << 24;

pub(super) fn profile() -> NumericObservationRidgeProfileV1 {
    NumericObservationRidgeProfileV1::new(
        id("ridge-cell"),
        vec![id("x"), id("y"), id("z")],
        vec![id("read"), id("abstain")],
        /*regularization_q24*/ Q as u64,
    )
    .unwrap()
}

pub(super) fn content() -> serde_json::Value {
    serde_json::json!({
        "schema": codex_hepta_agentd::SHARED_RIDGE_OBSERVATION_SCHEMA_V1,
        "feature_ids": ["x", "y", "z"],
        "action_ids": ["read", "abstain"],
        "observations": [
            {"decision_record_id": "first.decision", "features_q24": [-Q, 0, 0]},
            {"decision_record_id": "second.decision", "features_q24": [Q, 0, 0]}
        ]
    })
}

pub(super) fn definition(profile: &NumericObservationRidgeProfileV1) -> CellDefinitionV1 {
    let prior = profile.prior_head().unwrap();
    let mut candidates = profile
        .action_ids()
        .iter()
        .enumerate()
        .map(|(activation_index, candidate_id)| CellCandidateV1 {
            candidate_id: candidate_id.clone(),
            activation_index,
            kind: CellCandidateKindV1::Action,
        })
        .collect::<Vec<_>>();
    candidates.push(CellCandidateV1 {
        candidate_id: id("control-abstain"),
        activation_index: 4,
        kind: CellCandidateKindV1::Abstain,
    });
    let native = SparseConfig {
        model_digest: prior.head_digest(),
        normalization_digest: profile.normalization_digest(),
        generation: prior.generation(),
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
        config_id: id("ridge-config"),
        generation: prior.generation(),
        model_id: id("identity-readout"),
        model_manifest_digest: digest("model-manifest"),
        encoder_digest: profile.encoder_digest(),
        head_digest: prior.head_digest(),
        weights_digest: prior.head_digest(),
        tokenizer_digest: digest("no-tokenizer"),
        preprocessor_digest: digest("identity-preprocessor"),
        quantization_digest: digest("q24"),
        runtime_digest: digest("readout-runtime"),
        device_digest: digest("test-device"),
        normalization_digest: profile.normalization_digest(),
        native_config_digest: native.digest().unwrap(),
        input_feature_dimension: 3,
        state_width: 5,
        modulator_dimension: 4,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: digest("qualification-calibration"),
            ood_artifact_digest: digest("qualification-ood"),
            generation: prior.generation(),
            valid_from_sequence: 1,
            expires_after_sequence: 16,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 10_000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 2_000,
            maximum_false_acceptance_ppm: 5_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1_000_000,
            p99_latency_micros: 10_000_000,
            transient_allocation_bytes: 1 << 20,
            checkpoint_bytes: 1 << 20,
            write_amplification_ppm: 4_000_000,
        },
    };
    CellDefinitionV1 {
        cell_id: profile.cell_id().clone(),
        bundle_digest: digest("fixed-identity-bundle"),
        state_schema_digest: digest("cell-state-schema"),
        runtime,
        native,
        candidates,
        max_input_bytes: 4096,
        max_queue_age_micros: 1000,
        max_resident_bytes: 1 << 20,
    }
}

pub(super) fn parent_manifest(
    profile: &NumericObservationRidgeProfileV1,
) -> ValidatedArtifactManifestV2 {
    let prior = profile.prior_head().unwrap();
    validate_artifact_manifest_v2(
        LearningArtifactManifestV2 {
            artifact_id: id("ridge-parent"),
            kind: ArtifactKind::Parameters,
            generation: prior.generation(),
            provenance_mode: ProvenanceModeV1::DatasetIndependent,
            source_dataset_digests: vec![],
            lineage_digests: vec![prior.head_digest()],
            predecessor_ids: vec![],
            rollback_predecessor: None,
            bytes_digest: prior.head_digest(),
            encoded_size_bytes: encode_cell_head_payload_v1(&prior).len() as u64,
            training_code_digest: digest("deterministic-initializer"),
            runtime_tuple_digest: digest("identity-runtime"),
            device_profile_digest: digest("test-host"),
            objective_class_digest: digest("objective"),
            compatibility_digest: digest("initial-compatibility"),
            schema_profile_digest: Digest32::of_bytes(b"hepta.neuron.cell-head.v1"),
            normalization_digest: profile.normalization_digest(),
            producer_id: id("ridge-trainer"),
            created_at: 50,
            expires_at: 500,
        },
        /*now*/ 50,
    )
    .unwrap()
}

pub(super) fn plan(
    prepared: &PreparedSharedRidgeInputV1,
    profile: &NumericObservationRidgeProfileV1,
    source: &SharedExperienceUseV1,
) -> (CellPartitionOwnerV1, SharedRidgeFitPlanV1) {
    let definition = definition(profile);
    let binding = prepared.input_binding(&definition).unwrap();
    let update = CellUpdateRequestV1 {
        proposal_id: id("ridge-successor"),
        scope: CellScopeV1 {
            agent_id: id(source.consumer().agent_id().as_str()),
            cell_id: profile.cell_id().clone(),
            run_id: id("ridge-run"),
            principal_digest: digest("existing-cell-principal"),
        },
        base_bundle_digest: definition.bundle_digest,
        source_frontier: prepared.source_frontier(),
        dataset_digest: binding.dataset_digest,
        dataset_bytes: binding.dataset_bytes,
        credit_profile_digest: binding.credit_profile_digest,
        trainable_mask_digest: binding.trainable_mask_digest,
        trainable_parameters: binding.trainable_parameters,
        from_generation: Generation::new(/*value*/ 1).unwrap(),
        candidate_generation: Generation::new(/*value*/ 2).unwrap(),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: binding.dataset_bytes,
            maximum_steps: 1,
            maximum_elapsed_micros: 10_000_000,
            maximum_working_bytes: binding.reserved_working_bytes,
        },
    };
    let mut state = CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 1,
    )
    .unwrap();
    state
        .admit(
            update.scope.clone(),
            &definition,
            update.source_frontier,
            /*writer_epoch*/ 1,
        )
        .unwrap();
    (
        state,
        SharedRidgeFitPlanV1 {
            definition,
            update,
            parent_manifest: parent_manifest(profile),
        },
    )
}

pub(super) fn child_manifest(candidate: &SharedRidgeCandidateV1) -> LearningArtifactManifestV2 {
    let pin = candidate.pin();
    let numerical = &pin.numerical;
    LearningArtifactManifestV2 {
        artifact_id: numerical.update.proposal_id.clone(),
        generation: numerical.update.candidate_generation,
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: pin.source_dataset_digests(),
        lineage_digests: pin.lineage_digests(),
        predecessor_ids: vec![numerical.parent_artifact_id.clone()],
        rollback_predecessor: Some(numerical.parent_artifact_id.clone()),
        bytes_digest: numerical.head_digest,
        encoded_size_bytes: candidate.payload().len() as u64,
        compatibility_digest: pin.compatibility_digest(),
        schema_profile_digest: pin.schema_profile_digest(),
        normalization_digest: numerical.normalization_digest,
        ..numerical.parent_manifest.manifest.clone()
    }
}
