use crate::CountedPortfolioActionMapV1;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_joint_transition_model;
use codex_hepta_bellman_operator::predict_joint_transition;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::*;
use crate::CountedPortfolioWorkV1;
use crate::modality_portfolio::ConfigV1;
use crate::modality_portfolio::PhaseV1;
use crate::modality_portfolio::PolicyV1;
use crate::modality_portfolio::SessionV1;
use crate::modality_portfolio_counted::choose_counted_portfolio_v1;

#[path = "riccati_graph_invariants_tests.rs"]
mod invariants;

#[path = "riccati_graph_credit_tests.rs"]
mod credit;

#[path = "riccati_affine_vjp_tests.rs"]
mod affine_vjp;

#[path = "riccati_task_head_pullback_tests.rs"]
mod task_head_pullback;

const Q: i64 = 1_i64 << 32;

fn checked<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("graph fixture: {error:?}"),
    }
}
fn id(text: &str) -> StableId {
    checked(StableId::new(text))
}
fn hash(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
fn control() -> WorkControlV1 {
    checked(WorkControlV1::new(
        /*max_duration_millis*/ 10_000,
        /*max_operations*/ 200_000_000,
    ))
    .0
}
fn decision(name: &str, clock: u8, cost: i64) -> RiccatiGraphNodeV1 {
    RiccatiGraphNodeV1 {
        state_id: id(name),
        public_information_digest: hash(&format!("public:{name}")),
        pending_digest: hash("no-pending"),
        eligibility_digest: hash("declared-legal-catalog"),
        preference_digest: hash("same-held-P"),
        preference_axes_q32: [FixedQ32::ZERO; 2],
        clock,
        accumulated_cost_q32: FixedQ32::from_raw(cost),
        kind: RiccatiGraphNodeKindV1::Decision {
            legal_catalog: Vec::new(),
            actions: Vec::new(),
        },
    }
}
fn terminal(name: &str, clock: u8, cost: i64, gross: i64) -> RiccatiGraphNodeV1 {
    let mut node = decision(name, clock, cost);
    node.kind = RiccatiGraphNodeKindV1::Terminal {
        gross_assessment_q32: FixedQ32::from_raw(gross),
        evidence_digest: hash(&format!("terminal-evidence:{name}")),
    };
    node
}
fn graph(nodes: Vec<RiccatiGraphNodeV1>) -> RiccatiGraphV1 {
    RiccatiGraphV1 {
        model_id: id("model"),
        dataset_digest: hash("synthetic-dataset"),
        model_digest: hash("bound-by-original-predict"),
        objective_digest: hash("registered-terminal-gross-minus-C"),
        units_digest: hash("Q32-clock-cost"),
        query_digest: hash("fixture-query"),
        information_contract_digest: hash("declared-public-event-sufficiency"),
        deadline: 11,
        nodes,
    }
}

/// Synthetic source outcomes are legal [-1,1] join keys.
/// Gross -1/-3 belong to terminal assessments, not model source outcomes.
fn connect(
    graph: &mut RiccatiGraphV1,
    samples: &mut Vec<WorldModelSampleV1>,
    from: usize,
    action: &str,
    duration: u8,
    fee: i64,
    branches: &[(usize, i64, u32)],
) {
    let mut branches = branches.to_vec();
    branches
        .sort_by(|a, b| (&graph.nodes[a.0].state_id, a.1).cmp(&(&graph.nodes[b.0].state_id, b.1)));
    let count = branches.iter().map(|b| b.2).sum();
    let mut children = Vec::new();
    for (child, outcome, count) in branches {
        for _ in 0..count {
            let number = samples.len();
            samples.push(WorldModelSampleV1 {
                sample_id: id(&format!("sample-{number}")),
                state_id: graph.nodes[from].state_id.clone(),
                action_id: id(action),
                next_state_id: graph.nodes[child].state_id.clone(),
                outcome: FixedQ32::from_raw(outcome),
                evidence_digest: hash(&format!("sample-evidence-{number}")),
            });
        }
        children.push(RiccatiGraphEdgeV1 {
            child,
            outcome: FixedQ32::from_raw(outcome),
        });
    }
    let RiccatiGraphNodeKindV1::Decision {
        legal_catalog,
        actions,
    } = &mut graph.nodes[from].kind
    else {
        panic!("fixture decision expected")
    };
    legal_catalog.push(id(action));
    actions.push(RiccatiGraphActionV1 {
        action_id: id(action),
        conditional_law_digest: hash("bind-after-fit"),
        sample_count: count,
        duration,
        terminal_fee_q32: FixedQ32::from_raw(fee),
        children,
    });
}
fn bind(
    mut graph: RiccatiGraphV1,
    samples: Vec<WorldModelSampleV1>,
) -> (JointWorldModelV1, RiccatiGraphV1) {
    let model = checked(fit_joint_transition_model(
        graph.model_id.clone(),
        graph.dataset_digest,
        samples,
    ));
    for node in &mut graph.nodes {
        if let RiccatiGraphNodeKindV1::Decision { actions, .. } = &mut node.kind {
            for action in actions {
                let p = checked(predict_joint_transition(
                    &model,
                    &node.state_id,
                    &action.action_id,
                ));
                graph.model_digest = p.model_digest;
                action.conditional_law_digest = p.estimate_digest;
            }
        }
    }
    (model, graph)
}
fn run(
    model: &JointWorldModelV1,
    graph: &RiccatiGraphV1,
) -> (RiccatiGraphSolutionV1, RiccatiGraphProgressV1) {
    let mut progress = RiccatiGraphProgressV1::default();
    let result = checked(solve_riccati_graph_v1(
        model,
        graph,
        &control(),
        &mut progress,
    ));
    (result, progress)
}
fn row_actions(node: &mut RiccatiGraphNodeV1) -> &mut Vec<RiccatiGraphActionV1> {
    match &mut node.kind {
        RiccatiGraphNodeKindV1::Decision { actions, .. } => actions,
        RiccatiGraphNodeKindV1::Terminal { .. } => panic!("fixture decision expected"),
    }
}
fn five_menu() -> (JointWorldModelV1, RiccatiGraphV1) {
    let mut g = graph(vec![
        decision("root", /*clock*/ 0, /*cost*/ 0),
        terminal("good", /*clock*/ 0, /*cost*/ 0, /*gross*/ 0),
        terminal("bad", /*clock*/ 0, /*cost*/ 0, -4 * Q),
        terminal("middle", /*clock*/ 0, /*cost*/ 0, -2 * Q),
    ]);
    let mut samples = Vec::new();
    connect(
        &mut g,
        &mut samples,
        /*from*/ 0,
        "emit",
        /*duration*/ 0,
        /*fee*/ 0,
        &[(1, 0, 3), (2, 0, 1)],
    );
    for action in ["text", "audio", "image", "video"] {
        connect(
            &mut g,
            &mut samples,
            /*from*/ 0,
            action,
            /*duration*/ 0,
            /*fee*/ 0,
            &[(3, 0, 1)],
        );
    }
    bind(g, samples)
}
fn owner() -> SessionV1 {
    checked(SessionV1::new(ConfigV1 {
        session_id: 1,
        q_index: 0,
        q_digest: hash("fixture-query"),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: ["text", "audio", "image", "video"].map(hash),
        policy: PolicyV1::Adaptive,
    }))
}

#[test]
fn information_timing_reverses_root_choice() {
    let mut early = graph(vec![
        decision("root", /*clock*/ 0, /*cost*/ 0),
        decision("observe-good", /*clock*/ 1, /*cost*/ 0),
        decision("observe-bad", /*clock*/ 1, /*cost*/ 0),
        terminal("good", /*clock*/ 8, /*cost*/ 0, -Q),
        terminal("bad", /*clock*/ 8, /*cost*/ 0, -3 * Q),
        terminal("safe", /*clock*/ 8, /*cost*/ 0, -31 * Q / 16),
    ]);
    let mut samples = Vec::new();
    connect(
        &mut early,
        &mut samples,
        /*from*/ 0,
        "A",
        /*duration*/ 1,
        /*fee*/ 0,
        &[(1, 0, 1), (2, 0, 1)],
    );
    connect(
        &mut early,
        &mut samples,
        /*from*/ 0,
        "B",
        /*duration*/ 8,
        /*fee*/ 0,
        &[(5, 0, 1)],
    );
    connect(
        &mut early,
        &mut samples,
        /*from*/ 1,
        "wait",
        /*duration*/ 7,
        /*fee*/ 0,
        &[(3, 0, 1)],
    );
    connect(
        &mut early,
        &mut samples,
        /*from*/ 2,
        "wait",
        /*duration*/ 7,
        /*fee*/ 0,
        &[(4, 0, 1)],
    );
    let (model, early) = bind(early, samples);
    let (a, trace) = run(&model, &early);
    let mut late = graph(vec![
        decision("root", /*clock*/ 0, /*cost*/ 0),
        terminal("good", /*clock*/ 8, /*cost*/ 0, -Q),
        terminal("bad", /*clock*/ 8, /*cost*/ 0, -3 * Q),
        terminal("safe", /*clock*/ 8, /*cost*/ 0, -31 * Q / 16),
    ]);
    let mut samples = Vec::new();
    connect(
        &mut late,
        &mut samples,
        /*from*/ 0,
        "A",
        /*duration*/ 8,
        /*fee*/ 0,
        &[(1, 0, 1), (2, 0, 1)],
    );
    connect(
        &mut late,
        &mut samples,
        /*from*/ 0,
        "B",
        /*duration*/ 8,
        /*fee*/ 0,
        &[(3, 0, 1)],
    );
    let (model, late) = bind(late, samples);
    let (b, _) = run(&model, &late);
    assert_eq!(
        (a.root.selected_catalog_index, b.root.selected_catalog_index),
        (Some(0), Some(1))
    );
    assert!(a.root.strict_first_action && b.root.strict_first_action);
    let roots: Vec<_> = trace.rows().iter().filter(|r| r.node_index == 0).collect();
    assert!(roots[0].receipt.numeric.value.lower > roots[1].receipt.numeric.value.upper);
    assert!(a.root.value.lower > b.root.value.upper);
}

#[test]
fn joint_counts_not_uniform_and_root_handoff_uses_original_owner() {
    let (model, graph) = five_menu();
    let original = model.clone();
    let (solution, progress) = run(&model, &graph);
    assert!(progress.completed());
    let root = &progress.rows()[0];
    assert_eq!(
        (
            root.receipt.numeric.sample_count,
            root.receipt.numeric.mean_lower_q32_numerator,
            root.receipt.numeric.value
        ),
        (
            4,
            -4 * i128::from(Q),
            checked(RiccatiIntervalV1::point(FixedQ32::from_raw(-Q)))
        )
    );
    assert_eq!(
        root.receipt
            .service
            .children
            .iter()
            .map(|c| c.count)
            .collect::<Vec<_>>(),
        vec![1, 3]
    );
    let mut owner = owner();
    let before = owner.snapshot();
    let map = checked(CountedPortfolioActionMapV1::new(
        ["emit", "text", "audio", "image", "video"].map(id),
    ));
    let recorded = solution.cumulative_work_units();
    assert!(recorded > 0);
    let mut below = recorded - 1;
    assert_eq!(
        riccati_graph_root_table_v1(&solution, before, &map, &control(), &mut below,),
        Err(RiccatiGraphErrorV1::RootMenu)
    );
    assert_eq!(below, recorded - 1);
    assert_eq!(owner.snapshot(), before);
    let mut cumulative = solution.cumulative_work_units();
    let table = checked(riccati_graph_root_table_v1(
        &solution,
        before,
        &map,
        &control(),
        &mut cumulative,
    ));
    let mut work = CountedPortfolioWorkV1 {
        cumulative_units: cumulative,
        ..Default::default()
    };
    let selected = checked(choose_counted_portfolio_v1(
        &mut owner,
        before,
        &model,
        &map,
        &table,
        &control(),
        &mut work,
    ));
    assert_eq!(
        (
            selected.selected_index,
            selected.eligible_mask,
            work.completed_mask
        ),
        (0, 31, 31)
    );
    assert_eq!(owner.snapshot().phase, PhaseV1::AwaitOutputs);
    assert!(work.cumulative_units > cumulative && cumulative > solution.cumulative_work_units());
    assert_eq!(model, original);
    assert_eq!(solution.authority, AuthorityPosture::DENY_ALL);
}

#[test]
fn shared_child_computed_once() {
    let mut g = graph(vec![
        decision("root", /*clock*/ 0, /*cost*/ 0),
        decision("shared", /*clock*/ 1, /*cost*/ 0),
        terminal("good", /*clock*/ 2, /*cost*/ 0, -Q),
        terminal("bad", /*clock*/ 2, /*cost*/ 0, -2 * Q),
    ]);
    let mut samples = Vec::new();
    for action in ["left", "right"] {
        connect(
            &mut g,
            &mut samples,
            /*from*/ 0,
            action,
            /*duration*/ 1,
            /*fee*/ 0,
            &[(1, 0, 1)],
        );
    }
    connect(
        &mut g,
        &mut samples,
        /*from*/ 1,
        "good",
        /*duration*/ 1,
        /*fee*/ 0,
        &[(2, 0, 1)],
    );
    connect(
        &mut g,
        &mut samples,
        /*from*/ 1,
        "bad",
        /*duration*/ 1,
        /*fee*/ 0,
        &[(3, 0, 1)],
    );
    let (model, g) = bind(g, samples);
    let (solution, p) = run(&model, &g);
    assert_eq!((solution.computed_nodes, solution.computed_rows), (4, 4));
    assert_eq!(p.rows().iter().filter(|r| r.node_index == 1).count(), 2);
    let shared = p.nodes()[1].as_ref().unwrap();
    assert_eq!(shared.selected_catalog_index, Some(0));
    for row in p.rows().iter().filter(|r| r.node_index == 0) {
        assert_eq!(row.request.continuations[0].value, shared.value);
        assert_eq!(
            row.request.continuations[0].evidence_digest,
            shared.evidence_digest
        );
    }
}
