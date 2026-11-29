//! Deterministic NDU feasibility, policy-bound aggregation, tolerant Pareto
//! comparison and bounded preference primitives, with a separately versioned
//! native shadow covariance regression profile.
//!
//! This crate is authority-free: an advisory recommendation or local solver
//! receipt is never an operation, independent convergence certificate,
//! selection, promotion, release or external effect. Durable projection storage
//! remains activation-gated even when its source implementation is present.

#![forbid(unsafe_code)]

mod coefficient_profile;
mod conditional_moments;
mod covariance;
mod covariance_profile;
mod error;
mod evaluation_digest;
mod evaluator;
mod feedback_generation;
mod feedback_generation_protocol;
mod fixed;
mod hardening;
mod model;
mod owner;
mod preference;
mod projection_journal;
mod projection_store;
mod protocol;
mod recursive;
mod scoring;
mod sngr_affine_shadow;
mod sngr_graph_shadow;
mod z_conversion;

pub use coefficient_profile::AdmittedNduCoefficientProfileV1;
pub use coefficient_profile::NduCoefficientProfileError;
pub use coefficient_profile::NduCoefficientProfileV1;
pub use coefficient_profile::NduCoefficientProjectionV1;
pub use coefficient_profile::admit_ndu_coefficient_profile;
pub use coefficient_profile::project_z_estimate_to_coefficient_q24;
pub use conditional_moments::ConditionalMomentSampleV1;
pub use conditional_moments::ConditionalMomentsV1;
pub use conditional_moments::estimate_conditional_moments;
pub use covariance::ZEstimateV1;
pub use covariance::solve_backward_regression;
pub use covariance_profile::AdmittedCovarianceProfileV1;
pub use covariance_profile::CovarianceConventionV1;
pub use covariance_profile::CovarianceError;
pub use covariance_profile::NduCovarianceProfileV1;
pub use covariance_profile::admit_covariance_profile;
pub use error::NduError;
pub use evaluator::canonical_evaluation_policy_digest;
pub use evaluator::canonical_scalarization_digest;
pub use evaluator::canonical_utility_profile_digest;
#[allow(
    deprecated,
    reason = "retained as an explicit source-compatibility export; product callers use the policy-bound V2 entry"
)]
pub use evaluator::evaluate_candidates;
pub use evaluator::evaluate_candidates_with_policy;
pub use evaluator::legacy_evaluation_policy;
pub use feedback_generation::FeedbackActionV1;
pub use feedback_generation::FeedbackActionValueV1;
pub use feedback_generation::FeedbackDecisionV1;
pub use feedback_generation::FeedbackGenerationConfigV1;
pub use feedback_generation::FeedbackGenerationError;
pub use feedback_generation::FeedbackGenerationSessionV1;
pub use feedback_generation::FeedbackPhaseV1;
pub use feedback_generation::FeedbackSnapshotV1;
pub use feedback_generation_protocol::run_feedback_generation_protocol;
pub use fixed::mul_q32_ties_even;
pub use hardening::NduAuditMetricsV1;
pub use hardening::NduAuthoritativeUpdateV1;
pub use hardening::NduDurableProjectionArtifactV2;
pub use hardening::NduFiltrationContractV1;
pub use hardening::NduGrantRefreshPort;
pub use hardening::NduHardeningError;
pub use hardening::NduHierarchySnapshotProofV1;
pub use hardening::NduImmutableTrainingDataBindingV1;
pub use hardening::NduProjectionArtifactKindV2;
pub use hardening::NduProjectionArtifactPort;
pub use hardening::NduProjectionCatalogActionV2;
pub use hardening::NduProjectionCatalogEntryV2;
pub use hardening::NduProjectionCatalogV2;
pub use hardening::NduRevocationPort;
pub use hardening::NduShadowPromotionPolicyV1;
pub use hardening::NduTrustedTimePort;
pub use hardening::validate_authoritative_staged_updates;
pub use model::AggregationOperator;
pub use model::AxisAggregationRule;
pub use model::AxisDirection;
pub use model::AxisLimit;
pub use model::AxisValue;
pub use model::CandidateRejectionReason;
pub use model::CandidateUtility;
pub use model::ContributionSet;
pub use model::EvaluationDisposition;
pub use model::EvaluationPolicyV1;
pub use model::FeasibilityPosture;
pub use model::NduEvaluationReceipt;
pub use model::NduEvaluationReceiptV2;
pub use model::RejectedCandidate;
pub use model::RequiredOrganSet;
pub use model::ScalarizationProfile;
pub use model::SubjectClass;
pub use model::UtilityContribution;
pub use model::UtilityProfile;
pub use owner::NduAuthenticatedOwnerV1;
pub use owner::NduOwnerContextV1;
pub use owner::NduOwnerError;
pub use owner::NduOwnerMutationV1;
pub use owner::NduProductionPolicyV1;
pub use preference::NduSolverIterationReceipt;
pub use preference::NduSolverTerminationReceipt;
pub use preference::PreferenceState;
pub use preference::SolveDisposition;
pub use preference::UpdateGeneration;
pub use preference::solve_preference_target;
pub use preference::validate_staged_updates;
pub use projection_journal::NduProjectionEntryV1;
pub use projection_journal::NduProjectionJournalError;
pub use projection_journal::NduProjectionJournalV1;
pub use projection_journal::NduProjectionKindV1;
pub use projection_store::NduProjectionStoreError;
pub use projection_store::NduProjectionStoreV1;
pub use protocol::NduIterationContextV1;
pub use protocol::NduIterationReceiptV1;
pub use protocol::bind_solver_iteration_receipt_v1;
pub use recursive::RecursiveUtilityError;
pub use recursive::RecursiveUtilityPath;
pub use recursive::RecursiveUtilityReceipt;
pub use recursive::UtilityEvent;
pub use recursive::evaluate_recursive_utility;
pub use sngr_affine_shadow::SngrAffineBoundaryShadowV1;
pub use sngr_affine_shadow::SngrAffineShadowError;
pub use sngr_affine_shadow::SngrAffineShootingReceiptShadowV1;
pub use sngr_affine_shadow::SngrAffineShootingRequestShadowV1;
pub use sngr_affine_shadow::SngrAffineSliceShadowV1;
pub use sngr_affine_shadow::naive_sngr_terminal_reset_shadow;
pub use sngr_affine_shadow::sngr_affine_continuation_shadow;
pub use sngr_affine_shadow::solve_sngr_affine_shadow;
pub use sngr_graph_shadow::SngrActionShadowV1;
pub use sngr_graph_shadow::SngrChanceShadowV1;
pub use sngr_graph_shadow::SngrGraphNodeShadowV1;
pub use sngr_graph_shadow::SngrGraphReceiptShadowV1;
pub use sngr_graph_shadow::SngrGraphShadowError;
pub use sngr_graph_shadow::SngrGraphShadowV1;
pub use sngr_graph_shadow::evaluate_sngr_graph_shadow;
pub use z_conversion::AdmittedZConversionProfileV1;
pub use z_conversion::NduZConversionProfileV1;
pub use z_conversion::ZConversionError;
pub use z_conversion::ZCoordinateConventionV1;
pub use z_conversion::ZQ24ConversionReceiptV1;
pub use z_conversion::admit_z_conversion_profile;
pub use z_conversion::convert_z_to_original_q24;
