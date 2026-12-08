//! A new readout's actual selected-software feedback. This profile starts from
//! authored constants; it never imports a legacy trained head or target.
use crate::{AuthoredGoalErrorRootV1, SemanticPredictionResultV1 as Result};
use codex_hepta_types::Digest32;

#[path = "fresh_goal_error_original.rs"]
mod original;
#[path = "fresh_goal_error_program.rs"]
mod program;
#[path = "fresh_goal_error_authentication.rs"]
mod authentication;
#[path = "fresh_goal_error_dataset.rs"]
mod dataset;
pub(crate) use dataset::{FreshGoalErrorDatasetV1, FreshGoalErrorReferenceV1};
#[path = "fresh_goal_error_live.rs"]
mod live;
pub(crate) use live::{FreshGoalErrorLiveV1, FreshGoalErrorUseV1};
#[path="fresh_goal_error_numerical_source.rs"]
mod numerical_source;
pub(crate) use numerical_source::ReadoutNumericalSourceEntryV1;
#[path = "fresh_goal_error_model.rs"]
mod model;
#[path = "fresh_goal_error_fit.rs"]
mod fit;
#[path = "fresh_goal_error_numeric_wire.rs"]
mod numeric_wire;
#[path = "fresh_goal_error_continuation.rs"]
mod continuation;
pub(crate) use continuation::CompleteGoalErrorReadoutV2;
pub(crate) use model::{FreshGoalErrorFitPlanV1, FreshGoalErrorReadoutV1};
#[cfg(unix)]
#[path = "fresh_goal_error_training.rs"]
mod training;
#[cfg(unix)]
pub(crate) use training::{FreshGoalErrorTrainingAttemptV1, FreshGoalErrorTrainingCaptureV1, train_fresh_goal_error_v1};
#[path = "fresh_goal_error_recovery.rs"]
mod recovery;
#[path="fresh_goal_error_freeze_wire.rs"]
mod freeze_wire;
#[path="fresh_goal_error_runtime.rs"]
mod runtime;
pub(crate) use runtime::PreparedFreshGoalErrorRuntimeV1;
pub(crate) use recovery::recover_fresh_readout_original_v1;
#[cfg(unix)]
#[path="fresh_goal_error_artifact.rs"]
mod artifact;
#[cfg(unix)]
pub(crate) use artifact::{DecodedFreshReadoutArtifactV1,FreshReadoutArtifactMaterialV1,BUNDLE_PROFILE};
#[cfg(unix)]
#[path="fresh_goal_error_recorded_provenance.rs"]
mod recorded_provenance;
#[cfg(unix)]
#[path="fresh_goal_error_recorded_sources.rs"]
mod recorded_sources;
#[cfg(unix)]
pub(crate) use recorded_sources::{RecordedFreshReadoutSourcesV1,RecordedFreshReadoutLiveV1};
#[cfg(unix)]
#[path="fresh_goal_error_source_session.rs"]
mod source_session;
#[cfg(unix)]
pub(crate) use source_session::{PreparedReadoutSourceSessionV2,SignedReadoutSourceSessionV2};
#[cfg(unix)]
pub(crate) use source_session::{ReadoutSourceSessionRecoveryPinsV2,RecoveredReadoutSourceSessionV2};
#[cfg(test)]
pub(crate) use source_session::recheck_source_session_window;
#[cfg(unix)]
#[path="fresh_goal_error_source_issue.rs"]
mod source_issue;
#[cfg(unix)]
pub(crate) use source_issue::{IssuedReadoutSourceSessionV2,ReadoutSourceSessionIssueAttemptV2};
#[cfg(unix)]
#[path="fresh_goal_error_source_live.rs"]
mod source_live;
#[cfg(unix)]
pub(crate) use source_live::{ReadoutSourceSessionLiveV2,ReadoutSourceSessionUseV2};
#[cfg(unix)]
pub(crate) use source_live::{ReadoutDecisionSourceEntryV1,OriginalReadoutDecisionAppendV1};
#[cfg(target_os="linux")]
pub(crate) use source_live::{ReadoutProgramSourceEntryV1,ReadoutProgramPairReturnV1};
#[cfg(unix)]
#[path="fresh_goal_error_continued_sources.rs"]
mod continued_sources;
#[cfg(unix)]
pub(crate) use continued_sources::PreparedContinuedReadoutSourcesV2;
#[cfg(unix)]
#[path="fresh_goal_error_continued_issue.rs"]
mod continued_issue;
#[cfg(unix)]
pub(crate) use continued_issue::{RecordedContinuedReadoutSourcesV2,IssuedContinuedReadoutSourcesV2,ContinuedReadoutSourceIssueAttemptV2};
#[cfg(unix)]
#[path="fresh_goal_error_continued_live.rs"]
mod continued_live;
#[cfg(unix)]
pub(crate) use continued_live::{ContinuedReadoutLiveV2,ContinuedNumericalSourceUseV2};
#[cfg(unix)]
#[path="fresh_goal_error_continued_authority.rs"]
mod continued_authority;
#[cfg(unix)]
#[path="fresh_goal_error_continued_training.rs"]
mod continued_training;
#[cfg(unix)]
pub(crate) use continued_training::{ContinuedReadoutTrainingAttemptV2,ContinuedReadoutTrainingCaptureV2,train_continued_goal_error_v2};
#[cfg(unix)]
#[path="fresh_goal_error_continued_codec.rs"]
mod continued_codec;
#[cfg(unix)]
pub(crate) use continued_codec::{DecodedContinuedReadoutArtifactV2,CONTINUED_BUNDLE_PROFILE};
#[cfg(unix)]
#[path="fresh_goal_error_continued_material.rs"]
mod continued_material;
#[cfg(unix)]
pub(crate) use continued_material::{ContinuedReadoutArtifactMaterialV2,ContinuedReadoutMaterialAttemptV2};
#[cfg(unix)]
#[path="fresh_goal_error_continued_publication_source.rs"]
mod continued_publication_source;

pub(crate) const RECIPE: &str = "hepta.fresh-readout.actual-selected-software-failure.dev-fit.v1";

/// Not caller-constructible. One actual selected program gives one binary
/// target. Other candidate activations supply no counterfactual labels.
#[derive(Clone, Debug, PartialEq, serde::Serialize)]
pub(crate) struct FreshGoalErrorRowV1 {
    relation: String,
    decision_event: String,
    outcome_event: String,
    selected_candidate: String,
    feature_operation: String,
    outcome_operation: String,
    feature_f32le_sha256: String,
    semantic_source: String,
    outcome_source: String,
    signed_source: String,
    features: Vec<f32>,
    goal_error: bool,
}
