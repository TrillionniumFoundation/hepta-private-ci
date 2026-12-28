//! Adaptive full-menu successor for the NEW order-independent counted task.
//! Real synthetic F32 execution is tested on Image -> Emit; counterfactual
//! encoder/provenance confluence and natural decoder rewards are not assumed.
use super::*;
use crate::CountedPortfolioActionMapV1;
use pretty_assertions::assert_eq;

#[path = "modality_portfolio_adaptive_counts_fixture.rs"]
mod fixture;

/// Unlike the retained committed helper, both Adaptive decisions must evaluate
/// all five original eligible actions before committing the selected task.
fn choose_complete_episode(
    ledger: &mut EpisodePortfolioLedgerV1,
    budget: &EpisodeWorkAccountV1,
    model: &JointWorldModelV1,
    table: &EpisodeCountedPortfolioTableV1,
    tag: &str,
    selected: u8,
    expected_exponent_numerator_q38: u64,
) -> Digest32 {
    let before = ledger.snapshot();
    let old_spent = budget.snapshot().spent_units;
    let old_cost = ledger.known_paid_cost().unwrap();
    let at = ledger.last_committed_clock() + 1;
    assert_eq!(table.table().snapshot, before);
    assert_eq!(
        table
            .table()
            .rows
            .iter()
            .filter(|row| row.is_some())
            .count(),
        5
    );
    for (row, action) in table.table().rows.iter().zip(ACTIONS) {
        assert_eq!(row.as_ref().unwrap().action_id, id(action));
    }
    let intent_digest = hash(tag);
    let event =
        must(ledger.reserve_evaluation(before, intent_digest, FixedQ32::from_raw(PLAN_FEE), at));
    // Local reports may start at zero; the private episode is never reset.
    assert_eq!(ledger.pending().unwrap().work.cumulative_units, 0);
    assert!(budget.snapshot().spent_units > old_spent);
    assert_eq!(ledger.known_paid_cost(), Some(old_cost));
    must(ledger.record_evaluation_payment(payment(event, &format!("plan:{tag}"), PLAN_FEE)));
    assert_eq!(
        ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(old_cost.raw() + PLAN_FEE)),
    );
    assert_eq!(must(ledger.valuation_context()), &table.table().context);
    let before_evaluation = budget.snapshot().spent_units;
    must(ledger.evaluate(model, table));
    assert_eq!(ledger.snapshot(), before);
    let attempt = ledger.pending().unwrap();
    let choice = attempt.choice.as_ref().unwrap();
    assert_eq!(
        (choice.selected_index, choice.eligible_mask),
        (selected, 31)
    );
    assert_eq!(
        (attempt.work.attempted_mask, attempt.work.completed_mask),
        (31, 31)
    );
    assert!(attempt.work.rows.iter().all(Option::is_some));
    assert!(attempt.work.cumulative_units > 0);
    assert!(budget.snapshot().spent_units > before_evaluation);
    // These two particular menus have M=1. The graph also retains all M=2 rows.
    for row in attempt.work.rows.iter().flatten() {
        assert_eq!(
            (row.prediction.sample_count, row.prediction.atoms.len()),
            (1, 1)
        );
        assert_eq!(
            row.service.terminal_fee_q32,
            FixedQ32::from_raw(SERVICE_FEE)
        );
        assert_eq!(
            row.numeric.exponent_numerator_q38,
            expected_exponent_numerator_q38
        );
        assert_eq!(row.numeric.series_terms, 40);
    }
    let winner = attempt.work.rows[usize::from(selected)].as_ref().unwrap();
    for (i, other) in attempt.work.rows.iter().enumerate() {
        if i != usize::from(selected) {
            assert!(winner.numeric.value.lower > other.as_ref().unwrap().numeric.value.upper);
        }
    }
    let service =
        must(ledger.confirm_evaluation(observed_clock(intent_digest, &format!("eval:{tag}"), at)));
    must(ledger.record_service_payment(payment(service, &format!("task:{tag}"), SERVICE_FEE)));
    assert_eq!(
        ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(old_cost.raw() + PLAN_FEE + SERVICE_FEE)),
    );
    intent_digest
}

fn complete_counted_episode(
    ledger: &mut EpisodePortfolioLedgerV1,
    intent_digest: Digest32,
    tag: &str,
    child: &RiccatiGraphNodeV1,
) {
    must(ledger.confirm_service(RiccatiLedgerCompletionV1 {
        observed_clock: observed_clock(intent_digest, tag, child.clock),
        observable_binding_digest: child.public_information_digest,
        next_state_id: child.state_id.clone(),
        outcome: FixedQ32::ZERO,
    }));
}

#[test]
fn adaptive_counts_preserve_all_observations_and_finish_under_one_episode_cap() {
    let mut auth = Auth::new();
    let mut first = intent(&auth, payload());
    first.accounting.paid_cost = FixedQ32::from_raw(PREFIX);
    let mut next_payload = successor(&first.payload);
    // This new task uses a visible half-unit P change. The original shared
    // successor helper and all older tests keep their original tiny revision.
    assert_eq!(next_payload.state.values[0].axis, id("left"));
    next_payload.state.values[0].value = FixedQ32::from_raw(UNIT / 2);
    let state = &next_payload.state;
    next_payload.state.state_digest =
        Digest32::of_bytes(&crate::preference::canonical_preference_state_bytes(
            &state.subject_id,
            state.subject_class,
            state.revision,
            state.predecessor_digest,
            &state.values,
        ));
    assert_eq!(
        must(mapping(&first.payload).project(&first.payload)),
        [FixedQ32::ZERO; 2]
    );
    assert_eq!(
        must(mapping(&next_payload).project(&next_payload)),
        [FixedQ32::from_raw(UNIT / 2), FixedQ32::ZERO],
    );
    auth.publish(&first, NduProjectionKindV1::Preference);

    let mut f = Fixture::new();
    let (mut encoder, calls, macs) = driver();
    assert_eq!(parameters().policy, ModalityPortfolioPolicyV1::Adaptive);
    let session = start(&f, &mut encoder);
    let initial = session.snapshot();
    assert_eq!((initial.counts, initial.remaining_macs), ([0; 4], 347_648));
    let task = fixture::counts_fixture(&first.payload, &next_payload);
    let original_model = task.model.clone();
    let original_graph = task.graph.clone();

    // Fixed fixture construction and the initial synthetic encode are in the
    // declared prefix, outside this private reasoning-account consumer boundary.
    // Neither the prefix fee nor structural units claim measured CPU pricing.
    let budget = account(EPISODE_CAP);
    assert_eq!(budget.snapshot().maximum_units, 200_000_000);
    let mut planned = must(EpisodeRiccatiGraphV1::new(&budget));
    let result = must(planned.solve(&task.model, &task.graph));
    assert_eq!((result.computed_nodes, result.computed_rows), (44, 49));
    assert_eq!(result.root.selected_catalog_index, Some(3));
    assert!(result.root.strict_first_action);
    task.assert_retained_sources(planned.progress());
    let after_graph = budget.snapshot().spent_units;
    assert_eq!(after_graph, planned.local_spent_units());

    let map = must(CountedPortfolioActionMapV1::new(ACTIONS.map(id)));
    let root = must(planned.node_table(/*node_index*/ 0, initial, &map));
    assert_eq!(root.table().context.clock, 1);
    assert_eq!(
        root.table().context.accumulated_cost_q32,
        FixedQ32::from_raw(PREFIX + PLAN_FEE),
    );
    let mut ledger = must(EpisodePortfolioLedgerV1::new(
        &budget,
        session,
        origin(root.table().context.clone(), map.clone()),
    ));
    let initial_values = ledger
        .latents()
        .each_ref()
        .map(|latent| latent.values_q24().to_vec());
    let initial_bindings = ledger
        .latents()
        .each_ref()
        .map(crate::modality_portfolio_f32::F32PortfolioLatentV1::encoder_binding_digest);
    let before_p = budget.snapshot().spent_units;
    bind_episode(&mut auth, &mut ledger, &first);
    assert_eq!(ledger.snapshot(), initial);
    assert!(budget.snapshot().spent_units > before_p);
    assert!(before_p > after_graph);

    let first_intent = choose_complete_episode(
        &mut ledger,
        &budget,
        &task.model,
        &root,
        "adaptive-counts-first-plan",
        /*selected*/ 3,
        /*expected_exponent_numerator_q38*/ (4 * UNIT) as u64,
    );
    assert_eq!(ledger.snapshot().counts, [0, 0, 1, 0]);
    assert_eq!(ledger.snapshot().remaining_macs, 347_648 - 8_704);
    assert_eq!(ledger.last_committed_clock(), 1);
    f.bytes[1] = 0x3fc0_0000_u32.to_le_bytes();
    let inputs = f.inputs();
    must(ledger.run_refinement(
        &mut encoder,
        f.input(&inputs, "adaptive-counts-image-refine"),
    ));
    assert_eq!(ledger.phase(), RiccatiLedgerPhaseV1::EffectReturned);
    // Canonical tensor order is text,image,audio,video; MP1 count/menu order is
    // text,audio,image,video. Only the selected canonical Image block is replaced.
    assert_eq!(ledger.latents()[1].values_q24(), &[7 * Q / 8]);
    assert_ne!(
        ledger.latents()[1].encoder_binding_digest(),
        initial_bindings[1]
    );
    for i in [0, 2, 3] {
        assert_eq!(
            ledger.latents()[i].values_q24(),
            initial_values[i].as_slice()
        );
        assert_eq!(
            ledger.latents()[i].encoder_binding_digest(),
            initial_bindings[i]
        );
    }
    complete_counted_episode(
        &mut ledger,
        first_intent,
        "adaptive-counts-image-complete",
        &task.graph.nodes[task.image_plan],
    );
    assert_eq!(
        (ledger.phase(), ledger.last_committed_clock()),
        (RiccatiLedgerPhaseV1::Ready, 2)
    );
    let after_refine = budget.snapshot().spent_units;

    let mut next = intent(&auth, next_payload);
    next.accounting.clock = ledger.last_committed_clock();
    next.accounting.paid_cost = ledger.known_paid_cost().unwrap();
    next.accounting.receipt_digest = hash("adaptive-counts-prefix-covered-next-P");
    auth.publish(&next, NduProjectionKindV1::Preference);
    let before_adoption = ledger.snapshot();
    let proposed = must(ledger.selected_preference_update_binding(&auth.owner, &next));
    let signed = auth.sign(proposed);
    let reader = Reader::new(&next, Fault::None);
    let mut preference_work = NduPreferenceWorkV1::default();
    let adoption = must(ledger.adopt_selected_preference_v1(
        &mut auth.owner,
        EpisodePreferenceUseV1 {
            intent: &next,
            signed: &signed,
            reader: &reader,
            work: &mut preference_work,
        },
    ));
    assert_eq!(adoption.new_state_digest, next.payload.state.state_digest);
    assert_eq!(ledger.snapshot(), before_adoption);
    assert_eq!(
        (
            preference_work.charged_units(),
            preference_work.consumer_entries()
        ),
        (COPY_WORK, 1)
    );
    assert_eq!(reader.calls(), (1, 1));
    assert!(budget.snapshot().spent_units > after_refine);

    let child = must(planned.node_table(task.image_ready, ledger.snapshot(), &map));
    assert_eq!(
        child.table().context.state_id,
        task.graph.nodes[task.image_plan].state_id
    );
    assert_eq!(child.table().context.clock, 3);
    assert_eq!(
        child.table().context.preference_digest,
        next.payload.state.state_digest
    );
    assert_eq!(
        child.table().context.continuation_digest,
        root.table().context.continuation_digest,
    );
    assert_eq!(
        child.table().context.accumulated_cost_q32,
        FixedQ32::from_raw(PREFIX + 2 * PLAN_FEE + SERVICE_FEE),
    );
    let second_intent = choose_complete_episode(
        &mut ledger,
        &budget,
        &task.model,
        &child,
        "adaptive-counts-second-plan",
        /*selected*/ 0,
        /*expected_exponent_numerator_q38*/ (7 * UNIT / 2) as u64,
    );
    assert_eq!(ledger.snapshot().remaining_macs, 8_704);
    must(ledger.begin_output());
    // A declared test serialization of the ACTUAL returned latents. This is not
    // a natural text/image/audio/video decoder or a learned reward observation.
    let outputs = ledger
        .latents()
        .iter()
        .map(|latent| {
            latent
                .values_q24()
                .iter()
                .flat_map(|value| value.to_le_bytes())
                .collect::<Vec<_>>()
        })
        .collect::<Vec<_>>();
    must(ledger.record_outputs(std::array::from_fn(|i| outputs[i].as_slice())));
    complete_counted_episode(
        &mut ledger,
        second_intent,
        "adaptive-counts-emit-complete",
        &task.graph.nodes[task.image_terminal],
    );
    assert_eq!(
        (ledger.phase(), ledger.last_committed_clock()),
        (RiccatiLedgerPhaseV1::Sealed, 4)
    );
    assert_eq!(
        ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(PREFIX + 2 * PLAN_FEE + 2 * SERVICE_FEE)),
    );
    assert_eq!(
        (ledger.history().len(), ledger.journal().entries().count()),
        (2, 4)
    );
    assert!(ledger.pending().is_none());
    assert!(ledger.rejected_receipt().is_none());
    assert_eq!(ledger.snapshot().counts, [0, 0, 1, 0]);
    assert_eq!(ledger.snapshot().remaining_macs, 8_704);
    for attempt in ledger.history() {
        assert_eq!(
            (attempt.work.attempted_mask, attempt.work.completed_mask),
            (31, 31)
        );
        assert!(attempt.work.rows.iter().all(Option::is_some));
        assert!(attempt.work.cumulative_units > 0);
        assert_eq!(
            attempt.evaluation_payment.unwrap().observation,
            InformationCostObservationV1::Measured(FixedQ32::from_raw(PLAN_FEE)),
        );
        assert_eq!(
            attempt.service_payment.unwrap().observation,
            InformationCostObservationV1::Measured(FixedQ32::from_raw(SERVICE_FEE)),
        );
    }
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
    assert_eq!(
        (&task.model, &task.graph),
        (&original_model, &original_graph)
    );

    let report = budget.snapshot();
    assert_eq!(report.issued_counters, 2);
    assert_eq!(
        report.spent_units,
        planned.local_spent_units() + ledger.local_spent_units()
    );
    assert!(report.spent_units < EPISODE_CAP);
    assert_eq!(report.first_failure, None);
    assert_eq!(report.first_rejected_units, None);
    // Counters are summed here only as an audit identity: each precharge above
    // already passed through the same private atomic account before its work.
    drop(ledger);
    drop(planned);
    assert_eq!(budget.snapshot(), report);
}
