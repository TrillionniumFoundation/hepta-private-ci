//! The original first-action-dependent 62/61 task, without quotienting or caching.
//! Only prediction-copy accounting changes. All 71 returns remain fully owned.
//! Model/graph construction, initial encoding and test inspection are the existing
//! declared fixture prefix; this account covers the original reasoning pipeline.
use super::*;
use crate::EpisodePredictionAccountingV2;
use crate::InformationChargeV1;
use crate::JointCountedReceiptV1;
use crate::RiccatiGraphNodeResultV1;
use crate::RiccatiGraphRowReceiptV1;
use codex_hepta_bellman_operator::JointSampleSourceV1;
use codex_hepta_bellman_operator::JointTransitionAtomV1;
use codex_hepta_bellman_operator::JointWorldModelPredictionV1;
use codex_hepta_bellman_operator::joint_transition_pair_count_v2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::mem::size_of;

fn original_path_work_bound() -> u64 {
    // These are assertions about the target being tested, not assumed ABI sizes.
    println!(
        concat!(
            "{{\"schema\":\"trusted-shape-owned-v2.target-size-observation.v1\",",
            "\"source_bytes\":{},\"atom_bytes\":{},\"prediction_bytes\":{},",
            "\"stable_id_bytes\":{},\"optional_graph_node_bytes\":{},",
            "\"graph_row_receipt_bytes\":{},\"information_charge_bytes\":{},",
            "\"f32_session_bytes\":{},\"mp1_session_bytes\":{}}}"
        ),
        size_of::<JointSampleSourceV1>(),
        size_of::<JointTransitionAtomV1>(),
        size_of::<JointWorldModelPredictionV1>(),
        size_of::<StableId>(),
        size_of::<Option<RiccatiGraphNodeResultV1>>(),
        size_of::<RiccatiGraphRowReceiptV1>(),
        size_of::<InformationChargeV1>(),
        size_of::<F32PortfolioSessionV1>(),
        size_of::<crate::modality_portfolio::SessionV1>(),
    );
    assert!(size_of::<JointSampleSourceV1>() <= 64);
    assert!(size_of::<JointTransitionAtomV1>() <= 128);
    assert!(size_of::<JointWorldModelPredictionV1>() <= 512);
    assert!(size_of::<StableId>() <= 32);
    assert!(size_of::<Option<RiccatiGraphNodeResultV1>>() <= 128);
    assert!(size_of::<RiccatiGraphRowReceiptV1>() <= 2048);
    assert!(size_of::<InformationChargeV1>() <= 512);
    let session_bytes =
        size_of::<F32PortfolioSessionV1>() + size_of::<crate::modality_portfolio::SessionV1>();
    assert!(session_bytes <= 32_768);

    let lookup = 2 * (size_of::<StableId>() as u64 + 128) + 256 * 61;
    let body = (size_of::<JointSampleSourceV1>() as u64 + 128)
        + (size_of::<JointTransitionAtomV1>() as u64 + 128)
        + size_of::<JointWorldModelPredictionV1>() as u64
        + 3 * 128;
    let graph_validation = 1
        + 62
        + (1024 + size_of::<Option<RiccatiGraphNodeResultV1>>() as u64) * 62
        + (256 + size_of::<RiccatiGraphRowReceiptV1>() as u64) * 61
        + 128 * 61
        + 16 * 61;
    let graph_shape = 64 * 4096 + 32 * 16_384;
    let graph_nodes = 512 * 62;
    let graph_requests = (512 + 256) * 61;
    let root_requests = 256 * 5 + 61;
    let two_handoffs = 2 * (1 + 512 + 61 + 512 + 256 * 5);
    // Existing row entry/checks/numeric cost = 1 + 256 + 676 + 4352.
    let rows = 71 * (1 + lookup + body + 5285);
    let ledger_step = 4096 + 128 * (size_of::<InformationChargeV1>() as u64 + 64);
    let session_copy = 8 * 4096 + session_bytes as u64 + 4096;
    let total = 2
        + graph_shape
        + graph_validation
        + graph_nodes
        + graph_requests
        + root_requests
        + two_handoffs
        + rows
        + 4 * COPY_WORK
        + 16 * ledger_step
        + 2 * session_copy
        + 32;
    assert!(total <= 10_435_668);
    assert!(total < EPISODE_CAP);
    total
}

fn check_one_owned_row(receipt: &JointCountedReceiptV1, request: &crate::JointCountedRequestV1) {
    assert_eq!(receipt.prediction.model_id, request.model_id);
    assert_eq!(receipt.prediction.dataset_digest, request.dataset_digest);
    assert_eq!(
        receipt.prediction.model_digest,
        request.context.source_counts_digest
    );
    assert_eq!(
        receipt.prediction.estimate_digest,
        request.context.conditional_law_digest
    );
    assert_eq!(receipt.prediction.state_id, request.state_id);
    assert_eq!(receipt.prediction.action_id, request.action_id);
    assert_eq!(
        (
            receipt.prediction.sample_count,
            receipt.prediction.atoms.len()
        ),
        (1, 1)
    );
    assert_eq!(receipt.prediction.atoms[0].count, 1);
    assert_eq!(receipt.prediction.atoms[0].sources.len(), 1);
    assert_eq!(receipt.service.sample_count, 1);
    assert_eq!(
        (receipt.numeric.sample_count, receipt.numeric.atoms),
        (1, 1)
    );
    assert_eq!(receipt.numeric.series_terms, 40);
    assert!(receipt.prediction.synthetic);
    assert_eq!(receipt.prediction.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(receipt.numeric.authority, AuthorityPosture::DENY_ALL);
}

fn choose_full_original_menu(
    ledger: &mut EpisodePortfolioLedgerV1,
    budget: &EpisodeWorkAccountV1,
    model: &JointWorldModelV1,
    table: &EpisodeCountedPortfolioTableV1,
    tag: &str,
    selected: u8,
) -> Digest32 {
    let before = ledger.snapshot();
    let previous = budget.snapshot().spent_units;
    let at = ledger.last_committed_clock() + 1;
    let intent = hash(tag);
    let event = must(ledger.reserve_evaluation(before, intent, FixedQ32::from_raw(PLAN_FEE), at));
    assert_eq!(ledger.pending().unwrap().work.cumulative_units, 0);
    assert!(budget.snapshot().spent_units > previous);
    must(ledger.record_evaluation_payment(payment(event, &format!("plan:{tag}"), PLAN_FEE)));
    assert_eq!(must(ledger.valuation_context()), &table.table().context);
    assert!(table.table().rows.iter().all(Option::is_some));
    must(ledger.evaluate(model, table));
    assert_eq!(ledger.snapshot(), before);
    let pending = ledger.pending().unwrap();
    let choice = pending.choice.as_ref().unwrap();
    assert_eq!(
        (choice.selected_index, choice.eligible_mask),
        (selected, 31)
    );
    assert_eq!(
        (pending.work.attempted_mask, pending.work.completed_mask),
        (31, 31)
    );
    assert_eq!(pending.work.rows.iter().flatten().count(), 5);
    for (row, request) in pending.work.rows.iter().zip(&table.table().rows) {
        check_one_owned_row(row.as_ref().unwrap(), request.as_ref().unwrap());
    }
    let service =
        must(ledger.confirm_evaluation(observed_clock(intent, &format!("eval:{tag}"), at)));
    must(ledger.record_service_payment(payment(service, &format!("task:{tag}"), SERVICE_FEE)));
    intent
}

#[test]
fn original_adaptive_tree_and_two_full_menus_share_actual_shape_episode_budget() {
    let expected_work = original_path_work_bound();
    let mut auth = Auth::new();
    let mut first = intent(&auth, payload());
    first.accounting.paid_cost = FixedQ32::from_raw(PREFIX);
    // Keep the original task/P helper: this is not the separate Adaptive quotient.
    let next_payload = successor(&first.payload);
    auth.publish(&first, NduProjectionKindV1::Preference);
    let mut f = Fixture::new();
    let (mut encoder, calls, macs) = driver();
    let session = start(&f, &mut encoder);
    let initial = session.snapshot();
    let (model, graph, image_plan, image_node, image_emit) =
        graph_fixture(&first.payload, &next_payload, &graph_control());
    assert_eq!(joint_transition_pair_count_v2(&model), 61);
    let originals = (model.clone(), graph.clone());

    // The old account constructor and its 62-node rejection test remain intact.
    let budget = EpisodeWorkAccountV1::new_with_trusted_joint_shape_v2(
        must(WorkControlV1::new(
            /*max_duration_millis*/ 10_000,
            /*max_operations*/ EPISODE_CAP,
        ))
        .0,
    );
    assert_eq!(
        budget.prediction_accounting(),
        EpisodePredictionAccountingV2::TrustedShapeOwnedV2
    );
    let mut planned = must(EpisodeRiccatiGraphV1::new(&budget));
    let solution = must(planned.solve(&model, &graph));
    assert_eq!((solution.computed_nodes, solution.computed_rows), (62, 61));
    assert_eq!(solution.root.selected_catalog_index, Some(3));
    assert!(solution.root.strict_first_action);
    assert!(planned.progress().completed());
    assert_eq!(planned.progress().rows().len(), 61);
    let mut retained_sources = Vec::new();
    for row in planned.progress().rows() {
        check_one_owned_row(&row.receipt, &row.request);
        for source in &row.receipt.prediction.atoms[0].sources {
            retained_sources.push((source.sample_id.clone(), source.evidence_digest));
        }
    }
    retained_sources.sort_by(|a, b| a.0.cmp(&b.0));
    let mut expected_sources: Vec<_> = (0..61)
        .map(|i| {
            (
                id(&format!("sample-{i}")),
                hash(&format!("sample-evidence-{i}")),
            )
        })
        .collect();
    expected_sources.sort_by(|a, b| a.0.cmp(&b.0));
    assert_eq!(retained_sources, expected_sources);

    let map = must(CountedPortfolioActionMapV1::new(ACTIONS.map(id)));
    let root = must(planned.node_table(/*node_index*/ 0, initial, &map));
    let mut ledger = must(EpisodePortfolioLedgerV1::new(
        &budget,
        session,
        origin(root.table().context.clone(), map.clone()),
    ));
    bind_episode(&mut auth, &mut ledger, &first);
    let first_intent = choose_full_original_menu(
        &mut ledger,
        &budget,
        &model,
        &root,
        "shape-root",
        /*selected*/ 3,
    );
    assert_eq!(
        ledger.snapshot().remaining_macs,
        initial.remaining_macs - 8_704
    );
    f.bytes[1] = 0x3fc0_0000_u32.to_le_bytes();
    let inputs = f.inputs();
    must(ledger.run_refinement(&mut encoder, f.input(&inputs, "shape-image-refine")));
    assert_eq!(ledger.phase(), RiccatiLedgerPhaseV1::EffectReturned);
    complete_episode(&mut ledger, first_intent, &graph.nodes[image_plan]);
    assert_eq!(
        (ledger.phase(), ledger.last_committed_clock()),
        (RiccatiLedgerPhaseV1::Ready, 2)
    );
    assert_eq!(ledger.snapshot().counts, [0, 0, 1, 0]);
    assert_eq!(ledger.latents()[1].values_q24(), &[7 * Q / 8]);

    let mut next = intent(&auth, next_payload);
    next.accounting.clock = ledger.last_committed_clock();
    next.accounting.paid_cost = ledger.known_paid_cost().unwrap();
    next.accounting.receipt_digest = hash("shape-prepaid-second-read");
    auth.publish(&next, NduProjectionKindV1::Preference);
    let proposed = must(ledger.selected_preference_update_binding(&auth.owner, &next));
    let signed = auth.sign(proposed);
    let reader = Reader::new(&next, Fault::None);
    let mut work = NduPreferenceWorkV1::default();
    let adoption = must(ledger.adopt_selected_preference_v1(
        &mut auth.owner,
        EpisodePreferenceUseV1 {
            intent: &next,
            signed: &signed,
            reader: &reader,
            work: &mut work,
        },
    ));
    assert_eq!(adoption.new_state_digest, next.payload.state.state_digest);
    assert_eq!(
        (work.charged_units(), work.consumer_entries()),
        (COPY_WORK, 1)
    );
    assert_eq!(reader.calls(), (1, 1));
    let child = must(planned.node_table(image_node, ledger.snapshot(), &map));
    assert_eq!(
        child.table().context.continuation_digest,
        root.table().context.continuation_digest
    );
    assert_eq!(
        child.table().context.state_id,
        graph.nodes[image_plan].state_id
    );
    assert_eq!(
        child.table().context.preference_digest,
        next.payload.state.state_digest
    );
    let second_intent = choose_full_original_menu(
        &mut ledger,
        &budget,
        &model,
        &child,
        "shape-descendant",
        /*selected*/ 0,
    );
    must(ledger.begin_output());
    // Synthetic fixture serialization, not a learned or natural decoder.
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
    assert_eq!(outputs.iter().map(Vec::len).sum::<usize>(), 32);
    must(ledger.record_outputs(std::array::from_fn(|i| outputs[i].as_slice())));
    complete_episode(&mut ledger, second_intent, &graph.nodes[image_emit]);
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
    assert_eq!(ledger.snapshot().remaining_macs, 8_704);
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
    let menu_returns: usize = ledger
        .history()
        .iter()
        .map(|attempt| {
            assert_eq!(
                (attempt.work.attempted_mask, attempt.work.completed_mask),
                (31, 31)
            );
            attempt.work.rows.iter().flatten().count()
        })
        .sum();
    assert_eq!(menu_returns, 10);
    assert_eq!(planned.progress().rows().len() + menu_returns, 71);
    let report = budget.snapshot();
    println!(
        concat!(
            "{{\"schema\":\"trusted-shape-owned-v2.actual-work-observation.v1\",",
            "\"actual_charged_units\":{},\"graph_private_units\":{},",
            "\"ledger_private_units\":{},\"target_size_exact_formula_units\":{},",
            "\"conditional_upper_bound_units\":10435668,\"account_cap_units\":{},",
            "\"issued_counters\":{},\"retained_graph_rows\":{},",
            "\"retained_menu_rows\":{},\"retained_owned_returns\":{},",
            "\"first_failure_absent\":{},\"structural_units_not_wall_time\":true}}"
        ),
        report.spent_units,
        planned.local_spent_units(),
        ledger.local_spent_units(),
        expected_work,
        report.maximum_units,
        report.issued_counters,
        planned.progress().rows().len(),
        menu_returns,
        planned.progress().rows().len() + menu_returns,
        report.first_failure.is_none(),
    );
    assert_eq!(
        (report.maximum_units, report.issued_counters),
        (EPISODE_CAP, 2)
    );
    assert_eq!(
        report.spent_units,
        planned.local_spent_units() + ledger.local_spent_units()
    );
    assert_eq!(report.spent_units, expected_work);
    assert_eq!(report.first_failure, None);
    assert_eq!((model, graph), originals);
    drop(ledger);
    drop(planned);
    assert_eq!(budget.snapshot(), report);
}
