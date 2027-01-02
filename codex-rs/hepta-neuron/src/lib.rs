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
mod cell_batch;
mod cell_binding;
mod cell_composite;
mod cell_evidence;
mod cell_fence;
mod cell_gaussian_checkpoint;
mod cell_gaussian_failure_types;
mod cell_gaussian_journal_types;
mod cell_gaussian_kernel;
mod cell_gaussian_source_fence;
mod cell_head;
mod cell_head_artifact;
mod cell_inference;
mod cell_journal;
mod cell_journal_codec;
mod cell_kernel;
#[cfg(feature = "memory-cell-qualification")]
mod cell_memory;
mod cell_mixed;
mod cell_owner;
mod cell_population;
mod cell_role;
mod cell_split_typed;
#[cfg(test)]
mod cell_test_support;
mod cell_types;
mod cell_update;
mod continuous_time;
mod deletion;
mod f32_q24_input;
mod gaussian_pairwise_forecast;
#[cfg(feature = "gaussian-pairwise-forecast-native")]
mod gaussian_pairwise_forecast_native;
mod gaussian_pairwise_frame;
#[cfg(feature = "gaussian-pairwise-native")]
mod gaussian_pairwise_native;
mod gaussian_prior_migration;
mod hcsn_lattice_stopping;
mod hcsn_pen_phase;
pub mod hcsn_qvi;
pub mod hcsn_shadow_readout;
mod hcsn_three_step_stopping;
mod head_learning_contract;
mod inference_control;
mod journal;
mod journal_lock;
mod memory_model;
mod metrics;
mod multimodal_f32_input;
mod multimodal_shared_encoder;
mod multimodal_stem;
mod phase_belief_cell;
mod phase_pair_gate_value;
mod phase_pair_program;
mod plasticity;
mod population_v2;
mod program_cell;
mod protocol;
mod qualification;
mod runtime;
mod runtime_binding;
mod runtime_types;
mod shared_encoder;
mod sparse;
mod sparse_memory_hold;
mod task_head_native;
mod temporal_trace;
mod temporal_trace_v2;
mod weight_edit;
mod witness;

pub use gaussian_pairwise_forecast::GAUSSIAN_PAIRWISE_FORECAST_INPUT_BYTES_V1;
pub use gaussian_pairwise_forecast::GAUSSIAN_PAIRWISE_FORECAST_OUTPUT_BYTES_V1;
pub use gaussian_pairwise_forecast::GaussianPairwiseForecastIdentityV1;
pub use gaussian_pairwise_forecast::GaussianPairwiseForecastRequestV1;
pub use gaussian_pairwise_forecast::GaussianPairwiseForecastV1;
#[cfg(feature = "gaussian-pairwise-forecast-native")]
pub use gaussian_pairwise_forecast_native::GaussianPairwiseForecastLocalAttemptV1;
#[cfg(feature = "gaussian-pairwise-forecast-native")]
pub use gaussian_pairwise_forecast_native::GaussianPairwiseForecastNativeErrorV1;
#[cfg(feature = "gaussian-pairwise-forecast-native")]
pub use gaussian_pairwise_forecast_native::GaussianPairwiseForecastPurposeV1;
pub use gaussian_pairwise_frame::GAUSSIAN_PAIRWISE_FRAME_BYTES_V1;
pub use gaussian_pairwise_frame::GAUSSIAN_PAIRWISE_MASS_COUNT_V1;
pub use gaussian_pairwise_frame::GaussianPairwiseFrameErrorV1;
pub use gaussian_pairwise_frame::GaussianPairwiseFrameV1;
pub use gaussian_pairwise_frame::GaussianPairwiseObservationV1;
pub use gaussian_pairwise_frame::GaussianPairwiseRequestV1;
#[cfg(feature = "gaussian-pairwise-native")]
pub use gaussian_pairwise_native::GaussianPairwiseLocalAttemptV1;
#[cfg(feature = "gaussian-pairwise-native")]
pub use gaussian_pairwise_native::GaussianPairwiseLocalCostV1;
#[cfg(feature = "gaussian-pairwise-native")]
pub use gaussian_pairwise_native::GaussianPairwiseLocalPurposeV1;
#[cfg(feature = "gaussian-pairwise-native")]
pub use gaussian_pairwise_native::GaussianPairwiseNativeErrorV1;
pub use gaussian_prior_migration::GAUSSIAN_PRIOR_MIGRATION_INPUT_BYTES_V1;
pub use gaussian_prior_migration::GAUSSIAN_PRIOR_MIGRATION_OUTPUT_BYTES_V1;
pub use gaussian_prior_migration::GaussianPriorMigrationErrorV1;
pub use gaussian_prior_migration::GaussianPriorMigrationIdentityV1;
pub use gaussian_prior_migration::GaussianPriorMigrationReplyV1;
pub use gaussian_prior_migration::GaussianPriorMigrationRequestV1;

pub use cell::commit_cell_step;
pub use cell::decide_cell;
pub use cell::enter_cell_step;
pub use cell::prepare_cell_step;
pub use cell_batch::CellBatchQueueV1;
pub use cell_batch::CellBatchResultV1;
pub use cell_batch::CellMicrobatchInferenceControlPortV1;
pub use cell_binding::canonical_cell_step_request_digest_v1;
pub use cell_composite::CellCompositeBlockV1;
pub use cell_composite::CellCompositeErrorV1;
pub use cell_composite::CellCompositeHeadV1;
pub use cell_composite::CellCompositeOutputV1;
pub use cell_evidence::CellEvidenceError;
pub use cell_evidence::CellEvidenceV1;
pub use cell_evidence::bind_cell_evidence_v1;
pub use cell_evidence::canonical_cell_evidence_digest_v1;
pub use cell_fence::CellParentFenceReceiptV1;
pub use cell_fence::CellTemporalSplitFenceRequestV1;
pub use cell_gaussian_checkpoint::CellGaussianCheckpointV1;
pub use cell_gaussian_checkpoint::CellGaussianTransitionV1;
pub use cell_gaussian_failure_types::CellGaussianChildTerminationV1;
pub use cell_gaussian_failure_types::CellGaussianFailureReasonV1;
pub use cell_gaussian_failure_types::CellGaussianFailureReceiptV1;
pub use cell_gaussian_failure_types::CellGaussianWorkerFailureReadbackV1;
pub use cell_gaussian_journal_types::CellGaussianAdmissionV1;
pub use cell_gaussian_journal_types::CellGaussianDispatchV1;
pub use cell_gaussian_journal_types::CellGaussianDispositionV1;
pub use cell_gaussian_journal_types::CellGaussianInputV1;
pub use cell_gaussian_journal_types::CellGaussianReceiptV1;
pub use cell_gaussian_journal_types::CellGaussianWorkerBindingV1;
pub use cell_gaussian_journal_types::CellGaussianWorkerCostV1;
pub use cell_gaussian_kernel::CellGaussianKernelV1;
pub use cell_gaussian_source_fence::CellGaussianSourceFenceBindingV1;
pub use cell_gaussian_source_fence::CellGaussianSourceFenceReceiptV1;
pub use cell_gaussian_source_fence::CellGaussianSourceFenceRequestV1;
pub use cell_head::CellHeadError;
pub use cell_head::CellHeadOutputV1;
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
pub use cell_inference::CellInferenceReadbackPortV1;
pub use cell_inference::infer_cell;
pub use cell_inference::infer_cell_with_clock;
pub use cell_inference::recover_cell_inference;
pub use cell_journal::CellGaussianCommittedCheckpointV1;
pub use cell_journal::CellGaussianFailureSettlementV1;
pub use cell_journal::CellGaussianHostClockV1;
pub use cell_journal::CellGaussianPriorSourceV1;
pub use cell_journal::CellGaussianSettlementV1;
pub use cell_journal::CellGaussianTerminalSettlementV1;
pub use cell_journal::CellGaussianWorkerPortV1;
pub use cell_journal::CellGaussianWorkerReadbackV1;
pub use cell_journal::CellHistoricalCheckpointQueryV1;
pub use cell_journal::CellHistoricalCheckpointV1;
pub use cell_journal::CellHistoricalEligibilityV1;
pub use cell_journal::CellJournalPartitionV1;
pub use cell_journal::CellOwnerJournalReadbackV1;
pub use cell_journal::CellOwnerJournalV1;
pub use cell_journal::CellPlasticityActionV1;
pub use cell_journal::CellWitnessedCheckpointV1;
pub use cell_journal::CellWitnessedEligibilityHistoryV1;
pub use cell_journal::CellWitnessedGaussianSourcePairV1;
pub use cell_journal::CellWitnessedHistoryV1;
pub use cell_kernel::CellCheckpointV1;
pub use cell_kernel::CellKernelFrontierV1;
pub use cell_kernel::CellKernelSignalV1;
pub use cell_kernel::CellKernelTickV1;
pub use cell_kernel::CellKernelV1;
#[cfg(feature = "memory-cell-qualification")]
pub use cell_memory::qualify_cell_builtin_memory_with_clock;
pub use cell_mixed::CellMixedCheckpointV1;
pub use cell_mixed::CellMixedKernelV1;
pub use cell_owner::CellPartitionOwnerV1;
pub use cell_population::CellDeferredPreparationV1;
pub use cell_population::CellDispatchTimingV1;
pub use cell_population::CellPendingDispatchV1;
pub use cell_population::CellPopulationRunV1;
pub use cell_population::CellPreparedDispatchV1;
pub use cell_role::CellFamilyV1;
pub use cell_role::CellRoleEncoderV1;
pub use cell_role::CellRoleKernelV1;
pub use cell_split_typed::CellTemporalSplitChildV1;
pub use cell_split_typed::CellTemporalSplitGenesisV1;
pub use cell_split_typed::CellTemporalSplitReceiptV1;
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
pub use f32_q24_input::F32Q24InputError;
pub use f32_q24_input::f32_word_to_q24_v1;
pub use hcsn_lattice_stopping::HcsnLatticeErrorV1;
pub use hcsn_lattice_stopping::HcsnLatticePredictionV1;
pub use hcsn_lattice_stopping::HcsnLatticeStoppingHeadV1;
pub use hcsn_pen_phase::HcsnPenPhaseErrorV1;
pub use hcsn_pen_phase::HcsnPenPhaseV1;
pub use hcsn_pen_phase::HcsnPenPredictionV1;
pub use hcsn_pen_phase::HcsnPenReadoutPairV1;
pub use hcsn_three_step_stopping::HcsnStoppingInitialComparisonV1;
pub use hcsn_three_step_stopping::HcsnThreeStepErrorV1;
pub use hcsn_three_step_stopping::HcsnThreeStepPredictionV1;
pub use hcsn_three_step_stopping::HcsnThreeStepStoppingHeadV1;
pub use head_learning_contract::HeadLearningContractV1;
pub use head_learning_contract::HeadLearningErrorV1;
pub use head_learning_contract::HeadStatisticsV1;
pub use head_learning_contract::HeadTrainingRowV1;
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
pub use metrics::NeuronRecordedExecutionV1;
pub use multimodal_f32_input::ModalityF32InputV1;
pub use multimodal_f32_input::ModalityF32SpecV1;
pub use multimodal_f32_input::MultimodalF32BindingV1;
pub use multimodal_f32_input::MultimodalF32Error;
pub use multimodal_f32_input::MultimodalF32RequestV1;
pub use multimodal_f32_input::MultimodalF32SharedBatchV1;
pub use multimodal_f32_input::MultimodalF32StemV1;
pub use multimodal_shared_encoder::MultimodalSharedFeatureBatchV1;
pub use multimodal_shared_encoder::encode_multimodal_for_cells_v1;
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
pub use phase_belief_cell::PhaseBeliefCheckpointV1;
pub use phase_belief_cell::PhaseBeliefConfigV1;
pub use phase_belief_cell::forecast::CellPhaseForecastGenesisV1;
pub use phase_belief_cell::forecast::CellPhaseForecastReceiptV1;
pub use phase_belief_cell::warm_clone::CellPhaseCloneGenesisV1;
pub use phase_belief_cell::warm_clone::CellPhaseCloneReceiptV1;
pub use phase_pair_gate_value::PhasePairGateAdviceV1;
pub use phase_pair_gate_value::PhasePairGateChoiceV1;
pub use phase_pair_gate_value::PhasePairGateValueHeadV1;
pub use phase_pair_program::PhasePairProgramCheckpointV1;
pub use phase_pair_program::PhasePairProgramConfigV1;
pub use phase_pair_program::exact_clone::CellPhasePairCloneGenesisV1;
pub use phase_pair_program::exact_clone::CellPhasePairCloneReceiptV1;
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
pub use program_cell::ProgramCellCheckpointV1;
pub use program_cell::ProgramCellConfigV1;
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
pub use runtime::PreparedNeuronTickV1;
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
pub use sparse::InhibitoryEdge;
pub use sparse::SparseCheckpoint;
pub use sparse::SparseConfig;
pub use sparse::SparseError;
pub use sparse::SparseSignalReceipt;
pub use sparse::SparseTick;
pub use sparse::sparse_tick;
pub use sparse_memory_hold::SPARSE_MEMORY_HOLD_PROFILE_V1;
pub use sparse_memory_hold::SPARSE_MEMORY_PACKET_BYTES_V1;
pub use sparse_memory_hold::SparseMemoryErrorV1;
pub use sparse_memory_hold::SparseMemoryFrameV1;
pub use sparse_memory_hold::SparseMemoryObservationV1;
pub use sparse_memory_hold::SparseMemoryPolicyV1;
pub use sparse_memory_hold::SparseMemoryReceiverV1;
pub use sparse_memory_hold::SparseMemorySourceV1;
pub use task_head_native::LoadedTaskHeadV1;
pub use task_head_native::TaskFeatureIdentityV1;
pub use task_head_native::TaskHeadError;
pub use task_head_native::TaskPredictionV1;
pub use temporal_trace::TemporalTraceCheckpointV1;
pub use temporal_trace::TemporalTraceConfigV1;
pub use temporal_trace_v2::TemporalTraceCheckpointV2;
pub use temporal_trace_v2::TemporalTraceConfigV2;
pub use weight_edit::AffineEditConstraintV1;
pub use weight_edit::AffineEditGoalV1;
pub use weight_edit::CompiledAffineEditV1;
pub use weight_edit::FrozenAffineHeadV1;
pub use weight_edit::WeightDecoderV1;
pub use weight_edit::WeightEditBindingV1;
pub use weight_edit::WeightEditErrorV1;
pub use weight_edit::WeightOutputGroupV1;
pub use weight_edit::WeightTargetV1;
pub use weight_edit::compile_affine_weight_edit_v1;
pub use witness::FileAnchorWitnessStore;

// Pure state split planning is independent of worker and journal ownership.
mod cell_split;
pub use cell_split::CellStateSplitChildV1;
pub use cell_split::CellStateSplitChildV1 as NeuronCellStateSplitChildV1;
pub use cell_split::CellStateSplitError;
pub use cell_split::CellStateSplitPlanV1;
pub use cell_split::CellStateSplitPlanV1 as NeuronCellStateSplitPlanV1;
pub use cell_split::MAX_CELL_SPLIT_CHILDREN_V1;
pub use cell_split::canonical_partition_digest_v1;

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
