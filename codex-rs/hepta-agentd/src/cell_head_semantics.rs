//! Explicit direct Encoder-output / Q24 / one-hot CellHead semantics.
//!
//! These records declare meanings; they do not establish that the meanings are
//! true. An independently signed selection permits exact record loading only.
//! Existing source, learning-scope, evaluation and adoption owners remain
//! mandatory. A returned declaration is numeric input, never a training permit.

use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactSelectionError;
use codex_hepta_learning_artifacts::CellParameterBundleErrorV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_neuron::AnchoredHeadPriorV1;
use codex_hepta_neuron::AnchoredHeadRidgeErrorV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::HeadLearningErrorV1;
use codex_hepta_neuron::anchored_head_ridge_objective_v1;
use codex_hepta_neuron::trajectory_head_target_units_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellHeadPublicationErrorV1;

#[path = "cell_head_semantic_record.rs"]
mod record;
#[path = "cell_head_semantic_owner.rs"]
mod owner;
pub use owner::LoadedCellHeadSemanticRecordV1;
pub use owner::PreparedCellHeadSemanticRecordV1;

const SCHEMA: &str = "hepta.cell-head.semantic-record.direct-q24-one-hot.v1";
const MAX_BYTES: usize = 16 * 1024;

pub fn cell_head_semantic_record_schema_v1() -> Digest32 {
    Digest32::of_bytes(SCHEMA.as_bytes())
}

/// A numeric profile, not semantic or source authorization. Coordinate j is
/// the unchanged j-th output of the named SharedEncoder. Every feature uses
/// raw Q24 identity units; a chosen action has target 2^24 and other rows zero.
/// The caller explicitly supplies row order. No activation_index is consulted.
pub fn cell_head_direct_q24_contract_v1(
    head: &CellHeadV1,
    ordered_action_ids: Vec<StableId>,
    lambda_q24: i64,
) -> Result<HeadLearningContractV1, CellHeadSemanticErrorV1> {
    let prior = AnchoredHeadPriorV1::from_cell_head(head, ordered_action_ids.clone(), lambda_q24)?;
    let contract = HeadLearningContractV1 {
        encoder_digest: head.encoder_digest(),
        feature_schema_digest: Digest32::of_parts(&[
            b"hepta.cell-head.features.shared-output-complete-ordered.v1\0",
            head.encoder_digest().as_array(),
            &(head.input_width() as u64).to_be_bytes(),
        ]),
        normalization_digest: Digest32::of_bytes(b"hepta.cell-head.normalization.q24-identity.v1\0"),
        target_units_digest: trajectory_head_target_units_v1(),
        objective_digest: anchored_head_ridge_objective_v1(),
        prior_digest: prior.digest(),
        generation: head.generation(),
        feature_width: head.input_width(),
        action_ids: ordered_action_ids,
    };
    contract.digest()?;
    contract.require_head(head)?;
    Ok(contract)
}

#[derive(Debug, thiserror::Error)]
pub enum CellHeadSemanticErrorV1 {
    #[error("cell head semantic binding: {0}")]
    Binding(&'static str),
    #[error("cell head semantic record encoding: {0}")]
    Encoding(#[from] serde_json::Error),
    #[error("current published head: {0}")]
    Head(#[from] CellHeadPublicationErrorV1),
    #[error("cell bundle: {0}")]
    Bundle(#[from] CellParameterBundleErrorV1),
    #[error("artifact owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("artifact selection: {0}")]
    Selection(#[from] ArtifactSelectionError),
    #[error("artifact manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("pinned record: {0}")]
    Pin(#[from] PinnedCandidateLoadError),
    #[error("learning contract: {0}")]
    Contract(#[from] HeadLearningErrorV1),
    #[error("actual numeric prior: {0}")]
    Prior(#[from] AnchoredHeadRidgeErrorV1),
}
