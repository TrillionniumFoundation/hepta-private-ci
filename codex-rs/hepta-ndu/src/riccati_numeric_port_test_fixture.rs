use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_joint_transition_model;
use codex_hepta_bellman_operator::predict_joint_transition;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::CountedRiccatiReceiptV1;
use crate::RiccatiGraphActionV1;
use crate::RiccatiGraphEdgeV1;
use crate::RiccatiGraphNodeKindV1;
use crate::RiccatiGraphNodeV1;
use crate::RiccatiGraphV1;

use super::HiaRiccatiInputV1;
use super::HiaRiccatiOutputV1;

pub(super) const Q: i64 = 1_i64 << 32;
pub(super) const ROWS: usize = 6;
pub(super) const SAMPLES: usize = 202;

pub(super) fn checked<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("port fixture: {error:?}"),
    }
}
fn id(text: &str) -> StableId {
    checked(StableId::new(text))
}
fn digest(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}

pub(super) fn control() -> WorkControlV1 {
    checked(WorkControlV1::new(
        /*max_duration_millis*/ 40_000,
        /*max_operations*/ 200_000_000,
    ))
    .0
}

fn decision(name: &str, clock: u8) -> RiccatiGraphNodeV1 {
    RiccatiGraphNodeV1 {
        state_id: id(name),
        public_information_digest: digest(&format!("public:{name}")),
        pending_digest: digest("fixture:no-pending"),
        eligibility_digest: digest("fixture:declared-complete-menu"),
        preference_digest: digest("fixture:held-P"),
        preference_axes_q32: [FixedQ32::from_raw(Q / 4), FixedQ32::from_raw(-Q / 8)],
        clock,
        accumulated_cost_q32: FixedQ32::from_raw(Q / 16),
        kind: RiccatiGraphNodeKindV1::Decision {
            legal_catalog: Vec::new(),
            actions: Vec::new(),
        },
    }
}
fn terminal(name: &str, clock: u8, gross: i64) -> RiccatiGraphNodeV1 {
    let mut node = decision(name, clock);
    node.kind = RiccatiGraphNodeKindV1::Terminal {
        gross_assessment_q32: FixedQ32::from_raw(gross),
        evidence_digest: digest(&format!("fixture:assessment:{name}")),
    };
    node
}

fn add_action(
    graph: &mut RiccatiGraphV1,
    samples: &mut Vec<WorldModelSampleV1>,
    from: usize,
    action: &str,
    duration: u8,
    children: &[(usize, u32)],
) {
    let mut children = children.to_vec();
    children.sort_by(|a, b| graph.nodes[a.0].state_id.cmp(&graph.nodes[b.0].state_id));
    let mut edges = Vec::new();
    let mut sample_count = 0;
    for (child, count) in children {
        for _ in 0..count {
            let index = samples.len();
            samples.push(WorldModelSampleV1 {
                sample_id: id(&format!("hia-port-sample-{index}")),
                state_id: graph.nodes[from].state_id.clone(),
                action_id: id(action),
                next_state_id: graph.nodes[child].state_id.clone(),
                outcome: FixedQ32::ZERO,
                evidence_digest: digest(&format!("hia-port-sample-evidence-{index}")),
            });
        }
        sample_count += count;
        edges.push(RiccatiGraphEdgeV1 {
            child,
            outcome: FixedQ32::ZERO,
        });
    }
    let RiccatiGraphNodeKindV1::Decision {
        legal_catalog,
        actions,
    } = &mut graph.nodes[from].kind
    else {
        panic!("fixture source must be a decision")
    };
    legal_catalog.push(id(action));
    actions.push(RiccatiGraphActionV1 {
        action_id: id(action),
        conditional_law_digest: digest("bind-original-model-below"),
        sample_count,
        duration,
        terminal_fee_q32: FixedQ32::ZERO,
        children: edges,
    });
}

/// Fixed synthetic empirical law: seven nodes, six rows, 202 retained samples.
/// This uses the original immutable counted-model builder; it is not a trained
/// encoder, natural population-law admission or a replay of the 109 scalar cases.
pub(super) fn graph() -> (JointWorldModelV1, RiccatiGraphV1) {
    let mut graph = RiccatiGraphV1 {
        model_id: id("hia-port-synthetic-model"),
        dataset_digest: digest("hia-port-frozen-202-samples"),
        model_digest: digest("bind-original-model-below"),
        objective_digest: digest("terminal-gross-minus-full-C"),
        units_digest: digest("Q32-value-clock-cost"),
        query_digest: digest("hia-port-fixed-query"),
        information_contract_digest: digest("fixture-declared-public-event-state"),
        deadline: 11,
        nodes: vec![
            decision("root", /*clock*/ 0),
            decision("left", /*clock*/ 1),
            decision("right", /*clock*/ 1),
            terminal("terminal-a", /*clock*/ 2, -Q - 1),
            terminal("terminal-b", /*clock*/ 2, -3 * Q + 2),
            terminal("terminal-c", /*clock*/ 2, -2 * Q),
            terminal("terminal-zero-duration", /*clock*/ 1, -2 * Q - 1),
        ],
    };
    let mut samples = Vec::new();
    add_action(
        &mut graph,
        &mut samples,
        /*from*/ 0,
        "explore",
        /*duration*/ 1,
        &[(1, 1), (2, 2)],
    );
    add_action(
        &mut graph,
        &mut samples,
        /*from*/ 0,
        "direct",
        /*duration*/ 2,
        &[(3, 64), (4, 65)],
    );
    add_action(
        &mut graph,
        &mut samples,
        /*from*/ 1,
        "left-continue",
        /*duration*/ 1,
        &[(3, 1), (4, 2)],
    );
    add_action(
        &mut graph,
        &mut samples,
        /*from*/ 1,
        "left-complete",
        /*duration*/ 0,
        &[(6, 1)],
    );
    add_action(
        &mut graph,
        &mut samples,
        /*from*/ 2,
        "right-continue",
        /*duration*/ 1,
        &[(3, 32), (4, 33)],
    );
    add_action(
        &mut graph,
        &mut samples,
        /*from*/ 2,
        "right-safe",
        /*duration*/ 1,
        &[(5, 1)],
    );
    assert!(samples.len() == SAMPLES);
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

pub(super) fn output(reference: &CountedRiccatiReceiptV1) -> HiaRiccatiOutputV1 {
    let zero = reference.exponent_numerator_q38 == 0;
    HiaRiccatiOutputV1 {
        lower_q32: reference.value.lower.raw(),
        upper_q32: reference.value.upper.raw(),
        exp_lower_q48: reference.exp_lower_q48,
        exp_upper_q48: reference.exp_upper_q48,
        terms: reference.series_terms,
        final_lower_term_q48: if zero { 1_u64 << 48 } else { 0 },
        final_upper_term_q48: if zero { 1_u64 << 48 } else { 1 },
        tail_q48: if zero { 0 } else { 1 },
        width_q48: reference.exp_upper_q48 - reference.exp_lower_q48,
    }
}

pub(super) fn input(reference: &CountedRiccatiReceiptV1) -> [u8; 104] {
    checked(
        HiaRiccatiInputV1::from_counted_mean(
            u128::from(reference.exponent_numerator_q38),
            reference.mean_interval.lower.raw(),
            reference.mean_interval.upper.raw(),
        )
        .and_then(HiaRiccatiInputV1::encode),
    )
}

pub(super) fn write_output(frame: &mut [u8; 104], value: HiaRiccatiOutputV1) {
    let words = [
        u64::from_le_bytes(value.lower_q32.to_le_bytes()),
        u64::from_le_bytes(value.upper_q32.to_le_bytes()),
        value.exp_lower_q48,
        value.exp_upper_q48,
        u64::from(value.terms),
        value.final_lower_term_q48,
        value.final_upper_term_q48,
        value.tail_q48,
        value.width_q48,
    ];
    for (slot, word) in frame[32..].chunks_exact_mut(8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
}
