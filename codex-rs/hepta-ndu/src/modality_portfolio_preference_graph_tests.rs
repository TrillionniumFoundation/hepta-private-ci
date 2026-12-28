//! One synthetic, fully acknowledged P -> graph -> F32 -> graph -> Emit path.
//! Prefix payment covers graph preparation and two P reads. Both Plan events
//! and both selected task services have separate positive incremental fees.
//! Graph/handoff and ledger-attempt work counters are retained separately;
//! this regression does not claim a shared global budget or hardware tariff.
use super::*;
use crate::CountedPortfolioActionMapV1;
use crate::CountedPortfolioTableV1;
use crate::InformationCostObservationV1;
use crate::RiccatiGraphActionV1;
use crate::RiccatiGraphEdgeV1;
use crate::RiccatiGraphNodeKindV1;
use crate::RiccatiGraphNodeV1;
use crate::RiccatiGraphProgressV1;
use crate::RiccatiGraphV1;
use crate::RiccatiLedgerClockV1;
use crate::RiccatiLedgerCompletionV1;
use crate::RiccatiLedgerPaymentV1;
use crate::riccati_graph_node_table_v1;
use crate::riccati_graph_root_table_v1;
use crate::solve_riccati_graph_v1;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_joint_transition_model_controlled_v1;
use codex_hepta_bellman_operator::predict_joint_transition;
use pretty_assertions::assert_eq;

const UNIT: i64 = 1_i64 << 32;
const PREFIX: i64 = UNIT / 8;
const PLAN_FEE: i64 = UNIT / 32;
const SERVICE_FEE: i64 = UNIT / 64;
const ACTIONS: [&str; 5] = ["emit", "text", "audio", "image", "video"];

fn graph_control() -> WorkControlV1 {
    must(WorkControlV1::new(
        /*max_duration_millis*/ 10_000,
        /*max_operations*/ 200_000_000,
    ))
    .0
}

fn point(
    name: &str,
    clock: u8,
    cost: i64,
    preference: &NduPreferencePayloadV1,
    gross: Option<i64>,
) -> RiccatiGraphNodeV1 {
    RiccatiGraphNodeV1 {
        state_id: id(name),
        public_information_digest: hash(&format!("public:{name}:{clock}")),
        pending_digest: hash(if gross.is_some() { "terminal" } else { "ready" }),
        eligibility_digest: hash(&format!("complete-stage-catalog:{clock}")),
        preference_digest: preference.state.state_digest,
        preference_axes_q32: must(mapping(preference).project(preference)),
        clock,
        accumulated_cost_q32: FixedQ32::from_raw(cost),
        kind: gross.map_or_else(
            || RiccatiGraphNodeKindV1::Decision {
                legal_catalog: Vec::new(),
                actions: Vec::new(),
            },
            |gross| RiccatiGraphNodeKindV1::Terminal {
                gross_assessment_q32: FixedQ32::from_raw(gross),
                evidence_digest: hash(&format!("terminal:{name}")),
            },
        ),
    }
}

fn edge(
    graph: &mut RiccatiGraphV1,
    samples: &mut Vec<WorldModelSampleV1>,
    parent: usize,
    action: &str,
    child: usize,
    fee: i64,
) {
    let number = samples.len();
    samples.push(WorldModelSampleV1 {
        sample_id: id(&format!("sample-{number}")),
        state_id: graph.nodes[parent].state_id.clone(),
        action_id: id(action),
        next_state_id: graph.nodes[child].state_id.clone(),
        outcome: FixedQ32::ZERO,
        evidence_digest: hash(&format!("sample-evidence-{number}")),
    });
    let RiccatiGraphNodeKindV1::Decision {
        legal_catalog,
        actions,
    } = &mut graph.nodes[parent].kind
    else {
        panic!("decision fixture")
    };
    legal_catalog.push(id(action));
    actions.push(RiccatiGraphActionV1 {
        action_id: id(action),
        conditional_law_digest: hash("bind-after-original-fit"),
        sample_count: 1,
        duration: 1,
        terminal_fee_q32: FixedQ32::from_raw(fee),
        children: vec![RiccatiGraphEdgeV1 {
            child,
            outcome: FixedQ32::ZERO,
        }],
    });
}

fn graph_fixture(
    first: &NduPreferencePayloadV1,
    next: &NduPreferencePayloadV1,
    control: &WorkControlV1,
) -> (JointWorldModelV1, RiccatiGraphV1, usize, usize, usize) {
    let mut graph = RiccatiGraphV1 {
        model_id: id("preference-graph-model"),
        dataset_digest: hash("fixed-synthetic-two-refinement-tree"),
        model_digest: hash("bind-after-original-predict"),
        objective_digest: first.objective_digest,
        units_digest: mapping(first).units_digest,
        query_digest: parameters().q_digest,
        information_contract_digest: hash("declared-public-completion-fixture"),
        deadline: 6,
        // Root is the initial positive Plan's completion point.
        nodes: vec![point(
            "root",
            /*clock*/ 1,
            PREFIX + PLAN_FEE,
            first,
            None,
        )],
    };
    let mut samples = Vec::new();
    let mut first_level = Vec::new();
    for (action, name) in ACTIONS.iter().enumerate() {
        let child = graph.nodes.len();
        let cost = PREFIX + PLAN_FEE + SERVICE_FEE;
        if action == 0 {
            graph.nodes.push(point(
                "root-emit",
                /*clock*/ 2,
                cost,
                first,
                Some(-2 * UNIT),
            ));
        } else {
            let name = format!("refined-{action}");
            graph
                .nodes
                .push(point(&name, /*clock*/ 2, cost, next, None));
            let ready = graph.nodes.len();
            graph
                .nodes
                .push(point(&name, /*clock*/ 3, cost + PLAN_FEE, next, None));
            edge(&mut graph, &mut samples, child, "plan", ready, PLAN_FEE);
            first_level.push((child, ready, action));
        }
        edge(
            &mut graph,
            &mut samples,
            /*parent*/ 0,
            name,
            child,
            SERVICE_FEE,
        );
    }
    let image = first_level.iter().find(|(_, _, a)| *a == 3).unwrap();
    let (image_plan, image_node) = (image.0, image.1);
    let mut image_emit = 0;
    let mut second_level = Vec::new();
    for (_, parent, first_action) in first_level {
        for (action, action_name) in ACTIONS.iter().enumerate() {
            let child = graph.nodes.len();
            let name = format!("after-{first_action}-{action}");
            let cost = PREFIX + 2 * PLAN_FEE + 2 * SERVICE_FEE;
            if action == 0 {
                if first_action == 3 {
                    image_emit = child;
                }
                let gross = if first_action == 3 {
                    -UNIT / 2
                } else {
                    -3 * UNIT / 2
                };
                graph
                    .nodes
                    .push(point(&name, /*clock*/ 4, cost, next, Some(gross)));
            } else {
                graph
                    .nodes
                    .push(point(&name, /*clock*/ 4, cost, next, None));
                let ready = graph.nodes.len();
                graph
                    .nodes
                    .push(point(&name, /*clock*/ 5, cost + PLAN_FEE, next, None));
                edge(&mut graph, &mut samples, child, "plan", ready, PLAN_FEE);
                second_level.push((ready, first_action));
            }
            edge(
                &mut graph,
                &mut samples,
                parent,
                action_name,
                child,
                SERVICE_FEE,
            );
        }
    }
    for (parent, first_action) in second_level {
        let child = graph.nodes.len();
        let gross = if first_action == 3 { -UNIT } else { -2 * UNIT };
        graph.nodes.push(point(
            &format!("final-{parent}"),
            /*clock*/ 6,
            PREFIX + 3 * PLAN_FEE + 3 * SERVICE_FEE,
            next,
            Some(gross),
        ));
        edge(&mut graph, &mut samples, parent, "emit", child, SERVICE_FEE);
    }
    assert_eq!((graph.nodes.len(), samples.len()), (62, 61));
    let model = must(fit_joint_transition_model_controlled_v1(
        graph.model_id.clone(),
        graph.dataset_digest,
        samples,
        control,
    ));
    for node in &mut graph.nodes {
        if let RiccatiGraphNodeKindV1::Decision { actions, .. } = &mut node.kind {
            for action in actions {
                let prediction = must(predict_joint_transition(
                    &model,
                    &node.state_id,
                    &action.action_id,
                ));
                graph.model_digest = prediction.model_digest;
                action.conditional_law_digest = prediction.estimate_digest;
                assert_eq!((prediction.sample_count, prediction.atoms.len()), (1, 1));
            }
        }
    }
    (model, graph, image_plan, image_node, image_emit)
}

fn payment(event_id: Digest32, tag: &str, raw: i64) -> RiccatiLedgerPaymentV1 {
    RiccatiLedgerPaymentV1 {
        event_id,
        receipt_digest: hash(tag),
        observation: InformationCostObservationV1::Measured(FixedQ32::from_raw(raw)),
    }
}
fn observed_clock(intent: Digest32, tag: &str, clock: u8) -> RiccatiLedgerClockV1 {
    RiccatiLedgerClockV1 {
        intent_digest: intent,
        receipt_digest: hash(tag),
        contract_digest: hash("clock-contract"),
        clock,
    }
}
fn choose_paid(
    ledger: &mut RiccatiPortfolioLedgerV1,
    model: &JointWorldModelV1,
    table: &CountedPortfolioTableV1,
    tag: &str,
    selected: u8,
    control: &WorkControlV1,
) -> Digest32 {
    let before = ledger.snapshot();
    let at = ledger.last_committed_clock() + 1;
    let old_cost = ledger.known_paid_cost().unwrap();
    let intent = hash(tag);
    let event = must(ledger.reserve_evaluation(before, intent, FixedQ32::from_raw(PLAN_FEE), at));
    assert_eq!(ledger.known_paid_cost(), Some(old_cost));
    must(ledger.record_evaluation_payment(payment(event, &format!("plan:{tag}"), PLAN_FEE)));
    assert_eq!(must(ledger.valuation_context()), &table.context);
    must(ledger.evaluate(model, table, control));
    assert_eq!(ledger.snapshot(), before);
    assert_eq!(
        ledger
            .pending()
            .unwrap()
            .choice
            .as_ref()
            .unwrap()
            .selected_index,
        selected
    );
    assert_eq!(ledger.pending().unwrap().work.completed_mask, 31);
    assert!(ledger.pending().unwrap().work.cumulative_units > 0);
    let service =
        must(ledger.confirm_evaluation(observed_clock(intent, &format!("eval:{tag}"), at)));
    must(ledger.record_service_payment(payment(service, &format!("task:{tag}"), SERVICE_FEE)));
    intent
}
fn complete(
    ledger: &mut RiccatiPortfolioLedgerV1,
    intent: Digest32,
    tag: &str,
    child: &RiccatiGraphNodeV1,
) {
    must(ledger.confirm_service(RiccatiLedgerCompletionV1 {
        observed_clock: observed_clock(intent, tag, child.clock),
        observable_binding_digest: child.public_information_digest,
        next_state_id: child.state_id.clone(),
        outcome: FixedQ32::ZERO,
    }));
}
