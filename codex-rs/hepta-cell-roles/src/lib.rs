//! Semantic cell-role adapters and repository qualification owners.
//!
//! Adapters convert receipts from existing owners into the shared
//! [`codex_hepta_types::CellStepReceiptV1`] contract. The crate also includes deterministic
//! qualification owners and bounded snapshot/WAL implementations for testing
//! lifecycle, restart and fault contracts. Integrating these components does
//! not connect them to product dispatch, grant authority or establish the
//! external target-host evidence described in `ROLE_PRODUCTION.md`.
#![forbid(unsafe_code)]

mod action_proposal;
mod circuit_roles;
mod cognitive_closure;
mod communication;
mod control_backend;
mod control_owner;
mod decision_owner;
mod plasticity;
mod production_owner;

mod adapter_context;
mod decision;
mod decision_validation;
mod evaluator;
mod memory_read;
mod metric_policy;
mod predictor;
mod proposal_planner;
mod qualification_records;
mod representation;
mod role_gates;
mod role_mapping;
mod role_qualification;
mod role_split_admission;
mod role_split_metrics;
mod value;

pub use adapter_context::CELL_ROLE_ADAPTER_SCHEMA_V1;
pub use adapter_context::CellAdapterContextV1;
pub use adapter_context::CellRoleAdapterErrorV1;
pub use adapter_context::CellRoleStepV1;
pub use decision::DECISION_OWNER_MODULE;
pub use decision::DECISION_SCHEMA_V1;
pub use decision::DecisionAdapterErrorV1;
pub use decision::DecisionAdapterV1;
pub use decision::DecisionAuthenticationBindingV1;
pub use decision::DecisionExecutionBindingV1;
pub use decision::DecisionExecutionOwnerV1;
pub use decision::DecisionPolicyBindingV1;
pub use decision::DecisionProjectionOwnerV1;
pub use decision::DecisionResultV1;
pub use evaluator::EvaluatorAdapterV1;
pub use evaluator::EvaluatorResultV1;
pub use memory_read::MemoryReadAdapterV1;
pub use memory_read::MemoryReadResultV1;
pub use metric_policy::ROLE_METRIC_DECISION_SCHEMA_V1;
pub use metric_policy::ROLE_METRIC_POLICY_SCHEMA_V1;
pub use metric_policy::RoleMetricAcceptancePolicyV1;
pub use metric_policy::RoleMetricDecisionDispositionV1;
pub use metric_policy::RoleMetricDecisionReceiptV1;
pub use metric_policy::RoleMetricDirectionV1;
pub use metric_policy::RoleMetricPolicyErrorV1;
pub use metric_policy::RoleMetricThresholdV1;
pub use predictor::PredictorAdapterV1;
pub use predictor::PredictorResultV1;
pub use proposal_planner::CELL_SPLIT_PROPOSAL_PLANNER_SCHEMA_V1;
pub use proposal_planner::CELL_SPLIT_PROPOSAL_SIGNAL_SCHEMA_V1;
pub use proposal_planner::CellSplitProposalGovernanceV1;
pub use proposal_planner::CellSplitProposalPlannerErrorV1;
pub use proposal_planner::CellSplitProposalPlannerV1;
pub use proposal_planner::CellSplitProposalSignalV1;
pub use qualification_records::ROLE_QUALIFICATION_HARNESS_SCHEMA_V1;
pub use qualification_records::RoleIndependentEvaluatorDispositionV1;
pub use qualification_records::RoleIndependentEvaluatorReceiptV1;
pub use qualification_records::RoleQualificationArtifactReceiptV1;
pub use qualification_records::RoleQualificationErrorV1;
pub use qualification_records::RoleQualificationEvidenceOriginV1;
pub use qualification_records::RoleQualificationFaultKindV1;
pub use qualification_records::RoleQualificationFaultReceiptV1;
pub use qualification_records::RoleQualificationOwnerErrorV1;
pub use qualification_records::RoleQualificationOwnerV1;
pub use qualification_records::RoleQualificationReceiptV1;
pub use representation::RepresentationAdapterV1;
pub use representation::RepresentationResultV1;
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
pub use role_mapping::default_owner_module;
pub use role_mapping::role_schema_digest;
pub use role_qualification::RoleQualificationHarnessV1;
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
pub use value::ValueAdapterV1;
pub use value::ValueResultV1;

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

pub use action_proposal::ACTION_PROPOSAL_EXECUTION_ALLOWED_V1;
pub use action_proposal::ACTION_PROPOSAL_SCHEMA_V1;
pub use action_proposal::ActionProposalAdapterV1;
pub use action_proposal::ActionProposalErrorV1;
pub use action_proposal::ActionProposalExecutionModeV1;
pub use action_proposal::ActionProposalQualificationReceiptV1;
pub use action_proposal::ActionProposalResultV1;
pub use action_proposal::ActionProposalV1;
pub use circuit_roles::*;
pub use cognitive_closure::*;
pub use communication::COMMUNICATION_OWNER_MODULE;
pub use communication::COMMUNICATION_SCHEMA_V1;
pub use communication::CommunicationAdapterV1;
pub use communication::CommunicationEnvelopeV1;
pub use communication::CommunicationErrorV1;
pub use communication::CommunicationMessageV1;
pub use communication::CommunicationQualificationReceiptV1;
pub use communication::CommunicationReplayReceiptV1;
pub use communication::CommunicationResultV1;
pub use communication::CommunicationRouteBindingV1;
pub use control_backend::*;
pub use control_owner::*;
pub use decision_owner::DecisionCellExecutionV1;
pub use decision_owner::DecisionCellOwnerErrorV1;
pub use decision_owner::DecisionCellOwnerV1;
pub use decision_owner::DecisionCellStateV1;
pub use plasticity::*;
pub use production_owner::*;

use adapter_context::digest_bytes;
use adapter_context::step_receipt;
