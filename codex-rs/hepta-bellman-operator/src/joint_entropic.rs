//! Compatibility facade over the shared pure Bellman computations.

pub use codex_hepta_bellman_core::joint_entropic::FrozenJointEntropicTargetV1;
pub use codex_hepta_bellman_core::joint_entropic::JointEntropicError;
pub use codex_hepta_bellman_core::joint_entropic::JointEntropicEstimateV1;
pub use codex_hepta_bellman_core::joint_entropic::evaluate_joint_entropic;
pub use codex_hepta_bellman_core::joint_entropic::evaluate_joint_entropic_controlled_v1;
pub(crate) use codex_hepta_bellman_core::joint_entropic::finite;
pub(crate) use codex_hepta_bellman_core::joint_entropic::sum_finite;
#[cfg(test)]
use std::collections::BTreeMap;
#[cfg(test)]
use codex_hepta_types::AuthorityPosture;
#[cfg(test)]
use codex_hepta_types::Digest32;
#[cfg(test)]
use codex_hepta_types::FixedQ32;
#[cfg(test)]
use codex_hepta_types::StableId;
#[cfg(test)]
use crate::JointWorldModelPredictionV1;
#[cfg(test)]
use crate::JointWorldModelV1;
#[cfg(test)]
use crate::WorkControlError;
#[cfg(test)]
use crate::WorkControlV1;
#[cfg(test)]
use crate::WorldModelError;
#[cfg(test)]
use crate::predict_joint_transition;
#[cfg(test)]
use crate::world_model::MAX_COMPATIBILITY_SAMPLES;
#[cfg(test)]
use codex_hepta_bellman_core::joint_entropic::finish_estimate;

#[cfg(test)]
#[path = "joint_entropic_tests.rs"]
mod tests;
