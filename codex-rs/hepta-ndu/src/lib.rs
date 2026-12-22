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
mod generation_rollout;
mod group;
mod hardening;
// Preserve the historical 32-byte helper tests; product calls use fixed::native.
#[cfg(all(test, feature = "hia-native"))]
mod hia_native_fixed;
mod information_action;
mod model;
mod owner;
#[cfg(feature = "hia-native")]
mod pareto_native;
mod preference;
mod projection_journal;
mod projection_store;
mod protocol;
mod recursive;
#[cfg(feature = "hia-native")]
mod scalarization_native;
#[cfg(any(not(feature = "hia-native"), test))]
mod scoring;
mod shadow_system2;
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
pub use generation_rollout::GENERATION_ROLLOUT_MAX_BYTES;
pub use generation_rollout::GenerationRolloutError;
pub use generation_rollout::GenerationRolloutPinsV1;
pub use generation_rollout::GenerationRolloutReceiptV1;
pub use generation_rollout::evaluate_generation_rollout_v1;
pub use group::GroupBudgetPreflightErrorV1;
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
pub use group::canonical_group_candidate_set_digest_v1;
pub use group::canonical_group_subject_binding_digest_v1;
pub use group::decide_bound_group_continuation_v1;
pub use group::decide_group_continuation_v1;
pub use group::preflight_bound_group_future_cost_v1;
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
pub use information_action::GrossKeepChoiceV1;
pub use information_action::InformationBackupV1;
pub use information_action::InformationBranchV1;
pub use information_action::InformationChargeV1;
pub use information_action::InformationContextV1;
pub use information_action::InformationCostErrorV1;
pub use information_action::InformationCostJournalV1;
pub use information_action::InformationCostKnowledgeV1;
pub use information_action::InformationCostManifestV1;
pub use information_action::InformationCostObservationV1;
pub use information_action::InformationLawValueV1;
pub use information_action::InformationPhaseV1;
pub use information_action::InformationPreSpendV1;
pub use information_action::gross_common_keep_choice_v1;
pub use information_action::information_backup_v1;
pub use information_action::information_pre_spend_v1;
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
pub use owner::NduCurrentEvaluationV1;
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
pub use shadow_system2::MAX_NDU_SHADOW_BUDGET_MICROS_V1;
pub use shadow_system2::MAX_NDU_SHADOW_DEPTH_V1;
pub use shadow_system2::MAX_NDU_SHADOW_ID_BYTES_V1;
pub use shadow_system2::NduShadowActionV1;
pub use shadow_system2::NduShadowError;
pub use shadow_system2::NduShadowPolicyV1;
pub use shadow_system2::NduShadowRequestV1;
pub use shadow_system2::NduShadowSuggestionV1;
pub use shadow_system2::canonical_ndu_shadow_policy_digest_v1;
pub use shadow_system2::canonical_ndu_shadow_receipt_digest_v1;
pub use shadow_system2::canonical_ndu_shadow_request_digest_v1;
pub use shadow_system2::suggest_ndu_shadow_v1;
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
