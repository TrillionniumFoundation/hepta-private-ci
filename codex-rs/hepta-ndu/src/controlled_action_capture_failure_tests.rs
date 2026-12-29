use pretty_assertions::assert_eq;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;

use super::tests::*;
use super::*;
use crate::InformationCostObservationV1;
use codex_hepta_bellman_operator::WorkControlError;

#[test]
fn detached_contract_cannot_admit_without_a_live_completed_owner() {
    let mut f = Fixture::new(
        ControlledImageActionV1::StopEmit,
        /*limit*/ 200_000_000,
    );
    let account = f.account.clone();
    let mut owner = f.owner();
    assert_eq!(
        owner.prepare_post_payment_cohort().unwrap_err(),
        ControlledCaptureErrorV1::Phase
    );
    assert!(owner.retained_source().is_none());
    assert!(owner.progress().reservation().is_none());
    assert_eq!(account.snapshot().issued_counters, 1);
    assert_eq!(owner.journal().entries().count(), 1);
}

#[test]
fn unknown_prepay_remains_unknown_and_never_launches_the_service() {
    let mut f = Fixture::new(
        ControlledImageActionV1::StopEmit,
        /*limit*/ 200_000_000,
    );
    let mut port = Port::new(&f.contract, b"draft-output");
    port.payment = Err(ControlledCapturePortErrorV1::Unknown);
    let mut owner = f.owner();
    let error = ControlledCaptureErrorV1::Port(ControlledCapturePortErrorV1::Unknown);
    assert_eq!(execute_at(&mut owner, &mut port, &TIMES), Err(error));
    assert_eq!(port.calls, [1, 0, 0]);
    assert_eq!(
        owner.progress().prepay_nanoseconds(),
        (Some(100), Some(300))
    );
    assert_eq!(owner.journal().observed_total().unwrap(), None);
    let event = owner.progress().reservation().unwrap();
    assert_eq!(
        owner
            .journal()
            .entries()
            .find(|entry| entry.event_id == event)
            .unwrap()
            .observation,
        InformationCostObservationV1::Unknown
    );
    assert_eq!(owner.prepare_post_payment_cohort().unwrap_err(), error);
    assert!(owner.progress().payment().is_none());
    assert!(owner.service_start_cost().is_none());
}

#[test]
fn partial_output_failure_keeps_paid_fee_prefix_and_absorbs_reentry() {
    let mut f = Fixture::new(
        ControlledImageActionV1::StopEmit,
        /*limit*/ 200_000_000,
    );
    let account = f.account.clone();
    let mut port = Port::new(&f.contract, b"draft-output");
    port.mode = ProduceMode::UnknownAfterPrefix;
    let mut owner = f.owner();
    let error = ControlledCaptureErrorV1::Port(ControlledCapturePortErrorV1::Unknown);
    assert_eq!(execute_at(&mut owner, &mut port, &TIMES), Err(error));
    assert_eq!(port.calls, [1, 1, 0]);
    assert_eq!(owner.progress().output_prefix(), b"draft-");
    assert_eq!(
        owner.journal().observed_total().unwrap(),
        Some(FixedQ32::from_raw(3 * Q / 8))
    );
    assert!(owner.progress().payment().is_some());
    assert!(owner.progress().acknowledgement().is_none());
    assert!(owner.retained_source().is_none());
    let spent = account.snapshot().spent_units;
    assert_eq!(owner.prepare_post_payment_cohort().unwrap_err(), error);
    assert_eq!(execute_at(&mut owner, &mut port, &TIMES), Err(error));
    assert_eq!(account.snapshot().spent_units, spent);
    assert_eq!(port.calls, [1, 1, 0]);
}

#[test]
fn stop_output_and_ack_bindings_are_checked_at_distinct_effect_boundaries() {
    for wrong_output in [true, false] {
        let mut f = Fixture::new(
            ControlledImageActionV1::StopEmit,
            /*limit*/ 200_000_000,
        );
        let bytes: &[u8] = if wrong_output {
            b"different"
        } else {
            b"draft-output"
        };
        let mut port = Port::new(&f.contract, bytes);
        port.wrong_ack = !wrong_output;
        let mut owner = f.owner();
        let expected = if wrong_output {
            ControlledCaptureErrorV1::OutputBinding
        } else {
            ControlledCaptureErrorV1::AckBinding
        };
        assert_eq!(execute_at(&mut owner, &mut port, &TIMES), Err(expected));
        assert_eq!(port.calls, [1, 1, if wrong_output { 0 } else { 1 }]);
        assert_eq!(owner.progress().output_prefix(), bytes);
        assert_eq!(owner.progress().acknowledgement().is_some(), !wrong_output);
        assert!(owner.progress().payment().is_some());
        assert!(owner.retained_source().is_none());
    }
}

#[test]
fn foreign_input_model_or_extra_disclosure_is_retained_but_not_admitted() {
    for change in 0..3 {
        let mut f = Fixture::new(
            ControlledImageActionV1::RefineFullEmit,
            /*limit*/ 200_000_000,
        );
        let mut port = Port::new(&f.contract, b"refined-output");
        match change {
            0 => port.produced.input_digest = digest("other-input"),
            1 => port.produced.model_revision = digest("other-model"),
            _ => port.produced.disclosure = CohortObservationProfileV2::OtherSignals,
        }
        let mut owner = f.owner();
        assert_eq!(
            execute_at(&mut owner, &mut port, &TIMES),
            Err(ControlledCaptureErrorV1::Binding)
        );
        assert_eq!(port.calls, [1, 1, 0]);
        assert!(owner.progress().produced().is_some());
        assert!(owner.progress().payment().is_some());
        assert!(owner.retained_source().is_none());
    }
}

#[test]
fn zero_reversed_late_or_missing_completion_clock_never_admits_an_acked_output() {
    for times in [
        vec![0, 100, 300, 1_000, 1_000],
        vec![0, 100, 300, 1_000, 999],
        vec![0, 100, 300, 1_000, 4_000],
        vec![0, 100, 300, 1_000],
    ] {
        let mut f = Fixture::new(
            ControlledImageActionV1::StopEmit,
            /*limit*/ 200_000_000,
        );
        let mut port = Port::new(&f.contract, b"draft-output");
        let mut owner = f.owner();
        assert_eq!(
            execute_at(&mut owner, &mut port, &times),
            Err(ControlledCaptureErrorV1::Clock)
        );
        assert_eq!(port.calls, [1, 1, 1]);
        assert!(owner.progress().acknowledgement().is_some());
        assert_eq!(owner.progress().output_prefix(), b"draft-output");
        assert_eq!(
            owner.prepare_post_payment_cohort().unwrap_err(),
            ControlledCaptureErrorV1::Clock
        );
        assert!(owner.retained_source().is_none());
    }
}

#[test]
fn reversed_prepay_clock_keeps_the_actual_payment_and_blocks_production() {
    let mut f = Fixture::new(
        ControlledImageActionV1::StopEmit,
        /*limit*/ 200_000_000,
    );
    let mut port = Port::new(&f.contract, b"draft-output");
    let mut owner = f.owner();
    assert_eq!(
        execute_at(&mut owner, &mut port, &[0, 100, 90, 200]),
        Err(ControlledCaptureErrorV1::Clock)
    );
    assert_eq!(port.calls, [1, 0, 0]);
    assert_eq!(owner.progress().prepay_nanoseconds(), (Some(100), Some(90)));
    assert!(owner.progress().payment().is_some());
    assert_eq!(
        owner.journal().observed_total().unwrap(),
        Some(FixedQ32::from_raw(3 * Q / 8))
    );
    assert!(owner.retained_source().is_none());
}

#[test]
fn overrun_is_measured_without_clipping_or_producing() {
    let mut f = Fixture::new(
        ControlledImageActionV1::StopEmit,
        /*limit*/ 200_000_000,
    );
    let mut port = Port::new(&f.contract, b"draft-output");
    port.payment.as_mut().unwrap().paid_fee = FixedQ32::from_raw(Q / 2);
    let mut owner = f.owner();
    assert_eq!(
        execute_at(&mut owner, &mut port, &TIMES),
        Err(ControlledCaptureErrorV1::Payment)
    );
    assert_eq!(port.calls, [1, 0, 0]);
    assert!(owner.journal().observed_overrun());
    assert_eq!(
        owner.journal().observed_total().unwrap(),
        Some(FixedQ32::from_raw(5 * Q / 8))
    );
    assert_eq!(
        owner.progress().payment().unwrap().paid_fee,
        FixedQ32::from_raw(Q / 2)
    );
    assert!(owner.retained_source().is_none());
}

#[test]
fn cancellation_and_output_limit_reject_before_the_next_byte_copy() {
    for cancelled in [true, false] {
        let mut f = Fixture::new(
            ControlledImageActionV1::StopEmit,
            /*limit*/ 200_000_000,
        );
        let mut port = Port::new(&f.contract, b"draft-output");
        if cancelled {
            port.cancel_before_output = Some(f.cancel.clone());
        } else {
            port.bytes = vec![b'x'; CONTROLLED_CAPTURE_MAX_OUTPUT_BYTES_V1 + 1];
            port.whole_append = true;
        }
        let mut owner = f.owner();
        let expected = if cancelled {
            ControlledCaptureErrorV1::Work(EpisodeWorkFailureV1::Control(
                WorkControlError::Cancelled,
            ))
        } else {
            ControlledCaptureErrorV1::Shape
        };
        assert_eq!(execute_at(&mut owner, &mut port, &TIMES), Err(expected));
        assert_eq!(port.calls, [1, 1, 0]);
        assert!(owner.progress().output_prefix().is_empty());
        assert_eq!(owner.progress().first_error(), Some(expected));
        assert!(owner.progress().payment().is_some());
    }
}

#[test]
fn setup_and_conversion_budget_failures_preserve_the_admitted_prefix() {
    let mut tiny = Fixture::new(ControlledImageActionV1::StopEmit, /*limit*/ 1);
    let error = ControlledActionCaptureOwnerV1::new(
        &tiny.account,
        &tiny.clock,
        &mut tiny.journal,
        &tiny.contract,
    )
    .unwrap_err();
    let expected = ControlledCaptureErrorV1::Work(EpisodeWorkFailureV1::Control(
        WorkControlError::OperationBudgetExceeded,
    ));
    assert_eq!(error, expected);
    assert_eq!(tiny.account.snapshot().spent_units, 1);
    assert_eq!(
        tiny.account.snapshot().first_rejected_units,
        Some(SETUP_WORK)
    );
    assert_eq!(tiny.journal.entries().count(), 1);

    // The fixed fixture completes in 144,910 bridge/port units. 150k admits
    // that trace but rejects conversion before another counter or source copy.
    let mut f = Fixture::new(ControlledImageActionV1::StopEmit, /*limit*/ 150_000);
    let account = f.account.clone();
    let mut port = Port::new(&f.contract, b"draft-output");
    let mut owner = f.owner();
    execute_at(&mut owner, &mut port, &TIMES).unwrap();
    let spent = account.snapshot().spent_units;
    assert_eq!(spent, 144_910);
    assert_eq!(owner.prepare_post_payment_cohort().unwrap_err(), expected);
    assert_eq!(account.snapshot().spent_units, spent);
    assert_eq!(account.snapshot().issued_counters, 1);
    assert!(owner.post_payment_preparation().is_none());
    assert_eq!(owner.progress().output_prefix(), b"draft-output");
    assert!(owner.progress().acknowledgement().is_some());
}

#[test]
fn caught_output_callback_unwind_keeps_prefix_and_the_original_work_failure() {
    for fail_work_first in [false, true] {
        let mut f = Fixture::new(
            ControlledImageActionV1::StopEmit,
            /*limit*/ 200_000_000,
        );
        let account = f.account.clone();
        let mut port = Port::new(&f.contract, b"draft-output");
        port.mode = if fail_work_first {
            ProduceMode::WorkErrorThenPanic
        } else {
            ProduceMode::PanicAfterPrefix
        };
        let mut owner = f.owner();
        let caught = catch_unwind(AssertUnwindSafe(|| {
            execute_at(&mut owner, &mut port, &TIMES)
        }));
        assert!(caught.is_err());
        let error = if fail_work_first {
            ControlledCaptureErrorV1::Work(EpisodeWorkFailureV1::Arithmetic)
        } else {
            ControlledCaptureErrorV1::Unwound
        };
        assert_eq!(owner.progress().first_error(), Some(error));
        assert!(owner.progress().unwound());
        assert!(!owner.progress().in_flight());
        assert_eq!(owner.progress().output_prefix(), b"draft-");
        assert!(owner.progress().payment().is_some());
        assert!(owner.progress().acknowledgement().is_none());
        assert_eq!(
            owner.progress().charged_work_units(),
            owner.local_spent_units()
        );
        assert!(account.snapshot().first_failure.is_some());
        let spent = account.snapshot().spent_units;
        assert_eq!(execute_at(&mut owner, &mut port, &TIMES), Err(error));
        assert_eq!(owner.prepare_post_payment_cohort().unwrap_err(), error);
        assert_eq!(account.snapshot().spent_units, spent);
        assert_eq!(port.calls, [1, 1, 0]);
    }
}

#[test]
fn caught_prepay_callback_unwind_keeps_pending_fee_unknown() {
    let mut f = Fixture::new(
        ControlledImageActionV1::StopEmit,
        /*limit*/ 200_000_000,
    );
    let mut port = Port::new(&f.contract, b"draft-output");
    port.panic_prepay = true;
    let mut owner = f.owner();
    assert!(
        catch_unwind(AssertUnwindSafe(|| execute_at(
            &mut owner, &mut port, &TIMES
        )))
        .is_err()
    );
    assert_eq!(port.calls, [1, 0, 0]);
    assert_eq!(owner.progress().prepay_nanoseconds(), (Some(100), None));
    assert_eq!(
        owner.progress().first_error(),
        Some(ControlledCaptureErrorV1::Unwound)
    );
    assert!(owner.progress().unwound());
    assert!(!owner.progress().in_flight());
    assert_eq!(owner.journal().observed_total().unwrap(), None);
    assert!(owner.progress().raw_nanoseconds().1.is_some());
    assert!(owner.progress().payment().is_none());
    assert!(owner.retained_source().is_none());
}

#[test]
fn completed_ack_is_retained_when_another_scope_fences_the_account() {
    let mut f = Fixture::new(
        ControlledImageActionV1::StopEmit,
        /*limit*/ 200_000_000,
    );
    let account = f.account.clone();
    let mut port = Port::new(&f.contract, b"draft-output");
    port.reject_on_ack = Some(account.clone());
    let mut owner = f.owner();
    let failure = EpisodeWorkFailureV1::Consumer("independent scope failed during ACK");
    assert_eq!(
        execute_at(&mut owner, &mut port, &TIMES),
        Err(ControlledCaptureErrorV1::Work(failure))
    );
    assert_eq!(port.calls, [1, 1, 1]);
    assert_eq!(account.snapshot().first_failure, Some(failure));
    assert_eq!(
        owner.progress().acknowledgement().unwrap().output_digest,
        digest("draft-output")
    );
    assert_eq!(owner.progress().output_prefix(), b"draft-output");
    assert!(owner.progress().payment().is_some());
    assert!(owner.retained_source().is_none());
}

#[test]
fn original_journal_rejects_same_intent_execute_replay_before_the_port() {
    let mut f = Fixture::new(
        ControlledImageActionV1::StopEmit,
        /*limit*/ 200_000_000,
    );
    let mut first_port = Port::new(&f.contract, b"draft-output");
    {
        let mut owner = f.owner();
        execute_at(&mut owner, &mut first_port, &TIMES).unwrap();
        owner.prepare_post_payment_cohort().unwrap();
    }
    let mut second_port = Port::new(&f.contract, b"draft-output");
    let mut owner = f.owner();
    assert_eq!(
        execute_at(&mut owner, &mut second_port, &TIMES),
        Err(ControlledCaptureErrorV1::Journal(
            InformationCostErrorV1::DuplicatePhase
        ))
    );
    assert_eq!(second_port.calls, [0, 0, 0]);
    assert!(owner.progress().reservation().is_none());
    assert!(owner.retained_source().is_none());
    assert_eq!(owner.journal().entries().count(), 2);
    assert_eq!(
        owner.journal().observed_total().unwrap(),
        Some(FixedQ32::from_raw(3 * Q / 8))
    );
}
