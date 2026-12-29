pub use agent::{
    ResearchJointPortfolioV1 as Controller, ResearchPortfolioAckV1 as Ack,
    ResearchPortfolioActionsV1 as Actions, ResearchPortfolioContextV1 as Context,
    ResearchPortfolioContractV1 as Contract, ResearchPortfolioDecisionV1 as Decision,
    ResearchPortfolioEmitV1 as Emit, ResearchPortfolioError as Error,
};
pub use bellman::{JointEntropicActionTableV1, WorkControlV1};
pub use ndu::{
    Mp1ActionV1, Mp1ActionValueV1, Mp1ConfigV1, Mp1ModalityV1, Mp1PhaseV1, Mp1PolicyV1,
    Mp1PortfolioError, Mp1SessionV1, Mp1SnapshotV1, run_mp1_research_protocol,
};

pub const NEW: fn(
    Mp1ConfigV1,
    Contract,
    &JointWorldModelV1,
    &FrozenJointEntropicTargetV1,
) -> Result<Controller, Error> = Controller::new;
pub const SNAPSHOT: fn(&Controller) -> Mp1SnapshotV1 = Controller::snapshot;
pub const BINDING: fn(&Controller) -> Digest32 = Controller::binding_digest;
pub const OUTPUTS: fn(&Controller) -> Option<[Digest32; 4]> = Controller::output_digests;
pub const DECIDE: fn(
    &mut Controller,
    Emit,
    &JointWorldModelV1,
    &FrozenJointEntropicTargetV1,
    &WorkControlV1,
) -> Result<Decision, Error> = Controller::decide;
pub const CONFIRM_REFINEMENT: fn(
    &mut Controller,
    Mp1SnapshotV1,
    Mp1ModalityV1,
    [Digest32; 4],
    Digest32,
) -> Result<Ack, Error> = Controller::confirm_refinement;
pub const CONFIRM_EMISSION: fn(
    &mut Controller,
    Mp1SnapshotV1,
    [Digest32; 4],
    Digest32,
) -> Result<Ack, Error> = Controller::confirm_emission;

pub const WORLD_DIGEST: fn(&JointWorldModelV1) -> Digest32 = JointWorldModelV1::digest;
pub const TARGET_DIGEST: fn(&FrozenJointEntropicTargetV1) -> Digest32 =
    FrozenJointEntropicTargetV1::digest;

pub fn decision_borrows(
    value: &Decision,
) -> (
    &Context,
    &Mp1SnapshotV1,
    &Emit,
    &Option<JointEntropicActionTableV1>,
    &Mp1ActionValueV1,
    &types::AuthorityPosture,
) {
    (
        &value.context,
        &value.after,
        &value.emit,
        &value.table,
        &value.selected,
        &value.authority,
    )
}
