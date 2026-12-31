use super::super::ResearchCalibratedHistoryPlanV1;
use super::super::ResearchHistoryCalibrationV1;
use super::super::ResearchHistoryExtraErrorV1;
use super::super::ResearchHistoryModelV1;
use super::super::ResearchHistoryPolicyBoundV1;
use super::super::solve_research_calibrated_history_controlled_v1;
use crate::MomentNduParametersV1;
use crate::ResearchMomentTaskV1;
use crate::ResearchOccupancyBindingsV1;
use crate::ResearchOccupancyRadiusV1;
use crate::WorkControlV1;
use codex_hepta_types::Digest32;
use crate::ResearchMomentFirstActionV1;
use crate::ResearchMomentObservationV1;
use crate::ResearchMomentSecondActionV1;
use crate::ResearchMomentTerminalV1;
use codex_hepta_types::StableId;

pub(super) const ZERO: ResearchOccupancyRadiusV1 = ResearchOccupancyRadiusV1::Known(0);

/// Synthetic declared laws: [first action][observation][second action terminal loss].
/// This builds no model, calibrated observation or owner receipt.
pub(super) fn fixture(
    losses: &[&[&[u64]]],
    counts: &[&[u32]],
) -> (ResearchMomentTaskV1, ResearchHistoryCalibrationV1) {
    let digest = Digest32::of_bytes(b"calibrated-history-d2-synthetic-v1");
    let actions = losses.iter().enumerate().map(|(first, observations)| {
        ResearchMomentFirstActionV1 {
            action_id: StableId::new(format!("first-{first}")).unwrap(),
            loss_rate_ticks: 0,
            observations: observations.iter().enumerate().map(|(y, choices)| {
                ResearchMomentObservationV1 {
                    observation_id: StableId::new(format!("observation-{y}")).unwrap(),
                    count: counts[first][y], context_digest: digest,
                    actions: choices.iter().enumerate().map(|(second, loss)| {
                        ResearchMomentSecondActionV1 {
                            action_id: StableId::new(format!("second-{second}")).unwrap(),
                            loss_rate_ticks: 0,
                            outcomes: vec![ResearchMomentTerminalV1 {
                                observation_id: StableId::new("terminal").unwrap(),
                                count: 1, terminal_loss_ticks: *loss,
                                output_contract_digest: digest,
                            }],
                        }
                    }).collect(),
                }
            }).collect(),
        }
    }).collect();
    let models = counts.iter().map(|row| {
        let total = row.iter().copied().map(u64::from).sum::<u64>();
        let mut joint = [[[0; 4]; 4]; 4];
        for (y, count) in row.iter().copied().enumerate() {
            assert_eq!(4 * u64::from(count) % total, 0);
            joint[0][0][y] = 4 * u64::from(count) / total;
        }
        ResearchHistoryModelV1 {
            joint, first_radii: [ZERO; 4], second_radii: [[[ZERO; 4]; 4]; 4],
        }
    }).collect();
    (
        ResearchMomentTaskV1 {
            parameters: MomentNduParametersV1 {
                delta: 1.0, rho: 1.0, lambda: 0.0, beta: 0.0, bound: 1.0,
                reward_bound: 0.0,
            },
            objective_digest: digest, generator_digest: digest,
            observation_schema_digest: digest, cost_contract_digest: digest,
            initial_context: digest, actions,
        },
        ResearchHistoryCalibrationV1 {
            latent_states: 1, probability_bits: 2, radius_bits: 8,
            initial: [4, 0, 0, 0], initial_radius: ZERO, actions: models,
            bindings: ResearchOccupancyBindingsV1::new(
                [digest; 2], digest, [digest; 2], digest, (digest, 0),
                [digest; 2], [0; 2],
            ),
            extra_error: ResearchHistoryExtraErrorV1::DeclaredUpper(0.0),
        },
    )
}

pub(super) fn control() -> WorkControlV1 {
    WorkControlV1::new(/*max_duration_millis*/ 30_000, /*max_operations*/ 2_100_000).unwrap().0
}
pub(super) fn solve(
    task: &ResearchMomentTaskV1,
    calibration: &ResearchHistoryCalibrationV1,
) -> ResearchCalibratedHistoryPlanV1 {
    solve_research_calibrated_history_controlled_v1(task, calibration, &control()).unwrap()
}
pub(super) fn selected(plan: &ResearchCalibratedHistoryPlanV1) -> &ResearchHistoryPolicyBoundV1 {
    &plan.policies[plan.selected_ordinal]
}
pub(super) fn contains(interval: [f64; 2], value: f64) {
    assert!(interval[0] <= value && value <= interval[1], "{interval:?} does not contain {value}");
}
