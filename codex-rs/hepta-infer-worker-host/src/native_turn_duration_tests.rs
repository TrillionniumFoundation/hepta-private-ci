use super::*;
use std::time::Duration;

use codex_app_server_client::AppServerEvent;
use codex_app_server_protocol::TurnStatus;

use crate::native_app_server::NativeBoundaryStatus;
use crate::native_app_server::NativeOwnerAuthority;
use crate::native_app_server::observe_event;
use crate::native_app_server::tests::binding;
use crate::native_app_server::tests::observed;
use crate::native_app_server::tests::output;
use crate::native_app_server::tests::terminal;

#[test]
fn elapsed_conversion_preserves_zero_and_rejects_reverse_or_overflow() {
    let start = Instant::now();
    let later = start + Duration::from_nanos(/*nanos*/ 17);
    assert_eq!(elapsed_nanos(start, later), Ok(17));
    assert_eq!(elapsed_nanos(start, start), Ok(0));
    assert_eq!(
        elapsed_nanos(later, start),
        Err(NativeDurationUnknownReasonV1::ClockWentBackwards)
    );
    assert_eq!(duration_nanos(Duration::from_nanos(u64::MAX)), Ok(u64::MAX));
    assert_eq!(
        duration_nanos(Duration::from_nanos(u64::MAX) + Duration::from_nanos(/*nanos*/ 1)),
        Err(NativeDurationUnknownReasonV1::DurationOverflow)
    );
}

#[test]
fn no_live_start_or_terminal_remains_unknown_and_disabled_never_samples() {
    let binding = binding();
    let event = observed(terminal("thread-a", "turn-a", TurnStatus::Completed));
    let mut output = output();
    assert!(observe_event(&mut output, &event, &binding).unwrap());
    for mut capture in [
        NativeDurationCapture::disabled(),
        NativeDurationCapture::enabled(),
    ] {
        capture.correlated_terminal(&binding, &event, &output);
        let value = capture.finish(output.clone());
        assert_eq!(
            value.into_parts(),
            (
                output.clone(),
                NativeDurationObservationV1::Unknown(
                    NativeDurationUnknownReasonV1::NotProspectivelyCaptured
                )
            )
        );
    }
    let mut disabled = NativeDurationCapture::disabled();
    disabled.submitted("message-a", &binding.intent, /*connection_id*/ 7);
    disabled.correlated_terminal(&binding, &event, &output);
    assert_eq!(
        disabled.finish(output.clone()).duration(),
        &NativeDurationObservationV1::Unknown(
            NativeDurationUnknownReasonV1::NotProspectivelyCaptured
        )
    );
    let mut started = NativeDurationCapture::enabled();
    started.submitted("message-a", &binding.intent, /*connection_id*/ 7);
    assert_eq!(
        started.finish(output).duration(),
        &NativeDurationObservationV1::Unknown(NativeDurationUnknownReasonV1::NoCorrelatedTerminal)
    );
}

#[test]
fn actual_capture_keeps_late_cancellation_and_owner_loss_separate() {
    let binding = binding();
    let event = observed(terminal("thread-a", "turn-a", TurnStatus::Completed));
    let mut output = output();
    let outer = Instant::now();
    let mut capture = NativeDurationCapture::enabled();
    capture.submitted("message-a", &binding.intent, /*connection_id*/ 7);
    assert!(observe_event(&mut output, &event, &binding).unwrap());
    capture.correlated_terminal(&binding, &event, &output);
    output.boundary_status = NativeBoundaryStatus::Cancelled;
    output.owner_authority = NativeOwnerAuthority::Lost {
        reason: "original owner revoked".into(),
    };
    output.stop_reason = Some("cancelled after physical completion".into());
    let original = output.clone();
    let captured = capture.finish(output);
    assert_eq!(captured.output(), &original);
    assert!(!captured.output().succeeded());
    let NativeDurationObservationV1::Observed(value) = captured.duration() else {
        panic!("correlated live event must retain its physical interval");
    };
    assert_eq!(value.request_id(), "message-a");
    assert_eq!(
        value.request_digest(),
        codex_request_digest(&binding.intent)
    );
    assert_eq!(value.connection_id(), event.connection_id());
    assert_eq!(value.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(
        Some(value.correlation_digest().to_string()),
        original.codex_terminal_correlation_digest
    );
    assert!(u128::from(value.elapsed_nanos()) <= outer.elapsed().as_nanos());
}

#[test]
fn changed_live_domain_request_or_settled_terminal_cannot_make_a_duration() {
    let binding = binding();
    let event = observed(terminal("thread-a", "turn-a", TurnStatus::Completed));
    let mut output = output();
    assert!(observe_event(&mut output, &event, &binding).unwrap());
    for change in 0..4 {
        let mut capture = NativeDurationCapture::enabled();
        let mut changed_binding = binding.clone();
        let mut final_output = output.clone();
        capture.submitted("message-a", &binding.intent, /*connection_id*/ 7);
        let foreign = RemoteAppServerObservedEvent::from_test_event(
            AppServerEvent::ServerNotification(Box::new(terminal(
                "thread-a",
                "turn-a",
                TurnStatus::Completed,
            ))),
            /*connection_id*/ 8,
            Some("test-app-server".into()),
            Some("/home/agent".into()),
        );
        match change {
            0 => capture.correlated_terminal(&binding, &foreign, &output),
            1 => {
                changed_binding.intent.deadline_ms += 1;
                capture.correlated_terminal(&changed_binding, &event, &output);
            }
            2 => {
                capture.correlated_terminal(&binding, &event, &output);
                final_output.turn_id = "other-turn".into();
            }
            _ => {
                capture.correlated_terminal(&binding, &event, &output);
                final_output.codex_terminal_correlation_digest = None;
            }
        }
        let original = final_output.clone();
        assert_eq!(
            capture.finish(final_output).into_parts(),
            (
                original,
                NativeDurationObservationV1::Unknown(NativeDurationUnknownReasonV1::SourceMismatch)
            )
        );
    }
    let mut wrong_start = NativeDurationCapture::enabled();
    wrong_start.submitted("other-message", &binding.intent, /*connection_id*/ 7);
    wrong_start.correlated_terminal(&binding, &event, &output);
    assert_eq!(
        wrong_start.finish(output).duration(),
        &NativeDurationObservationV1::Unknown(NativeDurationUnknownReasonV1::SourceMismatch)
    );
}
