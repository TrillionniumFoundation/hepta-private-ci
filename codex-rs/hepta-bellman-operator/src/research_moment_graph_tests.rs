use super::*;
use crate::MomentNduError;
use crate::MomentNduParametersV1;
use crate::StochasticFiniteNduChoiceV1;
use crate::WorkControlError;
use crate::research_moment_history_types::ResearchMomentFirstActionV1;
use crate::research_moment_history_types::ResearchMomentObservationV1;
use crate::research_moment_history_types::ResearchMomentSecondActionV1;
use crate::research_moment_history_types::ResearchMomentTerminalV1;
use codex_hepta_types::StableId;

const TICKS: u64 = 10_000_000_000;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("{error:?}"))
}
fn named_digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn action(name: &str, losses: &[u64]) -> ResearchMomentSecondActionV1 {
    ResearchMomentSecondActionV1 {
        action_id: id(name),
        loss_rate_ticks: 0,
        outcomes: losses
            .iter()
            .enumerate()
            .map(|(i, loss)| ResearchMomentTerminalV1 {
                observation_id: id(&format!("terminal-{i}")),
                count: 1,
                terminal_loss_ticks: *loss,
                output_contract_digest: named_digest("terminal-task"),
            })
            .collect(),
    }
}
fn observation(name: &str, text: &[u64], audio: &[u64]) -> ResearchMomentObservationV1 {
    ResearchMomentObservationV1 {
        observation_id: id(name),
        count: 1,
        context_digest: named_digest(name),
        actions: vec![action("text", text), action("audio", audio)],
    }
}
fn feedback_task() -> ResearchMomentTaskV1 {
    ResearchMomentTaskV1 {
        parameters: MomentNduParametersV1 {
            delta: 1.0,
            rho: 1.0,
            lambda: 0.0,
            beta: 0.0,
            bound: 4.0,
            reward_bound: 0.5,
        },
        objective_digest: named_digest("objective"),
        generator_digest: named_digest("generator"),
        observation_schema_digest: named_digest("observations"),
        cost_contract_digest: named_digest("loss-rates"),
        initial_context: named_digest("initial"),
        actions: vec![
            ResearchMomentFirstActionV1 {
                action_id: id("observe"),
                loss_rate_ticks: TICKS / 8,
                observations: vec![
                    observation("left", &[TICKS / 4], &[2 * TICKS]),
                    observation("right", &[2 * TICKS], &[TICKS / 4]),
                ],
            },
            ResearchMomentFirstActionV1 {
                action_id: id("blind"),
                loss_rate_ticks: 0,
                observations: vec![observation(
                    "unknown",
                    &[TICKS / 4, 2 * TICKS],
                    &[TICKS / 4, 2 * TICKS],
                )],
            },
        ],
    }
}
fn control() -> WorkControlV1 {
    WorkControlV1::new(3_000, 5_000_000)
        .unwrap_or_else(|e| panic!("{e:?}"))
        .0
}
fn solve(task: &ResearchMomentTaskV1) -> ResearchMomentPlanV1 {
    solve_research_moment_history_controlled_v1(task, &control())
        .unwrap_or_else(|e| panic!("{e:?}"))
}

#[test]
fn paid_information_and_observed_history_change_the_complete_policy() {
    let result = solve(&feedback_task());
    let plan = &result.finite_plan;
    assert_eq!(plan.choices[0], StochasticFiniteNduChoiceV1::Action(0));
    assert_eq!(plan.choices[1], StochasticFiniteNduChoiceV1::Action(0));
    assert_eq!(plan.choices[2], StochasticFiniteNduChoiceV1::Action(1));
    assert_eq!(plan.choices[3], StochasticFiniteNduChoiceV1::Action(0));
    let root = plan.policy_value_intervals_f64[0];
    assert!(root[0] <= -0.125 && -0.125 <= root[1]);
    assert!(plan.action_intervals_f64[0][0][0] > plan.action_intervals_f64[0][1][1]);
    assert_eq!(plan.layer_count, 3);
    assert_eq!(plan.state_layers.len(), 12);
    assert_eq!(result.node_contexts.len(), 4);
    assert_eq!(result.terminal_contracts.len(), 8);
    assert_eq!(result.observation_edges.len(), 11);
    assert_eq!(plan.input_digest, Digest32::of_bytes(&result.graph_bytes));
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(plan.authority, AuthorityPosture::DENY_ALL);
    assert!(plan.root_policy_gap_upper_f64 < 1e-8);
}

#[test]
fn loss_rate_is_multiplied_by_delta_exactly_once() {
    let mut task = feedback_task();
    task.parameters.delta = 0.5;
    let mut terminal_action = action("emit", &[TICKS]);
    terminal_action.loss_rate_ticks = TICKS / 4;
    let mut observed = observation("observed", &[TICKS], &[TICKS]);
    observed.actions = vec![terminal_action];
    task.actions = vec![ResearchMomentFirstActionV1 {
        action_id: id("advance"),
        loss_rate_ticks: TICKS / 4,
        observations: vec![observed],
    }];
    let result = solve(&task);
    let root = result.finite_plan.policy_value_intervals_f64[0];
    let second = result.finite_plan.policy_value_intervals_f64[1];
    assert!(second[0] <= -0.75 && -0.75 <= second[1]);
    let exact = -7.0 / 12.0;
    assert!(root[0] <= exact && exact <= root[1]);
}
#[test]
fn ambiguous_observation_and_action_labels_refuse_without_a_policy() {
    let original = feedback_task();
    let mut duplicate_observation = original.clone();
    duplicate_observation.actions[0].observations[1].observation_id = id("left");
    let mut duplicate_action = original;
    duplicate_action.actions[0].observations[0].actions[1].action_id = id("text");
    for bad in [duplicate_observation, duplicate_action] {
        assert_eq!(
            solve_research_moment_history_controlled_v1(&bad, &control()),
            Err(E::InvalidInput("history label bound or duplicate"))
        );
    }
}
#[test]
fn zero_mass_does_not_hide_an_illegal_terminal() {
    let mut task = feedback_task();
    let outcomes = &mut task.actions[0].observations[0].actions[0].outcomes;
    let mut valid = outcomes[0].clone();
    valid.observation_id = id("valid");
    outcomes[0].count = 0;
    outcomes[0].terminal_loss_ticks = 4 * TICKS + 1;
    outcomes.push(valid);
    assert_eq!(
        solve_research_moment_history_controlled_v1(&task, &control()),
        Err(E::InvalidInput("history tick bound"))
    );
}
#[test]
fn original_count_cap_and_nonzero_bindings_remain_required() {
    let mut over = feedback_task();
    over.actions[0].observations[0].count = 1_000_000_000;
    assert_eq!(
        solve_research_moment_history_controlled_v1(&over, &control()),
        Err(E::InvalidInput("history total count bound"))
    );
    let mut unbound = feedback_task();
    unbound.cost_contract_digest = Digest32::ZERO;
    assert_eq!(
        solve_research_moment_history_controlled_v1(&unbound, &control()),
        Err(E::InvalidInput("history empty semantic binding"))
    );
}
#[test]
fn assembly_and_recursion_share_one_budget_and_cancellation() {
    let task = feedback_task();
    let result = solve(&task);
    assert!(result.assembly_operations > 0);
    let direct =
        crate::solve_stochastic_finite_ndu_tsv_controlled_v1(&result.graph_bytes, &control())
            .unwrap_or_else(|e| panic!("{e:?}"));
    assert_eq!(
        result.finite_plan.completed_operations,
        direct.completed_operations + result.assembly_operations
    );
    assert!(result.finite_plan.completed_operations > result.assembly_operations);
    assert_eq!(
        result.completed_operations,
        result.finite_plan.completed_operations + 1
    );
    let (short, _) = WorkControlV1::new(3_000, result.completed_operations - 1)
        .unwrap_or_else(|e| panic!("{e:?}"));
    assert_eq!(
        solve_research_moment_history_controlled_v1(&task, &short),
        Err(E::Backup(MomentNduError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        )))
    );
    let (cancelled, handle) =
        WorkControlV1::new(3_000, 5_000_000).unwrap_or_else(|e| panic!("{e:?}"));
    handle.cancel();
    assert_eq!(
        solve_research_moment_history_controlled_v1(&task, &cancelled),
        Err(E::Backup(MomentNduError::WorkControl(
            WorkControlError::Cancelled
        )))
    );
}
#[test]
fn semantic_labels_are_bound_even_when_the_numeric_law_is_unchanged() {
    let task = feedback_task();
    let original = solve(&task);
    let mut renamed = task;
    renamed.actions[0].observations[0].actions[0].action_id = id("letters");
    let changed = solve(&renamed);
    assert_ne!(
        original.finite_plan.input_digest,
        changed.finite_plan.input_digest
    );
    assert_ne!(
        original.finite_plan.binding_digests[3],
        changed.finite_plan.binding_digests[3]
    );
    assert_eq!(original.finite_plan.choices, changed.finite_plan.choices);
    assert_eq!(
        original.finite_plan.policy_value_intervals_f64,
        changed.finite_plan.policy_value_intervals_f64
    );
}
