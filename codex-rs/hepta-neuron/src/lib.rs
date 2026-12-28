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

pub use codex_hepta_infer_core::NeuronFeatureObservationV1;
pub use codex_hepta_infer_core::NeuronFeatureReceiptV1;
pub use codex_hepta_infer_core::NeuronFeatureRequestV1;
pub use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
pub use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
pub use codex_hepta_infer_core::durable_control::DurableInferenceControl;

mod barrier_event;
mod cell;
mod cell_action_head;
mod cell_action_head_batch;
mod cell_action_head_batch_types;
mod cell_activation_identity;
mod cell_batch;
mod cell_binding;
mod cell_composite;
mod cell_direct_quarter;
mod cell_edge;
mod cell_edge_objective;
mod cell_edge_selection;
mod cell_edge_selection_types;
mod cell_evidence;
mod cell_generation_types;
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
pub use cell_head_ridge::CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1;
pub use cell_head_ridge::CellHeadDualActionOnlyFitReceiptV1;
pub use cell_head_ridge::CellHeadDualActionOnlyFitV1;
pub use cell_head_ridge::fit_cell_head_action_only_dual_ridge;
mod cell_head;
mod cell_head_artifact;
mod cell_head_box;
mod cell_head_retention;
mod cell_head_ridge;
mod cell_head_ridge_solver;
mod cell_head_source_set_observations;
mod cell_head_training;
mod cell_head_update;
mod cell_inference;
#[cfg(target_os = "linux")]
mod cell_joint_generation;
#[cfg(target_os = "linux")]
mod cell_joint_observed;
#[cfg(target_os = "linux")]
mod cell_joint_process;
#[cfg(target_os = "linux")]
mod cell_joint_protocol;
mod cell_journal;
mod cell_journal_codec;
mod cell_kernel;
mod cell_mem;
mod cell_mem_codec;
mod cell_mem_credit_evaluation;
mod cell_mem_credit_log;
mod cell_mem_credit_materials;
mod cell_mem_credit_parameters;
mod cell_mem_credit_receipts;
mod cell_mem_credit_records;
mod cell_mem_credit_types;
mod cell_mem_credit_wire;
mod cell_mem_exact_loss;
mod cell_mem_native;
mod cell_mem_owner;
mod cell_mem_result;
#[cfg(test)]
#[path = "cell_mem_tests.rs"]
mod cell_mem_tests;
mod cell_owner;
mod cell_population;
mod cell_readout;
mod cell_readout_learner;
mod cell_readout_model;
mod cell_task_cost;
#[cfg(test)]
mod cell_test_support;
mod cell_types;
mod cell_update;
#[cfg(target_os = "linux")]
mod cell_v13_assets;
#[cfg(target_os = "linux")]
mod cell_v13_generation;
#[cfg(target_os = "linux")]
mod cell_v13_process;
#[cfg(target_os = "linux")]
mod cell_v13_protocol;
mod cell_version_trace;
mod continuous_time;
mod deletion;
mod diagonal_ssm_shadow;
mod effect_intent;
mod f32_q24_input;
mod feature_control;
mod gated_sparse_v3;
mod hcsn_native24_compact;
mod hcsn_native24_cyclic;
mod hcsn_native24_polynomial;
mod hcsn_pen_partition;
mod hcsn_pen_phase;
pub mod hcsn_qvi;
mod hcsn_recovery;
pub mod hcsn_rollover;
pub mod hcsn_shadow_readout;
mod hcsn_streaming;
mod hcsn_streaming_cost;
#[cfg(test)]
mod hcsn_streaming_test_support;
mod hcsn_streaming_update;
mod head_charpoly_psd_math;
mod head_charpoly_psd_moments;
mod head_congruence_moments;
mod head_exact_psd_math;
mod head_exact_psd_moments;
mod head_learning_contract;
mod head_psd_moment_sum;
mod head_ridge;
mod head_ridge_fit;
mod head_sdd_moments;
mod inference_control;
mod journal;
mod journal_lock;
mod learned_cell_features;
mod learned_cell_head;
mod low_rank_min_gru_shadow;
mod memory_model;
mod metrics;
mod multimodal_f32_input;
mod multimodal_shared_encoder;
mod multimodal_stem;
mod ndu_stage;
mod perception;
mod perception_encoder;
mod perception_proposal;
mod perception_source;
#[cfg(test)]
mod perception_test_support;
mod plasticity;
mod population_v2;
mod protocol;
mod qualification;
mod runtime;
mod runtime_binding;
mod runtime_shadow_types;
mod runtime_types;
mod shared_encoder;
mod sparse;
mod sparse_memory_hold;
mod task_head_native;
mod temporal_trace;
mod weight_edit;
mod weight_edit_barrier;
mod witness;

pub use barrier_event::BarrierEventErrorV1;
pub use barrier_event::BarrierEventLawV1;
pub use barrier_event::BarrierToleranceV1;
pub use barrier_event::validate_joint_barrier_events_v1;
pub use cell_direct_quarter::CELL_DIRECT_QUARTER_ABI_V1;
pub use cell_direct_quarter::CELL_DIRECT_QUARTER_BYTES_V1;
pub use cell_direct_quarter::CELL_DIRECT_QUARTER_SUCCESS_V1;
pub use cell_direct_quarter::CellDirectQuarterErrorV1;
pub use cell_direct_quarter::CellDirectQuarterNativeReturnV1;
pub use cell_direct_quarter::CellDirectQuarterPortV1;
pub use cell_direct_quarter::CellDirectQuarterReceiptV1;
pub use cell_direct_quarter::CellDirectQuarterRequestV1;
pub use cell_journal::CellMemCreditOwnerV1;
pub use cell_mem_credit_evaluation::CellMemCreditAcceptedPrefixV1;
pub use cell_mem_credit_materials::CellMemCreditMaterialsV1;
pub use cell_mem_credit_receipts::CellMemCreditCandidateV1;
pub use cell_mem_credit_receipts::CellMemCreditConsumptionCountsV1;
pub use cell_mem_credit_receipts::CellMemCreditUsageV1;
pub use cell_mem_credit_receipts::CellMemCreditWriteReceiptV1;
pub use cell_mem_credit_receipts::CellMemReadUseV1;
pub use cell_mem_credit_receipts::CellMemWriteOriginV1;
pub use cell_mem_credit_types::CellMemCreditBudgetV1;
pub use cell_mem_credit_types::CellMemCreditClockV1;
pub use cell_mem_credit_types::CellMemCreditCompletionV1;
pub use cell_mem_credit_types::CellMemCreditLibrariesV1;
pub use cell_mem_credit_types::CellMemCreditOperationV1;
pub use cell_mem_credit_types::CellMemCreditOutcomeSourceV1;
pub use cell_mem_credit_types::CellMemCreditOutcomeV1;
pub use cell_mem_credit_types::CellMemCreditProfileV1;
pub use cell_mem_credit_types::CellMemCreditReadRequestV1;
pub use cell_mem_credit_types::CellMemCreditWindowV1;
pub use cell_mem_exact_loss::CELL_MEM_EXACT_LOSS_ABI_V1;
pub use cell_mem_exact_loss::CELL_MEM_EXACT_LOSS_BYTES_V1;
pub use cell_mem_exact_loss::CELL_MEM_EXACT_LOSS_SUCCESS_V1;
pub use cell_mem_exact_loss::CellMemExactLossErrorV1;
pub use cell_mem_exact_loss::CellMemExactLossNativeReturnV1;
pub use cell_mem_exact_loss::CellMemExactLossPortV1;
pub use cell_mem_exact_loss::CellMemExactLossReceiptV1;
pub use cell_mem_exact_loss::CellMemExactLossRequestV1;
pub use cell_version_trace::CELL_VERSION_TRACE_BYTES_V1;
pub use cell_version_trace::CELL_VERSION_TRACE_STATE_BYTES_V1;
pub use cell_version_trace::CELL_VERSION_TRACE_SUCCESS_V1;
pub use cell_version_trace::CellVersionTraceErrorV1;
pub use cell_version_trace::CellVersionTraceNativeReturnV1;
pub use cell_version_trace::CellVersionTraceOperationV1;
pub use cell_version_trace::CellVersionTracePortV1;
pub use cell_version_trace::CellVersionTraceReceiptV1;
pub use cell_version_trace::CellVersionTraceRequestV1;
pub use cell_version_trace::CellVersionTraceStateV1;
pub use weight_edit_barrier::BarrierEditConstraintV1;
pub use weight_edit_barrier::BarrierEditErrorV1;
pub use weight_edit_barrier::BarrierEventScopeV1;
pub use weight_edit_barrier::BarrierOutputGroupsV1;
pub use weight_edit_barrier::CompiledBarrierEditV1;
pub use weight_edit_barrier::compile_joint_barrier_weight_edit_v1;
pub use weight_edit_barrier::joint_barrier_decoder_digest_v1;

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
pub use cell_composite::CellCompositeBlockV1;
pub use cell_composite::CellCompositeErrorV1;
pub use cell_composite::CellCompositeHeadV1;
pub use cell_composite::CellCompositeOutputV1;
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
pub use cell_generation_types::CellBackendManifestV2;
pub use cell_generation_types::CellEvolutionBindingV2;
pub use cell_generation_types::CellGenerationControlPortV2;
pub use cell_generation_types::CellGenerationDispositionV2;
pub use cell_generation_types::CellGenerationErrorV2;
pub use cell_generation_types::CellGenerationIntentV2;
pub use cell_generation_types::CellGenerationProposalV2;
pub use cell_generation_types::CellGenerationReceiptV2;
pub use cell_generation_types::CellGenerationRequestV2;
pub use cell_generation_types::CellGenerationScopeV2;
pub use cell_generation_types::CellLearningBindingV2;
pub use cell_generation_types::CellOutputChunkV2;
pub use cell_generation_types::CellRuntimeSnapshotV2;
pub use cell_head::CellHeadColumnShardV1;
pub use cell_head::CellHeadError;
pub use cell_head::CellHeadFeatureSliceV1;
pub use cell_head::CellHeadMergeContextV1;
pub use cell_head::CellHeadMergePlanV1;
pub use cell_head::CellHeadOutputV1;
pub use cell_head::CellHeadPartialErrorV1;
pub use cell_head::CellHeadPartialV1;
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
pub use cell_head_box::CellHeadBoxErrorV1;
pub use cell_head_box::CellHeadBoxReportV1;
pub use cell_head_box::CellHeadBoxRowKindV1;
pub use cell_head_box::CellHeadBoxRowV1;
pub use cell_head_box::CellHeadInputBoxV1;
pub use cell_head_box::check_cell_head_input_box_v1;
pub use cell_head_retention::CELL_HEAD_RETENTION_PROFILE_V1;
pub use cell_head_retention::CellHeadRetentionAnchorV1;
pub use cell_head_retention::CellHeadRetentionPlanV1;
pub use cell_head_retention::fit_cell_head_ridge_retained;
pub use cell_head_ridge::CELL_HEAD_ACTION_ONLY_CERTIFICATE_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_ACTION_ONLY_DUAL_DATASET_V1;
pub use cell_head_ridge::CELL_HEAD_ACTION_ONLY_DUAL_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_ACTION_ONLY_RIDGE_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_RIDGE_CERTIFICATE_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_RIDGE_PROFILE_V1;
pub use cell_head_ridge::CELL_HEAD_RIDGE_STATISTICS_PROFILE_V1;
pub use cell_head_ridge::CellHeadActionOnlyCertificateV1;
pub use cell_head_ridge::CellHeadActionOnlyDualBudgetV1;
pub use cell_head_ridge::CellHeadActionOnlyDualCostV1;
pub use cell_head_ridge::CellHeadActionOnlyDualFitV1;
pub use cell_head_ridge::CellHeadActionOnlyDualPlanV1;
pub use cell_head_ridge::CellHeadActionOnlyDualReceiptV1;
pub use cell_head_ridge::CellHeadActionOnlyFitReceiptV1;
pub use cell_head_ridge::CellHeadActionOnlyFitV1;
pub use cell_head_ridge::CellHeadActionOnlySourceSetFitReceiptV1;
pub use cell_head_ridge::CellHeadActionOnlySourceSetFitV1;
pub use cell_head_ridge::CellHeadActionOnlySourceSetV1;
pub use cell_head_ridge::CellHeadActionOnlyStatisticsFitReceiptV1;
pub use cell_head_ridge::CellHeadActionOnlyStatisticsFitV1;
pub use cell_head_ridge::CellHeadActionOnlyStatisticsV1;
pub use cell_head_ridge::CellHeadDualGapThresholdV1;
pub use cell_head_ridge::CellHeadEvaluationV1;
pub use cell_head_ridge::CellHeadFitReceiptV1;
pub use cell_head_ridge::CellHeadFitSampleV1;
pub use cell_head_ridge::CellHeadFitV1;
pub use cell_head_ridge::CellHeadRidgeCertificateV1;
pub use cell_head_ridge::CellHeadRidgeError;
pub use cell_head_ridge::CellHeadRidgeGapUpperBoundV1;
pub use cell_head_ridge::CellHeadRidgePlanV1;
pub use cell_head_ridge::CellHeadRidgeStatisticsV1;
pub use cell_head_ridge::fit_cell_head_action_only_dual;
pub use cell_head_ridge::fit_cell_head_action_only_ridge;
pub use cell_head_ridge::fit_cell_head_ridge;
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
pub use cell_head_training::CellHeadTrainingDualEvidenceV1;
pub use cell_head_training::CellHeadTrainingErrorV1;
pub use cell_head_training::CellHeadTrainingInputsV1;
pub use cell_head_training::CellHeadTrainingJournalV1;
pub use cell_head_training::CellHeadTrainingOwnerBindingV1;
pub use cell_head_training::CellHeadTrainingPermitV1;
pub use cell_head_training::CellHeadTrainingPreviewV1;
pub use cell_head_training::CellHeadTrainingStatusV1;
pub use cell_head_training::CellHeadTrainingUseV1;
pub use cell_head_training::CellTrainingDataJournalV1;
pub use cell_head_training::CellTrainingDataProfileV1;
pub use cell_head_training::budgeted as budgeted_cell_head_training;
pub use cell_head_update::CELL_HEAD_ACTION_ONLY_SOURCE_RETENTION_UPDATE_PROFILE_V1;
pub use cell_head_update::CELL_HEAD_ACTION_ONLY_SOURCE_SET_UPDATE_PROFILE_V1;
pub use cell_head_update::CELL_HEAD_ACTION_ONLY_STATISTICS_UPDATE_PROFILE_V1;
pub use cell_head_update::CellActionHeadTrainingSpecV1;
pub use cell_head_update::CellHeadDualUpdatePlanV1;
pub use cell_head_update::CellHeadRetentionSampleV1;
pub use cell_head_update::CellHeadSourceRetentionGroupV1;
pub use cell_head_update::CellHeadSourceRowObservationV1;
pub use cell_head_update::CellHeadSourceRowsViewV1;
pub use cell_head_update::CellHeadUpdateAttemptReceiptV1;
pub use cell_head_update::CellHeadUpdateDatasetV1;
pub use cell_head_update::CellHeadUpdateLearnerV1;
pub use cell_head_update::CellHeadUpdateObjectiveV1;
pub use cell_head_update::CellHeadUpdatePlanV1;
pub use cell_head_update::DecodedCellHeadSourceRowsV1;
pub use cell_inference::CellInferenceReadbackPortV1;
pub use cell_inference::infer_cell;
pub use cell_inference::infer_cell_with_clock;
pub use cell_inference::recover_cell_inference;
#[cfg(target_os = "linux")]
pub use cell_joint_generation::JointGenerationProcessConfigV1;
#[cfg(target_os = "linux")]
pub use cell_joint_generation::JointGenerationProcessFilesV1;
#[cfg(target_os = "linux")]
pub use cell_joint_generation::JointGenerationProcessWorkerV1;
#[cfg(target_os = "linux")]
pub use cell_joint_observed::JointGenerationCommandV2;
#[cfg(target_os = "linux")]
pub use cell_joint_observed::JointGenerationDeliveryContractV2;
#[cfg(target_os = "linux")]
pub use cell_joint_observed::JointGenerationInputV2;
#[cfg(target_os = "linux")]
pub use cell_joint_protocol::JointGenerationActionV1;
#[cfg(target_os = "linux")]
pub use cell_joint_protocol::JointGenerationCommandV1;
#[cfg(target_os = "linux")]
pub use cell_joint_protocol::JointGenerationInputV1;
#[cfg(target_os = "linux")]
pub use cell_joint_protocol::JointGenerationModalityV1;
#[cfg(target_os = "linux")]
pub use cell_joint_protocol::JointGenerationSamplerV1;
pub use cell_journal::CELL_SPARSE_MEM_QUERY_MAX_BYTES_V1;
pub use cell_journal::CELL_SPARSE_MEM_READSET_MAX_BYTES_V1;
pub use cell_journal::CellHistoricalCheckpointQueryV1;
pub use cell_journal::CellHistoricalCheckpointV1;
pub use cell_journal::CellJournalPartitionV1;
pub use cell_journal::CellJournalPartitionV2;
pub use cell_journal::CellMemCurrentCommitKeyV1;
pub use cell_journal::CellMemWitnessedCheckpointV1;
pub use cell_journal::CellOwnerJournalReadbackV1;
pub use cell_journal::CellOwnerJournalV1;
pub use cell_journal::CellSparseCurrentCommitKeyV1;
pub use cell_journal::CellSparseMemReadSetQueryV1;
pub use cell_journal::CellSparseMemWitnessedReadSetV1;
pub use cell_journal::CellWitnessedCheckpointV1;
pub use cell_journal::CellWitnessedHistoryV1;
pub use cell_journal::PreparedSparseSplitV1;
pub use cell_journal::SparseSplitDescriptorV1;
pub use cell_journal::SparseSplitReceiptV1;
pub use cell_journal::SparseSplitRequestV1;
pub use cell_kernel::CellCheckpointV1;
pub use cell_kernel::CellKernelFrontierV1;
pub use cell_kernel::CellKernelSignalV1;
pub use cell_kernel::CellKernelTickV1;
pub use cell_kernel::CellKernelV1;
pub use cell_mem::CELL_MEM_ABI_V1;
pub use cell_mem::CELL_MEM_PAIR_BYTES_V1;
pub use cell_mem::CellMemActionV1;
pub use cell_mem::CellMemAdmittedV1;
pub use cell_mem::CellMemDefinitionV1;
pub use cell_mem::CellMemPairStateV1;
pub use cell_mem::CellMemPreparedV1;
pub use cell_mem::CellMemProposalV1;
pub use cell_mem::CellMemReceiptV1;
pub use cell_mem::CellMemRegisterV1;
pub use cell_mem::CellMemSnapshotV1;
pub use cell_mem::CellMemStepEntryV1;
pub use cell_mem::CellMemStepInputV1;
pub use cell_mem_credit_parameters::CELL_MEM_CREDIT_HEAD_MAX_BYTES_V1;
pub use cell_mem_credit_parameters::CELL_MEM_CREDIT_SOURCE_MAX_BYTES_V1;
pub use cell_mem_credit_parameters::CellMemCreditCandidateEncoderV1;
pub use cell_mem_credit_parameters::CellMemCreditParameterSourceV1;
pub use cell_mem_credit_parameters::CellMemCreditParameterV1;
pub use cell_mem_native::CellMemNativePortV1;
pub use cell_mem_native::CellMemNativeReturnV1;
pub use cell_mem_native::run_cell_mem;
pub use cell_mem_owner::CellMemJournalPartitionV1;
pub use cell_mem_result::CellMemResultMaterialV1;
pub use cell_mem_result::MAX_CELL_MEM_RESULT_BYTES_V1;
pub use cell_owner::CellPartitionOwnerV1;
pub use cell_population::CellDeferredPreparationV1;
pub use cell_population::CellDispatchTimingV1;
pub use cell_population::CellPendingDispatchV1;
pub use cell_population::CellPopulationRunV1;
pub use cell_population::CellPreparedDispatchV1;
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
pub use cell_task_cost::CellCostAccountingV2;
pub use cell_task_cost::CellCostEntryV2;
pub use cell_task_cost::CellCostMetricsV2;
pub use cell_task_cost::CellCostOutcomeV2;
pub use cell_task_cost::CellCostRecordV2;
pub use cell_task_cost::CellCostStageV2;
pub use cell_task_cost::CellCostTotalV2;
pub use cell_task_cost::CellTaskCostErrorV2;
pub use cell_task_cost::CellTaskCostIdentityV2;
pub use cell_task_cost::CellTaskCostSummaryV2;
pub use cell_task_cost::CellTaskCostV2;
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
#[cfg(target_os = "linux")]
pub use cell_v13_generation::V13GenerationAssetFileV1;
#[cfg(target_os = "linux")]
pub use cell_v13_generation::V13GenerationProcessConfigV1;
#[cfg(target_os = "linux")]
pub use cell_v13_generation::V13GenerationProcessFilesV1;
#[cfg(target_os = "linux")]
pub use cell_v13_generation::V13GenerationProcessWorkerV1;
#[cfg(target_os = "linux")]
pub use cell_v13_protocol::V13LearningClosureV1;
#[cfg(target_os = "linux")]
pub use cell_v13_protocol::V13TaskInputV1;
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
pub use diagonal_ssm_shadow::DiagonalSsmCheckpointV1;
pub use diagonal_ssm_shadow::DiagonalSsmConfigV1;
pub use diagonal_ssm_shadow::DiagonalSsmErrorV1;
pub use diagonal_ssm_shadow::DiagonalSsmReceiptV1;
pub use diagonal_ssm_shadow::diagonal_ssm_tick_v1;
pub use diagonal_ssm_shadow::replay_diagonal_ssm_v1;
pub use effect_intent::DurableNeuronEffectIntentV1;
pub use effect_intent::NeuronEffectIntentErrorV1;
pub use effect_intent::NeuronEffectIntentStatusV1;
pub use f32_q24_input::F32Q24InputError;
pub use f32_q24_input::f32_word_to_q24_v1;
pub use feature_control::ControlledNeuronFeaturePortV1;
pub use feature_control::NeuronFeatureWorkerV1;
pub use gated_sparse_v3::GatedSparseCheckpointV3;
pub use gated_sparse_v3::GatedSparseConfigV3;
pub use gated_sparse_v3::GatedSparseErrorV3;
pub use gated_sparse_v3::GatedSparseSignalReceiptV3;
pub use gated_sparse_v3::TemporalGateV3;
pub use gated_sparse_v3::gated_sparse_tick_v3;
pub use gated_sparse_v3::replay_gated_sparse_v3;
pub use hcsn_native24_compact::HcsnNative24CompactPredictionErrorV1;
pub use hcsn_native24_compact::HcsnNative24CompactProfileV1;
pub use hcsn_native24_compact::HcsnNative24CompactScopeV1;
pub use hcsn_native24_compact::HcsnNative24CompactV1;
pub use hcsn_native24_cyclic::HcsnNative24CellOutputV1;
pub use hcsn_native24_cyclic::HcsnNative24CyclicErrorV1;
pub use hcsn_native24_cyclic::HcsnNative24CyclicOutputV1;
pub use hcsn_native24_cyclic::HcsnNative24CyclicProfileV1;
pub use hcsn_native24_cyclic::HcsnNative24CyclicScopeV1;
pub use hcsn_native24_cyclic::HcsnNative24CyclicV1;
pub use hcsn_native24_polynomial::HcsnNative24PolynomialPredictionErrorV1;
pub use hcsn_native24_polynomial::HcsnNative24PolynomialProfileV1;
pub use hcsn_native24_polynomial::HcsnNative24PolynomialScopeV1;
pub use hcsn_native24_polynomial::HcsnNative24PolynomialV1;
pub use hcsn_pen_partition::HcsnPenParameterPartitionV1;
pub use hcsn_pen_partition::HcsnPenPartitionErrorV1;
pub use hcsn_pen_partition::HcsnPenPartitionFetchErrorV1;
pub use hcsn_pen_partition::assemble_hcsn_pen_phase_v1;
pub use hcsn_pen_phase::HcsnPenPhaseErrorV1;
pub use hcsn_pen_phase::HcsnPenPhaseFileErrorV1;
pub use hcsn_pen_phase::HcsnPenPhaseV1;
pub use hcsn_pen_phase::HcsnPenPredictionV1;
pub use hcsn_recovery::HcsnOptimizerStateV2;
pub use hcsn_recovery::HcsnRecoveryBindingV2;
pub use hcsn_recovery::HcsnRecoveryContextV2;
pub use hcsn_recovery::HcsnRecoveryErrorV2;
pub use hcsn_recovery::HcsnResearchStateCodecV2;
pub use hcsn_recovery::HcsnResearchStateV2;
pub use hcsn_recovery::HcsnRestoredResearchStateV2;
pub use hcsn_recovery::restore_hcsn_research_state_v2;
pub use hcsn_streaming::HcsnStreamingCodecV1;
pub use hcsn_streaming::HcsnStreamingStateV1;
pub use hcsn_streaming_cost::HcsnStreamingCostV1;
pub use hcsn_streaming_update::HcsnStreamingUpdateAdmissionV1;
pub use hcsn_streaming_update::HcsnStreamingUpdatePortV1;
pub use hcsn_streaming_update::hcsn_streaming_request_digest_v1;
pub use head_charpoly_psd_math::HeadCharpolyPsdMathErrorV1;
pub use head_charpoly_psd_moments::HeadCharpolyPsdMomentsErrorV1;
pub use head_charpoly_psd_moments::HeadCharpolyPsdMomentsV1;
pub use head_congruence_moments::HeadCongruenceMomentsErrorV1;
pub use head_congruence_moments::HeadCongruenceMomentsV1;
pub use head_exact_psd_math::HeadExactPsdMathErrorV1;
pub use head_exact_psd_math::HeadPsdIntegerSignV1;
pub use head_exact_psd_math::HeadPsdIntegerV1;
pub use head_exact_psd_moments::HeadExactPsdMomentsErrorV1;
pub use head_exact_psd_moments::HeadExactPsdMomentsV1;
pub use head_learning_contract::HeadLearningContractV1;
pub use head_learning_contract::HeadLearningErrorV1;
pub use head_learning_contract::HeadStatisticsV1;
pub use head_learning_contract::HeadTrainingRowV1;
pub use head_psd_moment_sum::HeadPsdMomentSourceV1;
pub use head_psd_moment_sum::HeadPsdMomentSumErrorV1;
pub use head_psd_moment_sum::HeadPsdMomentSumV1;
pub use head_ridge::HeadRidgeConfigV1;
pub use head_ridge::HeadRidgeErrorV1;
pub use head_ridge::HeadRidgeSolutionV1;
pub use head_ridge::compile_head_charpoly_psd_ridge_v1;
pub use head_ridge::compile_head_congruence_ridge_v1;
pub use head_ridge::compile_head_exact_psd_ridge_v1;
pub use head_ridge::compile_head_psd_sum_ridge_v1;
pub use head_ridge::compile_head_ridge_v1;
pub use head_ridge::compile_head_sdd_ridge_v1;
pub use head_ridge::head_ridge_objective_digest_v1;
pub use head_ridge::head_ridge_prior_digest_v1;
pub use head_ridge_fit::HeadRidgeFitV1;
pub use head_ridge_fit::fit_cell_head_ridge_v1;
pub use head_ridge_fit::ridge_objective_digest_v1;
pub use head_ridge_fit::ridge_prior_digest_v1;
pub use head_sdd_moments::HeadSddMomentsErrorV1;
pub use head_sdd_moments::HeadSddMomentsV1;
pub use inference_control::InferenceControlModelPort;
pub use inference_control::NeuronInferenceControlPort;
pub use journal::JournalAnchor;
pub use journal::JournalError;
pub use journal::JournalScope;
pub use journal::SparseJournal;
pub use learned_cell_features::LearnedFeatureError770V1;
pub use learned_cell_features::LearnedFeaturePins770V1;
pub use learned_cell_features::SharedLearnedFeatures770V1;
pub use learned_cell_head::LearnedCellCalibration770V1;
pub use learned_cell_head::LearnedCellExecutionMode770V1;
pub use learned_cell_head::LearnedCellHead770V1;
pub use learned_cell_head::LearnedCellLogits770V1;
pub use learned_cell_head::LearnedHeadError770V1;
pub use learned_cell_head::LearnedHeadMode770V1;
pub use learned_cell_head::LearnedHeadPins770V1;
pub use low_rank_min_gru_shadow::LowRankMinGruCheckpointV1;
pub use low_rank_min_gru_shadow::LowRankMinGruConfigV1;
pub use low_rank_min_gru_shadow::LowRankMinGruErrorV1;
pub use low_rank_min_gru_shadow::LowRankMinGruReceiptV1;
pub use low_rank_min_gru_shadow::low_rank_min_gru_tick_v1;
pub use low_rank_min_gru_shadow::replay_low_rank_min_gru_v1;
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
pub use ndu_stage::NeuronNduStageBindingV1;
pub use ndu_stage::NeuronStageBindingErrorV1;
pub use ndu_stage::bind_ndu_snapshot_stage_v1;
pub use perception::PerceptionEncoderBindingV1;
pub use perception::PerceptionLatentV1;
pub use perception::PerceptionObservationV1;
pub use perception::PerceptionRepresentationV1;
pub use perception_encoder::PerceptionCellEncoderV1;
pub use perception_proposal::PerceptionObservationProposalV1;
pub use perception_proposal::PerceptionObservationTargetV1;
pub use perception_proposal::PerceptionProposalAssessmentV1;
pub use perception_proposal::PerceptionProposalDispositionV1;
pub use perception_proposal::PerceptionProposalErrorV1;
pub use perception_proposal::PerceptionProposalPolicyV1;
pub use perception_source::PerceptionActorSourceV1;
pub use perception_source::PerceptionCoordinatesV1;
pub use perception_source::PerceptionErrorV1;
pub use perception_source::PerceptionEvidenceV1;
pub use perception_source::PerceptionSourceLayoutV1;
pub use perception_source::PerceptionSourcePinV1;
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
pub use runtime::NeuronDurableTickAdmissionV1;
pub use runtime::NeuronRuntime;
pub use runtime::NeuronShadowRuntimeV1;
pub use runtime::PreparedNeuronTickV1;
pub use runtime::neuron_tick_final_use_binding_v1;
pub use runtime_binding::NeuronRuntimeBindingErrorV2;
pub use runtime_binding::NeuronRuntimeBindingV2;
pub use runtime_shadow_types::NeuronShadowConfigV1;
pub use runtime_shadow_types::NeuronShadowOutputV1;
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
#[cfg(target_os = "linux")]
pub use witness::observe_original_file_anchor_v1;

// Pure state split planning is independent of worker and journal ownership.
mod cell_split;
mod cell_state_migration;
pub use cell_split::CellStateSplitChildV1;
pub use cell_split::CellStateSplitChildV1 as NeuronCellStateSplitChildV1;
pub use cell_split::CellStateSplitError;
pub use cell_split::CellStateSplitPlanV1;
pub use cell_split::CellStateSplitPlanV1 as NeuronCellStateSplitPlanV1;
pub use cell_split::MAX_CELL_SPLIT_CHILDREN_V1;
pub use cell_split::canonical_partition_digest_v1;
pub use cell_state_migration::CellStateBatchReceiptV1;
pub use cell_state_migration::CellStateCasReceiptV1;
pub use cell_state_migration::CellStateMigrationErrorV1;
pub use cell_state_migration::CellStateMigrationPhaseV1;
pub use cell_state_migration::CellStateMigrationReceiptV1;
pub use cell_state_migration::CellStateMigrationV1;
pub use cell_state_migration::encode_cell_state_v1;

#[cfg(test)]
#[path = "cell_state_migration_tests.rs"]
mod cell_state_migration_tests;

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

mod shadow_candidates;
pub use shadow_candidates::ShadowCellCandidateErrorV1;
pub use shadow_candidates::ShadowCellCandidateKindV1;
pub use shadow_candidates::ShadowCellCandidatePayloadsV1;
pub use shadow_candidates::ShadowCellCandidateSetV1;
pub use shadow_candidates::ShadowCellCandidateV1;
pub use shadow_candidates::propose_shadow_cell_candidates_v1;

mod cell_generation_control;
mod cell_generation_current;
mod cell_generation_journal;
mod cell_generation_observation;
mod cell_generation_state;

pub use cell_generation_control::CellGenerationWorkerV2;
pub use cell_generation_control::ControlledCellGenerationConfigV2;
pub use cell_generation_control::ControlledCellGenerationPortV2;
pub use cell_generation_current::CellGenerationCurrentV1;
pub use cell_generation_current::CellGenerationOpenModeV1;
pub use cell_generation_current::CellGenerationOwnerBindingV1;
pub use cell_generation_current::CellGenerationPreparedCheckpointV1;
pub use cell_generation_journal::CellGenerationExpectedContextV1;
#[cfg(target_os = "linux")]
pub use cell_generation_journal::CellGenerationJournalObservedV1;
#[cfg(target_os = "linux")]
pub use cell_generation_journal::CellGenerationJournalObserverV1;
pub use cell_generation_journal::CellGenerationJournalV2;
#[cfg(target_os = "linux")]
pub use cell_generation_journal::CellGenerationObserverConfigV1;
#[cfg(target_os = "linux")]
pub use cell_generation_journal::CellGenerationUnpublishedObserverV1;
pub use cell_generation_observation::CellGenerationObservationV1;
pub use cell_generation_state::CellGenerationConfigV2;
#[cfg(target_os = "linux")]
pub use cell_journal::CellOriginalJournalFilesV1;
#[cfg(target_os = "linux")]
pub use cell_journal::CellOriginalJournalObservationV1;
#[cfg(target_os = "linux")]
pub use cell_journal::observe_original_guarded_cell_v1;

mod local_checkpoint_binding;

mod terminal_store;

mod trained_cell_v5;

pub use local_checkpoint_binding::NeuronLocalCheckpointBindingV1;
pub use runtime::NeuronShadowRuntime;
pub use terminal_store::NeuronTerminalStoreErrorV1;
pub use trained_cell_v5::MAX_TRAINED_CELL_BYTES_V5;
pub use trained_cell_v5::MAX_TRAINED_CELLS_V5;
pub use trained_cell_v5::TRAINED_CELL_CLASSES_V5;
pub use trained_cell_v5::TRAINED_CELL_ENCODER_WIDTH_V5;
pub use trained_cell_v5::TRAINED_CELL_WIDTH_V5;
pub use trained_cell_v5::TrainedCellBundleV5;
pub use trained_cell_v5::TrainedCellErrorV5;
pub use trained_cell_v5::TrainedCellHeadV5;
pub use trained_cell_v5::TrainedCellInputBindingV5;
pub use trained_cell_v5::TrainedCellModeV5;
pub use trained_cell_v5::TrainedCellOutputV5;
pub use trained_cell_v5::trained_cell_compatibility_digest_v5;
pub use trained_cell_v5::trained_cell_normalization_digest_v5;

#[cfg(all(test, unix))]
#[path = "cell_state_migration_positive_tests.rs"]
mod cell_state_migration_positive_tests;
