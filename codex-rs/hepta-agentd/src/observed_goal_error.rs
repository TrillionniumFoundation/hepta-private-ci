//! Explicit selected-program feedback law. The original Memory, Observer and
//! ledger own its rows, and the original authority registries admit its fit.
//! Its new signed-feature binary head remains a research candidate; no path
//! here converts it into a canonical policy, calibrated confidence or artifact
//! adoption. The legacy 14D onehot imitation contract is unchanged.

#[path = "observed_goal_error_artifact.rs"]
mod artifact;
#[path = "observed_goal_error_artifact_payload.rs"]
mod artifact_payload;
#[path = "observed_goal_error_feature.rs"]
mod feature;
#[path = "observed_goal_error_fit.rs"]
mod fit;
#[path = "observed_goal_error_inference.rs"]
mod inference;
#[path = "observed_goal_error_model.rs"]
mod model;
#[path = "observed_goal_error_pair.rs"]
mod pair;
#[path = "observed_goal_error_source.rs"]
mod source;
#[path = "observed_goal_error_storage.rs"]
mod storage;
#[path = "observed_goal_error_training.rs"]
mod training;

pub use artifact::RegisteredObservedGoalErrorResearchV1;
pub use artifact_payload::FrozenObservedGoalErrorArtifactV1;
pub use artifact_payload::ObservedGoalErrorArtifactProfileV1;
pub use feature::ObservedGoalErrorFeatureV1;
pub use fit::ObservedGoalErrorFitMeasurementsV1;
pub use model::ObservedGoalErrorModelV1;
pub use model::ObservedGoalErrorUpdatePlanV1;
pub use pair::RegisteredObservedGoalErrorPairV1;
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
#[path = "observed_goal_error_artifact_tests.rs"]
mod artifact_tests;
#[cfg(test)]
#[path = "observed_goal_error_feature_tests.rs"]
mod feature_tests;
#[cfg(test)]
#[path = "observed_goal_error_inference_tests.rs"]
mod inference_tests;
#[cfg(test)]
#[path = "observed_goal_error_math_tests.rs"]
mod math_tests;
#[cfg(test)]
#[path = "observed_goal_error_owner_tests.rs"]
mod owner_tests;
#[cfg(test)]
#[path = "observed_goal_error_test_realm.rs"]
mod test_realm;
#[cfg(test)]
#[path = "observed_goal_error_test_sources.rs"]
mod test_sources;
