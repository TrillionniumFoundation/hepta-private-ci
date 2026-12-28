//! A small committed Image -> Emit path uses the SAME 200m episode account.
//! The separate 62-node adaptive fixture remains a global-budget rejection.
//! Real utility fees and point-clock receipts stay in the original ledger.
use super::*;
use crate::EpisodeCountedPortfolioTableV1;
use crate::EpisodePortfolioErrorV1;
use crate::EpisodePortfolioLedgerV1;
use crate::EpisodePreferenceUseV1;
use crate::EpisodeRejectedReceiptV1;
use crate::EpisodeRiccatiGraphV1;
use crate::EpisodeWorkAccountV1;
use crate::EpisodeWorkFailureV1;
use crate::F32PortfolioSessionV1;
use crate::ModalityPortfolioModalityV1;
use crate::ModalityPortfolioPolicyV1;
use codex_hepta_bellman_operator::WorkControlError;
use pretty_assertions::assert_eq;

const EPISODE_CAP: u64 = 200_000_000;

fn account(cap: u64) -> EpisodeWorkAccountV1 {
    EpisodeWorkAccountV1::new(must(WorkControlV1::new(10_000, cap)).0)
}

fn small_graph(
    first: &NduPreferencePayloadV1,
    next: &NduPreferencePayloadV1,
) -> (JointWorldModelV1, RiccatiGraphV1) {
    let mut graph = RiccatiGraphV1 {
        model_id: id("episode-small-model"),
        dataset_digest: hash("fixed-committed-image-and-emit"),
        model_digest: hash("bind-original-model"),
        objective_digest: first.objective_digest,
        units_digest: mapping(first).units_digest,
        query_digest: parameters().q_digest,
        information_contract_digest: hash("public-committed-completions"),
        deadline: 4,
        nodes: vec![
            point("small-root", 1, PREFIX + PLAN_FEE, first, None),
            point(
                "small-refined",
                2,
                PREFIX + PLAN_FEE + SERVICE_FEE,
                next,
                None,
            ),
            point(
                "small-refined",
                3,
                PREFIX + 2 * PLAN_FEE + SERVICE_FEE,
                next,
                None,
            ),
            point(
                "small-emitted",
                4,
                PREFIX + 2 * PLAN_FEE + 2 * SERVICE_FEE,
                next,
                Some(-UNIT / 2),
            ),
        ],
    };
    let mut samples = Vec::new();
    edge(&mut graph, &mut samples, 0, "image", 1, SERVICE_FEE);
    edge(&mut graph, &mut samples, 1, "plan", 2, PLAN_FEE);
    edge(&mut graph, &mut samples, 2, "emit", 3, SERVICE_FEE);
    let model = must(fit_joint_transition_model_controlled_v1(
        graph.model_id.clone(),
        graph.dataset_digest,
        samples,
        &graph_control(),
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
            }
        }
    }
    (model, graph)
}

fn origin(
    mut context: crate::CountedPortfolioContextV1,
    map: CountedPortfolioActionMapV1,
) -> RiccatiLedgerOriginV1 {
    context.clock = 0;
    context.accumulated_cost_q32 = FixedQ32::from_raw(PREFIX);
    RiccatiLedgerOriginV1 {
        owner_epoch_digest: hash("epoch"),
        prefix_receipt_digest: hash("paid-prefix"),
        accounting_manifest_digest: hash("accounting"),
        clock_contract_digest: hash("clock-contract"),
        maximum_new_reservations: FixedQ32::from_raw(4 * UNIT),
        query_digest: parameters().q_digest,
        action_map: map,
        context,
    }
}

fn plain_ledger(
    account: &EpisodeWorkAccountV1,
    p: &NduPreferencePayloadV1,
) -> EpisodePortfolioLedgerV1 {
    let f = Fixture::new();
    let (mut encoder, _, _) = driver();
    let session = start(&f, &mut encoder);
    let (_, map, mut table) = model_fixture(session.snapshot());
    table.context.objective_digest = p.objective_digest;
    table.context.units_digest = mapping(p).units_digest;
    table.context.preference_digest = p.state.state_digest;
    table.context.preference_axes_q32 = must(mapping(p).project(p));
    must(EpisodePortfolioLedgerV1::new(
        account,
        session,
        origin(table.context, map),
    ))
}

fn bind_episode(
    auth: &mut Auth,
    ledger: &mut EpisodePortfolioLedgerV1,
    intent: &NduPreferenceIntentV1,
) {
    let map = mapping(&intent.payload);
    let proposed = must(ledger.external_preference_origin_binding(&auth.owner, &map, intent));
    let signed = auth.sign(proposed);
    let reader = Reader::new(intent, Fault::None);
    let mut work = NduPreferenceWorkV1::default();
    must(ledger.bind_external_preference_origin_v1(
        &mut auth.owner,
        map,
        EpisodePreferenceUseV1 {
            intent,
            signed: &signed,
            reader: &reader,
            work: &mut work,
        },
    ));
    assert_eq!(
        (work.charged_units(), work.consumer_entries()),
        (COPY_WORK, 1)
    );
    assert_eq!(reader.calls(), (1, 1));
}

fn choose_episode(
    ledger: &mut EpisodePortfolioLedgerV1,
    account: &EpisodeWorkAccountV1,
    model: &JointWorldModelV1,
    table: &EpisodeCountedPortfolioTableV1,
    tag: &str,
    selected: u8,
) -> Digest32 {
    let before = ledger.snapshot();
    let old_total = account.snapshot().spent_units;
    let at = ledger.last_committed_clock() + 1;
    let intent = hash(tag);
    let event = must(ledger.reserve_evaluation(before, intent, FixedQ32::from_raw(PLAN_FEE), at));
    // A new local report starts at zero, while the private episode stays spent.
    assert_eq!(ledger.pending().unwrap().work.cumulative_units, 0);
    assert!(account.snapshot().spent_units > old_total);
    must(ledger.record_evaluation_payment(payment(event, &format!("plan:{tag}"), PLAN_FEE)));
    assert_eq!(must(ledger.valuation_context()), &table.table().context);
    must(ledger.evaluate(model, table));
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
    assert_eq!(ledger.pending().unwrap().work.completed_mask, 1 << selected);
    assert!(ledger.pending().unwrap().work.cumulative_units > 0);
    let service = must(ledger.confirm_evaluation(observed_clock(intent, tag, at)));
    must(ledger.record_service_payment(payment(service, &format!("task:{tag}"), SERVICE_FEE)));
    intent
}

fn complete_episode(
    ledger: &mut EpisodePortfolioLedgerV1,
    intent: Digest32,
    child: &RiccatiGraphNodeV1,
) {
    must(ledger.confirm_service(RiccatiLedgerCompletionV1 {
        observed_clock: observed_clock(intent, "complete", child.clock),
        observable_binding_digest: child.public_information_digest,
        next_state_id: child.state_id.clone(),
        outcome: FixedQ32::ZERO,
    }));
}

#[test]
fn one_account_covers_positive_fee_p_graph_two_menus_refine_and_emit() {
    let budget = account(EPISODE_CAP);
    let mut auth = Auth::new();
    let mut first = intent(&auth, payload());
    first.accounting.paid_cost = FixedQ32::from_raw(PREFIX);
    let next_payload = successor(&first.payload);
    auth.publish(&first, NduProjectionKindV1::Preference);
    let mut f = Fixture::new();
    let (mut encoder, calls, macs) = driver();
    let inputs = f.inputs();
    let mut configuration = parameters();
    configuration.policy =
        ModalityPortfolioPolicyV1::Committed(vec![ModalityPortfolioModalityV1::Image]);
    let session = must(F32PortfolioSessionV1::encode_and_initialize(
        configuration,
        f.layout(),
        &mut encoder,
        f.input(&inputs, "episode-init"),
    ));
    let initial = session.snapshot();
    let (model, graph) = small_graph(&first.payload, &next_payload);
    let originals = (model.clone(), graph.clone());
    let mut planned = must(EpisodeRiccatiGraphV1::new(&budget));
    let result = must(planned.solve(&model, &graph));
    assert_eq!((result.computed_nodes, result.computed_rows), (4, 3));
    let map = must(CountedPortfolioActionMapV1::new(ACTIONS.map(id)));
    let root = must(planned.node_table(0, initial, &map));
    let mut ledger = must(EpisodePortfolioLedgerV1::new(
        &budget,
        session,
        origin(root.table().context.clone(), map.clone()),
    ));
    bind_episode(&mut auth, &mut ledger, &first);
    let first_intent = choose_episode(&mut ledger, &budget, &model, &root, "first", 3);
    f.bytes[1] = 0x3fc0_0000_u32.to_le_bytes();
    let inputs = f.inputs();
    must(ledger.run_refinement(&mut encoder, f.input(&inputs, "episode-image")));
    complete_episode(&mut ledger, first_intent, &graph.nodes[1]);
    let after_refine = budget.snapshot().spent_units;
    assert_eq!(ledger.snapshot().counts, [0, 0, 1, 0]);
    assert_eq!(ledger.latents()[1].values_q24(), &[7 * Q / 8]);

    let mut next = intent(&auth, next_payload);
    next.accounting.clock = ledger.last_committed_clock();
    next.accounting.paid_cost = ledger.known_paid_cost().unwrap();
    next.accounting.receipt_digest = hash("prepaid-second-read");
    auth.publish(&next, NduProjectionKindV1::Preference);
    let proposed = must(ledger.selected_preference_update_binding(&auth.owner, &next));
    let signed = auth.sign(proposed);
    let reader = Reader::new(&next, Fault::None);
    let mut work = NduPreferenceWorkV1::default();
    must(ledger.adopt_selected_preference_v1(
        &mut auth.owner,
        EpisodePreferenceUseV1 {
            intent: &next,
            signed: &signed,
            reader: &reader,
            work: &mut work,
        },
    ));
    let child = must(planned.node_table(2, ledger.snapshot(), &map));
    assert_eq!(
        child.table().context.continuation_digest,
        root.table().context.continuation_digest
    );
    let second_intent = choose_episode(&mut ledger, &budget, &model, &child, "second", 0);
    assert!(budget.snapshot().spent_units > after_refine);
    must(ledger.begin_output());
    let outputs: Vec<Vec<u8>> = ledger
        .latents()
        .iter()
        .map(|latent| {
            latent
                .values_q24()
                .iter()
                .flat_map(|value| value.to_le_bytes())
                .collect()
        })
        .collect();
    must(ledger.record_outputs(std::array::from_fn(|i| outputs[i].as_slice())));
    complete_episode(&mut ledger, second_intent, &graph.nodes[3]);
    assert_eq!(
        (ledger.phase(), ledger.last_committed_clock()),
        (RiccatiLedgerPhaseV1::Sealed, 4)
    );
    assert_eq!(
        ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(PREFIX + 2 * PLAN_FEE + 2 * SERVICE_FEE,))
    );
    assert_eq!(
        (ledger.history().len(), ledger.journal().entries().count()),
        (2, 4)
    );
    assert_eq!(
        (calls.load(Ordering::SeqCst), macs.load(Ordering::SeqCst)),
        (2, 64)
    );
    assert_eq!(
        ledger.preference_assurance(),
        NduPreferenceAssuranceV1::ExternalAuthorized
    );
    assert_eq!(
        ledger.output_digests(),
        Some([0, 2, 1, 3].map(|i| { Digest32::of_bytes(&outputs[i]) }))
    );
    let report = budget.snapshot();
    assert_eq!(report.issued_counters, 2);
    assert_eq!(
        report.spent_units,
        planned.local_spent_units() + ledger.local_spent_units()
    );
    assert!(report.spent_units < EPISODE_CAP);
    assert_eq!(report.first_failure, None);
    assert!(
        ledger
            .history()
            .iter()
            .all(|row| row.work.cumulative_units > 0)
    );
    assert_eq!((model, graph), originals);
    drop(ledger);
    drop(planned);
    assert_eq!(budget.snapshot(), report);
}

#[path = "modality_portfolio_episode_failure_tests.rs"]
mod failures;

#[path = "modality_portfolio_episode_unwind_tests.rs"]
mod unwind;

#[path = "modality_portfolio_adaptive_counts_tests.rs"]
mod adaptive_counts;

#[path = "modality_portfolio_prediction_accounting_tests.rs"]
mod prediction_accounting;
