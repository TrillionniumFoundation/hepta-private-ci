//! One-process-per-workspace Hepta agent host.
//!
//! `agentd` binds exactly one fleet `AgentId`, embeds the existing Codex App
//! Server execution path, and exposes a small local lifecycle/control socket.
//! It does not implement a second runtime kernel or a fleet-wide message bus.

// Reuse the existing durable integration fixtures in internal owner-boundary tests.
#[cfg(test)]
extern crate self as codex_hepta_agentd;

mod app_runtime;
mod authbus_checkpoint;
mod authbus_dispatch;
mod authbus_ingress;
mod authbus_trust;
mod automation;
mod automation_effect_host;
mod automation_recovery;
mod bounded_execution_measurements;
mod bounded_execution_membership;
mod bounded_execution_policy;
mod bounded_execution_readiness;
mod bounded_execution_reports;
mod browser_servo;
mod cell_head_artifact_publication;
mod cell_head_memory_source;
mod cell_head_model_update_lease;
mod cell_head_source_set_model_update_lease;
mod cell_learning_cold_start;
mod cell_learning_dataset;
mod cell_learning_runtime;
#[cfg(unix)]
mod cell_learning_training;
mod cell_semantic_binding;
mod cell_semantic_example;
mod cell_semantic_number;
#[cfg(unix)]
mod cell_semantic_process;
#[cfg(unix)]
mod cell_semantic_provider;
#[cfg(unix)]
mod cell_semantic_research;
mod cell_semantic_source;
mod cell_semantic_wire;
mod policy_eligible_tool_exposure_v2;
pub use policy_eligible_tool_exposure_v2::{PolicyEligibleToolExposureV2, PolicyToolContextV2,
    PolicyToolObservationV2, PolicyToolOperationV2, PolicyToolResolutionV2,
    PolicyToolStageReadEvidenceV2, PolicyToolStageReadFactV2, PolicyToolStageReadInputsV2};
mod frozen_software_feature_basis;
mod frozen_software_feature_source;
#[cfg(unix)]
mod frozen_software_feature_process;
#[cfg(unix)]
mod research_frozen_features_entry;
#[cfg(unix)]
mod research_frozen_program_entry;
#[cfg(unix)]
mod research_fresh_readout_entry;
#[cfg(unix)]
mod research_continued_readout_entry;
mod authored_goal_error_root;
pub use frozen_software_feature_basis::FrozenSoftwareFeatureBasisV1;
pub use frozen_software_feature_source::{FrozenSoftwareFeaturesV1,FrozenSoftwareActivationV1};
#[cfg(unix)]
pub use frozen_software_feature_process::{FrozenSoftwareFeatureProcessV1,FrozenSoftwareFeatureProcessConfigV1,FrozenFeatureDeviceV1};
#[cfg(unix)]
pub use research_frozen_features_entry::{ResearchFeatureCaptureModeV1,ResearchFrozenFeatureCaptureV1,capture_research_frozen_features_v1};
#[cfg(unix)]
pub use research_frozen_program_entry::{ResearchReadoutMemoryModeV1,ResearchFrozenProgramTaskV1,ResearchFrozenProgramResultV1,ResearchReadoutShadowPlanV1,execute_research_frozen_program_v1,execute_research_frozen_program_shadow_v1};
#[cfg(unix)]
pub use research_frozen_program_entry::{ResearchReadoutSourceSessionPlanV2,execute_research_frozen_program_session_shadow_v2};
#[cfg(target_os="linux")]
pub use research_learning_namespace::{ResearchReadoutSessionPredecessorV1,ResearchLearnedDecisionPlanV1,ResearchLearnedProgramResultV1,execute_research_learned_program_v1};
#[cfg(unix)]
pub use research_fresh_readout_entry::{ResearchOriginalReceptionReferenceV1,ResearchFreshReadoutTaskV1,ResearchFreshReadoutResultV1,train_research_fresh_readout_v1,train_publish_research_fresh_readout_v1,recover_research_fresh_readout_v1};
#[cfg(unix)]
pub use research_continued_readout_entry::{ResearchContinuedReadoutParentV2,ResearchContinuedReadoutTaskV2,ResearchContinuedReadoutResultV2,continue_publish_research_readout_v2};
pub use authored_goal_error_root::{AuthoredGoalErrorRootV1,AuthoredGoalErrorRootPinsV1,AUTHORED_GOAL_ERROR_ROOT_PROFILE_V1};
pub mod cell_split_owner;
mod client;
mod cognitive_context;
mod cognitive_ranker;
mod cognitive_retrieval_context;
mod cognitive_retrieval_learning;
mod config;
mod control;
mod cross_owner_terminal;
mod cross_owner_terminal_relation;
mod error;
mod event_buffer;
mod evidence_frontier;
mod evidence_host;
mod evidence_trust;
mod hcsn_pen_model;
mod intelligence_ingress;
mod intelligence_product;
mod intuition_policy;
mod intuition_policy_service;
mod intuition_policy_serving;
mod lane_b_runtime;
mod neuron_runtime;
#[cfg(feature = "frozen-credit-preview")]
mod objective_frozen_credit;
mod objective_input_replay;
mod objective_runtime;
#[cfg(unix)]
mod observed_goal_error;
mod plasticity_anchor_journal;
mod plasticity_host;
mod plasticity_learning_producer;
mod plasticity_owner_evidence;
mod plasticity_process_bootstrap;
mod plasticity_runtime;
mod predecision_input;
mod production_writer_host;
mod prompt_runtime;
mod prospective_behavior;
mod qualification_writer;
#[cfg(unix)]
mod registered_execution_basis;
pub use observed_goal_error::ProspectiveGoalErrorPoliciesV1;
#[cfg(unix)]
mod event_memory_completed;
#[cfg(unix)]
mod event_memory_process;
#[cfg(unix)]
mod learning_process_profile;
#[cfg(unix)]
mod policy_tool_state_process;
#[cfg(unix)]
mod policy_tool_state_codec;
#[cfg(unix)]
mod policy_tool_state_request;
#[cfg(unix)]
mod policy_tool_state_completed;
#[cfg(unix)]
mod policy_tool_state_history;
#[cfg(unix)]
mod learning_model_dispatch;
#[cfg(unix)]
mod policy_tool_state_update;
#[cfg(unix)]
mod authored_tool_state_root;
#[cfg(unix)]
mod policy_tool_artifact_lineage;
#[cfg(unix)]
mod event_memory_process_recovery;
#[cfg(unix)]
mod event_memory_process_source;
mod external_finite_observation;
#[cfg(unix)]
mod registered_outcome_origin;
#[cfg(unix)]
mod registered_software_action;
#[cfg(unix)]
mod registered_software_outcome;
#[cfg(unix)]
mod registered_software_process;
#[cfg(unix)]
mod registered_software_result;
#[cfg(unix)]
mod registered_verification_controller;
#[cfg(unix)]
mod registered_verification_plan;
#[cfg(unix)]
mod registered_verification_perception;
#[cfg(unix)]
mod registered_fixed_decision;
mod reserved_terminal_source_binding;
mod runtime;
mod runtime_tasks;
mod shared_terminal_cell;
mod shared_terminal_clock;
mod shared_terminal_publication;
mod shared_terminal_runtime;
mod shared_terminal_source_binding;
mod source_memory_artifact;
mod source_memory_observation;
mod source_memory_raw;
mod state;
pub use cell_head_artifact_publication::CELL_HEAD_PUBLICATION_PROFILE_V1;
pub use cell_head_artifact_publication::CellHeadPublicationErrorV1;
pub use cell_head_artifact_publication::CellHeadPublicationPinsV1;
pub use cell_head_artifact_publication::CellHeadPublicationSourceV1;
pub use cell_head_artifact_publication::CellHeadPublishedShadowV1;
pub use cell_head_artifact_publication::CellHeadShadowAdmissionV1;
pub use cell_head_artifact_publication::CellHeadShadowAttemptV1;
pub use cell_head_artifact_publication::CompletedCellHeadPublicationV1;
pub use cell_head_artifact_publication::PublishedCellHeadArtifactV1;
pub use cell_head_memory_source::CellHeadMemoryPayloadGroupV1;
pub use cell_head_memory_source::CellHeadMemoryReplayEntryV1;
pub use cell_head_memory_source::CellHeadMemoryReplayTargetV1;
pub use cell_head_memory_source::CellHeadMemorySourceAuthorizationV1;
pub use cell_head_memory_source::CellHeadReservedMemoryGroupV1;
pub use cell_head_memory_source::CellHeadReservedMemoryOwnerErrorV1;
pub use cell_head_memory_source::CellHeadReservedMemoryOwnerGroupV1;
pub use cell_head_memory_source::CellHeadReservedMemoryOwnerRequestV1;
pub use cell_head_memory_source::CellHeadReservedMemoryRequestV1;
pub use cell_head_memory_source::with_cell_head_memory_replay_v1;
pub use cell_head_memory_source::with_cell_head_reserved_memory_replay_v1;
pub use cell_head_memory_source::with_policy_owned_cell_head_reserved_memory_replay_v1;
pub use cell_head_model_update_lease::CellHeadModelUpdateLeaseV1;
pub use cell_head_model_update_lease::cell_head_model_update_binding_v1;
pub use cell_head_source_set_model_update_lease::CellHeadSourceSetModelUpdateLeaseV1;
pub use cell_head_source_set_model_update_lease::cell_head_source_set_model_update_binding_v1;
pub use cell_learning_cold_start::CELL_HEAD_COLD_SCORER_CONTRACT_V1;
pub use cell_learning_cold_start::CellHeadColdAdmissionV1;
pub use cell_learning_cold_start::CellHeadColdAttemptV1;
pub use cell_learning_cold_start::CellHeadColdStartAuthorityV1;
pub use cell_learning_cold_start::CellHeadColdStartPolicyV1;
pub use cell_learning_cold_start::CellHeadColdStartResultV1;
pub use cell_learning_cold_start::CellHeadScoredPolicyInputV1;
pub use cell_learning_cold_start::cell_head_cold_start_binding_v1;
pub use cell_learning_dataset::AgentdCellLearningDatasetV1;
pub use cell_learning_dataset::CellLearningDatasetErrorV1;
pub use cell_learning_runtime::AgentdCellLearningObservationOwnerV1;
pub use cell_learning_runtime::AgentdCellLearningObservationV1;
pub use cell_learning_runtime::CellLearningObservationCapacityV1;
pub use cell_learning_runtime::CellLearningSampleUseV1;
#[cfg(unix)]
pub use cell_learning_training::CellLearningCandidateRouteV1;
#[cfg(unix)]
pub use cell_learning_training::CellLearningRuntimeOwnersV1;
#[cfg(unix)]
pub use cell_learning_training::CellLearningTargetV1;
#[cfg(unix)]
pub use cell_learning_training::CellLearningTrainingAttemptV1;
#[cfg(unix)]
pub use cell_learning_training::CellLearningTrainingExecutionV1;
#[cfg(unix)]
pub use cell_learning_training::CellLearningTrainingResultV1;
#[cfg(unix)]
pub use cell_learning_training::train_agentd_cell_observations_v1;
pub use cell_semantic_example::AgentdSemanticCellLearningExampleV1;
#[cfg(unix)]
pub use cell_semantic_process::SoftwarePredictionProcessConfigV1;
#[cfg(unix)]
pub use cell_semantic_process::SoftwarePredictionProcessV1;
#[cfg(unix)]
pub use cell_semantic_provider::RegisteredSoftwareInvocationProviderV1;
#[cfg(unix)]
pub use cell_semantic_provider::RegisteredSoftwareInvocationTaskV1;
#[cfg(unix)]
pub use cell_semantic_provider::SoftwareOwnerComposerV1;
#[cfg(unix)]
pub use cell_semantic_research::SoftwareGoalErrorResearchSidecarV1;
pub use cell_semantic_source::SemanticActivationV1;
pub use cell_semantic_source::SemanticInferenceCostV1;
pub use cell_semantic_source::SoftwarePredictionObservationV1;
pub use cell_semantic_wire::SemanticEncoderIdentityV1;
pub use cell_semantic_wire::SemanticPredictionResultV1;
pub use cell_semantic_wire::SoftwareInferenceRequestV1;
pub use cell_semantic_wire::SoftwarePublicCandidateV1;
pub use cell_semantic_wire::SoftwarePublicViewV1;
pub use cross_owner_terminal::CrossOwnerTerminalPreviewV1;
pub use cross_owner_terminal::CrossOwnerTerminalRecipientPolicyV1;
pub use cross_owner_terminal::CrossOwnerTerminalReuseRequestV1;
pub use cross_owner_terminal::PreparedCrossOwnerTerminalReuseV1;
pub use cross_owner_terminal_relation::CrossOwnerTerminalReuseBindingV1;
pub use cross_owner_terminal_relation::CrossOwnerTerminalReuseErrorV1;
pub use cross_owner_terminal_relation::SignedCrossOwnerTerminalReuseV1;
pub use cross_owner_terminal_relation::cross_owner_terminal_reuse_payload_v1;
#[cfg(unix)]
pub use event_memory_process_source::EventMemoryProcessConfigV1;
pub use external_finite_observation::ExternalFiniteObservationPinsV1;
pub use external_finite_observation::ExternalFiniteObservationV1;
pub use external_finite_observation::ExternalFiniteSuiteResultV1;
pub use hcsn_pen_model::HcsnPenModelErrorV1;
pub use hcsn_pen_model::HcsnPenModelPredictionV1;
pub use hcsn_pen_model::HcsnPenPhaseProfileV1;
pub use hcsn_pen_model::PublishedHcsnPenPhaseModelV1;
#[cfg(unix)]
pub use observed_goal_error::OBSERVED_GOAL_ERROR_ARTIFACT_PROFILE_V1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorCandidateV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorDatasetV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorEvaluatorV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorFeedbackConfigV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorFeedbackConsumerV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorFeedbackReceiptV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorFitMeasurementsV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorModelV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorPublicationPinsV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorPublicationV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorReplayV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorShadowAuthorityV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorShadowV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorSourceOwnerV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorSourceReferenceV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorTrainingAttemptV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorTrainingExecutionV1;
#[cfg(unix)]
pub use observed_goal_error::ObservedGoalErrorUpdatePlanV1;
#[cfg(unix)]
pub use observed_goal_error::observed_goal_error_artifact_bytes_v1;
#[cfg(unix)]
pub use observed_goal_error::observed_goal_error_imported_parent_manifest_v1;
#[cfg(unix)]
pub use observed_goal_error::observed_goal_error_parameter_scope_v1;
#[cfg(unix)]
pub use observed_goal_error::observed_goal_error_shadow_binding_v1;
#[cfg(unix)]
pub use observed_goal_error::recover_observed_goal_error_candidate_v1;
#[cfg(unix)]
pub use observed_goal_error::score_cold_observed_goal_error_v1;
#[cfg(unix)]
pub use observed_goal_error::train_observed_program_goal_error_v1;
pub use shared_terminal_cell::AgentdSharedReplayHostV1;
pub use shared_terminal_cell::PublishedSharedTerminalCandidateV1;
pub use shared_terminal_cell::PublishedSharedTerminalModelV1;
pub use shared_terminal_cell::SharedTerminalCandidateV1;
pub use shared_terminal_cell::SharedTerminalCellError;
pub use shared_terminal_cell::SharedTerminalModelV1;
pub use shared_terminal_publication::SharedTerminalPublicationErrorV1;
pub use shared_terminal_runtime::NativeTerminalAppendIntentV1;
pub use shared_terminal_runtime::NativeTerminalBoundaryV1;
pub use shared_terminal_runtime::NativeTerminalCaptureAcknowledgementV1;
pub use shared_terminal_runtime::NativeTerminalCaptureAttemptV1;
pub use shared_terminal_runtime::NativeTerminalCaptureBindingV1;
pub use shared_terminal_runtime::NativeTerminalDecisionV1;
pub use shared_terminal_runtime::NativeTerminalObservationV1;
pub use shared_terminal_runtime::NativeTerminalPhysicalStatusV1;
pub use shared_terminal_runtime::NativeTerminalRunBindingV1;
pub use shared_terminal_runtime::NativeTerminalSignedOutcomeWireV1;
pub use shared_terminal_runtime::PreparedNativeTerminalCaptureV1;
pub use shared_terminal_runtime::SharedTerminalRuntimeBootstrapV1;
pub use shared_terminal_runtime::SharedTerminalRuntimeErrorV1;
pub use shared_terminal_runtime::SharedTerminalRuntimeHandleV1;
pub use shared_terminal_runtime::SharedTerminalRuntimeModelV1;
pub use shared_terminal_runtime::SharedTerminalRuntimeRecoveryV1;
pub use shared_terminal_runtime::SharedTerminalRuntimeReplyV1;
pub use shared_terminal_runtime::SharedTerminalRuntimeRequestV1;
pub use shared_terminal_runtime::SignedNativeTerminalOutcomeV1;
pub use shared_terminal_runtime::decode_native_terminal_capture_payload_v1;
pub use shared_terminal_runtime::native_terminal_capture_payload_v1;
pub use shared_terminal_runtime::native_terminal_outcome_relation_payload_v1;
pub use source_memory_artifact::SourceMemoryArtifactPinsV1;
pub use source_memory_artifact::SourceMemoryArtifactV1;
pub use source_memory_observation::SourceMemoryInferenceCostV1;
pub use source_memory_observation::SourceMemoryObservationV1;
#[doc(hidden)]
pub mod test_support;
mod topology_plasticity_host;

pub use authbus_ingress::authbus_text_claims;
pub use bounded_execution_policy::SelectedSoftwareCandidateV1;
pub use bounded_execution_policy::SelectedSoftwarePolicyInputV1;
pub use bounded_execution_policy::SoftwareCandidateCalibrationV1;
pub use bounded_execution_readiness::AgentdEvaluationPurposeV1;
pub use bounded_execution_readiness::BoundedExecutionUseBindingV1;
pub use bounded_execution_readiness::BoundedExecutionUseContextV1;
pub use bounded_execution_readiness::SignedBoundedExecutionReadinessV1;
pub use bounded_execution_reports::BoundedExecutionOriginalReportsV1;
pub use bounded_execution_reports::BoundedExecutionQualificationV1;
pub use bounded_execution_reports::BoundedExecutionReportPinsV1;
pub use bounded_execution_reports::SelectedSoftwareOriginalReportsV1;
pub use bounded_execution_reports::SelectedSoftwareSelectorV1;
pub use browser_servo::BrowserFinalUseInvocation;
pub use browser_servo::BrowserServoCall;
pub use browser_servo::BrowserServoError;
pub use browser_servo::BrowserServoMethod;
pub use browser_servo::BrowserServoPort;
pub use browser_servo::BrowserServoProcessConfig;
pub use browser_servo::BrowserServoTransport;
pub use browser_servo::ChildBrowserTransport;
pub use client::AgentdClient;
pub use codex_hepta_agent_protocol::AGENTD_CAPABILITY_AUTOMATION_CALENDAR_V2;
pub use codex_hepta_agent_protocol::AGENTD_CAPABILITY_AUTOMATION_EXTERNAL_EFFECT;
pub use codex_hepta_agent_protocol::AGENTD_CAPABILITY_CANONICAL_INTELLIGENCE_V1;
pub use codex_hepta_agent_protocol::AGENTD_CONTROL_OVERLOAD_FRAME;
pub use codex_hepta_agent_protocol::AGENTD_CONTROL_SCHEMA_VERSION;
pub use codex_hepta_agent_protocol::AGENTD_OVERLOAD_RETRY_AFTER_MS;
pub use codex_hepta_agent_protocol::AGENTD_RUN_LIFECYCLE_CAPABILITY_ID;
pub use codex_hepta_agent_protocol::AGENTD_RUN_LIFECYCLE_CAPABILITY_MAJOR;
pub use codex_hepta_agent_protocol::AGENTD_RUN_LIFECYCLE_CAPABILITY_MINOR;
pub use codex_hepta_agent_protocol::AgentCancellationDisposition;
pub use codex_hepta_agent_protocol::AgentContextAttachment;
pub use codex_hepta_agent_protocol::AgentRunCancellation;
pub use codex_hepta_agent_protocol::AgentRunPhase;
pub use codex_hepta_agent_protocol::AgentRunReceipt;
pub use codex_hepta_agent_protocol::AgentRunSnapshot;
pub use codex_hepta_agent_protocol::AgentdCapability;
pub use codex_hepta_agent_protocol::AgentdCapabilitySet;
pub use codex_hepta_agent_protocol::AgentdEvent;
pub use codex_hepta_agent_protocol::AgentdEventKind;
pub use codex_hepta_agent_protocol::AgentdMethod;
pub use codex_hepta_agent_protocol::AgentdPayload;
pub use codex_hepta_agent_protocol::AgentdRequest;
pub use codex_hepta_agent_protocol::AgentdResponse;
pub use codex_hepta_agent_protocol::AuthBusObjectiveBody;
pub use codex_hepta_agent_protocol::AuthBusObjectiveIngress;
pub use codex_hepta_agent_protocol::AuthBusTextBody;
pub use codex_hepta_agent_protocol::AuthBusTextIngress;
pub use codex_hepta_agent_protocol::AuthBusTextState;
pub use codex_hepta_agent_protocol::AuthBusTextStatus;
pub use codex_hepta_agent_protocol::AutomationEffectObservation;
pub use codex_hepta_agent_protocol::AutomationEffectReconcileSnapshot;
pub use codex_hepta_agent_protocol::AutomationEffectReconcileState;
pub use codex_hepta_agent_protocol::AutomationEffectSnapshot;
pub use codex_hepta_agent_protocol::COGNITIVE_CONTEXT_REVALIDATION_CAPABILITY;
pub use codex_hepta_agent_protocol::CognitiveContextItem;
pub use codex_hepta_agent_protocol::CognitiveContextPlan;
pub use codex_hepta_agent_protocol::CognitiveContextRevalidation;
pub use codex_hepta_agent_protocol::CognitiveContextSnapshot;
pub use codex_hepta_agent_protocol::EventBatch;
pub use codex_hepta_agent_protocol::HealthSnapshot;
pub use codex_hepta_agent_protocol::KernelEvidenceAppendIngress;
pub use codex_hepta_agent_protocol::KernelEvidenceCandidateV1;
pub use codex_hepta_agent_protocol::KernelEvidenceQueryV1;
pub use codex_hepta_agent_protocol::KernelEvidenceResult;
pub use codex_hepta_agent_protocol::KernelEvidenceVerifyV1;
pub use codex_hepta_agent_protocol::LifecycleSnapshot;
pub use codex_hepta_agent_protocol::MAX_AUTOMATION_EFFECT_WIRE_BYTES;
pub use codex_hepta_agent_protocol::MAX_COGNITIVE_CONTEXT_BYTES;
pub use codex_hepta_agent_protocol::MAX_CONTROL_FRAME_BYTES;
pub use codex_hepta_agent_protocol::MAX_EVENT_BATCH;
pub use codex_hepta_agent_protocol::MAX_FEDERATION_CONTROL_LIST;
pub use codex_hepta_agent_protocol::MemoryFederationCapabilityId;
pub use codex_hepta_agent_protocol::MemoryFederationCapabilitySnapshot;
pub use codex_hepta_agent_protocol::MemoryFederationCapabilityState;
pub use codex_hepta_agent_protocol::MemoryFederationScopeKind;
pub use codex_hepta_agent_protocol::ObjectiveRunAdmission;
pub use codex_hepta_agent_protocol::ObjectiveStartOutcome;
pub use codex_hepta_agent_protocol::ReadinessSnapshot;
pub use codex_hepta_agent_protocol::SessionIngress;
pub use codex_hepta_agent_protocol::SessionTransport;
pub use codex_hepta_automation::AutomationCalendarScheduleV2;
pub use codex_hepta_automation::AutomationDstGapPolicy;
pub use codex_hepta_automation::AutomationDstOverlapPolicy;
pub use codex_hepta_automation::AutomationMissedRunPolicy;
pub use codex_hepta_automation::AutomationOverlapPolicy;
pub use codex_hepta_automation::AutomationSchedule;
pub use codex_hepta_automation::AutomationTask;
pub use codex_hepta_automation::AutomationTaskDraft;
pub use codex_hepta_automation::AutomationTaskId;
pub use codex_hepta_automation::AutomationTimeZoneProfileV1;
pub use codex_hepta_automation::AutomationTimezoneTransitionV1;
pub use codex_hepta_memory::RetrievalExecutionContextV1;
pub use cognitive_ranker::CurrentCognitiveRegistry;
pub use cognitive_ranker::PinnedCognitiveRanker;
pub use cognitive_ranker::cognitive_action_id;
pub use cognitive_ranker::cognitive_sensor_id;
pub use cognitive_retrieval_context::CurrentMemoryRetrievalContext;
pub use cognitive_retrieval_learning::CognitiveRetrievalLearningSink;
pub use config::AgentdConfig;
pub use config::AgentdIdentity;
pub use config::CognitiveRetrievalMode;
pub use config::HEPTA_AGENT_GENERATION_ENV;
pub use config::HEPTA_AGENT_HOME_ENV;
pub use config::HEPTA_AGENT_ID_ENV;
pub use config::HEPTA_AGENT_RUN_ROOT_ENV;
pub use config::HEPTA_COGNITIVE_RETRIEVAL_MODE_ENV;
pub use error::AgentdError;
pub use evidence_frontier::EvidenceRecoveryFrontierV1;
pub use evidence_frontier::evidence_recovery_frontier_signing_bytes;
pub use evidence_host::kernel_evidence_claims;
pub use intelligence_ingress::AgentdIntelligenceInvocationProviderV1;
pub use intelligence_ingress::AgentdIntelligenceInvocationV1;
pub use intelligence_ingress::AgentdIntuitionProductInvocationV1;
pub use intelligence_product::AgentdEvaluationBindingV1;
pub use intelligence_product::AgentdIntelligenceAdmittedOutcomeV1;
pub use intelligence_product::AgentdIntelligenceEvaluationError;
pub use intelligence_product::AgentdIntelligenceLedgerError;
pub use intelligence_product::AgentdIntelligenceOwnerInputsV1;
pub use intelligence_product::AgentdIntelligenceProductError;
pub use intelligence_product::AgentdIntelligenceProductOutcomeV1;
pub use intelligence_product::AgentdIntelligenceProductRunnerV1;
pub use intelligence_product::AgentdSignedEvaluationV1;
pub use intelligence_product::IntelligenceAuthorityFileV1;
pub use intelligence_product::IntelligenceAuthorityOwnerFileV1;
pub use intelligence_product::IntelligenceAuthorityVerifierV1;
pub use intelligence_product::PendingIntelligenceLedgerAppendV1;
pub use intelligence_product::PreparedAgentdIntelligenceRunV1;
pub use intelligence_product::intelligence_evaluation_binding_payload_v1;
pub use intuition_policy::AgentdIntuitionDecisionReceiptV1;
pub use intuition_policy::AgentdIntuitionDecisionReceiptV2;
pub use intuition_policy::AgentdIntuitionPolicyError;
pub use intuition_policy::AgentdIntuitionPolicyHostV1;
pub use intuition_policy::AgentdIntuitionPolicyPinsV1;
pub use intuition_policy::AgentdIntuitionPolicyPinsV2;
pub use intuition_policy::IntuitionPolicyLearningSink;
pub use intuition_policy::PreparedAgentdIntuitionDecisionV3;
pub use intuition_policy::intuition_policy_record_id_v1;
pub use intuition_policy::intuition_risk_rule_digest_v1;
pub use intuition_policy_service::AgentdIntuitionServiceErrorV1;
pub use lane_b_runtime::AgentRunCoordinator;
pub use lane_b_runtime::AgentRunError;
pub use lane_b_runtime::CancellationDisposition;
pub use lane_b_runtime::ContextAttachment;
pub use lane_b_runtime::RunPhase;
pub use lane_b_runtime::RunReceipt;
pub use lane_b_runtime::RunRecovery;
pub use lane_b_runtime::RunSnapshot;
pub use lane_b_runtime::RuntimeComposition;
pub use neuron_runtime::AgentdNeuronOwner;
pub use objective_input_replay::AgentdObjectiveReplayInputV1;
pub use objective_input_replay::AgentdStoredObjectiveInputV1;
pub use objective_input_replay::ObjectiveInputReplayErrorV1;
pub use objective_runtime::AgentdObjectiveInputOwnerV1;
pub use objective_runtime::AgentdObservedObjectiveInputV1;
pub use objective_runtime::ObjectiveInputCapacityV1;
pub use plasticity_host::AgentdPlasticityAdmissionInputV1;
pub use plasticity_host::AgentdPlasticityAnchorStoreV1;
pub use plasticity_host::AgentdPlasticityHostErrorV1;
pub use plasticity_host::PlasticityOwnerEvidenceErrorV1;
pub use plasticity_host::PlasticityOwnerEvidenceKindV1;
pub use plasticity_host::PlasticityOwnerEvidencePolicyErrorV1;
pub use plasticity_host::PlasticityOwnerEvidencePolicyV1;
pub use plasticity_host::PlasticityOwnerEvidenceQueryV1;
pub use plasticity_host::PlasticityOwnerEvidenceResolverV1;
pub use plasticity_host::VerifiedPlasticityOwnerEvidenceV1;
pub use plasticity_host::bootstrap_agentd_plasticity_writer_v1;
pub use plasticity_host::propose_agentd_plasticity_v1;
pub use plasticity_host::reopen_agentd_plasticity_writer_v1;
pub use plasticity_host::resolve_agentd_plasticity_admission_v1;
pub use plasticity_host::resolve_agentd_plasticity_owner_evidence_set_v1;
pub use plasticity_host::resume_agentd_plasticity_writer_v1;
pub use plasticity_host::rollover_agentd_plasticity_writer_v1;
pub use plasticity_host::verify_agentd_plasticity_owner_evidence_v1;
pub use plasticity_owner_evidence::ConcretePlasticityOwnerEvidenceResolverV1;
pub use plasticity_owner_evidence::PlasticityArtifactOwnerBindingV1;
pub use plasticity_owner_evidence::PlasticityDynamicOwnerEvidenceResolverV1;
pub use plasticity_owner_evidence::PlasticityDynamicSignalBindingV1;
pub use plasticity_owner_evidence::plasticity_eligibility_digest_v1;
pub use plasticity_owner_evidence::plasticity_modulator_broadcast_digest_v1;
pub use plasticity_owner_evidence::plasticity_modulator_digest_v1;
pub use plasticity_owner_evidence::plasticity_parameter_signal_digest_v1;
pub use plasticity_process_bootstrap::load_plasticity_process_bootstrap_v1;
pub use plasticity_runtime::PlasticityRuntimeBootstrapV1;
pub use plasticity_runtime::PlasticityRuntimeCallErrorV1;
pub use plasticity_runtime::PlasticityRuntimeHandleV1;
pub use plasticity_runtime::PlasticityRuntimeOwnerV1;
pub use plasticity_runtime::plasticity_runtime_channel_v1;
pub use predecision_input::AgentdObservedInvocationInputV1;
pub use predecision_input::AgentdPredecisionInputOwnerV1;
pub use predecision_input::PredecisionInputErrorV1;
pub use predecision_input::PredecisionInputScopeV1;
pub use predecision_input::descriptive_calibrated_request_bytes_v1;
pub use predecision_input::descriptive_calibrated_request_from_bytes_v1;
pub use production_writer_host::AgentdFinalUseGrantProvider;
pub use production_writer_host::AgentdProductionOperationRuntimeConfig;
pub use production_writer_host::AgentdProductionWriterHost;
pub use prompt_runtime::AgentdPromptPipelineError;
pub use prompt_runtime::AgentdPromptPipelineOwner;
pub use prompt_runtime::AgentdPromptRuntimeError;
pub use prompt_runtime::AgentdPromptRuntimeOwner;
pub use prompt_runtime::PromptRuntimeStageDisposition;
pub use prospective_behavior::PreparedProspectiveBehaviorV1;
pub use prospective_behavior::PreparedProspectiveProgramV1;
pub use prospective_behavior::ProspectiveBehaviorGeneratorV1;
pub use prospective_behavior::ProspectiveBehaviorIntentV1;
pub use prospective_behavior::ProspectiveBehaviorOwnerContextV1;
pub use prospective_behavior::ProspectiveBehaviorPolicyV1;
pub use prospective_behavior::ProspectiveBehaviorProcessConfigV1;
pub use prospective_behavior::ProspectiveBehaviorProcessV1;
pub use prospective_behavior::ProspectiveBehaviorRequestV1;
pub use prospective_behavior::ProspectiveGoalErrorControllerV1;
pub use prospective_behavior::ProspectiveIpsEvidenceV1;
pub use prospective_behavior::ProspectiveProgramCaptureV1;
#[cfg(unix)]
pub use registered_software_action::PreparedRegisteredSoftwareActionV1;
#[cfg(unix)]
pub use registered_software_action::RegisteredSoftwareActionRequestV1;
#[cfg(unix)]
pub use registered_software_action::RegisteredSoftwareExecutionHostV1;
#[cfg(unix)]
pub use registered_software_outcome::RegisteredProgramReceptionOwnerV1;
#[cfg(unix)]
pub use registered_software_outcome::RegisteredSoftwareObserverV1;
#[cfg(unix)]
pub use registered_software_outcome::RegisteredSoftwareOutcomeAcknowledgedErrorV1;
#[cfg(unix)]
pub use registered_software_outcome::RegisteredSoftwareOutcomeOwnerV1;
#[cfg(unix)]
pub use registered_software_outcome::RegisteredSoftwareOutcomeReceiptV1;
#[cfg(unix)]
pub use registered_software_outcome::RegisteredSoftwareOutcomeSignaturesV1;
#[cfg(unix)]
pub use registered_software_outcome::RegisteredSoftwareOutcomeSigningV1;
#[cfg(unix)]
pub use registered_software_process::RegisteredSoftwareProcessConfigV1;
#[cfg(unix)]
pub use registered_software_process::RegisteredSoftwareProcessV1;
#[cfg(unix)]
pub use registered_software_result::RegisteredSoftwareActionObservationV1;
#[cfg(unix)]
pub use registered_verification_controller::RegisteredVerificationControllerV1;
#[cfg(unix)]
pub use registered_verification_controller::RegisteredVerificationGeneratorV1;
#[cfg(unix)]
pub use registered_verification_plan::RegisteredVerificationIntentV1;
#[cfg(unix)]
pub use registered_verification_plan::RegisteredVerificationPlanV1;
pub use runtime::run;
pub use runtime_tasks::RuntimeTaskFailure;
pub use runtime_tasks::RuntimeTasks;
pub use topology_plasticity_host::AgentdTopologyAdmissionInputV1;
pub use topology_plasticity_host::AgentdTopologyAnchorStoreV1;
pub use topology_plasticity_host::AgentdTopologyHostErrorV1;
pub use topology_plasticity_host::AgentdTopologyWriterStateV1;
pub use topology_plasticity_host::AgentdTopologyWriterV1;
pub use topology_plasticity_host::bootstrap_agentd_topology_writer_v1;
pub use topology_plasticity_host::propose_agentd_topology_plasticity_v1;
pub use topology_plasticity_host::reopen_agentd_topology_writer_v1;
pub use topology_plasticity_host::resolve_agentd_topology_admission_v1;
pub use topology_plasticity_host::resume_agentd_topology_writer_v1;
pub use topology_plasticity_host::rollover_agentd_topology_writer_v1;

use control::AgentdControlServer;
use event_buffer::EventBuffer;
use state::AgentdState;

pub use reserved_terminal_source_binding::ReservedDecisionReplayBindingV1;
pub use reserved_terminal_source_binding::ReservedDecisionReplayErrorV1;
pub use reserved_terminal_source_binding::SignedReservedDecisionReplayBindingV1;
pub use reserved_terminal_source_binding::reserved_decision_replay_bindings_v1;
pub use reserved_terminal_source_binding::reserved_decision_replay_payload_v1;
pub use reserved_terminal_source_binding::verify_reserved_decision_replay_bindings_v1;
pub use shared_terminal_source_binding::DecisionReplayBindingErrorV1;
pub use shared_terminal_source_binding::DecisionReplayBindingV1;
pub use shared_terminal_source_binding::SignedDecisionReplayBindingV1;
pub use shared_terminal_source_binding::decision_replay_binding_payload_v1;
pub use shared_terminal_source_binding::verify_decision_replay_bindings_v1;

mod calibrated_cell_activation;
pub use calibrated_cell_activation::CALIBRATED_CELL_ACTIVATION_PROFILE_V1;
pub use calibrated_cell_activation::CALIBRATED_CELL_ACTIVATION_WIDTH_V1;
pub use calibrated_cell_activation::CalibratedCellActivationErrorV1;
pub use calibrated_cell_activation::CalibratedCellActivationProfileV1;
pub use calibrated_cell_activation::CalibratedCellActivationV1;
pub use calibrated_cell_activation::CalibratedCellProfileSpecV1;

#[cfg(unix)]
mod cognitive_current_cut_host;
#[cfg(unix)]
pub(crate) mod current_artifact_replay_source;
#[cfg(unix)]
mod population_capsule_decode;
#[cfg(unix)]
mod population_capsule_source;
#[cfg(unix)]
mod policy_tool_state_dataset;
#[cfg(unix)]
pub use cognitive_current_cut_host::HostCurrentCutMemoryErrorV1;
#[cfg(unix)]
pub use cognitive_current_cut_host::HostCurrentCutMemoryV1;
#[cfg(unix)]
pub use cognitive_current_cut_host::HostMemoryRecoveryScopeV1;
#[cfg(unix)]
pub use cognitive_current_cut_host::MemoryCurrentCutFrontierV1;
#[cfg(unix)]
pub use cognitive_current_cut_host::RegistryMemoryAuthorityV1;
#[cfg(unix)]
pub use cognitive_current_cut_host::host_memory_recovery_binding_v1;

#[cfg(unix)]
mod research_learning_namespace;
#[cfg(unix)]
pub use research_learning_namespace::NewResearchLearningNamespaceV1;
#[cfg(unix)]
pub use research_learning_namespace::ResearchLearningNamespacePinV1;
#[cfg(unix)]
pub use research_learning_namespace::ResearchLearningNamespaceV1;
#[cfg(unix)]
pub use research_learning_namespace::ResearchLearningPathsV1;
#[cfg(unix)]
pub use research_learning_namespace::{ResearchRetainedSourcePinV1,ResearchRetainedToolActionV1,ResearchRetainedToolTaskV1,
    ResearchRetainedToolResultV1,execute_research_retained_tool_v1};
#[cfg(unix)]
pub use research_learning_namespace::{ResearchToolOriginalReferenceV1,ResearchToolStateTaskV1,
    ResearchToolWindowReferenceV1,ResearchToolStateBatchTaskV1,ResearchToolStateContinueTaskV1,ResearchToolStateResultV1,initialize_research_tool_state_v1,initialize_research_tool_state_batches_v1};
#[cfg(unix)]
pub use research_learning_namespace::continue_research_tool_state_v1;

#[cfg(unix)]
mod file_learning_custody;
#[cfg(unix)]
pub use file_learning_custody::{FileLearningSignerConfigV1,FileRegisteredProgramObserverV1,FileSnapshotEvaluatorV1,FileRegisteredVerificationGeneratorV1};
#[cfg(unix)]
pub use file_learning_custody::{FileSelfEvolutionSelectorV2,FileSelfEvolutionSelectionAttemptV2};
