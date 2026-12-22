//! Complete V1 field mapping. This is a claims codec, not an owner verifier.
//! Existing signature bytes are retained exactly; their existing owners verify them.

use crate::DecisionReplayBindingV1;
use crate::NumericObservationRidgeProfileV1;
use crate::SharedRidgeRestorePinV1;
use crate::SignedDecisionReplayBindingV1;
use crate::shared_ridge_restore::PublicationMetadataV1;
use crate::shared_ridge_restore::SharedRidgeRestoreErrorV1 as Error;
use crate::shared_ridge_restore_codec::Reader;
use crate::shared_ridge_restore_codec::Wire;
use crate::shared_ridge_restore_codec::put_slice;
use crate::shared_ridge_restore_codec::wire_struct;
use codex_hepta_intelligence::CellRidgeArtifactPinV1;
use codex_hepta_intelligence::CellRidgeArtifactPinV2;
use codex_hepta_intelligence::CellRidgeRowSourcesV1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::RegistryHeadWitnessV1;
use codex_hepta_learning_artifacts::SignedCurrentArtifactHeadV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::WithdrawalBoundArtifactAdmissionV3;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::DatasetSnapshotV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_neuron::CellCandidateKindV1;
use codex_hepta_neuron::CellCandidateV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellUpdateBudgetV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::InhibitoryEdge;
use codex_hepta_neuron::NeuronCalibrationProfileV1;
use codex_hepta_neuron::NeuronResourceEnvelopeV1;
use codex_hepta_neuron::NeuronRuntimeConfigV1;
use codex_hepta_neuron::SparseConfig;

wire_struct!(SharedRidgeRestorePinV1 {
    policy_id,
    dataset,
    profile,
    relations,
    definition,
    artifact,
});

wire_struct!(DecisionReplayBindingV1 {
    dataset_digest,
    decision_record_id,
    decision_event_digest,
    decision_support_digest,
    source_owner,
    source_policy_id,
    source_policy_revision,
    source_support_digest,
    consumer,
    consumer_workspace_digest,
    parameter_scope,
    artifact_consumer,
});

wire_struct!(SignedDecisionReplayBindingV1 { binding, evidence });

wire_struct!(DatasetSnapshotReceiptV3 {
    snapshot,
    producer,
    correction_cut_digest,
    revocation_cut_digest,
    inclusion_policy_digest,
});

wire_struct!(DatasetSnapshotV2 {
    snapshot_id,
    ledger_head_digest,
    objective_digest,
    eligible_frontier,
    outcome_watermark,
    source_record_digests,
    pending_outcomes,
    censored_outcomes,
    dataset_digest,
    authority,
});

wire_struct!(AuthenticatedPrincipalV1 {
    principal_id,
    credential_chain_digest,
    signing_key_digest,
    scope_digest,
    authority_epoch,
    authenticated_at,
    expires_at,
});

wire_struct!(SignedLearningEvidenceV1 {
    evidence_id,
    principal_id,
    role,
    trust_digest,
    scope_digest,
    objective_digest,
    authority_epoch,
    issued_at,
    expires_at,
    payload_digest,
    signature,
});

wire_struct!(CellDefinitionV1 {
    cell_id,
    bundle_digest,
    state_schema_digest,
    runtime,
    native,
    candidates,
    max_input_bytes,
    max_queue_age_micros,
    max_resident_bytes,
});

wire_struct!(CellCandidateV1 {
    candidate_id,
    activation_index,
    kind,
});

wire_struct!(CellScopeV1 {
    agent_id,
    cell_id,
    run_id,
    principal_digest,
});

wire_struct!(CellUpdateRequestV1 {
    proposal_id,
    scope,
    base_bundle_digest,
    source_frontier,
    dataset_digest,
    dataset_bytes,
    credit_profile_digest,
    trainable_mask_digest,
    trainable_parameters,
    from_generation,
    candidate_generation,
    budget,
});

wire_struct!(CellUpdateBudgetV1 {
    maximum_dataset_bytes,
    maximum_steps,
    maximum_elapsed_micros,
    maximum_working_bytes,
});

wire_struct!(NeuronRuntimeConfigV1 {
    config_id,
    generation,
    model_id,
    model_manifest_digest,
    encoder_digest,
    head_digest,
    weights_digest,
    tokenizer_digest,
    preprocessor_digest,
    quantization_digest,
    runtime_digest,
    device_digest,
    normalization_digest,
    native_config_digest,
    input_feature_dimension,
    state_width,
    modulator_dimension,
    calibration,
    resource_envelope,
});

wire_struct!(NeuronCalibrationProfileV1 {
    calibration_artifact_digest,
    ood_artifact_digest,
    generation,
    valid_from_sequence,
    expires_after_sequence,
    zero_confidence_error_q24,
    maximum_in_domain_error_q24,
    minimum_confidence_ppm,
    maximum_ood_ppm,
    minimum_active_ppm,
    maximum_active_ppm,
    maximum_projection_count,
    measured_ece_ppm,
    maximum_ece_ppm,
    measured_false_acceptance_ppm,
    maximum_false_acceptance_ppm,
});

wire_struct!(NeuronResourceEnvelopeV1 {
    p95_latency_micros,
    p99_latency_micros,
    transient_allocation_bytes,
    checkpoint_bytes,
    write_amplification_ppm,
});

wire_struct!(SparseConfig {
    model_digest,
    normalization_digest,
    generation,
    width,
    top_k,
    temporal_decay_q24,
    inhibition_gain_q24,
    inhibition,
    activity_decay_q24,
    target_activity_q24,
    threshold_rate_q24,
    threshold_min_q24,
    threshold_max_q24,
    eligibility_decay_q24,
});

wire_struct!(InhibitoryEdge {
    source,
    target,
    weight_q24,
});

wire_struct!(CellRidgeArtifactPinV1 {
    update,
    definition_digest,
    normalization_digest,
    encoder_digest,
    parent_artifact_id,
    parent_head_digest,
    parent_manifest,
    head_digest,
});

wire_struct!(CellRidgeArtifactPinV2 {
    numerical,
    row_sources,
});

wire_struct!(LearningArtifactManifestV2 {
    artifact_id,
    kind,
    generation,
    provenance_mode,
    source_dataset_digests,
    lineage_digests,
    predecessor_ids,
    rollback_predecessor,
    bytes_digest,
    encoded_size_bytes,
    training_code_digest,
    runtime_tuple_digest,
    device_profile_digest,
    objective_class_digest,
    compatibility_digest,
    schema_profile_digest,
    normalization_digest,
    producer_id,
    created_at,
    expires_at,
});

wire_struct!(ValidatedArtifactManifestV2 {
    manifest,
    manifest_digest,
    authority,
});

wire_struct!(WithdrawalBoundArtifactAdmissionV3 {
    validated_manifest,
    withdrawal_scope_digest,
    withdrawal_head_digest,
    admitted_at,
    admission_digest,
    authority,
});

wire_struct!(SignedCurrentArtifactHeadV1 {
    withdrawal_scope_digest,
    binding,
    witness,
    signature,
});

wire_struct!(RegistryHeadWitnessV1 {
    registry_id,
    generation,
    head_digest,
    predecessor_head_digest,
    authority_epoch,
    signer_id,
    signing_key_digest,
    issued_at,
    expires_at,
});

wire_struct!(PublicationMetadataV1 {
    operation_id,
    admission,
    signed_current_head,
    expected_registry_predecessor_head,
    now,
    payload_digest,
    payload_bytes,
});

impl Wire for NumericObservationRidgeProfileV1 {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        self.cell_id().put(output)?;
        put_slice(self.feature_ids(), output)?;
        put_slice(self.action_ids(), output)?;
        self.regularization_q24().put(output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        Self::new(
            Wire::get(input)?,
            Wire::get(input)?,
            Wire::get(input)?,
            Wire::get(input)?,
        )
        .map_err(|_| Error::Invalid("ridge profile"))
    }
}

impl Wire for CellRidgeRowSourcesV1 {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        self.numerical_snapshot_digest().put(output)?;
        self.row_manifest_digest().put(output)?;
        put_slice(self.source_dataset_digests(), output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        // The outer decoder re-encodes and checks exact canonical bytes, so the
        // constructor's sorting/deduplication cannot silently accept aliases.
        Self::new(Wire::get(input)?, Wire::get(input)?, Wire::get(input)?)
            .map_err(|_| Error::Invalid("row sources"))
    }
}

impl Wire for CellCandidateKindV1 {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        let tag: u8 = match self {
            Self::Action => 0,
            Self::Abstain => 1,
            Self::SlowPath => 2,
        };
        tag.put(output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        match u8::get(input)? {
            0 => Ok(Self::Action),
            1 => Ok(Self::Abstain),
            2 => Ok(Self::SlowPath),
            _ => Err(Error::Invalid("candidate kind")),
        }
    }
}

impl Wire for LearningEvidenceRoleV1 {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        if *self != Self::Generator {
            return Err(Error::Invalid("relation evidence role"));
        }
        0_u8.put(output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        match u8::get(input)? {
            0 => Ok(Self::Generator),
            _ => Err(Error::Invalid("relation evidence role")),
        }
    }
}

impl Wire for ArtifactKind {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        if *self != Self::Parameters {
            return Err(Error::Invalid("ridge artifact kind"));
        }
        0_u8.put(output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        match u8::get(input)? {
            0 => Ok(Self::Parameters),
            _ => Err(Error::Invalid("ridge artifact kind")),
        }
    }
}

impl Wire for ProvenanceModeV1 {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        let tag: u8 = match self {
            Self::DatasetDerived => 0,
            Self::DatasetIndependent => 1,
        };
        tag.put(output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        match u8::get(input)? {
            0 => Ok(Self::DatasetDerived),
            1 => Ok(Self::DatasetIndependent),
            _ => Err(Error::Invalid("provenance mode")),
        }
    }
}
