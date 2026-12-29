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
mod cell_evidence;
mod cell_head;
mod cell_inference;
mod cell_journal;
mod cell_journal_codec;
mod cell_owner;
mod cell_population;
#[cfg(test)]
mod cell_test_support;
mod cell_types;
mod cell_update;
mod continuous_time;
mod deletion;
mod hcsn_pen_phase;
pub mod hcsn_qvi;
mod hcsn_qvi_all_boundary_control;
mod hcsn_qvi_boundary_output;
#[cfg(test)]
mod hcsn_qvi_execution_spy;
mod hcsn_qvi_floor400;
mod hcsn_qvi_floor400_contract;
mod hcsn_qvi_floor400_ledger;
mod hcsn_qvi_floor400_model;
mod hcsn_qvi_floor400_session;
mod hcsn_qvi_initial_state;
mod hcsn_qvi_moment_policy;
mod hcsn_qvi_output_model;
mod hcsn_qvi_prepared400;
mod hcsn_qvi_root15_tree;
mod hcsn_qvi_tree400;
mod hcsn_qvi_tree400_ledger;
#[cfg(test)]
mod hcsn_qvi_tree400_test_support;
pub mod hcsn_shadow_readout;
mod head_learning_contract;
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
mod task_head_native;
mod weight_edit;
mod witness;

pub use cell::commit_cell_step;
pub use cell::decide_cell;
pub use cell::enter_cell_step;
pub use cell::prepare_cell_step;
pub use cell_batch::CellBatchQueueV1;
pub use cell_batch::CellBatchResultV1;
pub use cell_batch::CellMicrobatchInferenceControlPortV1;
pub use cell_binding::canonical_cell_step_request_digest_v1;
pub use cell_evidence::CellEvidenceError;
pub use cell_evidence::CellEvidenceV1;
pub use cell_evidence::bind_cell_evidence_v1;
pub use cell_evidence::canonical_cell_evidence_digest_v1;
pub use cell_head::CellHeadError;
pub use cell_head::CellHeadOutputV1;
pub use cell_head::CellHeadV1;
pub use cell_head::MAX_CELL_HEAD_ACTION_WIDTH_V1;
pub use cell_head::MAX_CELL_HEAD_INPUT_WIDTH_V1;
pub use cell_head::MAX_CELL_HEAD_PARAMS_V1;
pub use cell_head::MAX_CELL_HEAD_Q24_V1;
pub use cell_head::canonical_cell_head_digest_v1;
pub use cell_inference::CellInferenceReadbackPortV1;
pub use cell_inference::infer_cell;
pub use cell_inference::infer_cell_with_clock;
pub use cell_inference::recover_cell_inference;
pub use cell_journal::CellHistoricalCheckpointQueryV1;
pub use cell_journal::CellHistoricalCheckpointV1;
pub use cell_journal::CellJournalPartitionV1;
pub use cell_journal::CellOwnerJournalReadbackV1;
pub use cell_journal::CellOwnerJournalV1;
pub use cell_journal::CellWitnessedCheckpointV1;
pub use cell_journal::CellWitnessedHistoryV1;
pub use cell_owner::CellPartitionOwnerV1;
pub use cell_population::CellDeferredPreparationV1;
pub use cell_population::CellDispatchTimingV1;
pub use cell_population::CellPendingDispatchV1;
pub use cell_population::CellPopulationRunV1;
pub use cell_population::CellPreparedDispatchV1;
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
pub use hcsn_qvi_all_boundary_control::HCSN_QVI_ALL_BOUNDARY_CONTROL_BUDGET_V2;
pub use hcsn_qvi_all_boundary_control::HCSN_QVI_ALL_BOUNDARY_CONTROL_BYTES_V2;
pub use hcsn_qvi_all_boundary_control::HCSN_QVI_ALL_BOUNDARY_CONTROL_PROFILE_V2;
pub use hcsn_qvi_all_boundary_control::HCSN_QVI_ALL_BOUNDARY_CONTROL_TICKS_V2;
pub use hcsn_qvi_all_boundary_control::HcsnQviAllBoundaryActionV2;
pub use hcsn_qvi_all_boundary_control::HcsnQviAllBoundaryControlBindingV2;
pub use hcsn_qvi_all_boundary_control::HcsnQviAllBoundaryControlErrorV2;
pub use hcsn_qvi_all_boundary_control::HcsnQviAllBoundaryControlModelV2;
pub use hcsn_qvi_all_boundary_control::HcsnQviAllBoundaryControlParametersV2;
pub use hcsn_qvi_all_boundary_control::HcsnQviAllBoundaryDecisionV2;
pub use hcsn_qvi_all_boundary_control::HcsnQviAllBoundaryExecutionKindV2;
pub use hcsn_qvi_all_boundary_control::HcsnQviAllBoundaryExecutionV2;
pub use hcsn_qvi_all_boundary_control::HcsnQviAllBoundaryRouteV2;
pub use hcsn_qvi_all_boundary_control::HcsnQviAllBoundarySelectionV2;
pub use hcsn_qvi_boundary_output::HCSN_QVI_BOUNDARY_OUTPUT_EXITS_V2;
pub use hcsn_qvi_boundary_output::HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2;
pub use hcsn_qvi_boundary_output::HCSN_QVI_BOUNDARY_OUTPUT_PROFILE_V2;
pub use hcsn_qvi_boundary_output::HCSN_QVI_BOUNDARY_OUTPUT_UNIT_PRICE_V2;
pub use hcsn_qvi_boundary_output::HCSN_QVI_BOUNDARY_READOUT_PROFILE_V2;
pub use hcsn_qvi_boundary_output::HcsnQviBoundaryOutputErrorV2;
pub use hcsn_qvi_boundary_output::HcsnQviBoundaryOutputModelV2;
pub use hcsn_qvi_boundary_output::HcsnQviBoundaryOutputParametersV2;
pub use hcsn_qvi_boundary_output::HcsnQviBoundaryPairedOutputV2;
pub use hcsn_qvi_initial_state::HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1;
pub use hcsn_qvi_initial_state::HCSN_QVI_INITIAL_FEATURES_V1;
pub use hcsn_qvi_initial_state::HCSN_QVI_INITIAL_MASSES_V1;
pub use hcsn_qvi_initial_state::HCSN_QVI_INITIAL_STATE_PROFILE_V1;
pub use hcsn_qvi_initial_state::HcsnQviEncodedInitialStateV1;
pub use hcsn_qvi_initial_state::HcsnQviInitialIdentityV1;
pub use hcsn_qvi_initial_state::HcsnQviInitialInputV1;
pub use hcsn_qvi_initial_state::HcsnQviInitialLawV1;
pub use hcsn_qvi_initial_state::HcsnQviInitialPullbackV1;
pub use hcsn_qvi_initial_state::HcsnQviInitialStateEncoderV1;
pub use hcsn_qvi_initial_state::HcsnQviInitialStateErrorV1;
pub use hcsn_qvi_initial_state::HcsnQviStateCotangentV1;
pub use hcsn_qvi_moment_policy::HCSN_QVI_CONTROL_BUDGET_V1;
pub use hcsn_qvi_moment_policy::HCSN_QVI_CONTROL_FEATURES_V1;
pub use hcsn_qvi_moment_policy::HCSN_QVI_CONTROL_PROFILE_V1;
pub use hcsn_qvi_moment_policy::HcsnQviControlActionV1;
pub use hcsn_qvi_moment_policy::HcsnQviControlDecisionV1;
pub use hcsn_qvi_moment_policy::HcsnQviControlErrorV1;
pub use hcsn_qvi_moment_policy::HcsnQviControlledOutputV1;
pub use hcsn_qvi_moment_policy::HcsnQviVisibleMomentPolicyV1;
pub use hcsn_qvi_output_model::HCSN_QVI_OUTPUT_EXITS_V1;
pub use hcsn_qvi_output_model::HCSN_QVI_OUTPUT_MODEL_BYTES_V1;
pub use hcsn_qvi_output_model::HCSN_QVI_OUTPUT_PROFILE_V1;
pub use hcsn_qvi_output_model::HCSN_QVI_OUTPUT_UNIT_PRICE_V1;
pub use hcsn_qvi_output_model::HcsnQviObservedImageV1;
pub use hcsn_qvi_output_model::HcsnQviOutputArmV1;
pub use hcsn_qvi_output_model::HcsnQviOutputErrorV1;
pub use hcsn_qvi_output_model::HcsnQviOutputModelV1;
pub use hcsn_qvi_output_model::HcsnQviOutputParametersV1;
pub use hcsn_qvi_output_model::HcsnQviPairedOutputV1;
pub use hcsn_qvi_prepared400::HCSN_QVI_PREPARED400_BUDGET_V1;
pub use hcsn_qvi_prepared400::HCSN_QVI_PREPARED400_MAX_ROOT_TESTS_V1;
pub use hcsn_qvi_prepared400::HCSN_QVI_PREPARED400_PROFILE_V1;
pub use hcsn_qvi_prepared400::HcsnQviPrepared400BindingV1;
pub use hcsn_qvi_prepared400::HcsnQviPrepared400ErrorV1;
pub use hcsn_qvi_prepared400::HcsnQviPrepared400ExecutionV1;
pub use hcsn_qvi_prepared400::HcsnQviPrepared400RequestV1;
pub use hcsn_qvi_prepared400::HcsnQviPrepared400V1;
pub use hcsn_qvi_root15_tree::HCSN_QVI_ROOT15_TREE_FEATURE_PROFILE_V1;
pub use hcsn_qvi_root15_tree::HCSN_QVI_ROOT15_TREE_MAX_NODES_V1;
pub use hcsn_qvi_root15_tree::HCSN_QVI_ROOT15_TREE_MAX_TESTS_V1;
pub use hcsn_qvi_root15_tree::HcsnQviRoot15TreeErrorV1;
pub use hcsn_qvi_root15_tree::HcsnQviRoot15TreeNodeV1;
pub use hcsn_qvi_root15_tree::HcsnQviRoot15TreeParametersV1;
pub use hcsn_qvi_root15_tree::HcsnQviRoot15TreeV1;
pub use hcsn_qvi_tree400::HCSN_QVI_TREE400_BUDGET_V1;
pub use hcsn_qvi_tree400::HCSN_QVI_TREE400_PROFILE_V1;
pub use hcsn_qvi_tree400::HcsnQviTree400BindingV1;
pub use hcsn_qvi_tree400::HcsnQviTree400ErrorV1;
pub use hcsn_qvi_tree400::HcsnQviTree400ExecutionV1;
pub use hcsn_qvi_tree400::HcsnQviTree400FailureV1;
pub use hcsn_qvi_tree400::HcsnQviTree400PredicateV1;
pub use hcsn_qvi_tree400::HcsnQviTree400V1;
pub use hcsn_qvi_tree400_ledger::HcsnQviTree400CallCountV1;
pub use hcsn_qvi_tree400_ledger::HcsnQviTree400CallLedgerV1;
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
pub use sparse::InhibitoryEdge;
pub use sparse::SparseCheckpoint;
pub use sparse::SparseConfig;
pub use sparse::SparseError;
pub use sparse::SparseSignalReceipt;
pub use sparse::SparseTick;
pub use sparse::sparse_tick;
pub use task_head_native::LoadedTaskHeadV1;
pub use task_head_native::TaskFeatureIdentityV1;
pub use task_head_native::TaskHeadError;
pub use task_head_native::TaskPredictionV1;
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

pub use hcsn_qvi_floor400::HcsnQviFloor400ChallengeV1;
pub use hcsn_qvi_floor400::HcsnQviFloor400ExecutionV1;
pub use hcsn_qvi_floor400::HcsnQviFloor400FailureV1;
pub use hcsn_qvi_floor400::HcsnQviFloor400PendingV1;
pub use hcsn_qvi_floor400::HcsnQviFloor400TransitionV1;
pub use hcsn_qvi_floor400::HcsnQviFloor400V1;
pub use hcsn_qvi_floor400::HcsnQviFloor400VisitV1;
pub use hcsn_qvi_floor400_contract::HCSN_QVI_FLOOR400_BUDGET_V1;
pub use hcsn_qvi_floor400_contract::HCSN_QVI_FLOOR400_MODEL_BYTES_V1;
pub use hcsn_qvi_floor400_contract::HCSN_QVI_FLOOR400_NATIVE_SHA256_V1;
pub use hcsn_qvi_floor400_contract::HCSN_QVI_FLOOR400_PROFILE_V1;
pub use hcsn_qvi_floor400_contract::HCSN_QVI_FLOOR400_REPLY_BYTES_V1;
pub use hcsn_qvi_floor400_contract::HCSN_QVI_FLOOR400_REQUEST_BYTES_V1;
pub use hcsn_qvi_floor400_contract::HcsnQviFloor400ErrorV1;
pub use hcsn_qvi_floor400_contract::HcsnQviFloor400ReplyV1;
pub use hcsn_qvi_floor400_contract::HcsnQviFloor400RequestV1;
pub use hcsn_qvi_floor400_ledger::HcsnQviFloor400CallLedgerV1;
pub use hcsn_qvi_floor400_model::HcsnQviFloor400ModelV1;
