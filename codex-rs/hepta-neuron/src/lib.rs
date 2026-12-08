//! Deterministic, bounded temporal signal runtime for qualification use.
//!
//! Pure mechanisms emit state and signal receipts. An optional host-authorized
//! journal persists owned checkpoints; it grants no model dispatch, physical
//! effect, selection, promotion or release authority.

#![forbid(unsafe_code)]

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

mod cell;
mod cell_action_head;
mod cell_head_dual_action;
mod cell_head_dual_identity;
pub use cell_head_dual_action::CELL_HEAD_DUAL_ACTION_PROFILE_V1;
pub use cell_head_dual_action::CellHeadDualActionAttemptV1;
pub use cell_head_dual_action::CellHeadDualActionErrorV1;
pub use cell_head_dual_action::CellHeadDualActionPortV1;
pub use cell_head_dual_action::CellHeadDualActionRequestV1;
pub use cell_head_dual_action::FrozenCellHeadDualActionV1;
pub use cell_head_dual_identity::CELL_HEAD_DUAL_IDENTITY_PROFILE_V1;
pub use cell_head_dual_identity::CellHeadDualIdentityEncoderV1;
mod cell_action_head_batch;
mod cell_action_head_batch_types;
mod cell_activation_identity;
mod cell_batch;
mod cell_binding;
mod cell_edge;
mod cell_edge_objective;
mod cell_edge_selection;
mod cell_edge_selection_types;
mod cell_evidence;
mod cell_head;
mod cell_head_artifact;
mod cell_head_retention;
mod cell_head_ridge;
mod cell_head_ridge_solver;
mod cell_head_source_set_observations;
mod cell_head_training;
pub use cell_head_training::CELL_HEAD_STRICT_DUAL_SOURCE_TRAINING_PROFILE_V1;
pub use cell_head_training::CellHeadDualCompletedEntryV1;
pub use cell_head_training::CellHeadDualTrainingAdmissionV1;
pub use cell_head_training::CellHeadDualTrainingAuthorizationOwnerV1;
pub use cell_head_training::CellHeadDualTrainingBudgetV1;
pub use cell_head_training::CellHeadDualTrainingCurrentGuardV1;
pub use cell_head_training::CellHeadDualTrainingCurrentObservationsV1;
pub use cell_head_training::CellHeadDualTrainingInputsV1;
pub use cell_head_training::CellHeadDualTrainingJournalV1;
pub use cell_head_training::CellHeadDualTrainingOwnerBindingV1;
pub use cell_head_training::CellHeadDualTrainingPermitV1;
pub use cell_head_training::CellHeadDualTrainingPreviewV1;
pub use cell_head_training::CellHeadDualTrainingRecordedOutcomeV1;
pub use cell_head_training::CellHeadDualTrainingRecordedUseOutcomeV1;
pub use cell_head_training::CellHeadDualTrainingRunOutcomeV1;
pub use cell_head_training::CellHeadDualTrainingStatusV1;
pub use cell_head_training::CellHeadDualTrainingUseV1;
mod cell_head_dual_source_rows;
mod cell_head_gated_program;
pub use cell_head_gated_program::CELL_HEAD_GATED_MARGIN_PROGRAM_PROFILE_V1;
pub use cell_head_gated_program::CellHeadGatedMarginProgramV1;
pub use cell_head_gated_program::CellHeadGatedProgramObservationV1;
pub use cell_head_gated_program::CellHeadMarginGateV1;
mod cell_head_dual_update;
pub use cell_head_dual_source_rows::CellHeadDualSourceRowObservationV1;
pub use cell_head_dual_source_rows::CellHeadDualSourceRowsViewV1;
pub use cell_head_dual_source_rows::DecodedCellHeadDualSourceRowsV1;
mod cell_head_update;
pub use cell_head_dual_update::CELL_HEAD_DUAL_FEATURE_BINDING_PROFILE_V1;
pub use cell_head_dual_update::CELL_HEAD_DUAL_FEATURE_INPUT_RECIPE_V1;
pub use cell_head_dual_update::CELL_HEAD_DUAL_SOURCE_UPDATE_PROFILE_V1;
pub use cell_head_dual_update::CellHeadDualActionMaskV1;
pub use cell_head_dual_update::CellHeadDualFeatureBindingV1;
pub use cell_head_dual_update::CellHeadDualFeatureSpecV1;
pub use cell_head_dual_update::CellHeadDualNumericalObservationV1;
pub use cell_head_dual_update::CellHeadDualSourceGroupV1;
pub use cell_head_dual_update::CellHeadDualUpdateAttemptReceiptV1;
pub use cell_head_dual_update::CellHeadDualUpdateCandidateV1;
pub use cell_head_dual_update::CellHeadDualUpdateLearnerV1;
pub use cell_head_dual_update::CellHeadDualUpdateOutcomeV1;
pub use cell_head_dual_update::CellHeadDualUpdateRequestV1;
mod cell_inference;
mod cell_journal;
mod cell_journal_codec;
mod cell_owner;
mod cell_readout;
mod cell_readout_learner;
mod cell_readout_model;
#[cfg(test)]
mod cell_test_support;
mod cell_types;
mod cell_update;
mod continuous_time;
mod deletion;
mod hcsn_pen_phase;
pub mod hcsn_shadow_readout;
mod inference_control;
mod journal;
mod journal_lock;
mod memory_model;
mod metrics;
mod multimodal_stem;
mod plasticity;
mod population_v2;
mod protocol;
mod qualification;
mod runtime;
mod runtime_binding;
mod runtime_types;
mod shared_encoder;
mod sparse;
mod witness;

pub use cell::commit_cell_step;
pub use cell::decide_cell;
pub use cell::enter_cell_step;
pub use cell::prepare_cell_step;
pub use cell_action_head::CELL_ACTION_HEAD_INPUT_RECIPE_V1;
pub use cell_action_head::CELL_ACTION_HEAD_PROFILE_V1;
pub use cell_action_head::CellActionHeadAttemptV1;
pub use cell_action_head::CellActionHeadBindingV1;
pub use cell_action_head::CellActionHeadCostV1;
pub use cell_action_head::CellActionHeadErrorV1;
pub use cell_action_head::CellActionHeadFeaturesV1;
pub use cell_action_head::CellActionHeadPortV1;
pub use cell_action_head::CellActionHeadRequestV1;
pub use cell_action_head::CellActionHeadSpecV1;
pub use cell_action_head::FrozenCellActionHeadV1;
pub use cell_action_head_batch::FrozenCellActionHeadBatchV1;
pub use cell_action_head_batch_types::CELL_ACTION_HEAD_BATCH_PROFILE_V1;
pub use cell_action_head_batch_types::CellActionHeadBatchAttemptV1;
pub use cell_action_head_batch_types::CellActionHeadBatchBindingV1;
pub use cell_action_head_batch_types::CellActionHeadBatchBudgetV1;
pub use cell_action_head_batch_types::CellActionHeadBatchCostV1;
pub use cell_action_head_batch_types::CellActionHeadBatchEntryV1;
pub use cell_action_head_batch_types::CellActionHeadBatchRequestV1;
pub use cell_action_head_batch_types::CellActionHeadBatchResultV1;
pub use cell_action_head_batch_types::CellActionHeadBatchSourceV1;
pub use cell_action_head_batch_types::MAX_CELL_ACTION_HEAD_BATCH_BYTES_V1;
pub use cell_action_head_batch_types::MAX_CELL_ACTION_HEAD_BATCH_HEADS_V1;
pub use cell_activation_identity::CELL_ACTIVATION_IDENTITY_PROFILE_V1;
pub use cell_activation_identity::CellActivationIdentityEncoderV1;
pub use cell_batch::CellBatchQueueV1;
pub use cell_batch::CellBatchResultV1;
pub use cell_batch::CellMicrobatchInferenceControlPortV1;
pub use cell_binding::canonical_cell_step_request_digest_v1;
pub use cell_edge::CELL_EDGE_PROFILE_V1;
pub use cell_edge::CellEdgeBindingV1;
pub use cell_edge::CellEdgeCostV1;
pub use cell_edge::CellEdgeEncoderV1;
pub use cell_edge::CellEdgeError;
pub use cell_edge::CellEdgeSourceV1;
pub use cell_edge_objective::CellEdgeObjectiveError;
pub use cell_edge_objective::CellEdgeObjectiveV1;
pub use cell_edge_objective::CellEdgeScoreV1;
pub use cell_edge_selection::select_cell_edge;
pub use cell_edge_selection_types::CellEdgeAttemptV1;
pub use cell_edge_selection_types::CellEdgeFitOutcomeV1;
pub use cell_edge_selection_types::CellEdgeSelectionError;
pub use cell_edge_selection_types::CellEdgeSelectionPlanV1;
pub use cell_edge_selection_types::CellEdgeSelectionRunV1;
pub use cell_edge_selection_types::CellEdgeTopologyV1;
pub use cell_edge_selection_types::CellEdgeTrainingRowV1;
pub use cell_evidence::CellEvidenceError;
pub use cell_evidence::CellEvidenceV1;
pub use cell_evidence::bind_cell_evidence_v1;
pub use cell_evidence::canonical_cell_evidence_digest_v1;
pub use cell_head::CellHeadError;
pub use cell_head::CellHeadOutputV1;
pub use cell_head::CellHeadPartitionErrorV1;
pub use cell_head::CellHeadV1;
pub use cell_head::MAX_CELL_HEAD_ACTION_WIDTH_V1;
pub use cell_head::MAX_CELL_HEAD_INPUT_WIDTH_V1;
pub use cell_head::MAX_CELL_HEAD_PARAMS_V1;
pub use cell_head::MAX_CELL_HEAD_Q24_V1;
pub use cell_head::canonical_cell_head_digest_v1;
pub use cell_head_artifact::CELL_HEAD_ARTIFACT_PROFILE_V1;
pub use cell_head_artifact::CellHeadArtifactError;
pub use cell_head_artifact::CellHeadArtifactV1;
pub use cell_head_artifact::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
pub use cell_head_retention::CELL_HEAD_RETENTION_PROFILE_V1;
pub use cell_head_retention::CellHeadRetentionAnchorV1;
pub use cell_head_retention::CellHeadRetentionPlanV1;
pub use cell_head_retention::fit_cell_head_ridge_retained;
pub use cell_head_ridge::CELL_HEAD_ACTION_ONLY_CERTIFICATE_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_ACTION_ONLY_RIDGE_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_RIDGE_CERTIFICATE_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_RIDGE_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_RIDGE_STATISTICS_PROFILE_V1;
pub use cell_head_ridge::CellHeadActionOnlyCertificateV1;
pub use cell_head_ridge::CellHeadActionOnlyFitReceiptV1;
pub use cell_head_ridge::CellHeadActionOnlyFitV1;
pub use cell_head_ridge::CellHeadActionOnlySourceSetFitReceiptV1;
pub use cell_head_ridge::CellHeadActionOnlySourceSetFitV1;
pub use cell_head_ridge::CellHeadActionOnlySourceSetV1;
pub use cell_head_ridge::CellHeadActionOnlyStatisticsFitReceiptV1;
pub use cell_head_ridge::CellHeadActionOnlyStatisticsFitV1;
pub use cell_head_ridge::CellHeadActionOnlyStatisticsV1;
pub use cell_head_ridge::CellHeadDualActionOnlyFitReceiptV1;
pub use cell_head_ridge::CellHeadDualActionOnlyFitV1;
pub use cell_head_ridge::CellHeadEvaluationV1;
pub use cell_head_ridge::CellHeadFitReceiptV1;
pub use cell_head_ridge::CellHeadFitSampleV1;
pub use cell_head_ridge::CellHeadFitV1;
pub use cell_head_ridge::CellHeadRidgeCertificateV1;
pub use cell_head_ridge::CellHeadRidgeError;
pub use cell_head_ridge::CellHeadRidgeGapUpperBoundV1;
pub use cell_head_ridge::CellHeadRidgePlanV1;
pub use cell_head_ridge::CellHeadRidgeStatisticsV1;
pub use cell_head_ridge::fit_cell_head_action_only_dual_ridge;
pub use cell_head_ridge::fit_cell_head_action_only_ridge;
pub use cell_head_ridge::fit_cell_head_ridge;
pub use cell_head_training::CELL_HEAD_BUDGETED_RAW_TRAINING_PROFILE_V1;
pub use cell_head_training::CELL_HEAD_STRICT_SOURCE_SET_TRAINING_PROFILE_V1;
pub use cell_head_training::CellHeadSourceGrantBindingV1;
pub use cell_head_training::CellHeadSourceGrantRowKindV1;
pub use cell_head_training::CellHeadSourceGrantRowV1;
pub use cell_head_training::CellHeadSourceSetTrainingAdmissionV1;
pub use cell_head_training::CellHeadSourceSetTrainingAuthorizationOwnerV1;
pub use cell_head_training::CellHeadSourceSetTrainingBudgetV1;
pub use cell_head_training::CellHeadSourceSetTrainingColdRouteV1;
pub use cell_head_training::CellHeadSourceSetTrainingInputsV1;
pub use cell_head_training::CellHeadSourceSetTrainingJournalV1;
pub use cell_head_training::CellHeadSourceSetTrainingOwnerBindingV1;
pub use cell_head_training::CellHeadSourceSetTrainingPermitV1;
pub use cell_head_training::CellHeadSourceSetTrainingPreviewV1;
pub use cell_head_training::CellHeadSourceSetTrainingStatusV1;
pub use cell_head_training::CellHeadSourceSetTrainingUseV1;
pub use cell_head_training::CellHeadTrainingAdmissionV1;
pub use cell_head_training::CellHeadTrainingAuthorizationOwnerV1;
pub use cell_head_training::CellHeadTrainingAuthorizationReadbackV1;
pub use cell_head_training::CellHeadTrainingCompletionV1;
pub use cell_head_training::CellHeadTrainingContextV1;
pub use cell_head_training::CellHeadTrainingErrorV1;
pub use cell_head_training::CellHeadTrainingInputsV1;
pub use cell_head_training::CellHeadTrainingJournalV1;
pub use cell_head_training::CellHeadTrainingOwnerBindingV1;
pub use cell_head_training::CellHeadTrainingOwnerBudgetV1;
pub use cell_head_training::CellHeadTrainingPermitV1;
pub use cell_head_training::CellHeadTrainingPreviewV1;
pub use cell_head_training::CellHeadTrainingStatusV1;
pub use cell_head_training::CellHeadTrainingUseV1;
pub use cell_head_update::CELL_HEAD_ACTION_ONLY_SOURCE_RETENTION_UPDATE_PROFILE_V1;
pub use cell_head_update::CELL_HEAD_ACTION_ONLY_SOURCE_SET_UPDATE_PROFILE_V1;
pub use cell_head_update::CELL_HEAD_ACTION_ONLY_STATISTICS_UPDATE_PROFILE_V1;
pub use cell_head_update::CellActionHeadTrainingSpecV1;
pub use cell_head_update::CellHeadRetentionSampleV1;
pub use cell_head_update::CellHeadSourceRetentionGroupV1;
pub use cell_head_update::CellHeadSourceRowObservationV1;
pub use cell_head_update::CellHeadSourceRowsViewV1;
pub use cell_head_update::CellHeadUpdateAttemptReceiptV1;
pub use cell_head_update::CellHeadUpdateDatasetV1;
pub use cell_head_update::CellHeadUpdateLearnerV1;
pub use cell_head_update::CellHeadUpdatePlanV1;
pub use cell_head_update::DecodedCellHeadSourceRowsV1;
pub use cell_inference::CellInferenceReadbackPortV1;
pub use cell_inference::infer_cell;
pub use cell_inference::infer_cell_with_clock;
pub use cell_inference::recover_cell_inference;
pub use cell_journal::CellHistoricalCheckpointQueryV1;
pub use cell_journal::CellHistoricalCheckpointV1;
pub use cell_journal::CellJournalPartitionV1;
pub use cell_journal::CellOwnerJournalV1;
pub use cell_journal::CellWitnessedCheckpointV1;
pub use cell_journal::CellWitnessedHistoryV1;
pub use cell_owner::CellPartitionOwnerV1;
pub use cell_readout::CellReadoutArtifactV1;
pub use cell_readout::CellReadoutDatasetV1;
pub use cell_readout::CellReadoutLineageV1;
pub use cell_readout::CellReadoutProbeV1;
pub use cell_readout::CellReadoutSampleV1;
pub use cell_readout_learner::CellReadoutFitProfileV1;
pub use cell_readout_learner::CellReadoutLearnerV1;
pub use cell_readout_model::CellReadoutHostObservationV1;
pub use cell_readout_model::CellReadoutHostObserverV1;
pub use cell_readout_model::CellReadoutModelPortV1;
pub use cell_readout_model::cell_readout_reconstruction_manifest_v1;
pub use cell_types::CellCandidateKindV1;
pub use cell_types::CellCandidateMaskV1;
pub use cell_types::CellCandidateV1;
pub use cell_types::CellDecisionReceiptV1;
pub use cell_types::CellDefinitionV1;
pub use cell_types::CellEncodedInputV1;
pub use cell_types::CellEncodingRequestV1;
pub use cell_types::CellExecutionCostV1;
pub use cell_types::CellExecutionError;
pub use cell_types::CellInferenceAdmissionV1;
pub use cell_types::CellInputEncoderV1;
pub use cell_types::CellOwnerSnapshotV1;
pub use cell_types::CellPolicyEntryV1;
pub use cell_types::CellRepresentationV1;
pub use cell_types::CellScopeV1;
pub use cell_types::CellStateOwnerV1;
pub use cell_types::CellStateProposalV1;
pub use cell_types::CellStepEntryV1;
pub use cell_types::CellStepInputV1;
pub use cell_types::InferredCellStepV1;
pub use cell_types::PreparedCellStepV1;
pub use cell_update::CellUpdateBudgetV1;
pub use cell_update::CellUpdateCandidateV1;
pub use cell_update::CellUpdateOutcomeV1;
pub use cell_update::CellUpdatePortV1;
pub use cell_update::CellUpdateRequestV1;
pub use cell_update::propose_cell_update;
pub use continuous_time::HcsnClockCheckpointV1;
pub use continuous_time::HcsnClockIdentityV1;
pub use continuous_time::HcsnIntegrationV1;
pub use continuous_time::HcsnIntervalPlanV1;
pub use continuous_time::HcsnTimeError;
pub use continuous_time::HcsnTimeProfileV1;
pub use continuous_time::commit_hcsn_batch_v1;
pub use continuous_time::commit_hcsn_interval_v1;
pub use continuous_time::plan_hcsn_batch_v1;
pub use continuous_time::plan_hcsn_interval_v1;
pub use deletion::DeletionRebuildError;
pub use deletion::NeuronDeletionRebuildPlanV1;
pub use deletion::NeuronDeletionRebuildReceiptV1;
pub use deletion::validate_deletion_rebuild;
pub use hcsn_pen_phase::HcsnPenPhaseErrorV1;
pub use hcsn_pen_phase::HcsnPenPhaseV1;
pub use hcsn_pen_phase::HcsnPenPredictionV1;
pub use inference_control::InferenceControlModelPort;
pub use inference_control::NeuronInferenceControlPort;
pub use journal::JournalAnchor;
pub use journal::JournalError;
pub use journal::JournalScope;
pub use journal::SparseJournal;
pub use memory_model::MAX_MEMORY_CELL_ARTIFACT_BYTES;
pub use memory_model::MEMORY_CELL_Q12_PROFILE_V1;
pub use memory_model::MemoryCellArtifactV1;
pub use memory_model::MemoryCellModelError;
pub use memory_model::MemoryCellModelPortV1;
pub use memory_model::MemoryCellReadoutV1;
pub use metrics::NeuronBatchMetricV1;
pub use metrics::NeuronMetricsCommitV1;
pub use metrics::NeuronMetricsErrorV1;
pub use metrics::NeuronMetricsGroupCommitWriterV1;
pub use multimodal_stem::MAX_MULTIMODAL_FEATURES_V1;
pub use multimodal_stem::MAX_MULTIMODAL_INPUT_WIDTH_V1;
pub use multimodal_stem::MAX_MULTIMODAL_MODALITIES_V1;
pub use multimodal_stem::MAX_MULTIMODAL_OUTPUT_WIDTH_V1;
pub use multimodal_stem::MAX_MULTIMODAL_PROJECTOR_PARAMS_V1;
pub use multimodal_stem::MAX_MULTIMODAL_Q24_V1;
pub use multimodal_stem::ModalityInputV1;
pub use multimodal_stem::ModalityProjectorV1;
pub use multimodal_stem::MultimodalStemError;
pub use multimodal_stem::MultimodalStemOutputV1;
pub use multimodal_stem::MultimodalStemProjectionV1;
pub use multimodal_stem::MultimodalStemRequestV1;
pub use multimodal_stem::canonical_modality_projector_digest_v1;
pub use multimodal_stem::canonical_multimodal_manifest_digest_v1;
pub use multimodal_stem::canonical_multimodal_source_digest_v1;
pub use multimodal_stem::canonical_multimodal_stem_digest_v1;
pub use plasticity::EligibilityTraceSampleV1;
pub use plasticity::FrozenTemporalCreditProposalV1;
pub use plasticity::IndependentModulatorV1;
pub use plasticity::ParameterGroupDeltaV1;
pub use plasticity::ParameterGroupMapV1;
pub use plasticity::PlasticityError;
pub use plasticity::PlasticitySufficientStatisticsV1;
pub use plasticity::PlasticityTrustRegionV1;
pub use plasticity::TemporalCreditArmV1;
pub use plasticity::TemporalCreditContractV1;
pub use plasticity::TemporalCreditError;
pub use plasticity::TemporalCreditReceiptV1;
pub use plasticity::TemporalEligibilityActionV1;
pub use plasticity::TemporalFeedbackV1;
pub use plasticity::TemporalGroupDeltaV1;
pub use plasticity::TemporalSplitV1;
pub use plasticity::accumulate_frozen_temporal_credit_q24;
pub use plasticity::accumulate_plasticity;
pub use plasticity::accumulate_temporal_credit_q24;
pub use plasticity::real_time_credit;
pub use population_v2::ActivationPopulationV2;
pub use population_v2::PopulationSparseCheckpointV2;
pub use population_v2::PopulationSparseConfigV2;
pub use population_v2::PopulationSparseError;
pub use population_v2::PopulationSparseSignalReceiptV2;
pub use population_v2::PopulationSparseTickV2;
pub use population_v2::TemporalProjectionEdgeV2;
pub use population_v2::population_sparse_tick_v2;
pub use protocol::NeuronActivationSummaryV1;
pub use protocol::NeuronCheckpointV1;
pub use protocol::NeuronProtocolError;
pub use protocol::NeuronRuntimeConfigProtocolV1;
pub use protocol::NeuronTickReceiptProtocolV1;
pub use protocol::canonical_runtime_config_v1;
pub use protocol::canonical_tick_receipt_v1;
pub use protocol::decode_neuron_checkpoint_v1;
pub use protocol::decode_neuron_runtime_config_v1;
pub use protocol::decode_neuron_signal_receipt_v1;
pub use protocol::decode_neuron_tick_input_v1;
pub use protocol::decode_neuron_tick_receipt_v1;
pub use protocol::encode_neuron_checkpoint_v1;
pub use protocol::encode_neuron_runtime_config_v1;
pub use protocol::encode_neuron_signal_receipt_v1;
pub use protocol::encode_neuron_tick_input_v1;
pub use protocol::encode_neuron_tick_receipt_v1;
pub use qualification::NeuronAblationProfileV1;
pub use qualification::NeuronResourceSampleV1;
pub use qualification::NeuronResourceSummaryV1;
pub use qualification::QualificationError;
pub use qualification::ablate_eligibility_history;
pub use qualification::ablate_parameter_groups;
pub use qualification::ablate_sparse_config;
pub use qualification::requires_external_replay_ablation;
pub use qualification::summarize_resource_samples;
pub use runtime::NeuronRuntime;
pub use runtime_binding::NeuronRuntimeBindingErrorV2;
pub use runtime_binding::NeuronRuntimeBindingV2;
pub use runtime_types::AnchorWitnessStore;
pub use runtime_types::LocalModelRuntimeReceiptV1;
pub use runtime_types::NeuronCalibrationProfileV1;
pub use runtime_types::NeuronModelError;
pub use runtime_types::NeuronModelOutputV1;
pub use runtime_types::NeuronModelPort;
pub use runtime_types::NeuronModelRequestV1;
pub use runtime_types::NeuronResourceEnvelopeV1;
pub use runtime_types::NeuronResourceReceiptV1;
pub use runtime_types::NeuronRuntimeConfigV1;
pub use runtime_types::NeuronRuntimeError;
pub use runtime_types::NeuronRuntimeOutputV1;
pub use runtime_types::NeuronSignalReceiptV1;
pub use runtime_types::NeuronTickInputV1;
pub use runtime_types::NeuronTickReceiptV1;
pub use runtime_types::WitnessStoreError;
pub use runtime_types::canonical_feature_vector_digest_v1;
pub use runtime_types::canonical_model_output_digest_v1;
pub use shared_encoder::MAX_SHARED_ENCODER_CELLS_V1;
pub use shared_encoder::MAX_SHARED_ENCODER_FEATURES_V1;
pub use shared_encoder::SharedEncoderDriver;
pub use shared_encoder::SharedEncoderDriverError;
pub use shared_encoder::SharedEncoderError;
pub use shared_encoder::SharedEncoderOutputV1;
pub use shared_encoder::SharedEncoderOwnerV1;
pub use shared_encoder::SharedEncoderRequestV1;
pub use shared_encoder::SharedFeatureBatchV1;
pub use shared_encoder::canonical_shared_encoder_feature_digest_v1;
pub use shared_encoder::canonical_shared_encoder_input_digest_v1;
pub use shared_encoder::canonical_shared_encoder_space_digest_v1;
pub use sparse::InhibitoryEdge;
pub use sparse::SparseCheckpoint;
pub use sparse::SparseConfig;
pub use sparse::SparseError;
pub use sparse::SparseSignalReceipt;
pub use sparse::SparseTick;
pub use sparse::sparse_tick;
pub use witness::FileAnchorWitnessStore;

const MAX_FEATURES: usize = 4_096;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronState {
    pub model_digest: Digest32,
    pub generation: Generation,
    pub values: Vec<FixedQ32>,
    pub state_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StepRequest {
    pub run_id: StableId,
    pub model_digest: Digest32,
    pub source_digest: Digest32,
    pub generation: Generation,
    pub decay: FixedQ32,
    pub features: Vec<FixedQ32>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronSignalReceipt {
    pub run_id: StableId,
    pub model_digest: Digest32,
    pub source_digest: Digest32,
    pub state_digest: Digest32,
    pub signal_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Error {
    EmptyFeatures,
    FeatureLimitExceeded,
    EmptyDigest(&'static str),
    InvalidDecay,
    ModelDrift,
    WidthDrift,
    GenerationNotAdvanced,
    Arithmetic,
}

impl fmt::Display for Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for Error {}

pub fn step(
    request: StepRequest,
    previous: Option<&NeuronState>,
) -> Result<(NeuronState, NeuronSignalReceipt), Error> {
    validate_request(&request, previous)?;

    let complement = FixedQ32::ONE
        .checked_sub(request.decay)
        .map_err(|_| Error::Arithmetic)?;
    let mut values = Vec::with_capacity(request.features.len());
    for (index, feature) in request.features.iter().copied().enumerate() {
        let prior = previous.map_or(FixedQ32::ZERO, |state| state.values[index]);
        let retained = prior
            .checked_mul(request.decay)
            .map_err(|_| Error::Arithmetic)?;
        let injected = feature
            .checked_mul(complement)
            .map_err(|_| Error::Arithmetic)?;
        values.push(
            retained
                .checked_add(injected)
                .map_err(|_| Error::Arithmetic)?,
        );
    }

    let previous_digest = previous.map_or(Digest32::ZERO, |state| state.state_digest);
    let state_digest = digest_state(&request, previous_digest, &values);
    let signal_digest = digest_signal(&request, state_digest, &values);
    let state = NeuronState {
        model_digest: request.model_digest,
        generation: request.generation,
        values,
        state_digest,
    };
    let receipt = NeuronSignalReceipt {
        run_id: request.run_id,
        model_digest: request.model_digest,
        source_digest: request.source_digest,
        state_digest,
        signal_digest,
        authority: AuthorityPosture::DENY_ALL,
    };
    Ok((state, receipt))
}

fn validate_request(request: &StepRequest, previous: Option<&NeuronState>) -> Result<(), Error> {
    if request.features.is_empty() {
        return Err(Error::EmptyFeatures);
    }
    if request.features.len() > MAX_FEATURES {
        return Err(Error::FeatureLimitExceeded);
    }
    if request.model_digest.is_zero() {
        return Err(Error::EmptyDigest("model"));
    }
    if request.source_digest.is_zero() {
        return Err(Error::EmptyDigest("source"));
    }
    if request.decay < FixedQ32::ZERO || request.decay > FixedQ32::ONE {
        return Err(Error::InvalidDecay);
    }
    if let Some(state) = previous {
        if state.model_digest != request.model_digest {
            return Err(Error::ModelDrift);
        }
        if state.values.len() != request.features.len() {
            return Err(Error::WidthDrift);
        }
        if request.generation <= state.generation {
            return Err(Error::GenerationNotAdvanced);
        }
        if state.state_digest.is_zero() {
            return Err(Error::EmptyDigest("previous state"));
        }
    }
    Ok(())
}

fn digest_state(request: &StepRequest, previous_digest: Digest32, values: &[FixedQ32]) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.neuron.state.v1");
    push_id(&mut bytes, &request.run_id);
    bytes.extend_from_slice(request.model_digest.as_array());
    bytes.extend_from_slice(request.source_digest.as_array());
    bytes.extend_from_slice(&request.generation.get().to_be_bytes());
    bytes.extend_from_slice(&request.decay.raw().to_be_bytes());
    bytes.extend_from_slice(previous_digest.as_array());
    for value in values {
        bytes.extend_from_slice(&value.raw().to_be_bytes());
    }
    Digest32::of_bytes(&bytes)
}

fn digest_signal(request: &StepRequest, state_digest: Digest32, values: &[FixedQ32]) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.neuron.signal.v1");
    push_id(&mut bytes, &request.run_id);
    bytes.extend_from_slice(state_digest.as_array());
    for value in values {
        bytes.extend_from_slice(&value.raw().to_be_bytes());
    }
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&u32::try_from(raw.len()).unwrap_or(u32::MAX).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
#[path = "lib_tests.rs"]
mod tests;
