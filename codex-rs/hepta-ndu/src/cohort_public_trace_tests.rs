use super::*;
use crate::CohortPublicBindingsInputV2;
use crate::episode_work::EpisodeWorkAccountV1;
use codex_hepta_bellman_operator::WorkCancellationV1;
use codex_hepta_bellman_operator::WorkControlV1;
use pretty_assertions::assert_eq;

pub(super) fn must<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    result.expect("declared public trace fixture")
}
pub(super) fn id(text: &str) -> StableId {
    must(StableId::new(text))
}
pub(super) fn digest(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
pub(super) fn account(budget: u64) -> (EpisodeWorkAccountV1, WorkCancellationV1) {
    let (control, cancellation) = must(WorkControlV1::new(
        /* max_duration_millis */ 10_000, budget,
    ));
    (EpisodeWorkAccountV1::new(control), cancellation)
}
pub(super) fn context(start: u8, deadline: u8, cost: i64) -> CohortContextInputV2 {
    CohortContextInputV2::new(
        id("state:committed"),
        id("action:image-refine"),
        CohortPublicBindingsInputV2::new(
            digest("public-full-prefix"),
            digest("pending-request"),
            digest("eligibility"),
            digest("preference"),
        ),
        start,
        deadline,
        FixedQ32::from_raw(cost),
        [FixedQ32::from_raw(0); 2],
    )
}
pub(super) fn input(records: Vec<PublicTraceRecordInputV1>) -> PublicTraceSourceInputV1 {
    PublicTraceSourceInputV1 {
        origin: CohortOriginInputV2::new(
            id("source:declared-trace"),
            id("model:fixed"),
            digest("dataset"),
            digest("model-revision"),
            digest("full-public-grid"),
            digest("units-q32"),
            digest("fixed-terminal-assessor"),
        ),
        context: context(/* start */ 0, /* deadline */ 9, /* cost */ 0),
        records,
    }
}
pub(super) fn event(
    tick: u8,
    ordinal: u16,
    signal: PublicTraceSignalV1,
) -> PublicTraceEventInputV1 {
    let private_payment_receipt = if matches!(&signal, PublicTraceSignalV1::PaymentSettled { .. }) {
        Some(digest("private-payment"))
    } else {
        None
    };
    PublicTraceEventInputV1 {
        at: PublicTraceInstantV1 { tick, ordinal },
        signal,
        private_payment_receipt,
    }
}
pub(super) fn row(name: &str, gross: i64, fee: i64) -> PublicTraceRecordInputV1 {
    PublicTraceRecordInputV1 {
        sample_id: id(name),
        evidence: digest(name),
        private_next_state: id(&format!("private:{name}")),
        events: vec![
            event(
                /* tick */ 0,
                /* ordinal */ 1,
                PublicTraceSignalV1::PrepayStarted,
            ),
            event(
                /* tick */ 0,
                /* ordinal */ 2,
                PublicTraceSignalV1::PaymentSettled {
                    paid_fee: FixedQ32::from_raw(fee),
                },
            ),
            event(
                /* tick */ 0,
                /* ordinal */ 3,
                PublicTraceSignalV1::ServiceStarted,
            ),
            event(
                /* tick */ 0,
                /* ordinal */ 4,
                PublicTraceSignalV1::ServiceDone,
            ),
            event(
                /* tick */ 0,
                /* ordinal */ 5,
                PublicTraceSignalV1::Acknowledged,
            ),
        ],
        completion: PublicTraceCompletionV1::Complete {
            gross_assessment: FixedQ32::from_raw(gross),
        },
    }
}
pub(super) fn evaluate(source: &PublicTraceSourceInputV1) -> EpisodePublicTraceV1 {
    let (budget, _) = account(200_000_000);
    let mut owner = must(EpisodePublicTraceV1::new(&budget));
    must(owner.prepare(source));
    must(owner.evaluate());
    owner
}

#[test]
fn zero_tick_settlement_preserves_plan_cost_and_debits_fee_once() {
    let mut source = input(vec![row("sample:a", -Q, Q / 2)]);
    source.context = context(
        /* start */ 3,
        /* deadline */ 3,
        /* cost */ Q / 2,
    );
    for event in &mut source.records[0].events {
        event.at.tick = 3;
    }
    let owner = evaluate(&source);
    let preparation = owner.preparation();
    assert_eq!(preparation.nodes().len(), 6);
    assert_eq!(preparation.nodes()[0].accumulated_cost().raw(), Q / 2);
    assert_eq!(preparation.nodes()[2].accumulated_cost().raw(), Q);
    assert_eq!(preparation.terminal_values()[0].lower.raw(), -2 * Q);
    let receipt = owner.retained_receipt().unwrap();
    assert_eq!(receipt.value().lower.raw(), -2 * Q);
    assert_eq!(receipt.value().upper.raw(), -2 * Q);
    assert_eq!(
        receipt.scope(),
        PublicTraceScopeV1::CommittedRequestThroughAcknowledgement
    );
    assert!(receipt.synthetic());
    assert_eq!(receipt.authority(), AuthorityPosture::DENY_ALL);
    assert!(
        owner
            .valuation_attempts()
            .iter()
            .all(|attempt| { attempt.arithmetic().unwrap().series_terms == 0 })
    );
}

#[test]
fn hidden_rows_share_one_public_node_and_mix_before_positive_transport() {
    let mut source = input(vec![row("sample:a", -Q, 0), row("sample:b", -3 * Q, 0)]);
    for (index, record) in source.records.iter_mut().enumerate() {
        record.events[1].private_payment_receipt = Some(digest(&format!("receipt:{index}")));
        record.events[3].at = PublicTraceInstantV1 {
            tick: 1,
            ordinal: 0,
        };
        record.events[4].at = PublicTraceInstantV1 {
            tick: 1,
            ordinal: 1,
        };
    }
    let owner = evaluate(&source);
    assert_eq!(owner.preparation().nodes().len(), 6);
    assert!(
        owner
            .preparation()
            .nodes()
            .iter()
            .all(|node| node.member_indices() == [0, 1])
    );
    let expected = must(crate::riccati_common_clock::transport_counted_sums_v2(
        [FixedQ32::from_raw(0); 2],
        /* duration */ 1,
        /* mass */ 2,
        -4 * i128::from(Q),
        -4 * i128::from(Q),
    ));
    assert_eq!(owner.retained_receipt().unwrap().value(), expected.value);
    assert_eq!(owner.retained_receipt().unwrap().original_records(), 2);
    assert_eq!(owner.retained_receipt().unwrap().transport_calls(), 6);
    let fractional = evaluate(&input(vec![
        row("fraction:a", -Q, 0),
        row("fraction:b", -Q, 0),
        row("fraction:c", -Q - 1, 0),
    ]));
    let interval = fractional.retained_receipt().unwrap().value();
    let exact_sum = -3 * i128::from(Q) - 1;
    assert!(3 * i128::from(interval.lower.raw()) <= exact_sum);
    assert!(exact_sum <= 3 * i128::from(interval.upper.raw()));
    assert_eq!(interval.upper.raw() - interval.lower.raw(), 1);
}

pub(super) fn grid_source() -> PublicTraceSourceInputV1 {
    let mut a = row("sample:a", -Q, 0);
    a.events[1].at = PublicTraceInstantV1 {
        tick: 1,
        ordinal: 0,
    };
    a.events[2].at = PublicTraceInstantV1 {
        tick: 1,
        ordinal: 1,
    };
    a.events[3].at = PublicTraceInstantV1 {
        tick: 2,
        ordinal: 0,
    };
    a.events[4].at = PublicTraceInstantV1 {
        tick: 2,
        ordinal: 1,
    };
    let mut b = row("sample:b", -2 * Q, Q);
    b.events[1].at = PublicTraceInstantV1 {
        tick: 3,
        ordinal: 0,
    };
    b.events[2].at = PublicTraceInstantV1 {
        tick: 3,
        ordinal: 1,
    };
    b.events[3].at = PublicTraceInstantV1 {
        tick: 4,
        ordinal: 0,
    };
    b.events[4].at = PublicTraceInstantV1 {
        tick: 4,
        ordinal: 1,
    };
    b.events.insert(
        1,
        event(
            /* tick */ 1,
            /* ordinal */ 0,
            PublicTraceSignalV1::StillPending,
        ),
    );
    b.events.insert(
        2,
        event(
            /* tick */ 2,
            /* ordinal */ 0,
            PublicTraceSignalV1::StillPending,
        ),
    );
    input(vec![a, b])
}

#[test]
fn common_done_still_grid_preserves_original_membership_and_fee_branches() {
    let source = grid_source();
    let owner = evaluate(&source);
    let preparation = owner.preparation();
    let root = &preparation.nodes()[0];
    assert_eq!(root.member_indices(), &[0, 1]);
    let pending = &preparation.nodes()[root.child_indices()[0]];
    assert_eq!(pending.child_indices().len(), 2);
    let children: Vec<_> = pending
        .child_indices()
        .iter()
        .map(|index| &preparation.nodes()[*index])
        .collect();
    assert_eq!(children[0].at(), children[1].at());
    assert_eq!(children[0].member_indices(), &[0]);
    assert_eq!(children[1].member_indices(), &[1]);
    assert_eq!(preparation.terminal_values()[0].lower.raw(), -Q);
    assert_eq!(preparation.terminal_values()[1].lower.raw(), -3 * Q);
    assert_eq!(owner.retained_receipt().unwrap().original_records(), 2);
    assert!(
        owner
            .valuation_attempts()
            .iter()
            .all(|attempt| attempt.mass() != 0)
    );
}

#[test]
fn genuine_early_public_mark_changes_the_value_without_changing_private_worlds() {
    let late = grid_source();
    let mut early = late.clone();
    for (index, record) in early.records.iter_mut().enumerate() {
        record.events[0].at.ordinal = 2;
        record.events.insert(
            0,
            event(
                /* tick */ 0,
                /* ordinal */ 1,
                PublicTraceSignalV1::Mark {
                    kind: id("mark:early-world"),
                    bytes: vec![index as u8],
                },
            ),
        );
    }
    let late_owner = evaluate(&late);
    let early_owner = evaluate(&early);
    let late_value = late_owner.retained_receipt().unwrap().value();
    let early_value = early_owner.retained_receipt().unwrap().value();
    assert!(early_value.lower.raw() > late_value.upper.raw());
    assert_eq!(
        late_owner.preparation().terminal_values(),
        early_owner.preparation().terminal_values()
    );
    assert_ne!(
        late_owner.preparation().digest(),
        early_owner.preparation().digest()
    );
    // The native kernel uses canonical P=(0,0), not the proof's mathematical E=2.
    assert_eq!(
        early_owner.preparation().received_records()[0].sample_id,
        late.records[0].sample_id
    );
}

#[test]
fn zero_fee_settlement_and_same_tick_mark_order_remain_in_source_identity() {
    let first = input(vec![row("sample:a", -Q, 0)]);
    let mut second = first.clone();
    second.records[0].events.insert(
        1,
        event(
            /* tick */ 0,
            /* ordinal */ 2,
            PublicTraceSignalV1::Mark {
                kind: id("mark:receipt-visible"),
                bytes: vec![7],
            },
        ),
    );
    for (index, event) in second.records[0].events.iter_mut().enumerate() {
        event.at.ordinal = index as u16 + 1;
    }
    let a = evaluate(&first);
    let b = evaluate(&second);
    assert_eq!(
        a.retained_receipt().unwrap().value(),
        b.retained_receipt().unwrap().value()
    );
    assert_ne!(a.preparation().digest(), b.preparation().digest());
    assert_eq!(
        b.preparation().nodes().len(),
        a.preparation().nodes().len() + 1
    );
    assert!(b.preparation().received_records()[0].events.iter().any(|event| {
        matches!(&event.signal, PublicTraceSignalV1::PaymentSettled { paid_fee } if paid_fee.raw() == 0)
            && event.private_payment_receipt.is_some()
    }));
}

#[test]
fn borrowed_input_mutation_cannot_rewrite_prepared_source() {
    let mut source = input(vec![row("sample:a", -Q, 0)]);
    let (budget, _) = account(200_000_000);
    let mut owner = must(EpisodePublicTraceV1::new(&budget));
    must(owner.prepare(&source));
    let source_digest = owner.preparation().digest();
    source.records[0].completion = PublicTraceCompletionV1::Complete {
        gross_assessment: FixedQ32::from_raw(-4 * Q),
    };
    source.records[0].events.clear();
    let value = must(owner.evaluate()).value();
    assert_eq!(value.lower.raw(), -Q);
    assert_eq!(owner.preparation().digest(), source_digest);
    assert_eq!(owner.preparation().received_records()[0].events.len(), 5);
}

#[test]
fn full_64_by_32_grid_reuses_rows_without_creating_independent_samples() {
    let records = (0..64)
        .map(|index| {
            let mut record = row(&format!("sample:{index}"), -Q, 0);
            let mut events: Vec<_> = (1..=27)
                .map(|ordinal| {
                    event(
                        /* tick */ 0,
                        ordinal,
                        PublicTraceSignalV1::Mark {
                            kind: id("mark:public-pulse"),
                            bytes: Vec::new(),
                        },
                    )
                })
                .collect();
            for (index, mut event) in record.events.into_iter().enumerate() {
                event.at.ordinal = index as u16 + 28;
                events.push(event);
            }
            record.events = events;
            record
        })
        .collect();
    let owner = evaluate(&input(records));
    let preparation = owner.preparation();
    assert_eq!(preparation.validated_records(), 64);
    assert_eq!(preparation.nodes().len(), 33);
    assert_eq!(
        preparation
            .nodes()
            .iter()
            .map(|node| node.member_indices().len())
            .sum::<usize>(),
        2_112
    );
    assert_eq!(owner.retained_receipt().unwrap().original_records(), 64);
    assert_eq!(owner.retained_receipt().unwrap().value().lower.raw(), -Q);
    assert!(owner.charged_work_units() < 200_000_000);
    assert_eq!(owner.charged_work_units(), owner.local_spent_units());
}
