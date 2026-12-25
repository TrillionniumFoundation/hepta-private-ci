//! Explicit Source16d advisory receipt and group-budget protocols.
//!
//! This profile retains the source branch's public receipt layouts, raw
//! floating-point encoding, source-bound solve interface and group trace
//! contract. None of these receipts confer authority. There is no implicit
//! conversion or fallback into the current crate-root evidence APIs.

mod evidence_v2;
mod group;
#[path = "../legacy_protocol.rs"]
mod legacy_protocol;
mod observation_adapter;
mod protocol;
#[path = "../protocol_v2.rs"]
mod protocol_v2;
mod z_conversion;

pub use evidence_v2::NduEvidenceV2Error;
pub use evidence_v2::NduIterationReceiptV2 as NduMigratedIterationReceiptV2;
pub use evidence_v2::ZQ24ConversionReceiptV2;
pub use evidence_v2::bind_solver_iteration_receipt_v2 as bind_legacy_solver_iteration_receipt_v2;
pub use evidence_v2::convert_z_to_original_q24_v2;
pub use evidence_v2::migrate_iteration_receipt_v1;
pub use evidence_v2::migrate_z_q24_receipt_v1;
pub use evidence_v2::validate_iteration_receipt_v1;
pub use evidence_v2::validate_z_q24_receipt_v1;
pub use group::GroupBudgetPreflightV1;
pub use group::GroupCellObservationV1;
pub use group::GroupContinuationCandidateV1;
pub use group::GroupDecisionTraceV1;
pub use group::GroupNduSubjectV1;
pub use group::GroupSubjectClassV1;
pub use group::GroupSystem2DecisionV1;
pub use group::GroupSystem2Error;
pub use group::MAX_GROUP_CANDIDATES_V1;
pub use group::MAX_GROUP_CELLS_V1;
pub use group::MAX_GROUP_ID_BYTES_V1;
pub use group::MAX_GROUP_RUN_ID_BYTES_V1;
pub use group::canonical_group_subject_binding_digest_v1;
pub use group::decide_group_continuation_v1;
pub use group::preflight_group_future_cost_v1;
pub use legacy_protocol::NduIterationReceiptV1 as NduLegacyIterationReceiptV1;
pub use legacy_protocol::bind_solver_iteration_receipt_v1 as bind_legacy_solver_iteration_receipt_v1;
pub use observation_adapter::group_cell_observation_from_evidence_v1;
pub use protocol::NduIterationContextV1;
pub use protocol::NduIterationReceiptV1;
pub use protocol::bind_solver_iteration_receipt_v1;
pub use protocol::solve_preference_target_with_context_v1;
pub use protocol_v2::NduIterationReceiptV2;
pub use protocol_v2::NduSourceBoundSolverIterationReceiptV2;
pub use protocol_v2::bind_solver_iteration_receipt_v2;
pub use protocol_v2::solve_preference_target_with_context_v2;
pub use z_conversion::AdmittedZConversionProfileV1;
pub use z_conversion::NduZConversionProfileV1;
pub use z_conversion::ZConversionError;
pub use z_conversion::ZCoordinateConventionV1;
pub use z_conversion::ZQ24ConversionReceiptV1;
pub use z_conversion::admit_z_conversion_profile;
pub use z_conversion::convert_z_to_original_q24;

#[cfg(test)]
#[path = "profile_boundary_tests.rs"]
mod profile_boundary_tests;

// Explicit Source16d numeric/advisory protocols; no current-profile conversions.
mod coefficient_profile;
mod fbsde_evidence;
mod fbsde_training;
mod output_portfolio;
mod output_portfolio_types;

pub use coefficient_profile::AdmittedNduCoefficientProfileV1;
pub use coefficient_profile::NduCoefficientProfileError;
pub use coefficient_profile::NduCoefficientProfileV1;
pub use coefficient_profile::NduCoefficientProjectionV1;
pub use coefficient_profile::admit_ndu_coefficient_profile;
pub use coefficient_profile::project_z_estimate_to_coefficient_q24;
pub use coefficient_profile::validate_ndu_coefficient_projection_v1;
pub use fbsde_evidence::NduFbsdeIndependentAcceptanceReceiptV2;
pub use fbsde_evidence::NduFbsdeIndependentEvidenceErrorV2;
pub use fbsde_evidence::NduFbsdeIndependentEvidenceV2;
pub use fbsde_evidence::NduFbsdeRollbackPolicyV1;
pub use fbsde_evidence::NduFbsdeRollbackReceiptV1;
pub use fbsde_evidence::NduFbsdeRuntimeObservationV1;
pub use fbsde_evidence::evaluate_fbsde_rollback_v1;
pub use fbsde_evidence::seal_fbsde_independent_acceptance_v2;
pub use fbsde_training::AdmittedNduFbsdeTrainingPolicyV1;
pub use fbsde_training::NduFbsdeDatasetSnapshotV1;
pub use fbsde_training::NduFbsdeFoldV1;
pub use fbsde_training::NduFbsdeMetricsV1;
pub use fbsde_training::NduFbsdePublicationBindingV1;
pub use fbsde_training::NduFbsdeReferenceReceiptV1;
pub use fbsde_training::NduFbsdeShadowEvidenceV1;
pub use fbsde_training::NduFbsdeShadowGateReceiptV1;
pub use fbsde_training::NduFbsdeShadowPolicyV1;
pub use fbsde_training::NduFbsdeShadowStageV1;
pub use fbsde_training::NduFbsdeStepV1;
pub use fbsde_training::NduFbsdeTimeSliceV1;
pub use fbsde_training::NduFbsdeTrainingCandidateV1;
pub use fbsde_training::NduFbsdeTrainingError;
pub use fbsde_training::NduFbsdeTrainingPolicyV1;
pub use fbsde_training::NduFbsdeTrajectoryV1;
pub use fbsde_training::admit_ndu_fbsde_training_policy_v1;
pub use fbsde_training::bind_ndu_fbsde_publication_v1;
pub use fbsde_training::evaluate_ndu_fbsde_shadow_gate_v1;
pub use fbsde_training::reference_evaluate_ndu_fbsde_v1;
pub use fbsde_training::seal_ndu_fbsde_dataset_v1;
pub use fbsde_training::train_discrete_ndu_fbsde_v1;
pub use output_portfolio::output_efficient_frontier_v1;
pub use output_portfolio::select_output_portfolio_v1;
pub use output_portfolio::verify_output_portfolio_receipt_v1;
pub use output_portfolio_types::OutputPortfolioAllocationV1;
pub use output_portfolio_types::OutputPortfolioBudgetV1;
pub use output_portfolio_types::OutputPortfolioCandidateV1;
pub use output_portfolio_types::OutputPortfolioContextV1;
pub use output_portfolio_types::OutputPortfolioDispositionV1;
pub use output_portfolio_types::OutputPortfolioFrontierPointV1;
pub use output_portfolio_types::OutputPortfolioSelectionReceiptV1;
pub use output_portfolio_types::OutputProtocolV1;
pub use output_portfolio_types::SemanticRiskEstimateV1;

#[cfg(test)]
mod coefficient_boundary_tests;
