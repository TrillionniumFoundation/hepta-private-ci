use super::super::RiskFilterShapeV1;
use super::super::RiskObservationAtomV1;
use super::*;
use codex_hepta_types::StableId;

// Tuple columns: state, action, successor, observation, count, net reward.
type Row = (usize, usize, usize, usize, u32, f64);

fn frozen(shape: RiskFilterShapeV1, rows: Vec<Row>) -> FrozenRiskObservationModelV1 {
    FrozenRiskObservationModelV1::new(
        StableId::new("finite-risk-planner").unwrap(),
        Digest32::of_bytes(b"joint-hidden-reward-index-contract"),
        shape,
        std::f64::consts::LN_2,
        rows.into_iter()
            .map(
                |(state, action, successor, observation, count, net_reward)| {
                    RiskObservationAtomV1 {
                        state,
                        action,
                        successor,
                        observation,
                        count,
                        net_reward,
                    }
                },
            )
            .collect(),
    )
    .unwrap()
}

fn close(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() <= 2e-13 * expected.abs().max(1.0),
        "{actual} != {expected}"
    );
}

fn control() -> WorkControlV1 {
    WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 65_536,
    )
    .unwrap()
    .0
}

// Independent full-policy and physical-path oracle for two stages/two labels.
// It never calls observe, a risk update, or the planner's Bellman recursion.
fn two_stage_oracle(
    model: &FrozenRiskObservationModelV1,
    prior: &[f64],
    request: &RiskFiniteHorizonRequestV1,
) -> (usize, f64, usize) {
    assert_eq!(model.shape.observations, 2);
    let mut best = (usize::MAX, f64::INFINITY, 0);
    for root in &request.actions_by_stage[0] {
        for left in &request.actions_by_stage[1] {
            for right in &request.actions_by_stage[1] {
                let continuation = [*left, *right];
                let feasible = continuation.iter().all(|next| {
                    request.action_costs[*root]
                        + request.action_costs[*next]
                        + request.terminal_reserve
                        <= request.budget
                });
                if !feasible {
                    continue;
                }
                best.2 += 1;
                let mut moment = 0.0;
                for first in model.atoms.iter().filter(|atom| atom.action == *root) {
                    let first_total: u64 = model
                        .atoms
                        .iter()
                        .filter(|atom| atom.state == first.state && atom.action == *root)
                        .map(|atom| u64::from(atom.count))
                        .sum();
                    let next = continuation[first.observation];
                    let second_total: u64 = model
                        .atoms
                        .iter()
                        .filter(|atom| atom.state == first.successor && atom.action == next)
                        .map(|atom| u64::from(atom.count))
                        .sum();
                    for second in model
                        .atoms
                        .iter()
                        .filter(|atom| atom.state == first.successor && atom.action == next)
                    {
                        let probability = prior[first.state] * f64::from(first.count)
                            / first_total as f64
                            * f64::from(second.count)
                            / second_total as f64;
                        let reward = first.net_reward
                            + second.net_reward
                            + request.terminal_rewards[second.successor];
                        moment += probability * (-model.eta * reward).exp();
                    }
                }
                if moment < best.1 {
                    best.0 = *root;
                    best.1 = moment;
                }
            }
        }
    }
    best
}

#[test]
fn risk_state_planner_matches_complete_policy_and_physical_path_enumeration() {
    let mut rows = Vec::new();
    for state in 0..2 {
        for tag in 0..2 {
            rows.push((
                state,
                0,
                state,
                tag,
                1,
                if state == tag { 0.0 } else { 2.0 },
            ));
        }
        for action in 1..=2 {
            rows.push((
                state,
                action,
                state,
                0,
                1,
                f64::from(u8::from(state == action - 1)),
            ));
        }
    }
    let model = frozen(
        RiskFilterShapeV1 {
            states: 2,
            actions: 3,
            observations: 2,
        },
        rows,
    );
    let state = model.initial_state(&[0.5, 0.5]).unwrap();
    let unchanged = state.clone();
    let request = RiskFiniteHorizonRequestV1 {
        actions_by_stage: vec![vec![0, 1, 2], vec![1, 2]],
        action_costs: vec![0, 1, 1],
        budget: 3,
        terminal_reserve: 1,
        terminal_rewards: vec![0.0, 0.0],
        max_nodes: 100,
    };
    let oracle = two_stage_oracle(&model, &[0.5, 0.5], &request);
    let result = plan_finite_risk_v1(&model, &state, &request, &control()).unwrap();
    assert_eq!((result.selected_action, oracle.0, oracle.2), (0, 0, 12));
    close(result.future_log_moment.exp(), oracle.1);
    close(oracle.1, 3.0 / 8.0);
    close(result.history_joint_log_moment, result.future_log_moment);
    close(
        result.conditional_total_log_moment,
        result.future_log_moment,
    );
    assert_eq!(result.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(state, unchanged);

    let continuation = RiskFiniteHorizonRequestV1 {
        actions_by_stage: vec![vec![1, 2]],
        budget: 2,
        ..request
    };
    for tag in 0..2 {
        let observed = model.observe(&state, /*action*/ 0, tag).unwrap();
        let result = plan_finite_risk_v1(&model, &observed, &continuation, &control()).unwrap();
        assert_eq!(result.selected_action, tag + 1);
        close(result.future_log_moment.exp(), 3.0 / 5.0);
        close(result.history_joint_log_moment.exp(), 3.0 / 16.0);
        close(result.conditional_total_log_moment.exp(), 3.0 / 8.0);
    }
}

#[test]
fn future_mandatory_actions_and_terminal_reserve_constrain_every_root_choice() {
    let model = frozen(
        RiskFilterShapeV1 {
            states: 1,
            actions: 3,
            observations: 1,
        },
        vec![
            (0, 0, 0, 0, 1, 5.0),
            (0, 1, 0, 0, 1, 0.0),
            (0, 2, 0, 0, 1, 1.0),
        ],
    );
    let state = model.initial_state(&[1.0]).unwrap();
    let mut request = RiskFiniteHorizonRequestV1 {
        actions_by_stage: vec![vec![0, 1], vec![2]],
        action_costs: vec![2, 0, 2],
        budget: 3,
        terminal_reserve: 1,
        terminal_rewards: vec![0.0],
        max_nodes: 10,
    };
    let result = plan_finite_risk_v1(&model, &state, &request, &control()).unwrap();
    assert_eq!(
        (
            result.selected_action,
            result.expanded_nodes,
            result.evaluated_actions
        ),
        (1, 3, 2)
    );
    close(result.future_log_moment.exp(), 0.5);
    request.budget = 2;
    assert_eq!(
        plan_finite_risk_v1(&model, &state, &request, &control()),
        Err(RiskFiniteHorizonError::BudgetInfeasible)
    );
    request.budget = u64::MAX;
    request.terminal_reserve = u64::MAX;
    assert_eq!(
        plan_finite_risk_v1(&model, &state, &request, &control()),
        Err(RiskFiniteHorizonError::Arithmetic)
    );
}

#[test]
fn branch_risk_mass_is_summed_once_and_exhaustion_discards_an_already_scored_best() {
    let model = frozen(
        RiskFilterShapeV1 {
            states: 1,
            actions: 2,
            observations: 2,
        },
        vec![
            (0, 0, 0, 0, 1, 0.0),
            (0, 0, 0, 1, 1, 2.0),
            (0, 1, 0, 0, 1, 0.0),
        ],
    );
    let state = model.initial_state(&[1.0]).unwrap();
    let unchanged = state.clone();
    let mut request = RiskFiniteHorizonRequestV1 {
        actions_by_stage: vec![vec![0, 1]],
        action_costs: vec![0, 0],
        budget: 1,
        terminal_reserve: 1,
        terminal_rewards: vec![0.0],
        max_nodes: 4,
    };
    let result = plan_finite_risk_v1(&model, &state, &request, &control()).unwrap();
    assert_eq!(
        (
            result.selected_action,
            result.expanded_nodes,
            result.evaluated_actions
        ),
        (0, 4, 2)
    );
    close(result.future_log_moment.exp(), 5.0 / 8.0);
    request.max_nodes = 3;
    assert_eq!(
        plan_finite_risk_v1(&model, &state, &request, &control()),
        Err(RiskFiniteHorizonError::NodeLimitExceeded { limit: 3 })
    );
    request.max_nodes = 4;
    let (limited, cancellation) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 3,
    )
    .unwrap();
    assert_eq!(
        plan_finite_risk_v1(&model, &state, &request, &limited),
        Err(RiskFiniteHorizonError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        ))
    );
    cancellation.cancel();
    assert_eq!(
        plan_finite_risk_v1(&model, &state, &request, &limited),
        Err(RiskFiniteHorizonError::WorkControl(
            WorkControlError::Cancelled
        ))
    );
    request.actions_by_stage[0] = vec![1];
    let legal_only = plan_finite_risk_v1(&model, &state, &request, &control()).unwrap();
    assert_eq!(legal_only.selected_action, 1);
    close(legal_only.future_log_moment, 0.0);
    request.actions_by_stage[0] = vec![0, 0];
    assert_eq!(
        plan_finite_risk_v1(&model, &state, &request, &control()),
        Err(RiskFiniteHorizonError::InvalidRequest("legal action set"))
    );
    request.actions_by_stage[0] = vec![2];
    assert_eq!(
        plan_finite_risk_v1(&model, &state, &request, &control()),
        Err(RiskFiniteHorizonError::InvalidRequest("legal action set"))
    );
    assert_eq!(state, unchanged);
}

#[test]
fn mixed_successors_keep_reward_correlation_and_use_terminal_state_rewards() {
    let model = frozen(
        RiskFilterShapeV1 {
            states: 2,
            actions: 1,
            observations: 2,
        },
        vec![
            (0, 0, 0, 0, 1, 0.0),
            (0, 0, 1, 0, 1, 1.0),
            (0, 0, 1, 1, 2, 2.0),
            (1, 0, 0, 0, 2, 2.0),
            (1, 0, 1, 0, 1, 0.0),
            (1, 0, 0, 1, 1, -1.0),
        ],
    );
    let prior = [1.0 / 3.0, 2.0 / 3.0];
    let state = model.initial_state(&prior).unwrap();
    let observed = model
        .observe(&state, /*action*/ 0, /*observation*/ 0)
        .unwrap();
    close(observed.ordinary_posterior()[0], 5.0 / 8.0);
    close(observed.risk_posterior()[0], 4.0 / 9.0);
    close(observed.log_history_probability.exp(), 2.0 / 3.0);
    close(observed.log_risk_mass.exp(), 3.0 / 8.0);
    let request = RiskFiniteHorizonRequestV1 {
        actions_by_stage: vec![vec![0]],
        action_costs: vec![0],
        budget: 1,
        terminal_reserve: 1,
        terminal_rewards: vec![1.0, 0.0],
        max_nodes: 3,
    };
    let result = plan_finite_risk_v1(&model, &state, &request, &control()).unwrap();
    let direct: f64 = model
        .atoms
        .iter()
        .map(|atom| {
            let total: u64 = model
                .atoms
                .iter()
                .filter(|other| other.state == atom.state)
                .map(|other| u64::from(other.count))
                .sum();
            prior[atom.state] * f64::from(atom.count) / total as f64
                * (-model.eta * (atom.net_reward + request.terminal_rewards[atom.successor])).exp()
        })
        .sum();
    close(result.future_log_moment.exp(), direct);
    close(direct, 0.5);
}
