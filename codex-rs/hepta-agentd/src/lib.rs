//! One-process-per-workspace Hepta agent host.
//!
//! `agentd` binds exactly one fleet `AgentId`, embeds the existing Codex App
//! Server execution path, and exposes a small local lifecycle/control socket.
//! It does not implement a second runtime kernel or a fleet-wide message bus.

mod android_runtime;
mod app_runtime;
#[cfg(target_os = "linux")]
mod calculator_bootstrap;
#[cfg(target_os = "linux")]
mod calculator_recovery_process;
#[cfg(target_os = "linux")]
mod desktop_root_composition;
#[cfg(target_os = "linux")]
mod desktop_startup;
#[cfg(target_os = "linux")]
mod notes_document_observer;
#[cfg(target_os = "linux")]
mod notes_recovery_process;
#[cfg(target_os = "linux")]
mod production_root_composition;
#[cfg(target_os = "linux")]
mod recovery_process_custody;
#[cfg(target_os = "linux")]
pub use calculator_recovery_process::AgentdCalculatorPreviousRecoveryLaunch;
#[cfg(target_os = "linux")]
pub use desktop_root_composition::AgentdDesktopProductionAttachment;
#[cfg(target_os = "linux")]
pub use desktop_root_composition::attach_root_desktop_operation_host_with_startup;
#[cfg(target_os = "linux")]
pub use desktop_startup::AgentdDesktopStartupRelease;
#[cfg(target_os = "linux")]
pub use notes_bootstrap::AgentdNotesStartupRelease;
#[cfg(target_os = "linux")]
pub use notes_document_observer::AgentdNotesDocumentObserver;
#[cfg(target_os = "linux")]
pub use notes_recovery_process::AgentdNotesPreviousRecoveryLaunch;
#[cfg(target_os = "linux")]
pub use production_root_composition::AgentdRootProductionAttachment;
#[cfg(target_os = "linux")]
pub use production_root_composition::attach_root_notes_operation_host;
#[cfg(target_os = "linux")]
pub use production_root_composition::attach_root_notes_operation_host_with_startup;
#[cfg(target_os = "linux")]
pub use production_root_composition::attach_root_production_operation_host;
#[cfg(target_os = "linux")]
pub use production_root_composition::attach_root_production_operation_host_with_startup;
#[cfg(target_os = "linux")]
mod authority_host_consumer_frontier;
#[cfg(target_os = "linux")]
pub use authority_host_consumer_frontier::HostConsumerFrontier;
#[cfg(target_os = "linux")]
mod authority_host_checkpoint;
#[cfg(target_os = "linux")]
pub use authority_host_checkpoint::HostCognitiveCheckpoint;
#[cfg(target_os = "linux")]
pub use authority_host_checkpoint::HostCognitiveCheckpointRegistration;
#[cfg(target_os = "linux")]
pub use authority_host_checkpoint::HostPhysicalCurrentObservation;
#[cfg(target_os = "linux")]
pub use authority_host_checkpoint::RetainedCheckpointPublisher;
#[cfg(target_os = "linux")]
pub use authority_host_checkpoint::RetiredCheckpointPublisher;
#[cfg(target_os = "linux")]
mod authority_host_bootstrap;
#[cfg(target_os = "linux")]
mod authority_host_bootstrap_seal;
#[cfg(target_os = "linux")]
mod authority_host_config;
#[cfg(target_os = "linux")]
mod authority_host_wire;
#[cfg(target_os = "linux")]
mod cognitive_checkpoint_unix;
#[cfg(target_os = "linux")]
mod root_authority_session;
#[cfg(target_os = "linux")]
mod root_bootstrap_validation;
#[cfg(target_os = "linux")]
mod root_observation_cache;
#[cfg(target_os = "linux")]
mod root_observation_stream;
#[cfg(target_os = "linux")]
mod root_production_handoff;
#[cfg(target_os = "linux")]
mod root_production_inputs;
#[cfg(target_os = "linux")]
mod root_writer_proof;
#[cfg(target_os = "linux")]
mod root_writer_registration;
#[cfg(target_os = "linux")]
mod root_writer_startup;
#[cfg(target_os = "linux")]
pub use authority_host_bootstrap::HOST_AUTHORITY_BOOTSTRAP_BOUND;
#[cfg(target_os = "linux")]
pub use authority_host_bootstrap::HOST_AUTHORITY_BOOTSTRAP_V1;
#[cfg(target_os = "linux")]
pub use authority_host_bootstrap::HostAuthorityFiveLanePathsV1;
#[cfg(target_os = "linux")]
pub use authority_host_bootstrap::HostAuthorityPublicBootstrapV1;
#[cfg(target_os = "linux")]
pub use authority_host_bootstrap::HostAuthorityPublicConsumerV1;
#[cfg(target_os = "linux")]
pub use authority_host_bootstrap::HostAuthorityPublicConsumersV1;
#[cfg(target_os = "linux")]
pub use authority_host_bootstrap::HostAuthorityPublicIssuerKeyV1;
#[cfg(target_os = "linux")]
pub use authority_host_bootstrap_seal::seal_host_authority_bootstrap;
#[cfg(target_os = "linux")]
pub use authority_host_config::HostAuthorityRegisteredIdentity;
#[cfg(target_os = "linux")]
pub use authority_host_config::HostAuthorityRegistration;
#[cfg(target_os = "linux")]
pub use authority_host_wire::HOST_AUTHORITY_OBSERVATION_V2;
#[cfg(target_os = "linux")]
pub use authority_host_wire::HOST_WRITER_AUTHORIZATION_V1;
#[cfg(target_os = "linux")]
pub use authority_host_wire::HostAuthorityObservationRequestV2;
#[cfg(target_os = "linux")]
pub use authority_host_wire::HostAuthorityObservationResponseV2;
#[cfg(target_os = "linux")]
pub use authority_host_wire::HostAuthorityWriterObservationV2;
#[cfg(target_os = "linux")]
pub use authority_host_wire::HostConsumerFrontierRequestV1;
#[cfg(target_os = "linux")]
pub use authority_host_wire::HostConsumerFrontierResponseV1;
#[cfg(target_os = "linux")]
pub use authority_host_wire::HostConsumerFrontierStatusV1;
#[cfg(target_os = "linux")]
pub use authority_host_wire::HostSignedWriterAuthorizationV1;
#[cfg(target_os = "linux")]
pub use authority_host_wire::HostWriterAuthorizationClaimsV1;
#[cfg(target_os = "linux")]
pub use authority_host_wire::HostWriterAuthorizationReadRequestV1;
#[cfg(target_os = "linux")]
pub use authority_host_wire::HostWriterAuthorizationReadResponseV1;
#[cfg(target_os = "linux")]
pub use cognitive_checkpoint_unix::AgentdCognitiveCheckpointPeer;
#[cfg(target_os = "linux")]
pub use cognitive_checkpoint_unix::AgentdUnixCognitiveCheckpointTransport;
#[cfg(target_os = "linux")]
pub use root_authority_session::AgentdRootAuthoritySession;
#[cfg(target_os = "linux")]
pub use root_observation_stream::AgentdRootAuthorityPeer;
#[cfg(target_os = "linux")]
pub use root_production_handoff::RootProductionWriterDescriptor;
#[cfg(target_os = "linux")]
pub use root_production_handoff::receive_root_production_handoff;
#[cfg(target_os = "linux")]
pub use root_production_handoff::receive_root_production_writer_handoff;
#[cfg(target_os = "linux")]
pub use root_production_handoff::send_root_production_handoff;
#[cfg(target_os = "linux")]
pub use root_production_handoff::send_root_production_writer_handoff;
#[cfg(target_os = "linux")]
pub use root_production_inputs::AgentdRootProductionInputs;
#[cfg(target_os = "linux")]
pub use root_production_inputs::receive_root_production_inputs;
#[cfg(target_os = "linux")]
pub use root_writer_proof::AgentdRootAuthorityError;
#[cfg(target_os = "linux")]
pub use root_writer_proof::AgentdRootWriterTrust;
#[cfg(target_os = "linux")]
pub use root_writer_registration::HostAuthorityWriterRegistration;
#[cfg(target_os = "linux")]
pub use root_writer_startup::AgentdRootWriterStartup;
mod authbus_checkpoint;
mod authbus_dispatch;
mod authbus_ingress;
mod authbus_trust;
mod automation;
mod automation_effect_host;
mod automation_recovery;
mod browser_servo;
pub mod cell_split_owner;
mod client;
mod cognitive_context;
mod cognitive_ranker;
mod cognitive_retrieval_context;
mod cognitive_retrieval_learning;
mod cognitive_retrieval_provider;
pub mod compaction_checkpoint_host;
mod compaction_recovery_runtime;
mod config;
mod control;
mod control_engineering_terminal_journal;
mod control_engineering_terminal_records;
mod cross_owner_terminal;
mod cross_owner_terminal_relation;
mod error;
mod event_buffer;
mod evidence_frontier;
mod evidence_host;
mod evidence_trust;
mod hcsn_native24_model;
mod hcsn_pen_model;
mod intelligence_authority;
mod intelligence_authority_files;
mod intelligence_authority_rollback;
#[cfg(test)]
mod intelligence_authority_test_support;
mod intelligence_ingress;
mod intelligence_learning_host;
mod intelligence_learning_outbox;
mod intelligence_observability;
mod intelligence_physical;
mod intelligence_product;
mod intelligence_prompt_binding;
mod intelligence_run_start;
mod intuition_policy;
mod intuition_policy_service;
mod intuition_policy_serving;
mod lane_b_runtime;
mod native_memory;
mod native_memory_context_binding;
#[cfg(test)]
#[path = "native_memory_control_tests.rs"]
mod native_memory_control_tests;
mod native_memory_current;
#[cfg(all(test, unix))]
#[path = "native_memory_current_test_support.rs"]
mod native_memory_current_test_support;
#[cfg(all(test, unix))]
#[path = "native_memory_current_tests.rs"]
mod native_memory_current_tests;
#[cfg(target_os = "linux")]
mod native_memory_host_bootstrap;
#[cfg(target_os = "linux")]
mod native_memory_host_control;
#[cfg(target_os = "linux")]
mod native_memory_host_session;
mod native_memory_model;
mod native_memory_process;
#[cfg(target_os = "linux")]
mod native_memory_process_schema;
#[cfg(target_os = "linux")]
mod native_memory_process_trust;
mod native_memory_registration;
mod native_memory_shadow_namespace;
#[cfg(test)]
mod native_memory_test_support;
mod native_memory_tick_binding;
mod native_memory_tick_owner;
mod native_memory_types;
mod neuron_runtime;
#[cfg(feature = "frozen-credit-preview")]
mod objective_frozen_credit;
mod objective_input_replay;
mod objective_runtime;
mod plasticity_anchor_journal;
mod plasticity_host;
mod plasticity_learning_producer;
mod plasticity_owner_evidence;
mod plasticity_process_bootstrap;
mod plasticity_runtime;
#[cfg(unix)]
mod private_directory_fd;
mod production_writer_host;
mod prompt_runtime;
pub mod provider_bound_prompt_runtime;
mod qualification_writer;
mod runtime;
mod runtime_tasks;
mod self_iteration;
mod shared_terminal_cell;
mod shared_terminal_clock;
mod shared_terminal_publication;
mod shared_terminal_runtime;
mod shared_terminal_source_binding;
mod state;
pub use cross_owner_terminal::CrossOwnerTerminalPreviewV1;
pub use cross_owner_terminal::CrossOwnerTerminalRecipientPolicyV1;
pub use cross_owner_terminal::CrossOwnerTerminalReuseRequestV1;
pub use cross_owner_terminal::PreparedCrossOwnerTerminalReuseV1;
pub use cross_owner_terminal_relation::CrossOwnerTerminalReuseBindingV1;
pub use cross_owner_terminal_relation::CrossOwnerTerminalReuseErrorV1;
pub use cross_owner_terminal_relation::SignedCrossOwnerTerminalReuseV1;
pub use cross_owner_terminal_relation::cross_owner_terminal_reuse_payload_v1;
pub use hcsn_native24_model::HcsnNative24LoadV1;
pub use hcsn_native24_model::HcsnNative24ModelErrorV1;
pub use hcsn_native24_model::HcsnNative24ModelPredictionV1;
pub use hcsn_native24_model::HcsnNative24ModelProfileV1;
pub use hcsn_pen_model::HcsnPenModelErrorV1;
pub use hcsn_pen_model::HcsnPenModelPredictionV1;
pub use hcsn_pen_model::HcsnPenPhaseProfileV1;
pub use hcsn_pen_model::PublishedHcsnPenPhaseModelV1;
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
#[doc(hidden)]
pub mod test_support;
mod topology_plasticity_host;

pub use android_runtime::AgentdAndroidRuntimeInputs;
pub use android_runtime::AgentdAndroidRuntimeSession;
pub use android_runtime::AgentdAndroidTextDevice;
pub use android_runtime::AndroidRuntimeAttempt;
pub use android_runtime::prepare_android_runtime_target;
pub use authbus_ingress::authbus_text_claims;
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
pub use codex_hepta_agent_protocol::AutomationEffectChainObservation;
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
pub use codex_hepta_agent_protocol::ObjectiveAdmissionOutcome;
pub use codex_hepta_agent_protocol::ObjectiveAdmissionPublication;
pub use codex_hepta_agent_protocol::ObjectiveAdmissionQuery;
pub use codex_hepta_agent_protocol::ObjectiveAdmissionUnknownReason;
pub use codex_hepta_agent_protocol::ObjectiveJournalAnchor;
pub use codex_hepta_agent_protocol::ObjectivePublicationOutcome;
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
pub use cognitive_retrieval_provider::MemoryRetrievalContextSnapshotV1;
pub use cognitive_retrieval_provider::ProductMemoryRetrievalContextV1;
pub use compaction_recovery_runtime::AgentdCompactionRecoveryRuntimeConfigV1;
pub use config::AgentdConfig;
pub use config::AgentdIdentity;
pub use config::COGNITIVE_RETRIEVAL_CANARY_DENOMINATOR;
pub use config::CognitiveRetrievalMode;
pub use config::HEPTA_AGENT_GENERATION_ENV;
pub use config::HEPTA_AGENT_HOME_ENV;
pub use config::HEPTA_AGENT_ID_ENV;
pub use config::HEPTA_AGENT_RUN_ROOT_ENV;
pub use config::HEPTA_COGNITIVE_RETRIEVAL_MODE_ENV;
pub use control_engineering_terminal_journal::DurableIterationTerminalJournalV1;
pub use control_engineering_terminal_records::DurableIterationJournalErrorV1;
pub use control_engineering_terminal_records::IterationPlasticityKindV1;
pub use control_engineering_terminal_records::IterationPlasticityTerminalDispositionV1;
pub use control_engineering_terminal_records::IterationPlasticityTerminalReceiptV1;
pub use error::AgentdError;
pub use evidence_frontier::EvidenceRecoveryFrontierV1;
pub use evidence_frontier::evidence_recovery_frontier_signing_bytes;
pub use evidence_host::kernel_evidence_claims;
pub use intelligence_authority::intelligence_authority_manifest_digest_v1;
pub use intelligence_authority::intelligence_authority_signing_payload_v2;
pub use intelligence_authority_rollback::IntelligenceAuthorityRollbackErrorV1;
pub use intelligence_authority_rollback::IntelligenceAuthorityRollbackGuardV1;
pub use intelligence_ingress::AgentdIntelligenceInvocationProviderV1;
pub use intelligence_ingress::AgentdIntelligenceInvocationV1;
pub use intelligence_ingress::AgentdIntuitionProductInvocationV1;
pub use intelligence_ingress::AgentdPhysicalProductQualifiedInvocationV1;
pub use intelligence_ingress::AgentdProductQualifiedInvocationV1;
pub use intelligence_learning_host::AgentdIntelligenceAppendKnowledgeV1;
pub use intelligence_learning_host::AgentdIntelligenceDecisionAppendV1;
pub use intelligence_learning_host::AgentdIntelligenceLearningDispositionV1;
pub use intelligence_learning_host::AgentdIntelligenceLearningErrorV1;
pub use intelligence_learning_host::AgentdIntelligenceLearningHostV1;
pub use intelligence_learning_host::AgentdIntelligenceLearningReceiptV1;
pub use intelligence_learning_host::AgentdIntelligenceOutcomeAppendV1;
pub use intelligence_learning_host::AgentdIntelligenceReconciliationSummaryV1;
pub use intelligence_learning_outbox::IntelligenceLearningIntentKindV1;
pub use intelligence_learning_outbox::IntelligenceLearningIntentV1;
pub use intelligence_learning_outbox::IntelligenceLearningOutboxError;
pub use intelligence_learning_outbox::IntelligenceLearningOutboxRecordV1;
pub use intelligence_learning_outbox::IntelligenceLearningOutboxStateV1;
pub use intelligence_learning_outbox::IntelligenceLearningOutboxV1;
pub use intelligence_observability::AgentdIntelligenceRunDwellSnapshotV1;
pub use intelligence_observability::AgentdIntelligenceRunPhaseDurationV1;
pub use intelligence_observability::AgentdIntelligenceStageTelemetrySnapshotV1;
pub use intelligence_observability::AgentdIntelligenceTelemetrySnapshotV1;
pub use intelligence_observability::AgentdIntelligenceTelemetryV1;
pub use intelligence_observability::AgentdIntelligenceWorkerSnapshotV1;
pub use intelligence_physical::AgentdIntelligenceOutcomeEvidenceV1;
pub use intelligence_physical::AgentdIntelligencePhysicalErrorV1;
pub use intelligence_physical::AgentdIntelligencePhysicalFutureV1;
pub use intelligence_physical::AgentdIntelligencePhysicalHostV1;
pub use intelligence_physical::AgentdIntelligencePhysicalReceiptV1;
pub use intelligence_physical::AgentdIntelligencePhysicalRunV1;
pub use intelligence_physical::AgentdIntelligencePhysicalTerminalV1;
pub use intelligence_product::AgentdEvaluationBindingV1;
pub use intelligence_product::AgentdIntelligenceAdmittedOutcomeV1;
pub use intelligence_product::AgentdIntelligenceEvaluationError;
pub use intelligence_product::AgentdIntelligenceIoErrorV1;
pub use intelligence_product::AgentdIntelligenceIoObservationV1;
pub use intelligence_product::AgentdIntelligenceLedgerError;
pub use intelligence_product::AgentdIntelligenceOwnerInputsV1;
pub use intelligence_product::AgentdIntelligenceProductError;
pub use intelligence_product::AgentdIntelligenceProductOutcomeV1;
pub use intelligence_product::AgentdIntelligenceProductRunnerV1;
pub use intelligence_product::AgentdProductEvaluationError;
pub use intelligence_product::AgentdProductEvaluationV1;
pub use intelligence_product::AgentdSignedEvaluationInputV2;
pub use intelligence_product::AgentdSignedEvaluationV1;
pub use intelligence_product::AgentdSignedProductEvaluationV2;
pub use intelligence_product::IntelligenceAuthorityFileV1;
pub use intelligence_product::IntelligenceAuthorityOwnerFileV1;
pub use intelligence_product::IntelligenceAuthorityVerifierV1;
pub use intelligence_product::PendingIntelligenceLedgerAppendV1;
pub use intelligence_product::PreparedAgentdIntelligenceRunV1;
pub use intelligence_product::intelligence_evaluation_binding_payload_v1;
pub use intelligence_product::intelligence_product_evaluation_binding_payload_v1;
pub use intelligence_product::intelligence_product_evaluation_binding_payload_v2;
pub use intelligence_prompt_binding::AgentdIntelligencePromptDeliveryV1;
pub use intelligence_prompt_binding::prompt_conditioned_state_digest_v1;
pub use intelligence_run_start::agentd_intelligence_decision_snapshot_digest_v1;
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
pub use intuition_policy_service::CanonicalIntuitionAdmissionV2;
pub use lane_b_runtime::AgentRunCoordinator;
pub use lane_b_runtime::AgentRunError;
pub use lane_b_runtime::CancellationDisposition;
pub use lane_b_runtime::ContextAttachment;
pub use lane_b_runtime::RunPhase;
pub use lane_b_runtime::RunReceipt;
pub use lane_b_runtime::RunRecovery;
pub use lane_b_runtime::RunSnapshot;
pub use lane_b_runtime::RuntimeComposition;
pub use native_memory::AgentdNativeMemoryCell;
pub use native_memory_context_binding::NativeMemoryContextBindingV1;
pub use native_memory_current::AgentdNativeMemoryContextHostV1;
pub use native_memory_current::AgentdNativeMemoryCurrentContextV1;
pub use native_memory_current::AgentdNativeMemoryPreparedReadV1;
pub use native_memory_current::NativeMemoryClockObservationV1;
pub use native_memory_current::NativeMemoryTickClockV1;
pub use native_memory_current::native_memory_subject_digest_v1;
#[cfg(target_os = "linux")]
pub use native_memory_host_bootstrap::configure_native_memory_process_v1;
pub use native_memory_registration::AgentdNativeMemoryHostV1;
pub use native_memory_registration::AgentdNativeMemoryRegistrationV1;
pub use native_memory_registration::NativeMemorySourceConfigV1;
pub use native_memory_shadow_namespace::NativeMemoryShadowFilesV1;
pub use native_memory_shadow_namespace::NativeMemoryShadowProfileV1;
pub use native_memory_shadow_namespace::NativeMemoryShadowStartV1;
pub use native_memory_tick_owner::AgentdNativeMemoryShadowOwner;
pub use native_memory_tick_owner::NativeMemoryContextAuthorityV1;
pub use native_memory_tick_owner::NativeMemoryShadowReadV1;
pub use native_memory_tick_owner::NativeMemoryTickContextV1;
pub use native_memory_types::NativeMemoryError;
pub use native_memory_types::NativeMemoryExecutionV1;
pub use native_memory_types::NativeMemoryModelConfigV1;
pub use native_memory_types::NativeMemoryPinsV1;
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
pub use plasticity_host::AgentdPlasticityOwnersV1;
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
pub use plasticity_host::replay_agentd_plasticity_v1;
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
pub use plasticity_runtime::PlasticityRuntimeLimitsV1;
pub use plasticity_runtime::PlasticityRuntimeMetricsV1;
pub use plasticity_runtime::PlasticityRuntimeOwnerV1;
pub use plasticity_runtime::SelfIterationRuntimeErrorV1;
pub use plasticity_runtime::plasticity_runtime_channel_v1;
pub use production_writer_host::AgentdFinalUseGrantProvider;
pub use production_writer_host::AgentdProductionOperationRuntimeConfig;
pub use production_writer_host::AgentdProductionWriterHost;
pub use production_writer_host::AgentdProtectedCheckpointInputs;
pub use prompt_runtime::AgentdPromptPipelineError;
pub use prompt_runtime::AgentdPromptPipelineOwner;
pub use prompt_runtime::AgentdPromptRuntimeError;
pub use prompt_runtime::AgentdPromptRuntimeOwner;
pub use prompt_runtime::PromptRuntimeStageDisposition;
pub use provider_bound_prompt_runtime::AgentdProviderBoundPromptRuntimeErrorV2;
pub use provider_bound_prompt_runtime::AgentdProviderBoundPromptRuntimeV2;
pub use provider_bound_prompt_runtime::ProviderBoundDispatchDispositionV2;
pub use provider_bound_prompt_runtime::ProviderBoundDispatchLeaseV2;
pub use provider_bound_prompt_runtime::ProviderBoundPromptStageV2;
pub use provider_bound_prompt_runtime::ProviderBoundRuntimeSnapshotV2;
pub use provider_bound_prompt_runtime::ProviderBoundStageDispositionV2;
pub use provider_bound_prompt_runtime::ProviderBoundTerminalDispositionV2;
pub use runtime::run;
pub use runtime::run_with_shutdown;
pub use runtime_tasks::RuntimeTaskFailure;
pub use runtime_tasks::RuntimeTasks;
pub use self_iteration::SelfIterationParameterReceiptV1;
pub use self_iteration::SelfIterationParameterSubmissionV1;
pub use self_iteration::SelfIterationPlasticityErrorV1;
pub use self_iteration::SelfIterationPlasticityTerminalV1;
pub use self_iteration::SelfIterationTopologyReceiptV1;
pub use self_iteration::SelfIterationTopologySubmissionV1;
pub use self_iteration::authenticate_self_iteration_parameter_v1;
pub use self_iteration::finalize_self_iteration_parameter_receipt_v1;
pub use self_iteration::finalize_self_iteration_topology_receipt_v1;
pub use self_iteration::iteration_envelope_digest_v1;
pub use self_iteration::parameter_iteration_proposal_id_v1;
pub use self_iteration::topology_iteration_proposal_id_v1;
pub use self_iteration::validate_self_iteration_parameter_bindings_v1;
pub use self_iteration::validate_self_iteration_topology_bindings_v1;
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

pub use shared_terminal_source_binding::DecisionReplayBindingErrorV1;
pub use shared_terminal_source_binding::DecisionReplayBindingV1;
pub use shared_terminal_source_binding::SignedDecisionReplayBindingV1;
pub use shared_terminal_source_binding::decision_replay_binding_payload_v1;
pub use shared_terminal_source_binding::verify_decision_replay_bindings_v1;

#[cfg(target_os = "linux")]
mod calculator_channel;
#[cfg(target_os = "linux")]
mod calculator_deadline;
#[cfg(target_os = "linux")]
mod calculator_host;
#[cfg(target_os = "linux")]
mod calculator_observer;
#[cfg(target_os = "linux")]
pub use calculator_channel::AgentdCalculatorChannel;
#[cfg(target_os = "linux")]
pub use calculator_channel::AgentdCalculatorRecoveryChannel;
#[cfg(target_os = "linux")]
pub use calculator_observer::AgentdCalculatorStateObserver;

#[cfg(target_os = "linux")]
mod final_use_issuer;
mod grant_provider_worker;
#[cfg(target_os = "linux")]
mod hos2_device;
#[cfg(target_os = "linux")]
mod notes_bootstrap;
#[cfg(unix)]
mod notes_channel;
#[cfg(target_os = "linux")]
mod production_authority;
#[cfg(target_os = "linux")]
mod production_composition;
#[cfg(target_os = "linux")]
pub use client::AgentdObjectiveClient;
#[cfg(target_os = "linux")]
pub use client::AgentdObjectiveClientError;
#[cfg(target_os = "linux")]
pub use client::AgentdObjectiveHistory;
#[cfg(target_os = "linux")]
pub use client::AgentdObjectivePeer;
#[cfg(target_os = "linux")]
pub use client::AgentdObjectiveWindow;
#[cfg(target_os = "linux")]
pub use client::ObjectiveClientMode;
#[cfg(target_os = "linux")]
pub use final_use_issuer::AgentdFinalUseIssuerError;
#[cfg(target_os = "linux")]
pub use final_use_issuer::AgentdFinalUseIssuerPeer;
#[cfg(target_os = "linux")]
pub use final_use_issuer::AgentdUnixFinalUseGrantProvider;
#[cfg(target_os = "linux")]
pub use hos2_device::AgentdHos2Device;
#[cfg(target_os = "linux")]
pub use hos2_device::AgentdHos2Usage;
#[cfg(unix)]
pub use notes_channel::AgentdNotesChannel;
#[cfg(unix)]
pub use notes_channel::AgentdNotesRecoveryChannel;
#[cfg(target_os = "linux")]
pub use production_authority::AgentdFinalUseHostInputs;
#[cfg(target_os = "linux")]
pub use production_composition::AgentdProductionHostAttachment;
#[cfg(target_os = "linux")]
pub use production_composition::AgentdProductionHostInputs;
#[cfg(target_os = "linux")]
pub use production_composition::AgentdProductionNotesInputs;
#[cfg(target_os = "linux")]
pub use production_composition::attach_production_operation_host;
#[cfg(all(target_os = "linux", feature = "desktop-objective-ui"))]
mod desktop_objective_ui;
#[cfg(all(target_os = "linux", feature = "desktop-objective-ui"))]
pub use desktop_objective_ui::AgentdObjectiveUiError;
#[cfg(all(target_os = "linux", feature = "desktop-objective-ui"))]
pub use desktop_objective_ui::AgentdObjectiveUiInputs;
#[cfg(all(target_os = "linux", feature = "desktop-objective-ui"))]
pub use desktop_objective_ui::install_original_objective_ui;

#[cfg(target_os = "linux")]
mod root_bound_socket;
#[cfg(target_os = "linux")]
pub use authority_host_config::HostAuthorityBindIdentity;
#[cfg(target_os = "linux")]
pub use authority_host_config::HostAuthorityConsumerConfig;
#[cfg(target_os = "linux")]
pub use authority_host_config::HostAuthorityConsumersConfig;
#[cfg(target_os = "linux")]
pub use authority_host_config::HostAuthorityServiceConfig;
#[cfg(target_os = "linux")]
pub use authority_host_config::HostAuthoritySocketPaths;
#[cfg(target_os = "linux")]
pub use authority_host_config::HostIssuerRecordProfile;
#[cfg(target_os = "linux")]
pub use root_bound_socket::bind_root_agentd_socket;
#[cfg(target_os = "linux")]
pub use root_bound_socket::listen_root_bound_socket;
#[cfg(target_os = "linux")]
mod authority_host_native_launch;
#[cfg(target_os = "linux")]
mod authority_host_runtime;
#[cfg(target_os = "linux")]
pub use authority_host_native_launch::HostAuthorityNativeProfile;
#[cfg(target_os = "linux")]
pub use authority_host_native_launch::NativeLaunchDiagnostic;
#[cfg(target_os = "linux")]
pub use authority_host_native_launch::diagnose_native_launch;
#[cfg(target_os = "linux")]
pub use authority_host_native_launch::launch_host_authority_native_session;
#[cfg(target_os = "linux")]
mod authority_host_admin;
#[cfg(target_os = "linux")]
mod authority_host_service;
#[cfg(target_os = "linux")]
pub use authority_host_admin::ROOT_ADMIN_FRAME_BOUND;
#[cfg(target_os = "linux")]
pub use authority_host_admin::RootAdminAction;
#[cfg(target_os = "linux")]
pub use authority_host_admin::RootAdminCapability;
#[cfg(target_os = "linux")]
pub use authority_host_admin::RootAdminConsumerSynchronization;
#[cfg(target_os = "linux")]
pub use authority_host_admin::RootAdminInstance;
#[cfg(target_os = "linux")]
pub use authority_host_admin::RootAdminObservation;
#[cfg(target_os = "linux")]
pub use authority_host_admin::RootAdminRequest;
#[cfg(target_os = "linux")]
pub use authority_host_admin::RootAdminResponse;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::HostAuthorityBootstrap;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::HostAuthorityInitialized;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::HostIssuerLeaseRenewalPlan;
#[cfg(target_os = "linux")]
pub(crate) use authority_host_runtime::OriginalRootBEvaluationBorrowV1;
#[cfg(target_os = "linux")]
pub(crate) use authority_host_runtime::OriginalRootIndependentBEvaluationFilesV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::PreparedHostAuthoritySession;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootIndependentBEvaluationOfferV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootIndependentBSourceOfferV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootNotesPolicyPredecessor;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::commit_host_issuer_lease_renewal;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::initialize_host_authority;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::prepare_host_issuer_lease_renewal;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::register_host_learning_checkpoint;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::register_host_writer_authorization;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::rotate_host_writer_authorization;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::serve_host_authority_session;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::serve_host_authority_session_with_text;
#[cfg(target_os = "linux")]
pub use authority_host_service::FreshHostCognitiveState;
#[cfg(target_os = "linux")]
pub use authority_host_service::HostAuthorityLane;
#[cfg(target_os = "linux")]
pub use authority_host_service::HostAuthorityLearningRegistrationV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::HostAuthorityQ24ModelFactoryProfileV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::HostAuthorityQ24ModelFactoryReservationV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::HostAuthorityService;
#[cfg(target_os = "linux")]
pub use authority_host_service::HostAuthorityTextUiRegistration;
#[cfg(target_os = "linux")]
pub use authority_host_service::RootQ24ModelFactoryOfferV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::register_host_q24_model_factory;
#[cfg(target_os = "linux")]
mod deployment_frontier;
#[cfg(target_os = "linux")]
pub use deployment_frontier::DeploymentFrontierStore;
#[cfg(target_os = "linux")]
mod deployment_issuer;
#[cfg(target_os = "linux")]
pub use deployment_issuer::DeploymentFinalUseIssuer;
#[cfg(target_os = "linux")]
pub use deployment_issuer::DeploymentGrantPolicy;
#[cfg(target_os = "linux")]
pub use deployment_issuer::DeploymentIssuerObserver;
#[cfg(target_os = "linux")]
pub use deployment_issuer::RootDesktopPolicy;
#[cfg(target_os = "linux")]
pub use deployment_issuer::RootIssuedNotesGrantObservation;
#[cfg(target_os = "linux")]
pub use deployment_issuer::RootIssuedNotesGrantSelection;
#[cfg(target_os = "linux")]
pub use deployment_issuer::RootNotesGrantAdmission;
#[cfg(target_os = "linux")]
mod notes_launch_mode;
#[cfg(target_os = "linux")]
mod notes_literal_adapter;
#[cfg(target_os = "linux")]
mod notes_ui_endpoint;
#[cfg(target_os = "linux")]
mod notes_ui_queue;
#[cfg(target_os = "linux")]
mod notes_ui_wire;
#[cfg(target_os = "linux")]
mod production_launcher;
pub mod text_session;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootGenerationInitialDeploymentFilesV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootGenerationInitialDeploymentSessionV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootGenerationInitialDeploymentV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootGenerationInitialEnrollmentCapabilityV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootGenerationInitialRegistrationV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootGenerationPublicationDeploymentSessionV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootGenerationPublicationDeploymentV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootGenerationPublicationEnrollmentCapabilityV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootGenerationPublicationRegistrationV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootHistoricalSourceCaptureCapabilityV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootHistoricalSourceCaptureReceiptV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::RootInitialLearningTrustFilesV1;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::recover_host_resident_learning_v3;
#[cfg(target_os = "linux")]
pub use authority_host_runtime::register_host_resident_learning_v3;
#[cfg(target_os = "linux")]
pub use authority_host_service::HostGenerationInitialDeploymentV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::RootArtifactPublicationInputsV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::RootGenerationInitialEnrollmentV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::RootGenerationInitialModeV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::RootGenerationInitialOfferV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::RootGenerationJournalInputsV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::RootGenerationPublicationEnrollmentV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::RootGenerationPublicationModeV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::RootGenerationPublicationOfferV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::RootHistoricalSourceInputsV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::RootPublicationFinalUseConsumerV1;
#[cfg(target_os = "linux")]
pub use authority_host_service::resident::AgentdRootResidentLearningClientV3;
#[cfg(target_os = "linux")]
pub use authority_host_service::resident::ROOT_RESIDENT_LEARNING_EXECUTE_V3;
#[cfg(target_os = "linux")]
pub use authority_host_service::resident::ROOT_RESIDENT_LEARNING_READBACK_V3;
#[cfg(target_os = "linux")]
pub(crate) use authority_host_service::resident::RootResidentLearningEffectGateV3;
#[cfg(target_os = "linux")]
pub use authority_host_service::resident::RootResidentLearningHandleV3;
#[cfg(target_os = "linux")]
pub use authority_host_service::resident::RootResidentLearningObservationV3;
#[cfg(target_os = "linux")]
pub use authority_host_service::resident::RootResidentLearningProfileV3;
#[cfg(target_os = "linux")]
pub use authority_host_service::resident::RootResidentLearningReadbackAuthorizationV3;
#[cfg(target_os = "linux")]
pub use authority_host_service::resident::RootResidentLearningRegistrationV3;
#[cfg(target_os = "linux")]
pub use authority_host_service::resident::RootResidentLearningRuntimeV3;
#[cfg(target_os = "linux")]
pub use deployment_issuer::TextIssuerOperation;
#[cfg(target_os = "linux")]
pub use notes_literal_adapter::AgentdNotesLiteralAdapter;
#[cfg(target_os = "linux")]
pub use notes_literal_adapter::AgentdNotesLiteralBindings;
#[cfg(target_os = "linux")]
pub use notes_literal_adapter::AgentdNotesPreparedObjective;
#[cfg(target_os = "linux")]
pub use notes_literal_adapter::AgentdNotesRetainedIntents;
#[cfg(target_os = "linux")]
pub use notes_literal_adapter::AgentdNotesUiRuntime;
#[cfg(target_os = "linux")]
pub use notes_ui_endpoint::AgentdNotesSessionLifetime;
#[cfg(target_os = "linux")]
pub use notes_ui_endpoint::AgentdNotesUiPeer;
#[cfg(target_os = "linux")]
pub use production_launcher::AgentdProductionLaunch;
#[cfg(target_os = "linux")]
pub use production_launcher::AgentdProductionStartup;

#[cfg(target_os = "linux")]
pub use config::PreparedRootAgentdConfig;
#[cfg(target_os = "linux")]
pub use config::drop_root_native_owner_credentials;

#[cfg(target_os = "linux")]
mod desktop_thread_catalog;
#[cfg(target_os = "linux")]
mod desktop_thread_execution;
#[cfg(target_os = "linux")]
mod desktop_thread_seed;
#[cfg(target_os = "linux")]
mod desktop_thread_tool;
#[cfg(target_os = "linux")]
mod notes_action_observer;
#[cfg(target_os = "linux")]
mod notes_held_file;
#[cfg(target_os = "linux")]
mod notes_literal_control;
#[cfg(target_os = "linux")]
mod notes_literal_observation;
#[cfg(target_os = "linux")]
mod notes_literal_prepare;
#[cfg(target_os = "linux")]
mod notes_literal_receipts;
#[cfg(target_os = "linux")]
mod notes_thread_execution;
#[cfg(target_os = "linux")]
mod notes_thread_seed;
#[cfg(target_os = "linux")]
mod notes_thread_tool;
#[cfg(target_os = "linux")]
pub use desktop_thread_catalog::original_desktop_thread_tools;
#[cfg(target_os = "linux")]
pub use desktop_thread_execution::ORIGINAL_DESKTOP_THREAD_ENVIRONMENTS_CONFIG;
#[cfg(target_os = "linux")]
pub use desktop_thread_execution::ORIGINAL_DESKTOP_THREAD_EXECUTION_CONFIG;
#[cfg(target_os = "linux")]
pub use desktop_thread_seed::DesktopThreadSeedOptions;
#[cfg(target_os = "linux")]
pub use desktop_thread_seed::DesktopThreadSeedReceipt;
#[cfg(target_os = "linux")]
pub use desktop_thread_seed::seed_original_desktop_thread;
#[cfg(target_os = "linux")]
pub use desktop_thread_seed::verify_original_desktop_thread_seed;
#[cfg(target_os = "linux")]
pub use desktop_thread_tool::AgentdDesktopThreadToolRuntime;
#[cfg(target_os = "linux")]
pub use notes_literal_observation::AgentdNotesObservationRetention;
#[cfg(target_os = "linux")]
pub use notes_literal_observation::AgentdNotesSubmissionObservation;
#[cfg(target_os = "linux")]
pub use notes_literal_observation::AgentdNotesSubmissionState;
#[cfg(target_os = "linux")]
pub use notes_thread_execution::ORIGINAL_NOTES_THREAD_ENVIRONMENTS_CONFIG;
#[cfg(target_os = "linux")]
pub use notes_thread_execution::ORIGINAL_NOTES_THREAD_EXECUTION_CONFIG;
#[cfg(target_os = "linux")]
pub use notes_thread_seed::NotesThreadSeedOptions;
#[cfg(target_os = "linux")]
pub use notes_thread_seed::NotesThreadSeedReceipt;
#[cfg(target_os = "linux")]
pub use notes_thread_seed::seed_original_notes_thread;
#[cfg(target_os = "linux")]
pub use notes_thread_seed::verify_original_notes_thread_seed;
#[cfg(target_os = "linux")]
pub use notes_thread_tool::AgentdNotesThreadToolRuntime;
#[cfg(target_os = "linux")]
pub use notes_thread_tool::original_notes_thread_tools;
pub use objective_runtime::authbus_objective_claims;
pub use state::AgentdDesktopObjectiveConfig;
pub use state::AgentdNotesObjectiveConfig;
