//! Shared bounded Bellman mathematics without ledger, runtime, or execution dependencies.

#![forbid(unsafe_code)]

pub mod world_model;
pub mod joint_world_model;
pub mod joint_entropic;
pub mod joint_action_table;
pub mod work_control;

pub use world_model::TabularWorldModelV1;
pub use world_model::TransitionBranchV1;
pub use world_model::TransitionEstimateV1;
pub use world_model::WorldModelError;
pub use world_model::WorldModelPredictionV1;
pub use world_model::WorldModelSampleV1;
pub use world_model::fit_transition_model;
pub use world_model::fit_transition_model_controlled_v3;
pub use world_model::predict_transition;
pub use joint_world_model::JointSampleSourceV1;
pub use joint_world_model::JointTransitionAtomV1;
pub use joint_world_model::JointWorldModelPredictionV1;
pub use joint_world_model::JointWorldModelV1;
pub use joint_world_model::fit_joint_transition_model;
pub use joint_world_model::fit_joint_transition_model_controlled_v1;
pub use joint_world_model::predict_joint_transition;
pub use joint_entropic::FrozenJointEntropicTargetV1;
pub use joint_entropic::JointEntropicError;
pub use joint_entropic::JointEntropicEstimateV1;
pub use joint_entropic::evaluate_joint_entropic;
pub use joint_entropic::evaluate_joint_entropic_controlled_v1;
pub use joint_action_table::JointActionTableError;
pub use joint_action_table::JointEntropicActionTableV1;
pub use joint_action_table::evaluate_joint_action_table_controlled_v1;
pub use work_control::WorkCancellationV1;
pub use work_control::WorkControlError;
pub use work_control::WorkControlV1;

fn push_id(bytes: &mut Vec<u8>, value: &codex_hepta_types::StableId) {
    let raw = value.as_str().as_bytes();
    let length = u32::try_from(raw.len()).unwrap_or(u32::MAX);
    bytes.extend_from_slice(&length.to_be_bytes());
    bytes.extend_from_slice(raw);
}
