//! Compatibility facade over the shared pure Bellman computations.

#[cfg(test)]
use crate::WorkControlV1;
#[cfg(test)]
use crate::WorldModelError;
#[cfg(test)]
use crate::WorldModelSampleV1;
pub use codex_hepta_bellman_core::joint_world_model::JointSampleSourceV1;
pub use codex_hepta_bellman_core::joint_world_model::JointTransitionAtomV1;
pub use codex_hepta_bellman_core::joint_world_model::JointWorldModelPredictionV1;
pub use codex_hepta_bellman_core::joint_world_model::JointWorldModelV1;
#[cfg(test)]
use codex_hepta_bellman_core::joint_world_model::MAX_JOINT_ATOMS;
pub use codex_hepta_bellman_core::joint_world_model::fit_joint_transition_model;
pub use codex_hepta_bellman_core::joint_world_model::fit_joint_transition_model_controlled_v1;
pub use codex_hepta_bellman_core::joint_world_model::predict_joint_transition;
#[cfg(test)]
use codex_hepta_types::AuthorityPosture;
#[cfg(test)]
use codex_hepta_types::Digest32;
#[cfg(test)]
use codex_hepta_types::FixedQ32;
#[cfg(test)]
use codex_hepta_types::ProbabilityQ32;
#[cfg(test)]
use codex_hepta_types::StableId;

#[cfg(test)]
#[path = "joint_world_model_tests.rs"]
mod tests;
