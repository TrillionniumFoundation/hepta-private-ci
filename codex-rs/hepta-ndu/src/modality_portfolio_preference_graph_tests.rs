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

#[test]
fn authorized_preference_graph_refinement_and_descendant_emit_use_original_acks() {
    let mut auth = Auth::new();
    let mut first = intent(&auth, payload());
    first.accounting.paid_cost = FixedQ32::from_raw(PREFIX);
    let next_payload = successor(&first.payload);
    auth.publish(&first, NduProjectionKindV1::Preference);
    let mut f = Fixture::new();
    let (mut encoder, calls, macs) = driver();
    let session = start(&f, &mut encoder);
    let initial = session.snapshot();
    let limits = graph_control();
    let (model, graph, image_plan, image_node, image_emit) =
        graph_fixture(&first.payload, &next_payload, &limits);
    let original_model = model.clone();
    let original_graph = graph.clone();
    let mut progress = RiccatiGraphProgressV1::default();
    let solution = must(solve_riccati_graph_v1(
        &model,
        &graph,
        &limits,
        &mut progress,
    ));
    assert!(progress.completed());
    assert_eq!((solution.computed_nodes, solution.computed_rows), (62, 61));
    assert_eq!(solution.root.selected_catalog_index, Some(3));
    assert!(solution.root.strict_first_action);
    let map = must(CountedPortfolioActionMapV1::new(ACTIONS.map(id)));
    let mut cumulative = solution.cumulative_work_units();
    let root = must(riccati_graph_root_table_v1(
        &solution,
        initial,
        &map,
        &limits,
        &mut cumulative,
    ));
    let graph_work = solution.cumulative_work_units();
    // The origin is before the initial declared Plan. No private field is
    // modified: original record_evaluation_payment advances its C/clock later.
    let mut origin_context = root.context.clone();
    origin_context.clock = 0;
    origin_context.accumulated_cost_q32 = FixedQ32::from_raw(PREFIX);
    let mut ledger = must(RiccatiPortfolioLedgerV1::new(
        session,
        RiccatiLedgerOriginV1 {
            owner_epoch_digest: hash("epoch"),
            prefix_receipt_digest: hash("paid-prefix"),
            accounting_manifest_digest: hash("accounting"),
            clock_contract_digest: hash("clock-contract"),
            maximum_new_reservations: FixedQ32::from_raw(4 * UNIT),
            query_digest: parameters().q_digest,
            action_map: map.clone(),
            context: origin_context,
        },
    ));
    bind(&mut auth, &mut ledger, &first);
    assert!(matches!(
        ledger.update_preference(
            ledger.snapshot(),
            hash("forged"),
            [FixedQ32::ONE; 2],
            hash("other-graph")
        ),
        Err(RiccatiLedgerErrorV1::RequiresAuthorizedPreference)
    ));
    assert!(matches!(
        ledger.evaluate(&model, &root, &limits),
        Err(RiccatiLedgerErrorV1::Phase)
    ));
    assert_eq!(ledger.snapshot(), initial);
    let first_choice = choose_paid(
        &mut ledger,
        &model,
        &root,
        "root-plan",
        /*selected*/ 3,
        &limits,
    );
    assert_eq!(ledger.snapshot().counts, [0, 0, 1, 0]);
    assert_eq!(
        ledger.snapshot().remaining_macs,
        initial.remaining_macs - 8_704
    );
    f.bytes[1] = 0x3fc0_0000_u32.to_le_bytes();
    let inputs = f.inputs();
    must(ledger.run_refinement(&mut encoder, f.input(&inputs, "graph-image-refine")));
    assert_eq!(ledger.phase(), RiccatiLedgerPhaseV1::EffectReturned);
    assert_eq!(ledger.latents()[1].values_q24(), &[7 * Q / 8]);
    complete(
        &mut ledger,
        first_choice,
        "refinement-complete",
        &graph.nodes[image_plan],
    );
    assert_eq!(ledger.phase(), RiccatiLedgerPhaseV1::Ready);
    assert_eq!(ledger.last_committed_clock(), 2);
    assert_eq!(
        ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(PREFIX + PLAN_FEE + SERVICE_FEE))
    );

    let mut next = intent(&auth, next_payload);
    next.accounting.clock = ledger.last_committed_clock();
    next.accounting.paid_cost = ledger.known_paid_cost().unwrap();
    next.accounting.receipt_digest = hash("prefix-covered-second-preference-read");
    auth.publish(&next, NduProjectionKindV1::Preference);
    let before_adoption = ledger.snapshot();
    let signed = auth.sign(must(
        ledger.selected_preference_update_binding(&auth.owner, &next),
    ));
    let reader = Reader::new(&next, Fault::None);
    let mut preference_work = NduPreferenceWorkV1::default();
    let adoption = must(ledger.adopt_selected_preference_v1(
        &mut auth.owner,
        NduPreferenceUseV1 {
            intent: &next,
            signed: &signed,
            reader: &reader,
            control: &control(),
            work: &mut preference_work,
        },
    ));
    assert_eq!(ledger.snapshot(), before_adoption);
    assert_eq!(adoption.new_state_digest, next.payload.state.state_digest);
    assert_eq!(
        (
            preference_work.charged_units(),
            preference_work.consumer_entries()
        ),
        (COPY_WORK, 1)
    );
    assert_eq!(reader.calls(), (1, 1));
    let child = must(riccati_graph_node_table_v1(
        &solution,
        &progress,
        image_node,
        ledger.snapshot(),
        &map,
        &limits,
        &mut cumulative,
    ));
    assert_eq!(
        child.context.continuation_digest,
        root.context.continuation_digest
    );
    assert_eq!(child.context.state_id, graph.nodes[image_plan].state_id);
    assert_eq!(
        child.context.preference_digest,
        next.payload.state.state_digest
    );
    let emit = choose_paid(
        &mut ledger,
        &model,
        &child,
        "descendant-plan",
        /*selected*/ 0,
        &limits,
    );
    must(ledger.begin_output());
    let outputs: Vec<Vec<u8>> = ledger
        .latents()
        .iter()
        .map(|latent| {
            latent
                .values_q24()
                .iter()
                .flat_map(|x| x.to_le_bytes())
                .collect()
        })
        .collect();
    must(ledger.record_outputs(std::array::from_fn(|i| outputs[i].as_slice())));
    complete(&mut ledger, emit, "emit-complete", &graph.nodes[image_emit]);
    assert_eq!(
        (ledger.phase(), ledger.last_committed_clock()),
        (RiccatiLedgerPhaseV1::Sealed, 4)
    );
    assert_eq!(
        ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(PREFIX + 2 * PLAN_FEE + 2 * SERVICE_FEE))
    );
    assert_eq!(
        (ledger.history().len(), ledger.journal().entries().count()),
        (2, 4)
    );
    assert!(ledger.pending().is_none());
    for attempt in ledger.history() {
        assert_eq!(
            attempt.evaluation_payment.unwrap().observation,
            InformationCostObservationV1::Measured(FixedQ32::from_raw(PLAN_FEE))
        );
        assert_eq!(
            attempt.service_payment.unwrap().observation,
            InformationCostObservationV1::Measured(FixedQ32::from_raw(SERVICE_FEE))
        );
    }
    assert_eq!(ledger.snapshot().remaining_macs, 8_704);
    assert_eq!(
        ledger.output_digests(),
        Some([0, 2, 1, 3].map(|i| Digest32::of_bytes(&outputs[i])))
    );
    assert_eq!(
        (calls.load(Ordering::SeqCst), macs.load(Ordering::SeqCst)),
        (2, 64)
    );
    assert_eq!(
        ledger.preference_assurance(),
        NduPreferenceAssuranceV1::ExternalAuthorized
    );
    let attempt_work: Vec<_> = ledger
        .history()
        .iter()
        .map(|a| a.work.cumulative_units)
        .collect();
    assert_eq!(attempt_work.len(), 2);
    assert!(attempt_work.iter().all(|units| *units > 0));
    assert!(cumulative > graph_work);
    // Retention only: this post-hoc sum is NOT a global prevention mechanism.
    let retained = attempt_work
        .iter()
        .try_fold(cumulative + 2 * COPY_WORK, |sum, units| {
            sum.checked_add(*units)
        })
        .unwrap();
    assert!(retained > cumulative);
    assert_eq!(model, original_model);
    assert_eq!(graph, original_graph);
}

#[path = "modality_portfolio_episode_tests.rs"]
mod episode_account;
