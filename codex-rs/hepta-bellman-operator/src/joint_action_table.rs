//! Compatibility facade over the shared pure Bellman computations.

pub use codex_hepta_bellman_core::joint_action_table::JointActionTableError;
pub use codex_hepta_bellman_core::joint_action_table::JointEntropicActionTableV1;
pub use codex_hepta_bellman_core::joint_action_table::evaluate_joint_action_table_controlled_v1;
#[cfg(test)]
use codex_hepta_types::AuthorityPosture;
#[cfg(test)]
use codex_hepta_types::Digest32;
#[cfg(test)]
use codex_hepta_types::StableId;
#[cfg(test)]
use crate::FrozenJointEntropicTargetV1;
#[cfg(test)]
use crate::JointEntropicError;
#[cfg(test)]
use crate::JointWorldModelV1;
#[cfg(test)]
use crate::WorkControlError;
#[cfg(test)]
use crate::WorkControlV1;
#[cfg(test)]
use crate::WorldModelError;
#[cfg(test)]
use crate::evaluate_joint_entropic_controlled_v1;

#[cfg(test)]
#[path = "joint_action_table_tests.rs"]
mod tests;
