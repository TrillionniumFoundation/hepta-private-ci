//! Original predecision randomized-behavior evidence. Preparing a draw grants
//! no effect, qualification, fold independence, fitting, or adoption authority.

#[path = "prospective_behavior_controller.rs"]
mod controller;
#[path = "prospective_behavior_decision.rs"]
mod decision;
#[path = "prospective_behavior_evaluation.rs"]
mod evaluation;
#[path = "prospective_behavior_observe.rs"]
mod observe;
#[path = "prospective_behavior_prepared.rs"]
mod prepared;
#[path = "prospective_behavior_process.rs"]
mod process;
#[path = "prospective_behavior_wire.rs"]
mod wire;

pub use controller::PreparedProspectiveProgramV1;
pub use controller::ProspectiveBehaviorGeneratorV1;
pub use controller::ProspectiveBehaviorIntentV1;
pub use controller::ProspectiveGoalErrorControllerV1;
pub use evaluation::ProspectiveIpsEvidenceV1;
pub use evaluation::ProspectiveProgramCaptureV1;
pub use prepared::PreparedProspectiveBehaviorV1;
pub use process::ProspectiveBehaviorProcessConfigV1;
pub use process::ProspectiveBehaviorProcessV1;
pub use wire::ProspectiveBehaviorOwnerContextV1;
pub use wire::ProspectiveBehaviorPolicyV1;
pub use wire::ProspectiveBehaviorRequestV1;

#[cfg(test)]
#[path = "prospective_behavior_tests.rs"]
mod tests;
