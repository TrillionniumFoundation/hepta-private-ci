use super::*;
use crate::CountedPortfolioTableV1;
use crate::InformationCostObservationV1;
use crate::RiccatiLedgerClockV1;
use crate::RiccatiLedgerCompletionV1;
use crate::RiccatiLedgerOriginV1;
use crate::RiccatiLedgerPaymentV1;
use crate::RiccatiLedgerPhaseV1;
use crate::RiccatiPortfolioLedgerV1;
use crate::modality_portfolio_counted::tests::Q as CQ;
use crate::modality_portfolio_counted::tests::fixture as model_fixture;
use crate::modality_portfolio_counted::tests::hash;
use crate::modality_portfolio_counted::tests::limits;
use crate::modality_portfolio_counted::tests::price;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

struct Setup {
    f: Fixture,
    encoder: SharedEncoderOwnerV1<LinearFixtureDriver>,
    calls: Arc<AtomicUsize>,
    model: JointWorldModelV1,
    table: CountedPortfolioTableV1,
    ledger: RiccatiPortfolioLedgerV1,
}

fn setup() -> Setup {
    let f = Fixture::new();
    let (mut encoder, calls, _) = driver();
    let session = start(&f, &mut encoder);
    let (model, map, table) = model_fixture(session.snapshot());
    let origin = RiccatiLedgerOriginV1 {
        owner_epoch_digest: hash("epoch"),
        prefix_receipt_digest: hash("paid-prefix"),
        accounting_manifest_digest: hash("accounting"),
        clock_contract_digest: hash("clock-contract"),
        maximum_new_reservations: FixedQ32::from_raw(4 * CQ),
        query_digest: parameters().q_digest,
        action_map: map,
        context: table.context.clone(),
    };
    let ledger = must(RiccatiPortfolioLedgerV1::new(session, origin));
    Setup {
        f,
        encoder,
        calls,
        model,
        table,
        ledger,
    }
}

fn payment(event: Digest32, tag: &str, fee: i64) -> RiccatiLedgerPaymentV1 {
    RiccatiLedgerPaymentV1 {
        event_id: event,
        receipt_digest: hash(tag),
        observation: InformationCostObservationV1::Measured(FixedQ32::from_raw(fee)),
    }
}
fn clock(intent: Digest32, tag: &str, t: u8) -> RiccatiLedgerClockV1 {
    RiccatiLedgerClockV1 {
        intent_digest: intent,
        receipt_digest: hash(tag),
        contract_digest: hash("clock-contract"),
        clock: t,
    }
}
fn paid_plan(s: &mut Setup, tag: &str, t: u8) -> Digest32 {
    let intent = hash(tag);
    let before = s.ledger.known_paid_cost();
    let event = must(s.ledger.reserve_evaluation(
        s.ledger.snapshot(),
        intent,
        FixedQ32::from_raw(CQ / 16),
        t,
    ));
    assert_eq!(s.ledger.known_paid_cost(), before);
    assert_eq!(s.ledger.phase(), RiccatiLedgerPhaseV1::EvaluationReserved);
    must(
        s.ledger
            .record_evaluation_payment(payment(event, &format!("paid-{tag}"), CQ / 16)),
    );
    intent
}
fn evaluate(s: &mut Setup, target: usize) {
    let c = must(s.ledger.valuation_context()).clone();
    let mut gross = [-2 * CQ; 5];
    gross[target] = -CQ / 2;
    s.table.snapshot = s.ledger.snapshot();
    price(&mut s.table, c, gross, [1; 5], [CQ / 64; 5]);
    must(s.ledger.evaluate(&s.model, &s.table, &limits()));
}
fn pay_task(s: &mut Setup, intent: Digest32, tag: &str, t: u8) {
    let event = must(
        s.ledger
            .confirm_evaluation(clock(intent, &format!("eval-{tag}"), t)),
    );
    must(
        s.ledger
            .record_service_payment(payment(event, &format!("task-paid-{tag}"), CQ / 64)),
    );
}
fn completion(intent: Digest32, tag: &str, t: u8) -> RiccatiLedgerCompletionV1 {
    RiccatiLedgerCompletionV1 {
        observed_clock: clock(intent, tag, t),
        observable_binding_digest: hash(&format!("public-{tag}")),
        next_state_id: id("state"),
        outcome: FixedQ32::ZERO,
    }
}

#[test]
fn actual_f32_refinement_and_output_ack_advance_clock_only_after_completion() {
    let mut s = setup();
    let initial = s.ledger.snapshot();
    let intent = paid_plan(&mut s, "first", /*t*/ 1);
    evaluate(&mut s, /*target*/ 3);
    assert_eq!(s.ledger.snapshot(), initial);
    assert_eq!(s.ledger.last_committed_clock(), 0);
    assert_eq!(s.ledger.pending().unwrap().work.completed_mask, 31);
    pay_task(&mut s, intent, "first", /*t*/ 1);
    assert_eq!(s.ledger.last_committed_clock(), 1);
    assert_eq!(
        s.ledger.snapshot().remaining_macs,
        initial.remaining_macs - 8_704
    );
    assert!(
        s.ledger
            .update_preference(
                s.ledger.snapshot(),
                hash("new-P"),
                [FixedQ32::ZERO; 2],
                hash("next-continuation")
            )
            .is_err()
    );
    let inputs = s.f.inputs();
    must(
        s.ledger
            .run_refinement(&mut s.encoder, s.f.input(&inputs, "ledger-refine")),
    );
    assert_eq!(s.calls.load(Ordering::SeqCst), 2);
    assert_eq!(s.ledger.phase(), RiccatiLedgerPhaseV1::EffectReturned);
    assert_eq!(s.ledger.last_committed_clock(), 1);
    assert!(
        s.ledger
            .reserve_evaluation(
                s.ledger.snapshot(),
                hash("too-early"),
                FixedQ32::ZERO,
                /*projected_clock*/ 2
            )
            .is_err()
    );
    must(
        s.ledger
            .confirm_service(completion(intent, "refined", /*t*/ 2)),
    );
    assert_eq!(s.ledger.phase(), RiccatiLedgerPhaseV1::Ready);
    assert_eq!(s.ledger.last_committed_clock(), 2);
    must(s.ledger.update_preference(
        s.ledger.snapshot(),
        hash("visible-next-P"),
        [FixedQ32::from_raw(CQ / 2), FixedQ32::from_raw(-CQ / 2)],
        hash("next-continuation"),
    ));
    let intent = paid_plan(&mut s, "second", /*t*/ 3);
    evaluate(&mut s, /*target*/ 0);
    pay_task(&mut s, intent, "second", /*t*/ 3);
    must(s.ledger.begin_output());
    // Actual bytes derived from retained fixture features, not a natural decoder.
    let outputs: Vec<Vec<u8>> = s
        .ledger
        .latents()
        .iter()
        .map(|l| {
            l.values_q24()
                .iter()
                .flat_map(|x| x.to_le_bytes())
                .collect()
        })
        .collect();
    must(
        s.ledger
            .record_outputs(std::array::from_fn(|i| outputs[i].as_slice())),
    );
    assert_eq!(s.ledger.last_committed_clock(), 3);
    must(
        s.ledger
            .confirm_service(completion(intent, "emitted", /*t*/ 4)),
    );
    assert_eq!(
        (s.ledger.phase(), s.ledger.last_committed_clock()),
        (RiccatiLedgerPhaseV1::Sealed, 4)
    );
    assert_eq!(
        s.ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(2 * (CQ / 16 + CQ / 64)))
    );
    assert_eq!(s.ledger.journal().entries().count(), 4);
    assert_eq!(s.ledger.history().len(), 2);
    assert_eq!(
        s.ledger.output_digests(),
        Some([0, 2, 1, 3].map(|i| Digest32::of_bytes(&outputs[i])))
    );
    assert_eq!(s.calls.load(Ordering::SeqCst), 2);
}

#[test]
fn old_cost_table_cannot_be_used_after_payment_and_does_not_commit_owner() {
    let mut s = setup();
    let before = s.ledger.snapshot();
    let _ = paid_plan(&mut s, "stale-cost", /*t*/ 1);
    assert!(s.ledger.evaluate(&s.model, &s.table, &limits()).is_err());
    assert_eq!(s.ledger.phase(), RiccatiLedgerPhaseV1::Blocked);
    assert_eq!(s.ledger.snapshot(), before);
    assert_eq!(
        s.ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(CQ / 16))
    );
    assert_eq!(s.ledger.pending().unwrap().work.cumulative_units, 0);
    assert!(
        s.ledger
            .reserve_evaluation(
                before,
                hash("replacement"),
                FixedQ32::ZERO,
                /*projected_clock*/ 1
            )
            .is_err()
    );
}

#[test]
fn actual_evaluation_clock_mismatch_retains_fee_work_and_uncommitted_owner() {
    let mut s = setup();
    let before = s.ledger.snapshot();
    let intent = paid_plan(&mut s, "clock-mismatch", /*t*/ 1);
    evaluate(&mut s, /*target*/ 3);
    assert!(
        s.ledger
            .confirm_evaluation(clock(intent, "late-evaluation", /*t*/ 2))
            .is_err()
    );
    assert_eq!(s.ledger.snapshot(), before);
    assert_eq!(s.ledger.last_committed_clock(), 0);
    assert_eq!(s.ledger.phase(), RiccatiLedgerPhaseV1::Blocked);
    assert_eq!(
        s.ledger.pending().unwrap().evaluation_clock.unwrap().clock,
        2
    );
    assert_eq!(s.ledger.pending().unwrap().work.completed_mask, 31);
    assert!(s.ledger.pending().unwrap().work.cumulative_units > 0);
    assert_eq!(
        s.ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(CQ / 16))
    );
}

#[test]
fn unknown_payment_is_not_zero_or_replayable() {
    let mut s = setup();
    let before = s.ledger.snapshot();
    let event = must(s.ledger.reserve_evaluation(
        before,
        hash("unknown"),
        FixedQ32::from_raw(CQ / 16),
        /*projected_clock*/ 1,
    ));
    assert!(
        s.ledger
            .record_evaluation_payment(RiccatiLedgerPaymentV1 {
                event_id: event,
                receipt_digest: hash("unknown-payment"),
                observation: InformationCostObservationV1::Unknown,
            })
            .is_err()
    );
    assert_eq!(s.ledger.known_paid_cost(), None);
    assert_eq!(s.ledger.journal().observed_total(), Ok(None));
    assert_eq!(
        s.ledger.journal().reserved_total(),
        FixedQ32::from_raw(CQ / 16)
    );
    assert!(
        s.ledger
            .record_evaluation_payment(payment(event, "late-replacement", /*fee*/ 0))
            .is_err()
    );
    assert_eq!(s.ledger.snapshot(), before);
    assert!(s.ledger.valuation_context().is_err());
}

#[test]
fn failed_copy_budget_retains_prepaid_fee_and_structural_prefix() {
    let mut s = setup();
    let before = s.ledger.snapshot();
    let _ = paid_plan(&mut s, "budget", /*t*/ 1);
    let c = must(s.ledger.valuation_context()).clone();
    price(
        &mut s.table,
        c,
        [-2 * CQ, -CQ, -2 * CQ, -CQ / 2, -2 * CQ],
        [1; 5],
        [CQ / 64; 5],
    );
    let (control, _) = must(WorkControlV1::new(
        /*max_duration_millis*/ 10_000, /*max_operations*/ 1,
    ));
    assert!(s.ledger.evaluate(&s.model, &s.table, &control).is_err());
    let w = &s.ledger.pending().unwrap().work;
    assert_eq!(
        (w.cumulative_units, w.attempted_mask, w.completed_mask),
        (1, 1, 0)
    );
    assert_eq!(s.ledger.snapshot(), before);
    assert_eq!(
        s.ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(CQ / 16))
    );
    assert_eq!(s.ledger.phase(), RiccatiLedgerPhaseV1::Blocked);
}

#[test]
fn changed_actual_task_fee_is_retained_and_fences_stale_point_choice() {
    let mut s = setup();
    let intent = paid_plan(&mut s, "task-fee", /*t*/ 1);
    evaluate(&mut s, /*target*/ 3);
    let event = must(
        s.ledger
            .confirm_evaluation(clock(intent, "evaluation", /*t*/ 1)),
    );
    let pending = s.ledger.snapshot();
    assert!(
        s.ledger
            .record_service_payment(payment(event, "changed-task-fee", CQ / 64 - 1))
            .is_err()
    );
    assert_eq!(s.ledger.snapshot(), pending);
    assert_eq!(
        s.ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(CQ / 16 + CQ / 64 - 1))
    );
    assert_eq!(s.ledger.phase(), RiccatiLedgerPhaseV1::Blocked);
    assert_eq!(s.calls.load(Ordering::SeqCst), 1);
}

#[test]
fn failed_actual_encoder_call_is_not_retried_or_given_a_free_ready_state() {
    let mut s = setup();
    let intent = paid_plan(&mut s, "driver-error", /*t*/ 1);
    evaluate(&mut s, /*target*/ 3);
    pay_task(&mut s, intent, "driver-error", /*t*/ 1);
    let pending = s.ledger.snapshot();
    let bad_calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let mut bad = must(SharedEncoderOwnerV1::new(
        Fixture::encoder(),
        generation(),
        LinearFixtureDriver {
            calls: Arc::clone(&bad_calls),
            macs: Arc::new(AtomicUsize::new(/*v*/ 0)),
            truncate: true,
        },
    ));
    let inputs = s.f.inputs();
    assert!(
        s.ledger
            .run_refinement(&mut bad, s.f.input(&inputs, "wrong-width"))
            .is_err()
    );
    assert_eq!(bad_calls.load(Ordering::SeqCst), 1);
    assert_eq!(s.ledger.snapshot(), pending);
    assert_eq!(s.ledger.phase(), RiccatiLedgerPhaseV1::Blocked);
    assert!(
        s.ledger.pending().unwrap().effect_attempted && s.ledger.pending().unwrap().effect_returned
    );
    assert!(
        s.ledger
            .run_refinement(&mut bad, s.f.input(&inputs, "forbidden-retry"))
            .is_err()
    );
    assert_eq!(bad_calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        s.ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(CQ / 16 + CQ / 64))
    );
}

#[test]
fn unknown_decoder_effect_keeps_paid_pending_state_and_original_intent() {
    let mut s = setup();
    let intent = paid_plan(&mut s, "output-unknown", /*t*/ 1);
    evaluate(&mut s, /*target*/ 0);
    pay_task(&mut s, intent, "output-unknown", /*t*/ 1);
    must(s.ledger.begin_output());
    let before = s.ledger.snapshot();
    let original_unknown = hash("original-output-job-unknown");
    must(s.ledger.record_unknown_effect(original_unknown));
    let first_error = s.ledger.pending().unwrap().error.clone();
    assert!(
        s.ledger
            .record_unknown_effect(hash("replacement-job"))
            .is_err()
    );
    assert_eq!(
        (
            s.ledger.pending().unwrap().unknown_effect_receipt,
            &s.ledger.pending().unwrap().error
        ),
        (Some(original_unknown), &first_error)
    );
    assert_eq!(s.ledger.phase(), RiccatiLedgerPhaseV1::Blocked);
    assert_eq!(s.ledger.pending().unwrap().intent_digest, intent);
    assert_eq!(s.ledger.snapshot(), before);
    assert!(s.ledger.output_digests().is_none());
    assert!(s.ledger.record_outputs([b"", b"", b"", b""]).is_err());
    assert_eq!(
        s.ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(CQ / 16 + CQ / 64))
    );
}

#[test]
fn wrong_public_completion_cannot_expose_ready_or_reset_cost_clock() {
    let mut s = setup();
    let intent = paid_plan(&mut s, "wrong-atom", /*t*/ 1);
    evaluate(&mut s, /*target*/ 3);
    pay_task(&mut s, intent, "wrong-atom", /*t*/ 1);
    let inputs = s.f.inputs();
    must(
        s.ledger
            .run_refinement(&mut s.encoder, s.f.input(&inputs, "completed-forward")),
    );
    let mut observed = completion(intent, "wrong-state", /*t*/ 2);
    observed.next_state_id = id("unregistered-state");
    assert!(s.ledger.confirm_service(observed.clone()).is_err());
    assert_eq!(s.ledger.phase(), RiccatiLedgerPhaseV1::Blocked);
    assert_eq!(s.ledger.pending().unwrap().completion, Some(observed));
    let first_error = s.ledger.pending().unwrap().error.clone();
    must(
        s.ledger
            .record_unknown_effect(hash("completion-transport-unknown")),
    );
    assert_eq!(s.ledger.pending().unwrap().error, first_error);
    assert_eq!(s.ledger.last_committed_clock(), 1);
    assert_eq!(
        s.ledger.known_paid_cost(),
        Some(FixedQ32::from_raw(CQ / 16 + CQ / 64))
    );
    assert!(
        s.ledger
            .reserve_evaluation(
                s.ledger.snapshot(),
                hash("new-intent"),
                FixedQ32::ZERO,
                /*projected_clock*/ 2
            )
            .is_err()
    );
}
