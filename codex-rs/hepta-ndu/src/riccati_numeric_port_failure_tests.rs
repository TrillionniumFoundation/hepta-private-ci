//! Contract-only unwind/account tests. These callbacks do not execute native code.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn counted_port_caught_unwind_retains_mutated_frame_and_refuses_reentry() {
    let (_, _, _, trace) = reference();
    let original = &trace.rows()[0].receipt.numeric;
    let mut port = fixture::checked(HiaCountedNumericPortV1::new(
        /*cap*/ 6,
        |_: &CountedRiccatiReceiptV1, frame: &mut [u8; 104]| -> Result<u64, ()> {
            frame[32] = 19;
            frame[103] = 23;
            panic!("fixed callback unwind after a partial frame write");
        },
    ));
    let caught = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| port.evaluate(original)));
    assert!(caught.is_err());
    assert_eq!(
        port.first_error(),
        Some(RiccatiNumericPortErrorV1::InFlightOrUnwound)
    );
    assert_eq!(
        port.preflight(),
        Err(RiccatiNumericPortErrorV1::FailedAttempt)
    );
    assert_eq!(
        port.evaluate(original),
        Err(RiccatiNumericPortErrorV1::FailedAttempt)
    );
    assert_eq!(port.callback_attempts(), 1);
    assert_eq!(port.callback_returns(), 0);
    assert_eq!(port.attempts().len(), 1);
    let retained = &port.attempts()[0];
    assert_eq!(retained.reference, *original);
    assert_eq!(
        retained.failure,
        Some(RiccatiNumericPortErrorV1::InFlightOrUnwound)
    );
    assert!(retained.observation.is_none());
    match &retained.frame {
        Some(frame) => {
            assert_eq!(frame.before, fixture::input(original));
            assert_eq!(frame.after[32], 19);
            assert_eq!(frame.after[103], 23);
            assert_eq!(&frame.after[..32], &frame.before[..32]);
        }
        None => panic!("callback frame was lost during unwind"),
    }
}

#[test]
fn counted_port_private_account_keeps_reference_and_bridge_spend() {
    let (model, graph) = fixture::graph();
    let account = crate::EpisodeWorkAccountV1::new(fixture::control());
    let mut reference = fixture::checked(crate::EpisodeRiccatiGraphV1::new(&account));
    let original = fixture::checked(reference.solve(&model, &graph)).clone();
    let first = account.snapshot();
    let mut port = fixture::checked(HiaCountedNumericPortV1::new(
        /*cap*/ 6,
        |reference: &CountedRiccatiReceiptV1, frame: &mut [u8; 104]| {
            fixture::write_output(frame, fixture::output(reference));
            Ok::<u64, ()>(0)
        },
    ));
    let mut verified = fixture::checked(crate::EpisodeRiccatiGraphV1::new(&account));
    let result =
        fixture::checked(verified.solve_with_numeric_port(&model, &graph, &mut port)).clone();
    let last = account.snapshot();
    assert_eq!(result.root, original.root);
    assert_eq!(verified.progress().nodes(), reference.progress().nodes());
    assert_eq!(
        result.charged_work_units,
        original.charged_work_units + 6 * HIA_RICCATI_BRIDGE_WORK_V1
    );
    assert_eq!(first.issued_counters, 1);
    assert_eq!(last.issued_counters, 2);
    assert_eq!(first.spent_units, reference.local_spent_units());
    assert_eq!(
        last.spent_units,
        reference.local_spent_units() + verified.local_spent_units()
    );
    assert_eq!(last.first_failure, None);
    assert_eq!(port.callback_attempts(), 6);
    assert_eq!(port.callback_returns(), 6);
    for (new, old) in verified
        .progress()
        .rows()
        .iter()
        .zip(reference.progress().rows())
    {
        assert_eq!(new.receipt.numeric, old.receipt.numeric);
        assert_eq!(new.receipt.prediction, old.receipt.prediction);
        assert_eq!(new.receipt.service, old.receipt.service);
    }
}

#[test]
fn counted_port_unwind_also_fences_the_original_shared_account() {
    let (model, graph) = fixture::graph();
    let account = crate::EpisodeWorkAccountV1::new(fixture::control());
    let mut episode = fixture::checked(crate::EpisodeRiccatiGraphV1::new(&account));
    let mut port = fixture::checked(HiaCountedNumericPortV1::new(
        /*cap*/ 6,
        |_: &CountedRiccatiReceiptV1, frame: &mut [u8; 104]| -> Result<u64, ()> {
            frame[40] = 29;
            panic!("fixed account callback unwind");
        },
    ));
    let caught = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        episode
            .solve_with_numeric_port(&model, &graph, &mut port)
            .map(|_| ())
    }));
    assert!(caught.is_err());
    assert_eq!(
        account.snapshot().first_failure,
        Some(crate::EpisodeWorkFailureV1::Consumer("unwound graph solve"))
    );
    assert!(crate::EpisodeRiccatiGraphV1::new(&account).is_err());
    assert_eq!(
        port.preflight(),
        Err(RiccatiNumericPortErrorV1::FailedAttempt)
    );
    assert_eq!(port.callback_attempts(), 1);
    assert_eq!(port.callback_returns(), 0);
    assert!(episode.progress().rows().is_empty());
    assert!(
        port.attempts()[0]
            .frame
            .as_ref()
            .is_some_and(|frame| frame.after[40] == 29)
    );
}

#[test]
fn counted_port_retains_success_before_outer_account_checkpoint_failure() {
    let (model, graph) = fixture::graph();
    let account = crate::EpisodeWorkAccountV1::new(fixture::control());
    let mut episode = fixture::checked(crate::EpisodeRiccatiGraphV1::new(&account));
    let mut port = fixture::checked(HiaCountedNumericPortV1::new(
        /*cap*/ 6,
        |reference: &CountedRiccatiReceiptV1, frame: &mut [u8; 104]| {
            fixture::write_output(frame, fixture::output(reference));
            account.reject(crate::EpisodeWorkFailureV1::Consumer(
                "fixed post-return rejection",
            ));
            Ok::<u64, ()>(0)
        },
    ));
    let result = episode
        .solve_with_numeric_port(&model, &graph, &mut port)
        .map(|_| ());
    assert!(result.is_err());
    assert!(!episode.progress().completed());
    assert!(episode.progress().rows().is_empty());
    assert_eq!(
        account.snapshot().first_failure,
        Some(crate::EpisodeWorkFailureV1::Consumer(
            "fixed post-return rejection"
        ))
    );
    assert!(crate::EpisodeRiccatiGraphV1::new(&account).is_err());
    assert_eq!(port.callback_attempts(), 1);
    assert_eq!(port.callback_returns(), 1);
    assert_eq!(port.first_error(), None);
    assert_eq!(port.attempts().len(), 1);
    let retained = &port.attempts()[0];
    assert_eq!(retained.failure, None);
    match &retained.observation {
        Some(HiaRiccatiObservationV1::Returned {
            attempt,
            validation,
        }) => {
            assert_eq!(attempt.status, 0);
            assert_eq!(*validation, Ok(fixture::output(&retained.reference)));
            let frame = retained.frame.as_ref();
            assert!(frame.is_some_and(|f| f.after == attempt.after && f.before == attempt.before));
        }
        _ => panic!("completed callback was lost after outer account failure"),
    }
}
