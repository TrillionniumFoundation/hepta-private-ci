//! Compatibility facade over the shared pure Bellman computations.

pub use codex_hepta_bellman_core::world_model::TabularWorldModelV1;
pub use codex_hepta_bellman_core::world_model::TransitionBranchV1;
pub use codex_hepta_bellman_core::world_model::TransitionEstimateV1;
pub use codex_hepta_bellman_core::world_model::WorldModelError;
pub use codex_hepta_bellman_core::world_model::WorldModelPredictionV1;
pub use codex_hepta_bellman_core::world_model::WorldModelSampleV1;
pub use codex_hepta_bellman_core::world_model::fit_transition_model;
pub use codex_hepta_bellman_core::world_model::fit_transition_model_controlled_v3;
pub use codex_hepta_bellman_core::world_model::predict_transition;
pub(crate) use codex_hepta_bellman_core::world_model::MAX_COMPATIBILITY_SAMPLES;
pub(crate) use codex_hepta_bellman_core::world_model::MAX_QUALIFIED_SAMPLES;
#[cfg(test)]
use codex_hepta_types::Digest32;
#[cfg(test)]
use codex_hepta_types::FixedQ32;
#[cfg(test)]
use codex_hepta_types::ProbabilityQ32;
#[cfg(test)]
use codex_hepta_types::StableId;
#[cfg(test)]
use codex_hepta_bellman_core::world_model::MAX_BRANCHES_PER_STATE_ACTION;
#[cfg(test)]
use codex_hepta_bellman_core::world_model::MAX_STATE_ACTIONS;
#[cfg(test)]
use codex_hepta_bellman_core::world_model::Q32_SCALE;

#[cfg(test)]
#[path = "world_model_tests.rs"]
mod tests;
