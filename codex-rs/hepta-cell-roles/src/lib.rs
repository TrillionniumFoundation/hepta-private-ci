//! Thin, typed adapters for the semantic cell roles.
//!
//! This crate deliberately owns no runtime, store, route, authority, artifact,
//! or promotion lifecycle.  It converts receipts from existing owners into the
//! shared [`codex_hepta_types::CellStepReceiptV1`] contract so a circuit can compose
//! Representation, MemoryRead, Predictor, Value, and Evaluator roles without
//! making each role a new process or persistence owner.
#![forbid(unsafe_code)]

mod adapter_context;
mod representation;
mod memory_read;
mod predictor;
mod value;
mod evaluator;
mod role_mapping;
mod decision;
mod decision_validation;
mod qualification_records;
mod role_qualification;
mod role_gates;
mod metric_policy;
mod role_split_admission;
mod role_split_metrics;
mod proposal_planner;

pub use adapter_context::CELL_ROLE_ADAPTER_SCHEMA_V1;
pub use adapter_context::CellAdapterContextV1;
pub use adapter_context::CellRoleAdapterErrorV1;
pub use adapter_context::CellRoleStepV1;
pub use representation::RepresentationResultV1;
pub use representation::RepresentationAdapterV1;
pub use memory_read::MemoryReadResultV1;
pub use memory_read::MemoryReadAdapterV1;
pub use predictor::PredictorResultV1;
pub use predictor::PredictorAdapterV1;
pub use value::ValueResultV1;
pub use value::ValueAdapterV1;
pub use evaluator::EvaluatorResultV1;
pub use evaluator::EvaluatorAdapterV1;
pub use role_mapping::default_owner_module;
pub use role_mapping::role_schema_digest;
pub use decision::DECISION_SCHEMA_V1;
pub use decision::DECISION_OWNER_MODULE;
pub use decision::DecisionPolicyBindingV1;
pub use decision::DecisionAuthenticationBindingV1;
pub use decision::DecisionExecutionBindingV1;
pub use decision::DecisionResultV1;
pub use decision::DecisionAdapterErrorV1;
pub use decision::DecisionAdapterV1;
pub use decision::DecisionExecutionOwnerV1;
pub use decision::DecisionProjectionOwnerV1;
pub use qualification_records::ROLE_QUALIFICATION_HARNESS_SCHEMA_V1;
pub use qualification_records::RoleQualificationEvidenceOriginV1;
pub use qualification_records::RoleQualificationArtifactReceiptV1;
pub use qualification_records::RoleQualificationFaultKindV1;
pub use qualification_records::RoleQualificationFaultReceiptV1;
pub use qualification_records::RoleIndependentEvaluatorDispositionV1;
pub use qualification_records::RoleIndependentEvaluatorReceiptV1;
pub use qualification_records::RoleQualificationOwnerErrorV1;
pub use qualification_records::RoleQualificationOwnerV1;
pub use qualification_records::RoleQualificationReceiptV1;
pub use qualification_records::RoleQualificationErrorV1;
pub use role_qualification::RoleQualificationHarnessV1;
pub use role_gates::CellRoleGateErrorV1;
pub use role_gates::CellRoleMetricKindV1;
pub use role_gates::CellRoleMetricProfileV1;
pub use role_gates::CellRoleMetricReceiptV1;
pub use role_gates::CellRoleMetricUnitV1;
pub use role_gates::CellRoleMetricV1;
pub use role_gates::CellRoleStateTransformKindV1;
pub use role_gates::CellRoleStateTransformV1;
pub use role_gates::CellRoleTransitionModeV1;
pub use role_gates::CellRoleTransitionV1;
pub use role_gates::ROLE_GATES_SCHEMA_V1;
pub use metric_policy::ROLE_METRIC_DECISION_SCHEMA_V1;
pub use metric_policy::ROLE_METRIC_POLICY_SCHEMA_V1;
pub use metric_policy::RoleMetricAcceptancePolicyV1;
pub use metric_policy::RoleMetricDecisionDispositionV1;
pub use metric_policy::RoleMetricDecisionReceiptV1;
pub use metric_policy::RoleMetricDirectionV1;
pub use metric_policy::RoleMetricPolicyErrorV1;
pub use metric_policy::RoleMetricThresholdV1;
pub use role_split_admission::ROLE_SPLIT_ADMISSION_SCHEMA_V1;
pub use role_split_admission::RoleSplitAdmissionErrorV1;
pub use role_split_admission::RoleSplitAdmissionEvidenceV1;
pub use role_split_admission::RoleSplitAdmissionReceiptV1;
pub use role_split_admission::RoleSplitAdmissionV1;
pub use role_split_metrics::ROLE_SPLIT_METRIC_BINDING_SCHEMA_V1;
pub use role_split_metrics::RoleSplitMetricAdmissionReceiptV1;
pub use role_split_metrics::RoleSplitMetricAdmissionV1;
pub use role_split_metrics::RoleSplitMetricBindingErrorV1;
pub use role_split_metrics::RoleSplitMetricBindingSetV1;
pub use role_split_metrics::RoleSplitMetricObservationBindingV1;
pub use proposal_planner::CELL_SPLIT_PROPOSAL_PLANNER_SCHEMA_V1;
pub use proposal_planner::CELL_SPLIT_PROPOSAL_SIGNAL_SCHEMA_V1;
pub use proposal_planner::CellSplitProposalGovernanceV1;
pub use proposal_planner::CellSplitProposalPlannerErrorV1;
pub use proposal_planner::CellSplitProposalPlannerV1;
pub use proposal_planner::CellSplitProposalSignalV1;

mod learned_runtime;
mod plasticity_receipt;

pub use learned_runtime::LearnedRoleDecisionInputV1;
pub use learned_runtime::LearnedRoleRuntimeErrorV1;
pub use learned_runtime::LearnedRoleRuntimeExecutionV1;
pub use learned_runtime::LearnedRoleRuntimeInputV1;
pub use learned_runtime::LearnedRoleRuntimeOutputV1;
pub use plasticity_receipt::PlasticityCandidateQualificationReceiptV1;

mod plasticity_receipt_verification;

pub use plasticity_receipt_verification::PlasticityCandidateQualificationVerificationErrorV1;
pub use plasticity_receipt_verification::verify_plasticity_candidate_qualification_v1;

#[cfg(test)]
#[path = "adapter_tests.rs"]
mod tests;
