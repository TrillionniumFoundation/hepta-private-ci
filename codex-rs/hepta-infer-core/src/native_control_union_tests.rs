//! Exercise the semantic join of qualified state and incoming authority paths.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn both_maintenance_formats_preserve_the_same_live_pre_effect_proof() {
    let paths = TestPaths::new("union-local-proof");
    let fixture = authority_fixture("request-1");
    let mut control = DurableInferenceControl::open(&paths.journal, 8).unwrap();
    control.reserve_native(request("request-1"), 1).unwrap();
    control
        .bind_native_execution("request-1", &fixture.plan, NOW)
        .unwrap();
    let (_, token) = control
        .dispatch_native_authorized_with_pre_effect_abort(
            "request-1",
            dispatch("thread-1"),
            &fixture.plan,
            NOW,
        )
        .unwrap();
    let original = control.native_record("request-1").unwrap().clone();
    control.compact_native_journal().unwrap();
    control.compact_journal().unwrap();
    assert_eq!(control.native_record("request-1"), Some(&original));
    let stopped = control
        .abort_native_before_effect(token, "still proven before effect".to_string())
        .unwrap();
    assert_eq!(stopped.state, NativeReservationState::Released);
    drop(control);
    let reopened = DurableInferenceControl::open(&paths.journal, 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&stopped));
    assert_eq!(reopened.native_metrics(NOW).checkpoint_generation, 1);
}

#[test]
fn compact_usage_events_cannot_skip_a_bound_output_policy() {
    let paths = TestPaths::new("union-authorized-usage");
    let fixture = authority_fixture("request-1");
    let mut control = DurableInferenceControl::open(&paths.journal, 8).unwrap();
    start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
    let mut raw = terminal_output("thread-1", "turn-1", "private output");
    let settled = control
        .settle_native_authorized("request-1", &fixture.plan, NOW, raw.clone(), None)
        .unwrap();
    let before = control.held_checkpoint_bytes().unwrap();
    let mut marker_retry = settled.observation.clone().unwrap();
    marker_retry.observed_output_tokens = Some(8);
    assert_eq!(
        control.settle_native("request-1", marker_retry),
        Err(Error::InvalidIdentity("native protected output")),
    );
    assert_eq!(control.native_record("request-1"), Some(&settled));
    assert_eq!(control.held_checkpoint_bytes().unwrap(), before);
    raw.observed_output_tokens = Some(8);
    let refined = control
        .settle_native_authorized("request-1", &fixture.plan, NOW, raw, None)
        .unwrap();
    assert_eq!(
        refined.observation.as_ref().unwrap().observed_output_tokens,
        Some(8)
    );
    control.compact_journal().unwrap();
    drop(control);
    let reopened = DurableInferenceControl::open(&paths.journal, 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&refined));
}

#[test]
fn both_checkpoint_formats_retain_reconciliation_and_earlier_protected_metadata() {
    let paths = TestPaths::new("union-reconciled-checkpoint");
    let fixture = authority_fixture("request-1");
    let mut control = DurableInferenceControl::open(&paths.journal, 8).unwrap();
    start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
    let mut unknown = indeterminate_output("thread-1", "turn-1");
    unknown.output = "earlier protected partial output".to_string();
    let held = control
        .settle_native_authorized("request-1", &fixture.plan, NOW, unknown, None)
        .unwrap();
    assert!(held.protected_output.is_some());
    let verified = reconciliation(&fixture, &held, NOW + 100);
    let settled = control
        .reconcile_native("request-1", &fixture.plan, NOW, &verified)
        .unwrap();
    assert_eq!(settled.protected_output, held.protected_output);
    control.compact_journal().unwrap();
    control.compact_native_journal().unwrap();
    control.compact_journal().unwrap();
    assert_eq!(control.native_record("request-1"), Some(&settled));
    drop(control);
    let reopened = DurableInferenceControl::open(&paths.journal, 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&settled));
    assert_eq!(reopened.native_metrics(NOW).checkpoint_generation, 1);
}

#[test]
fn both_checkpoint_formats_retain_dual_control_retirement_without_terminal_fiction() {
    let paths = TestPaths::new("union-retired-checkpoint");
    let fixture = authority_fixture("request-1");
    let mut control = DurableInferenceControl::open(&paths.journal, 8).unwrap();
    let held = held_run(&mut control, &fixture);
    let verified = retirement(&fixture, &held, NOW + 100);
    let retired = control
        .retire_native_indeterminate("request-1", &fixture.plan, NOW, &verified)
        .unwrap();
    assert_eq!(retired.state, NativeReservationState::Released);
    assert!(!retired.observation.as_ref().unwrap().terminal_observed);
    control.compact_journal().unwrap();
    control.compact_native_journal().unwrap();
    control.compact_journal().unwrap();
    drop(control);
    let reopened = DurableInferenceControl::open(&paths.journal, 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&retired));
    assert_eq!(reopened.native_metrics(NOW).checkpoint_generation, 1);
}
