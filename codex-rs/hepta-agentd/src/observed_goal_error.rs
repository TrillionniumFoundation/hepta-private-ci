//! Explicit selected-program feedback law. The original Memory, Observer and
//! ledger own its rows, and the original authority registries admit its fit.
//! Its new signed-feature binary head remains a research candidate; no path
//! here converts it into a canonical policy, calibrated confidence or artifact
//! adoption. The legacy 14D onehot imitation contract is unchanged.

#[path = "observed_goal_error_artifact.rs"]
mod artifact;
#[path = "observed_goal_error_artifact_lineage.rs"]
mod artifact_lineage;
#[path = "observed_goal_error_artifact_payload.rs"]
mod artifact_payload;

#[path = "observed_goal_error_feedback.rs"]
mod feedback;
#[path = "observed_goal_error_fit.rs"]
mod fit;
#[path = "observed_goal_error_model.rs"]
mod model;
#[path = "observed_goal_error_replay.rs"]
mod replay;
#[path = "observed_goal_error_score.rs"]
mod score;
#[path = "observed_goal_error_shadow.rs"]
mod shadow;
#[path = "observed_goal_error_source.rs"]
mod source;
#[path = "observed_goal_error_storage.rs"]
mod storage;
#[path = "observed_goal_error_training.rs"]
mod training;

pub use artifact::ObservedGoalErrorPublicationPinsV1;
pub use artifact::ObservedGoalErrorPublicationV1;
pub use artifact::observed_goal_error_imported_parent_manifest_v1;
pub use artifact_payload::OBSERVED_GOAL_ERROR_ARTIFACT_PROFILE_V1;
pub use artifact_payload::observed_goal_error_artifact_bytes_v1;
pub use feedback::ObservedGoalErrorEvaluatorV1;
pub use feedback::ObservedGoalErrorFeedbackConfigV1;
pub use feedback::ObservedGoalErrorFeedbackConsumerV1;
pub use feedback::ObservedGoalErrorFeedbackReceiptV1;
pub use fit::ObservedGoalErrorFitMeasurementsV1;
pub use model::ObservedGoalErrorModelV1;
pub use model::ObservedGoalErrorUpdatePlanV1;
pub use replay::ObservedGoalErrorReplayV1;
pub use score::score_cold_observed_goal_error_v1;
pub use shadow::ObservedGoalErrorShadowAuthorityV1;
pub use shadow::ObservedGoalErrorShadowV1;
pub use shadow::ProspectiveGoalErrorPoliciesV1;
pub use shadow::observed_goal_error_shadow_binding_v1;
pub use source::ObservedGoalErrorDatasetV1;
pub use source::ObservedGoalErrorSourceOwnerV1;
pub use source::ObservedGoalErrorSourceReferenceV1;
pub use storage::ObservedGoalErrorCandidateV1;
pub use storage::recover_observed_goal_error_candidate_v1;
pub use training::ObservedGoalErrorTrainingAttemptV1;
pub use training::ObservedGoalErrorTrainingExecutionV1;
pub use training::observed_goal_error_parameter_scope_v1;
pub use training::train_observed_program_goal_error_v1;

#[cfg(test)]
#[path = "observed_goal_error_artifact_tests_support.rs"]
mod artifact_tests_support;
#[cfg(test)]
#[path = "observed_goal_error_daemon_tests.rs"]
mod daemon_tests;
#[cfg(test)]
#[path = "observed_goal_error_feedback_tests.rs"]
mod feedback_tests;
#[cfg(test)]
#[path = "registered_outcome_reception_tests.rs"]
mod native_reception_tests;
#[cfg(test)]
#[path = "observed_goal_error_live_tests.rs"]
mod live_tests;
#[cfg(test)]
#[path = "observed_goal_error_math_tests.rs"]
mod math_tests;
#[cfg(test)]
#[path = "observed_goal_error_owner_tests.rs"]
mod owner_tests;
#[cfg(test)]
#[path = "observed_goal_error_prospective_tests.rs"]
mod prospective_tests;
#[cfg(test)]
#[path = "observed_goal_error_shadow_live_setup.rs"]
mod shadow_live_setup;
#[cfg(test)]
#[path = "observed_goal_error_shadow_live_tests.rs"]
mod shadow_live_tests;
#[cfg(test)]
#[path = "observed_goal_error_shadow_tests.rs"]
mod shadow_tests;
#[cfg(test)]
#[path = "observed_goal_error_test_realm.rs"]
mod test_realm;
#[cfg(test)]
#[path = "observed_goal_error_test_sources.rs"]
mod test_sources;
