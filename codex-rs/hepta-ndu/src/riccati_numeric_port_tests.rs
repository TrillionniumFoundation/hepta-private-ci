use codex_hepta_bellman_operator::WorkControlV1;
use pretty_assertions::assert_eq;

use super::test_fixture as fixture;
use super::*;
use crate::RiccatiGraphErrorV1;
use crate::RiccatiGraphProgressV1;
use crate::solve_riccati_graph_v1;
use crate::solve_riccati_graph_with_numeric_port_v1;

fn reference() -> (
    codex_hepta_bellman_operator::JointWorldModelV1,
    crate::RiccatiGraphV1,
    crate::RiccatiGraphSolutionV1,
    RiccatiGraphProgressV1,
) {
    let (model, graph) = fixture::graph();
    let mut progress = RiccatiGraphProgressV1::default();
    let result = fixture::checked(solve_riccati_graph_v1(
        &model,
        &graph,
        &fixture::control(),
        &mut progress,
    ));
    (model, graph, result, progress)
}

#[test]
fn counted_port_preserves_full_rows_mean_extra_and_shared_work() {
    #[cfg(unix)]
    fixture::checked(super::host_tests::capture_normal_test_executable());
    let (model, graph, old, before) = reference();
    let mut port = fixture::checked(HiaCountedNumericPortV1::new(
        /*cap*/ 6,
        |reference: &CountedRiccatiReceiptV1, frame: &mut [u8; 104]| {
            assert_eq!(*frame, fixture::input(reference));
            assert_eq!(
                u64::from_le_bytes(fixture::checked(frame[24..32].try_into())),
                1
            );
            fixture::write_output(frame, fixture::output(reference));
            Ok::<u64, ()>(0)
        },
    ));
    let mut progress = RiccatiGraphProgressV1::with_spent_work(old.cumulative_work_units());
    let now = fixture::checked(solve_riccati_graph_with_numeric_port_v1(
        &model,
        &graph,
        &fixture::control(),
        &mut progress,
        &mut port,
    ));
    assert_eq!(now.root, old.root);
    assert_eq!(now.graph_digest, old.graph_digest);
    assert_eq!(progress.nodes(), before.nodes());
    assert_eq!(port.callback_attempts(), 6);
    assert_eq!(port.callback_returns(), 6);
    assert_eq!(progress.rows().len(), fixture::ROWS);
    assert_eq!(
        now.charged_work_units,
        old.charged_work_units + 6 * HIA_RICCATI_BRIDGE_WORK_V1
    );
    for (row, prior) in progress.rows().iter().zip(before.rows()) {
        assert_eq!(row.request, prior.request);
        assert_eq!(row.receipt.numeric, prior.receipt.numeric);
        assert_eq!(row.receipt.prediction, prior.receipt.prediction);
        assert_eq!(row.receipt.service, prior.receipt.service);
    }
    assert!(
        progress
            .rows()
            .iter()
            .any(|r| r.receipt.numeric.sample_count == 3
                && r.receipt.numeric.mean_rounding_extra_raw_numerator > 0)
    );
    assert!(
        progress
            .rows()
            .iter()
            .any(|r| r.receipt.numeric.sample_count == 65)
    );
    assert!(
        progress
            .rows()
            .iter()
            .any(|r| r.receipt.numeric.sample_count == 129)
    );
    assert_eq!(
        port.attempts()
            .iter()
            .filter(|r| r.reference.series_terms == 0)
            .count(),
        1
    );
    assert!(port.attempts().iter().all(|r| r.failure.is_none()));
}

#[test]
fn counted_port_mismatch_retains_pending_row_without_publishing_or_fallback() {
    let (model, graph, _, _) = reference();
    let mut number = 0;
    let mut port = fixture::checked(HiaCountedNumericPortV1::new(
        /*cap*/ 6,
        |reference: &CountedRiccatiReceiptV1, frame: &mut [u8; 104]| {
            let mut output = fixture::output(reference);
            if number == 2 {
                output.lower_q32 -= 1;
            }
            number += 1;
            fixture::write_output(frame, output);
            Ok::<u64, ()>(0)
        },
    ));
    let mut progress = RiccatiGraphProgressV1::default();
    let result = solve_riccati_graph_with_numeric_port_v1(
        &model,
        &graph,
        &fixture::control(),
        &mut progress,
        &mut port,
    );
    assert_eq!(
        result,
        Err(RiccatiGraphErrorV1::Joint(
            JointCountedErrorV1::NumericPort(RiccatiNumericPortErrorV1::ReferenceMismatch,)
        ))
    );
    assert_eq!(progress.rows().len(), 2);
    assert_eq!(progress.active_row(), Some((1, 0)));
    assert!(!progress.completed());
    assert_eq!(port.attempts().len(), 3);
    assert_eq!(
        port.attempts()[2].failure,
        Some(RiccatiNumericPortErrorV1::ReferenceMismatch)
    );
    assert!(port.attempts()[2].observation.is_some());
    assert!(!port.attempts()[2].reference.evidence_digest.is_zero());
}

#[test]
fn counted_port_transport_failure_retains_changed_prefix_and_closes_attempt() {
    let (_, _, _, trace) = reference();
    let original = &trace.rows()[0].receipt.numeric;
    let mut port = fixture::checked(HiaCountedNumericPortV1::new(
        /*cap*/ 6,
        |_: &CountedRiccatiReceiptV1, frame: &mut [u8; 104]| {
            frame[32] = 7;
            Err::<u64, _>("fixed transport failure")
        },
    ));
    assert_eq!(
        port.evaluate(original),
        Err(RiccatiNumericPortErrorV1::CallDidNotReturn)
    );
    assert_eq!(
        port.evaluate(original),
        Err(RiccatiNumericPortErrorV1::FailedAttempt)
    );
    assert_eq!(port.callback_attempts(), 1);
    assert_eq!(port.callback_returns(), 0);
    assert_eq!(port.attempts().len(), 1);
    match port.attempts()[0].observation.as_ref() {
        Some(HiaRiccatiObservationV1::NotReturned {
            before,
            after,
            error,
            ..
        }) => {
            assert_eq!(after[32], 7);
            assert!(before != after);
            assert_eq!(*error, "fixed transport failure");
        }
        other => panic!("wrong retained prefix: {other:?}"),
    }
}

#[test]
fn counted_port_status_failure_preserves_original_raw_frame() {
    let (_, _, _, trace) = reference();
    let original = &trace.rows()[0].receipt.numeric;
    let mut port = fixture::checked(HiaCountedNumericPortV1::new(
        /*cap*/ 1,
        |_: &CountedRiccatiReceiptV1, _: &mut [u8; 104]| Ok::<u64, ()>(17),
    ));
    assert_eq!(
        port.evaluate(original),
        Err(RiccatiNumericPortErrorV1::Wire(
            HiaRiccatiWireErrorV1::Status(17),
        ))
    );
    match port.attempts()[0].observation.as_ref() {
        Some(HiaRiccatiObservationV1::Returned { attempt, .. }) => {
            assert_eq!(attempt.before, attempt.after);
            assert_eq!(attempt.status, 17);
        }
        other => panic!("wrong retained prefix: {other:?}"),
    }
}

#[test]
fn counted_port_rejects_mutated_input_before_using_output() {
    let (_, _, _, trace) = reference();
    let mut port = fixture::checked(HiaCountedNumericPortV1::new(
        /*cap*/ 1,
        |reference: &CountedRiccatiReceiptV1, frame: &mut [u8; 104]| {
            fixture::write_output(frame, fixture::output(reference));
            frame[0] ^= 1;
            Ok::<u64, ()>(0)
        },
    ));
    assert_eq!(
        port.evaluate(&trace.rows()[0].receipt.numeric),
        Err(RiccatiNumericPortErrorV1::Wire(
            HiaRiccatiWireErrorV1::InputChanged
        ))
    );
    assert_eq!(port.callback_returns(), 1);
    assert_eq!(port.attempts().len(), 1);
}

#[test]
fn counted_port_rejects_wrong_full_exp_trace() {
    let (_, _, _, trace) = reference();
    let mut port = fixture::checked(HiaCountedNumericPortV1::new(
        /*cap*/ 1,
        |reference: &CountedRiccatiReceiptV1, frame: &mut [u8; 104]| {
            let mut output = fixture::output(reference);
            output.tail_q48 = 0;
            fixture::write_output(frame, output);
            Ok::<u64, ()>(0)
        },
    ));
    assert_eq!(
        port.evaluate(&trace.rows()[0].receipt.numeric),
        Err(RiccatiNumericPortErrorV1::Wire(
            HiaRiccatiWireErrorV1::ExpTrace
        ))
    );
}

#[test]
fn counted_port_cap_prevents_next_callback_and_preserves_completed_rows() {
    let (model, graph, _, _) = reference();
    let mut port = fixture::checked(HiaCountedNumericPortV1::new(
        /*cap*/ 1,
        |reference: &CountedRiccatiReceiptV1, frame: &mut [u8; 104]| {
            fixture::write_output(frame, fixture::output(reference));
            Ok::<u64, ()>(0)
        },
    ));
    let mut progress = RiccatiGraphProgressV1::default();
    let result = solve_riccati_graph_with_numeric_port_v1(
        &model,
        &graph,
        &fixture::control(),
        &mut progress,
        &mut port,
    );
    assert_eq!(
        result,
        Err(RiccatiGraphErrorV1::Joint(
            JointCountedErrorV1::NumericPort(RiccatiNumericPortErrorV1::Cap,)
        ))
    );
    assert_eq!(progress.rows().len(), 1);
    assert_eq!(port.callback_attempts(), 1);
    assert_eq!(port.attempts().len(), 1);
}

#[test]
fn counted_port_reserves_copy_and_io_budget_before_original_row() {
    let (model, _, _, trace) = reference();
    let tiny = fixture::checked(WorkControlV1::new(
        /*max_duration_millis*/ 40_000, /*max_operations*/ 1,
    ))
    .0;
    let mut work = 0;
    let mut port = fixture::checked(HiaCountedNumericPortV1::new(
        /*cap*/ 1,
        |_: &CountedRiccatiReceiptV1, _: &mut [u8; 104]| -> Result<u64, ()> {
            panic!("callback must not run without bridge budget");
        },
    ));
    let result = evaluate_joint_counted_riccati_with_port_v1(
        &model,
        &trace.rows()[0].request,
        &tiny,
        &mut work,
        &mut port,
    );
    assert!(matches!(result, Err(JointCountedErrorV1::Work(_))));
    assert_eq!(port.callback_attempts(), 0);
    assert!(port.attempts().is_empty());
    assert_eq!(port.first_error(), None);
    assert_eq!(work, 0);
}

struct CorruptPort;
impl CountedRiccatiNumericPortV1 for CorruptPort {
    fn preflight(&mut self) -> Result<(), RiccatiNumericPortErrorV1> {
        Ok(())
    }
    fn evaluate(
        &mut self,
        reference: &CountedRiccatiReceiptV1,
    ) -> Result<HiaRiccatiOutputV1, RiccatiNumericPortErrorV1> {
        let mut output = fixture::output(reference);
        output.upper_q32 += 1;
        Ok(output)
    }
}

#[test]
fn untrusted_port_cannot_change_original_joint_arithmetic() {
    let (model, graph, _, _) = reference();
    let mut progress = RiccatiGraphProgressV1::default();
    let result = solve_riccati_graph_with_numeric_port_v1(
        &model,
        &graph,
        &fixture::control(),
        &mut progress,
        &mut CorruptPort,
    );
    assert_eq!(
        result,
        Err(RiccatiGraphErrorV1::Joint(
            JointCountedErrorV1::NumericPort(RiccatiNumericPortErrorV1::ReferenceMismatch,)
        ))
    );
    assert!(progress.rows().is_empty());
    assert!(progress.nodes().iter().flatten().count() >= 4);
    assert!(!progress.completed());
}

#[test]
fn invalid_wire_domain_does_not_invoke_provider() {
    let request = HiaRiccatiInputV1 {
        u: 0,
        z_lower: 0,
        z_upper: 0,
        mass: u32::MAX,
    };
    let mut called = false;
    let observed = HiaRiccatiFrameV1::new(request).map(|mut frame| {
        wire::invoke_once(&mut frame, |_| {
            called = true;
            Ok::<u64, ()>(0)
        })
    });
    assert!(matches!(observed, Err(HiaRiccatiWireErrorV1::InputDomain)));
    assert!(!called);
}

#[path = "riccati_numeric_wire_tests.rs"]
mod historical_wire;

#[path = "riccati_numeric_port_failure_tests.rs"]
mod failure_account;
