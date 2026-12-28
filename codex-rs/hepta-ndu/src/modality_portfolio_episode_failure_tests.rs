//! Refusals retain paid prefixes, private work, and actual returned evidence.
use super::*;
use pretty_assertions::assert_eq;
use std::mem::size_of;
use std::sync::Mutex;

fn budget_failure(account: &EpisodeWorkAccountV1) {
    let state = account.snapshot();
    assert_eq!(
        state.first_failure,
        Some(EpisodeWorkFailureV1::Control(
            WorkControlError::OperationBudgetExceeded,
        ))
    );
    assert!(state.spent_units <= state.maximum_units);
    assert!(state.first_rejected_units.is_some());
}

#[test]
fn graph_precharge_rejects_before_copy_and_never_restarts_the_account() {
    let first = payload();
    let (model, graph) = small_graph(&first, &successor(&first));
    let budget = account(1);
    let mut planned = must(EpisodeRiccatiGraphV1::new(&budget));
    assert!(planned.solve(&model, &graph).is_err());
    budget_failure(&budget);
    let before = budget.snapshot();
    assert_eq!(before.spent_units, 1);
    assert!(planned.progress().nodes().is_empty());
    assert!(planned.progress().rows().is_empty());
    assert!(planned.solve(&model, &graph).is_err());
    assert!(EpisodeRiccatiGraphV1::new(&budget).is_err());
    assert_eq!(budget.snapshot(), before);
}

#[test]
fn cancellation_is_the_original_flag_and_prevents_graph_copy() {
    let first = payload();
    let (model, graph) = small_graph(&first, &successor(&first));
    let (control, cancel) = must(WorkControlV1::new(10_000, EPISODE_CAP));
    let budget = EpisodeWorkAccountV1::new(control);
    let mut planned = must(EpisodeRiccatiGraphV1::new(&budget));
    cancel.cancel();
    assert!(planned.solve(&model, &graph).is_err());
    assert_eq!(
        budget.snapshot().first_failure,
        Some(EpisodeWorkFailureV1::Control(WorkControlError::Cancelled,))
    );
    assert!(planned.progress().nodes().is_empty());
    assert_eq!(budget.snapshot().spent_units, 1);
}

#[test]
fn unfinished_graph_or_ledger_drop_fences_the_same_episode() {
    let graph_budget = account(EPISODE_CAP);
    drop(must(EpisodeRiccatiGraphV1::new(&graph_budget)));
    assert_eq!(
        graph_budget.snapshot().first_failure,
        Some(EpisodeWorkFailureV1::Consumer("unfinished graph dropped"))
    );
    assert!(EpisodeRiccatiGraphV1::new(&graph_budget).is_err());
    let ledger_budget = account(EPISODE_CAP);
    drop(plain_ledger(&ledger_budget, &payload()));
    assert_eq!(
        ledger_budget.snapshot().first_failure,
        Some(EpisodeWorkFailureV1::Consumer("unfinished ledger dropped"))
    );
    assert!(ledger_budget.snapshot().spent_units > 1);
}

#[test]
fn preference_shared_budget_fails_before_read_and_keeps_the_paid_prefix() {
    let setup = 1 + 4096 + 128 * (size_of::<crate::InformationChargeV1>() as u64 + 64);
    let budget = account(setup);
    let mut auth = Auth::new();
    let mut input = intent(&auth, payload());
    input.accounting.paid_cost = FixedQ32::from_raw(PREFIX);
    auth.publish(&input, NduProjectionKindV1::Preference);
    let mut ledger = plain_ledger(&budget, &input.payload);
    let map = mapping(&input.payload);
    // A matching legacy proposal is an explicit fixture precondition; it does
    // not read the artifact or consume its real final-use grant.
    let f = Fixture::new();
    let (mut encoder, _, _) = driver();
    let session = start(&f, &mut encoder);
    let (_, actions, mut table) = model_fixture(session.snapshot());
    table.context.objective_digest = input.payload.objective_digest;
    table.context.units_digest = map.units_digest;
    table.context.preference_digest = input.payload.state.state_digest;
    table.context.preference_axes_q32 = must(map.project(&input.payload));
    let declared = must(RiccatiPortfolioLedgerV1::new(
        session,
        origin(table.context, actions),
    ));
    let proposal = must(declared.external_preference_origin_binding(&auth.owner, &map, &input));
    let signed = auth.sign(proposal);
    let reader = Reader::new(&input, Fault::None);
    let mut work = NduPreferenceWorkV1::default();
    let before = ledger.snapshot();
    for _ in 0..2 {
        assert!(matches!(
            ledger.bind_external_preference_origin_v1(
                &mut auth.owner,
                map.clone(),
                EpisodePreferenceUseV1 {
                    intent: &input,
                    signed: &signed,
                    reader: &reader,
                    work: &mut work,
                },
            ),
            Err(EpisodePortfolioErrorV1::Work(_))
        ));
    }
    assert_eq!(reader.calls(), (0, 0));
    assert_eq!((work.charged_units(), work.owner_entries()), (0, 0));
    assert_eq!(ledger.snapshot(), before);
    assert_eq!(ledger.known_paid_cost(), Some(FixedQ32::from_raw(PREFIX)));
    assert_eq!(budget.snapshot().spent_units, setup);
    assert_eq!(budget.snapshot().first_rejected_units, Some(COPY_WORK));
    budget_failure(&budget);
}

#[test]
fn failed_real_reader_consumption_stays_charged_and_cannot_be_retried() {
    let budget = account(EPISODE_CAP);
    let mut auth = Auth::new();
    let mut input = intent(&auth, payload());
    input.accounting.paid_cost = FixedQ32::from_raw(PREFIX);
    auth.publish(&input, NduProjectionKindV1::Preference);
    let mut ledger = plain_ledger(&budget, &input.payload);
    let map = mapping(&input.payload);
    let proposed = must(ledger.external_preference_origin_binding(&auth.owner, &map, &input));
    let signed = auth.sign(proposed);
    let reader = Reader::new(&input, Fault::Flip);
    let before = ledger.snapshot();
    let before_work = budget.snapshot().spent_units;
    let mut work = NduPreferenceWorkV1::default();
    assert!(
        ledger
            .bind_external_preference_origin_v1(
                &mut auth.owner,
                map.clone(),
                EpisodePreferenceUseV1 {
                    intent: &input,
                    signed: &signed,
                    reader: &reader,
                    work: &mut work
                },
            )
            .is_err()
    );
    assert_eq!(reader.calls(), (1, 1));
    assert_eq!(work.charged_units(), COPY_WORK);
    assert_eq!(budget.snapshot().spent_units, before_work + COPY_WORK);
    assert_eq!(ledger.snapshot(), before);
    let retained = budget.snapshot();
    let mut next_work = NduPreferenceWorkV1::default();
    let next_reader = Reader::new(&input, Fault::None);
    assert!(
        ledger
            .bind_external_preference_origin_v1(
                &mut auth.owner,
                map,
                EpisodePreferenceUseV1 {
                    intent: &input,
                    signed: &signed,
                    reader: &next_reader,
                    work: &mut next_work,
                },
            )
            .is_err()
    );
    assert_eq!(next_reader.calls(), (0, 0));
    assert_eq!(next_work.charged_units(), 0);
    assert_eq!(budget.snapshot(), retained);
}

struct DropScopeReader {
    inner: Reader,
    scope: Mutex<Option<EpisodeRiccatiGraphV1>>,
}
impl NduProjectionArtifactPort for DropScopeReader {
    fn verify_available(
        &self,
        artifact: &NduDurableProjectionArtifactV2,
    ) -> Result<Digest32, NduHardeningError> {
        self.inner.verify_available(artifact)
    }
}
impl NduPreferenceReadPortV1 for DropScopeReader {
    fn read_into(
        &self,
        artifact: &NduDurableProjectionArtifactV2,
        out: &mut [u8],
        control: &WorkControlV1,
    ) -> Result<NduPreferenceReadEndV1, NduPreferenceReadFailureV1> {
        let admitted_other_scope = self.scope.lock().unwrap().take();
        drop(admitted_other_scope);
        self.inner.read_into(artifact, out, control)
    }
}

#[test]
fn successful_final_use_return_survives_a_concurrent_episode_failure() {
    let budget = account(EPISODE_CAP);
    let mut auth = Auth::new();
    let mut first = intent(&auth, payload());
    first.accounting.paid_cost = FixedQ32::from_raw(PREFIX);
    auth.publish(&first, NduProjectionKindV1::Preference);
    let mut ledger = plain_ledger(&budget, &first.payload);
    bind_episode(&mut auth, &mut ledger, &first);
    let mut next = intent(&auth, successor(&first.payload));
    next.accounting.paid_cost = FixedQ32::from_raw(PREFIX);
    auth.publish(&next, NduProjectionKindV1::Preference);
    let binding = must(ledger.selected_preference_update_binding(&auth.owner, &next));
    let signed = auth.sign(binding);
    let expected = NduPreferenceAdoptionReceiptV1 {
        old_state_digest: first.payload.state.state_digest,
        new_state_digest: next.payload.state.state_digest,
        new_revision: next.payload.state.revision.get(),
        selected_entry: must(auth.owner.selected_preference_entry(&next)),
        payload_digest: next.artifact.projection_digest(),
        axes_q32: must(mapping(&next.payload).project(&next.payload)),
    };
    let reader = DropScopeReader {
        inner: Reader::new(&next, Fault::None),
        scope: Mutex::new(Some(must(EpisodeRiccatiGraphV1::new(&budget)))),
    };
    let before = ledger.snapshot();
    let mut work = NduPreferenceWorkV1::default();
    assert!(matches!(
        ledger.adopt_selected_preference_v1(
            &mut auth.owner,
            EpisodePreferenceUseV1 {
                intent: &next,
                signed: &signed,
                reader: &reader,
                work: &mut work,
            },
        ),
        Err(EpisodePortfolioErrorV1::Work(
            EpisodeWorkFailureV1::Consumer("unfinished graph dropped"),
        ))
    ));
    assert_eq!((reader.inner.calls(), work.consumer_entries()), ((1, 1), 1));
    assert_eq!(ledger.snapshot(), before);
    // The saved receipt is the original live consumer return for the new P.
    assert_eq!(ledger.phase(), RiccatiLedgerPhaseV1::Ready);
    assert_eq!(
        ledger.preference_assurance(),
        NduPreferenceAssuranceV1::ExternalAuthorized
    );
    let Some(EpisodeRejectedReceiptV1::PreferenceAdoption(saved)) = ledger.rejected_receipt()
    else {
        panic!("missing completed adoption");
    };
    assert_eq!(saved, &expected);
    let retained = budget.snapshot();
    let mut fresh = NduPreferenceWorkV1::default();
    let untouched_reader = Reader::new(&next, Fault::None);
    assert!(
        ledger
            .adopt_selected_preference_v1(
                &mut auth.owner,
                EpisodePreferenceUseV1 {
                    intent: &next,
                    signed: &signed,
                    reader: &untouched_reader,
                    work: &mut fresh,
                }
            )
            .is_err()
    );
    assert_eq!(
        (untouched_reader.calls(), fresh.charged_units()),
        ((0, 0), 0)
    );
    assert_eq!(budget.snapshot(), retained);
}

#[test]
fn returned_payment_is_retained_even_when_cancellation_prevents_admission() {
    let (control, cancellation) = must(WorkControlV1::new(10_000, EPISODE_CAP));
    let budget = EpisodeWorkAccountV1::new(control);
    let mut ledger = plain_ledger(&budget, &payload());
    let initial = ledger.snapshot();
    let event =
        must(ledger.reserve_evaluation(initial, hash("plan"), FixedQ32::from_raw(PLAN_FEE), 1));
    let observation = payment(event, "actual-payment", PLAN_FEE);
    cancellation.cancel();
    assert!(ledger.record_evaluation_payment(observation).is_err());
    assert!(matches!(ledger.rejected_receipt(),
        Some(EpisodeRejectedReceiptV1::EvaluationPayment(saved)) if *saved == observation));
    assert_eq!(ledger.snapshot(), initial);
    assert_eq!(ledger.known_paid_cost(), Some(FixedQ32::from_raw(PREFIX)));
    assert!(ledger.pending().unwrap().evaluation_payment.is_none());
}

#[test]
fn a_table_paid_by_a_different_account_cannot_enter_a_new_menu() {
    let first = payload();
    let (model, graph) = small_graph(&first, &successor(&first));
    let old_account = account(EPISODE_CAP);
    let mut planned = must(EpisodeRiccatiGraphV1::new(&old_account));
    must(planned.solve(&model, &graph));
    let f = Fixture::new();
    let (mut encoder, _, _) = driver();
    let session = start(&f, &mut encoder);
    let initial = session.snapshot();
    let map = must(CountedPortfolioActionMapV1::new(ACTIONS.map(id)));
    let table = must(planned.node_table(0, initial, &map));
    let fresh_account = account(EPISODE_CAP);
    let mut ledger = must(EpisodePortfolioLedgerV1::new(
        &fresh_account,
        session,
        origin(table.table().context.clone(), map),
    ));
    let event = must(ledger.reserve_evaluation(
        initial,
        hash("wrong-account"),
        FixedQ32::from_raw(PLAN_FEE),
        1,
    ));
    must(ledger.record_evaluation_payment(payment(event, "paid", PLAN_FEE)));
    assert!(matches!(
        ledger.evaluate(&model, &table),
        Err(EpisodePortfolioErrorV1::Work(
            EpisodeWorkFailureV1::CounterBinding
        ))
    ));
    assert_eq!(ledger.snapshot(), initial);
    assert_eq!(ledger.pending().unwrap().work.cumulative_units, 0);
    assert_eq!(
        ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(PREFIX + PLAN_FEE))
    );
    assert_eq!(old_account.snapshot().first_failure, None);
}

#[test]
fn the_original_62_node_work_cannot_be_laundered_through_new_menu_counters() {
    let budget = account(EPISODE_CAP);
    let mut auth = Auth::new();
    let mut first = intent(&auth, payload());
    first.accounting.paid_cost = FixedQ32::from_raw(PREFIX);
    auth.publish(&first, NduProjectionKindV1::Preference);
    let (model, graph, _, _, _) =
        graph_fixture(&first.payload, &successor(&first.payload), &graph_control());
    let f = Fixture::new();
    let (mut encoder, _, _) = driver();
    let session = start(&f, &mut encoder);
    let before = session.snapshot();
    let mut planned = must(EpisodeRiccatiGraphV1::new(&budget));
    must(planned.solve(&model, &graph));
    let map = must(CountedPortfolioActionMapV1::new(ACTIONS.map(id)));
    let root = must(planned.node_table(0, before, &map));
    let graph_work = planned.local_spent_units();
    let mut ledger = must(EpisodePortfolioLedgerV1::new(
        &budget,
        session,
        origin(root.table().context.clone(), map),
    ));
    let reader = Reader::new(&first, Fault::None);
    let mut work = NduPreferenceWorkV1::default();
    let outcome = (|| -> Result<(), EpisodePortfolioErrorV1> {
        let map = mapping(&first.payload);
        let binding = ledger.external_preference_origin_binding(&auth.owner, &map, &first)?;
        let signed = auth.sign(binding);
        ledger.bind_external_preference_origin_v1(
            &mut auth.owner,
            map,
            EpisodePreferenceUseV1 {
                intent: &first,
                signed: &signed,
                reader: &reader,
                work: &mut work,
            },
        )?;
        let event = ledger.reserve_evaluation(
            before,
            hash("large-plan"),
            FixedQ32::from_raw(PLAN_FEE),
            1,
        )?;
        ledger.record_evaluation_payment(payment(event, "large-payment", PLAN_FEE))?;
        ledger.evaluate(&model, &root)
    })();
    assert!(outcome.is_err());
    budget_failure(&budget);
    assert_eq!(ledger.snapshot(), before);
    assert_eq!(
        budget.snapshot().spent_units,
        graph_work + ledger.local_spent_units()
    );
    assert!(budget.snapshot().spent_units > 190_000_000);
    assert!(ledger.known_paid_cost().is_some());
    let saved = budget.snapshot();
    assert!(EpisodeRiccatiGraphV1::new(&budget).is_err());
    assert_eq!(budget.snapshot(), saved);
}
