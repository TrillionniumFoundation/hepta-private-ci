use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use crate::MomentNduParametersV1;
use crate::ResearchHistoryCalibrationV1;
use crate::ResearchHistoryExtraErrorV1;
use crate::ResearchHistoryModelV1;
use crate::ResearchMomentFirstActionV1;
use crate::ResearchMomentObservationV1;
use crate::ResearchMomentSecondActionV1;
use crate::ResearchMomentTaskV1;
use crate::ResearchMomentTerminalV1;
use crate::ResearchOccupancyBindingsV1;
use crate::ResearchOccupancyRadiusV1;
use crate::WorkControlV1;
use super::super::ResearchTerminalKernelFailureV1;
use super::super::ResearchTerminalKernelHistoryPlanV1;
use super::super::ResearchTerminalKernelModelV1;
use super::super::ResearchTerminalKernelRowV1;
use super::super::solve_research_terminal_kernel_history_controlled_v1;

pub(super) fn fixture() -> (
    ResearchMomentTaskV1, ResearchHistoryCalibrationV1, ResearchTerminalKernelModelV1,
) {
    let digest = Digest32::of_bytes(b"terminal-kernel-synthetic-v1");
    let terminal = ResearchMomentTerminalV1 {
        observation_id: StableId::new("terminal-0").unwrap(), count: 1,
        terminal_loss_ticks: 5_000_000_000, output_contract_digest: digest,
    };
    let task = ResearchMomentTaskV1 {
        parameters: MomentNduParametersV1 {
            delta: 1.0, rho: 1.0, lambda: 0.0, beta: 0.0, bound: 1.0, reward_bound: 0.0,
        },
        objective_digest: digest, generator_digest: digest,
        observation_schema_digest: digest, cost_contract_digest: digest,
        initial_context: digest,
        actions: vec![ResearchMomentFirstActionV1 {
            action_id: StableId::new("first").unwrap(), loss_rate_ticks: 0,
            observations: vec![ResearchMomentObservationV1 {
                observation_id: StableId::new("seen").unwrap(), count: 1, context_digest: digest,
                actions: vec![ResearchMomentSecondActionV1 {
                    action_id: StableId::new("second").unwrap(), loss_rate_ticks: 0,
                    outcomes: vec![terminal.clone()],
                }],
            }],
        }],
    };
    let bindings = ResearchOccupancyBindingsV1::new(
        [digest; 2], digest, [digest; 2], digest, (digest, 0), [digest; 2], [0; 2],
    );
    let mut first_joint = [[[0; 4]; 4]; 4];
    first_joint[0][0][0] = 4;
    let zero = ResearchOccupancyRadiusV1::Known(0);
    let calibration = ResearchHistoryCalibrationV1 {
        latent_states: 1, probability_bits: 2, radius_bits: 8, initial: [4, 0, 0, 0],
        initial_radius: zero,
        actions: vec![ResearchHistoryModelV1 {
            joint: first_joint, first_radii: [zero; 4], second_radii: [[[zero; 4]; 4]; 4],
        }],
        bindings, extra_error: ResearchHistoryExtraErrorV1::DeclaredUpper(0.0),
    };
    let mut rows = std::array::from_fn(|_| std::array::from_fn(|_| {
        std::array::from_fn(|_| ResearchTerminalKernelRowV1::default())
    }));
    let mut second_joint = [[[0; 4]; 4]; 4];
    second_joint[0][0][0] = 2;
    rows[0][0][0] = ResearchTerminalKernelRowV1::new(
        [Some(terminal), None, None, None], second_joint,
    );
    (task, calibration, ResearchTerminalKernelModelV1::new(
        /*next_latent_states*/ 1, /*probability_bits*/ 1, bindings, rows,
    ))
}

pub(super) fn solve(
    task: &ResearchMomentTaskV1,
    calibration: &ResearchHistoryCalibrationV1,
    second: &ResearchTerminalKernelModelV1,
) -> Result<ResearchTerminalKernelHistoryPlanV1, ResearchTerminalKernelFailureV1> {
    let control = WorkControlV1::new(/*max_duration_millis*/ 30_000, /*max_operations*/ 2_100_000).unwrap().0;
    solve_research_terminal_kernel_history_controlled_v1(task, calibration, second, &control)
}
