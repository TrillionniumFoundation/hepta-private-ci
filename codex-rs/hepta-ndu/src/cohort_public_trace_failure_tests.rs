use super::tests::*;
use super::*;
use codex_hepta_bellman_operator::WorkControlError;
use pretty_assertions::assert_eq;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;

fn rejected(source: &PublicTraceSourceInputV1) -> (EpisodePublicTraceV1, PublicTraceErrorV1) {
    let (budget, _) = account(200_000_000);
    let mut owner = must(EpisodePublicTraceV1::new(&budget));
    let error = owner.prepare(source).unwrap_err();
    assert!(!owner.preparation().complete());
    assert_eq!(owner.first_error(), Some(error));
    assert!(owner.work_snapshot().first_failure.is_some());
    (owner, error)
}

#[test]
fn differing_private_next_times_without_common_observation_grid_are_rejected() {
    let mut source = grid_source();
    source.records[1]
        .events
        .retain(|event| !matches!(&event.signal, PublicTraceSignalV1::StillPending));
    let (owner, error) = rejected(&source);
    assert_eq!(error, PublicTraceErrorV1::NextBoundary { node: 1 });
    assert_eq!(owner.preparation().validated_records(), 1);
    assert_eq!(owner.preparation().received_records().len(), 2);
    assert!(owner.charged_work_units() > 1);
}

#[test]
fn unknown_censored_or_missing_original_row_cannot_be_filtered_out() {
    for (completion, expected) in [
        (
            PublicTraceCompletionV1::Unknown,
            PublicTraceErrorV1::UnknownCompletion { row: 1 },
        ),
        (
            PublicTraceCompletionV1::RightCensored,
            PublicTraceErrorV1::RightCensored { row: 1 },
        ),
        (
            PublicTraceCompletionV1::Missing,
            PublicTraceErrorV1::MissingCompletion { row: 1 },
        ),
    ] {
        let mut source = input(vec![row("sample:a", -Q, 0), row("sample:b", -Q, 0)]);
        source.records[1].completion = completion;
        let (mut owner, error) = rejected(&source);
        assert_eq!(error, expected);
        assert_eq!(owner.preparation().validated_records(), 1);
        assert_eq!(owner.preparation().received_records().len(), 2);
        assert_eq!(owner.preparation().terminal_values().len(), 1);
        let spent = owner.local_spent_units();
        assert_eq!(owner.evaluate().unwrap_err(), expected);
        assert_eq!(owner.local_spent_units(), spent);
        assert!(owner.valuation_attempts().is_empty());
    }
}

#[test]
fn duplicate_original_identity_is_not_a_new_conditioned_sample() {
    for duplicate_evidence in [false, true] {
        let mut source = input(vec![row("sample:a", -Q, 0), row("sample:b", -Q, 0)]);
        let expected = if duplicate_evidence {
            source.records[1].evidence = source.records[0].evidence;
            PublicTraceErrorV1::DuplicateEvidence { row: 1 }
        } else {
            source.records[1].sample_id = source.records[0].sample_id.clone();
            PublicTraceErrorV1::DuplicateSample { row: 1 }
        };
        let (owner, error) = rejected(&source);
        assert_eq!(error, expected);
        assert_eq!(owner.preparation().validated_records(), 1);
    }
}

#[test]
fn clock_requires_ordered_same_tick_events_and_admitted_interval_length() {
    for (tick, ordinal) in [(0, 1), (1, 1), (10, 0)] {
        let mut source = input(vec![row("sample:a", -Q, 0)]);
        source.context = context(
            /* start */ 0, /* deadline */ 11, /* cost */ 0,
        );
        source.records[0].events[1].at = PublicTraceInstantV1 { tick, ordinal };
        let (_, error) = rejected(&source);
        assert_eq!(error, PublicTraceErrorV1::Clock { row: 0, event: 1 });
    }
}

#[test]
fn payment_requires_once_only_phase_nonnegative_fee_and_private_receipt() {
    for case in 0..4 {
        let mut source = input(vec![row("sample:a", -Q, 0)]);
        let expected = match case {
            0 => {
                source.records[0].events[1].private_payment_receipt = None;
                PublicTraceErrorV1::Payment { row: 0, event: 1 }
            }
            1 => {
                source.records[0].events[0].private_payment_receipt =
                    Some(digest("misplaced-receipt"));
                PublicTraceErrorV1::Payment { row: 0, event: 0 }
            }
            2 => {
                source.records[0].events[1].signal = PublicTraceSignalV1::PaymentSettled {
                    paid_fee: FixedQ32::from_raw(-1),
                };
                PublicTraceErrorV1::CostDomain { row: 0, event: 1 }
            }
            _ => {
                source.records[0].events[2].signal = PublicTraceSignalV1::PaymentSettled {
                    paid_fee: FixedQ32::from_raw(0),
                };
                source.records[0].events[2].private_payment_receipt =
                    Some(digest("second-receipt"));
                PublicTraceErrorV1::Payment { row: 0, event: 2 }
            }
        };
        let (owner, error) = rejected(&source);
        assert_eq!(error, expected);
        assert_eq!(owner.preparation().received_records().len(), 1);
    }
}

#[test]
fn incomplete_ack_and_out_of_domain_terminal_keep_prepared_prefixes() {
    let mut source = input(vec![row("sample:a", -Q, 0)]);
    source.records[0].events.pop();
    let (owner, error) = rejected(&source);
    assert_eq!(error, PublicTraceErrorV1::Incomplete);
    assert_eq!(owner.preparation().validated_records(), 0);
    assert_eq!(
        owner.preparation().nodes().last().unwrap().phase(),
        PublicTracePhaseV1::AwaitingAcknowledgement
    );
    let (owner, error) = rejected(&input(vec![row("sample:b", -4 * Q, Q)]));
    assert_eq!(
        error,
        PublicTraceErrorV1::Numeric(RiccatiErrorV1::ValueDomain)
    );
    assert_eq!(
        owner
            .preparation()
            .nodes()
            .last()
            .unwrap()
            .accumulated_cost()
            .raw(),
        Q
    );
    assert!(owner.preparation().terminal_values().is_empty());
}

#[test]
fn bounded_preflight_rejects_counts_and_payload_before_retained_copies() {
    let base = input(vec![row("sample:a", -Q, 0)]);
    let mut too_many_rows = base.clone();
    too_many_rows.records.resize(65, base.records[0].clone());
    let mut too_many_events = base.clone();
    too_many_events.records[0]
        .events
        .resize(33, base.records[0].events[4].clone());
    let mut too_large_mark = base.clone();
    too_large_mark.records[0].events.insert(
        0,
        event(
            /* tick */ 0,
            /* ordinal */ 1,
            PublicTraceSignalV1::Mark {
                kind: id("mark:too-large"),
                bytes: vec![0; 1_025],
            },
        ),
    );
    let mut total = input(Vec::new());
    for index in 0..3 {
        let mut record = row(&format!("sample:{index}"), -Q, 0);
        let mut marks: Vec<_> = (1..=27)
            .map(|ordinal| {
                event(
                    /* tick */ 0,
                    ordinal,
                    PublicTraceSignalV1::Mark {
                        kind: id("mark:bounded"),
                        bytes: vec![0; 1_024],
                    },
                )
            })
            .collect();
        for (index, mut event) in record.events.into_iter().enumerate() {
            event.at.ordinal = index as u16 + 28;
            marks.push(event);
        }
        record.events = marks;
        total.records.push(record);
    }
    for source in [too_many_rows, too_many_events, too_large_mark, total] {
        let (owner, error) = rejected(&source);
        assert_eq!(error, PublicTraceErrorV1::Shape);
        assert!(owner.preparation().received_records().is_empty());
        assert!(owner.preparation().canonical_prefix().is_empty());
    }
}

#[test]
fn preparation_budget_failure_happens_before_copy_and_cannot_restart() {
    let (budget, _) = account(1);
    let mut owner = must(EpisodePublicTraceV1::new(&budget));
    let source = input(vec![row("sample:a", -Q, 0)]);
    let expected = PublicTraceErrorV1::Work(EpisodeWorkFailureV1::Control(
        WorkControlError::OperationBudgetExceeded,
    ));
    assert_eq!(owner.prepare(&source).unwrap_err(), expected);
    assert_eq!(owner.charged_work_units(), 1);
    assert!(owner.preparation().received_records().is_empty());
    assert_eq!(owner.prepare(&source).unwrap_err(), expected);
    assert_eq!(owner.work_snapshot().spent_units, 1);
    assert_eq!(
        owner.work_snapshot().first_rejected_units,
        Some(HEADER_WORK)
    );
}

#[test]
fn cancellation_after_prepare_preserves_source_but_prevents_numeric_work() {
    let (budget, cancel) = account(200_000_000);
    let mut owner = must(EpisodePublicTraceV1::new(&budget));
    must(owner.prepare(&input(vec![row("sample:a", -Q, 0)])));
    let spent = owner.local_spent_units();
    cancel.cancel();
    let error =
        PublicTraceErrorV1::Work(EpisodeWorkFailureV1::Control(WorkControlError::Cancelled));
    assert_eq!(owner.evaluate().unwrap_err(), error);
    assert_eq!(owner.local_spent_units(), spent);
    assert!(owner.preparation().complete());
    assert!(owner.valuation_attempts().is_empty());
}

#[test]
fn another_scope_failure_fences_new_work_without_replacing_account() {
    let (budget, _) = account(200_000_000);
    let mut owner = must(EpisodePublicTraceV1::new(&budget));
    must(owner.prepare(&input(vec![row("sample:a", -Q, 0)])));
    let other = must(budget.counter());
    let failure = EpisodeWorkFailureV1::Consumer("other admitted scope failed");
    assert_eq!(other.reject(failure), failure);
    let before = budget.snapshot();
    assert_eq!(
        owner.evaluate().unwrap_err(),
        PublicTraceErrorV1::Work(failure)
    );
    assert_eq!(budget.snapshot(), before);
    assert!(owner.preparation().complete());
    assert!(owner.valuation_attempts().is_empty());
    assert_eq!(
        EpisodePublicTraceV1::new(&budget).unwrap_err(),
        PublicTraceErrorV1::Work(failure)
    );
}

#[test]
fn separate_consumers_add_to_the_same_account_and_reports_cannot_refund() {
    let (budget, _) = account(200_000_000);
    let source = input(vec![row("sample:a", -Q, 0)]);
    let mut first = must(EpisodePublicTraceV1::new(&budget));
    let mut second = must(EpisodePublicTraceV1::new(&budget));
    must(first.prepare(&source));
    must(first.evaluate());
    must(second.prepare(&source));
    must(second.evaluate());
    assert_eq!(
        budget.snapshot().spent_units,
        first.local_spent_units() + second.local_spent_units()
    );
    let actual = budget.snapshot();
    let mut detached = actual;
    detached.spent_units = 0;
    assert_ne!(detached, budget.snapshot());
    assert_eq!(actual, budget.snapshot());
    assert_eq!(
        first.retained_receipt().unwrap().value(),
        second.retained_receipt().unwrap().value()
    );
}

#[test]
fn repeating_an_operation_is_absorbing_and_keeps_completed_receipt() {
    let source = input(vec![row("sample:a", -Q, 0)]);
    let (budget, _) = account(200_000_000);
    let mut owner = must(EpisodePublicTraceV1::new(&budget));
    must(owner.prepare(&source));
    let spent = owner.local_spent_units();
    assert_eq!(
        owner.prepare(&source).unwrap_err(),
        PublicTraceErrorV1::AlreadyPrepared
    );
    assert_eq!(
        owner.prepare(&source).unwrap_err(),
        PublicTraceErrorV1::AlreadyPrepared
    );
    assert_eq!(owner.local_spent_units(), spent);
    let mut owner = evaluate(&source);
    let before = owner.local_spent_units();
    let value = owner.retained_receipt().unwrap().value();
    assert_eq!(
        owner.evaluate().unwrap_err(),
        PublicTraceErrorV1::ValuationAlreadyStarted
    );
    assert_eq!(
        owner.evaluate().unwrap_err(),
        PublicTraceErrorV1::ValuationAlreadyStarted
    );
    assert_eq!(owner.local_spent_units(), before);
    assert_eq!(owner.retained_receipt().unwrap().value(), value);
}

#[test]
fn actual_private_operation_unwind_keeps_charge_and_first_global_failure() {
    for prior_failure in [false, true] {
        let (budget, _) = account(200_000_000);
        let mut owner = must(EpisodePublicTraceV1::new(&budget));
        let existing = EpisodeWorkFailureV1::Consumer("earlier scope failure");
        let caught = catch_unwind(AssertUnwindSafe(|| {
            let _ = owner.operation(|owner| {
                owner.charge(11)?;
                if prior_failure {
                    assert_eq!(budget.reject(existing), existing);
                }
                panic!("test-only unwind after successful real charge");
            });
        }));
        assert!(caught.is_err());
        assert!(!owner.in_flight());
        assert_eq!(owner.charged_work_units(), 12);
        assert_eq!(owner.local_spent_units(), 12);
        let expected = if prior_failure {
            PublicTraceErrorV1::Work(existing)
        } else {
            PublicTraceErrorV1::Unwound
        };
        assert_eq!(owner.first_error(), Some(expected));
        let before = budget.snapshot();
        assert_eq!(
            owner
                .prepare(&input(vec![row("sample:a", -Q, 0)]))
                .unwrap_err(),
            expected
        );
        assert_eq!(budget.snapshot(), before);
        assert!(before.first_failure.is_some());
    }
}
