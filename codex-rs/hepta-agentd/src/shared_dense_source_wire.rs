//! Versioned, bounded source assertions for dense trajectory projection.
//! These input words are authorized Memory content, not authenticated original
//! agent inputs. Matching an episode/run digest cannot strengthen that claim.

use serde::Deserialize;
use serde::Serialize;

pub const SHARED_DENSE_SOURCE_PROFILE_V1: &str = "hepta.shared-dense-source.q24.v1";
pub const SHARED_DENSE_PROJECTION_PROFILE_V1: &str =
    "hepta.shared-dense-source.one-hot-terminal-q32-to-q24-nearest-even.v1";

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SharedDenseInputOriginV1 {
    AuthorizedSourceAssertion,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SharedDenseRowRoleV1 {
    Training,
    ParentAnchor,
    Retention,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SharedDenseSourceRowV1 {
    pub episode_id: String,
    pub run_snapshot_digest: [u8; 32],
    pub role: SharedDenseRowRoleV1,
    pub input_features_q24: Vec<i64>,
}

/// Canonical JSON stored as the exact granted Memory revision. No targets are
/// accepted here: selected actions and terminal values come from the ledger.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SharedDenseSourceDocumentV1 {
    pub profile: String,
    pub input_origin: SharedDenseInputOriginV1,
    pub cell_id: String,
    pub encoder_digest: [u8; 32],
    pub objective_digest: [u8; 32],
    pub unit_profile_digest: [u8; 32],
    /// This explicit order defines the head's action coordinates.
    pub action_ids: Vec<String>,
    pub rows: Vec<SharedDenseSourceRowV1>,
}
