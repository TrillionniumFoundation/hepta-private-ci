use super::*;
use pretty_assertions::assert_eq;

fn receipt(phase: RunPhase, revision: u64) -> RunReceipt {
    RunReceipt {
        run_id: "run.telemetry".to_string(),
        revision,
        phase,
        context_digest: None,
        authority_epoch: 1,
        generation: 2,
        fence_digest: "1".repeat(64),
        deadline_ms: 10_000,
        cancel_reason: None,
        cancel_ack_deadline_ms: None,
        compilation_receipt_digest: None,
        terminal_observed: matches!(
            phase,
            RunPhase::Cancelled | RunPhase::Succeeded | RunPhase::Failed
        ),
        idempotent: false,
    }
}

#[test]
fn run_phase_dwell_accumulates_exact_transitions() {
    let tracker = RunDwellTracker::default();
    tracker.observe(
        &receipt(RunPhase::Admitted, /*revision*/ 1),
        /*observed_at_ms*/ 100,
    );
    tracker.observe(
        &receipt(RunPhase::ContextAttached, /*revision*/ 2),
        /*observed_at_ms*/ 130,
    );
    tracker.observe(
        &receipt(RunPhase::Dispatched, /*revision*/ 3),
        /*observed_at_ms*/ 180,
    );
    let snapshot = tracker
        .snapshot("run.telemetry", /*observed_at_ms*/ 225)
        .expect("run dwell");
    assert_eq!(snapshot.durations[0].elapsed_ms, 30);
    assert_eq!(snapshot.durations[1].elapsed_ms, 50);
    assert_eq!(snapshot.durations[2].elapsed_ms, 45);
    assert!(snapshot.durations[2].current);
}

#[test]
fn same_phase_idempotent_replay_does_not_reset_dwell() {
    let tracker = RunDwellTracker::default();
    let mut admitted = receipt(RunPhase::Admitted, /*revision*/ 1);
    tracker.observe(&admitted, /*observed_at_ms*/ 100);
    admitted.idempotent = true;
    tracker.observe(&admitted, /*observed_at_ms*/ 120);
    let snapshot = tracker
        .snapshot("run.telemetry", /*observed_at_ms*/ 150)
        .expect("run dwell");
    assert_eq!(snapshot.current_phase_entered_at_ms, 100);
    assert_eq!(snapshot.durations[0].elapsed_ms, 50);
}

#[test]
fn older_revision_conflicting_equal_revision_and_backwards_clock_do_not_rewrite_dwell() {
    let tracker = RunDwellTracker::default();
    tracker.observe(
        &receipt(RunPhase::Dispatched, /*revision*/ 3),
        /*observed_at_ms*/ 180,
    );
    tracker.observe(
        &receipt(RunPhase::ContextAttached, /*revision*/ 2),
        /*observed_at_ms*/ 190,
    );
    tracker.observe(
        &receipt(RunPhase::Succeeded, /*revision*/ 3),
        /*observed_at_ms*/ 195,
    );
    tracker.observe(
        &receipt(RunPhase::Succeeded, /*revision*/ 4),
        /*observed_at_ms*/ 179,
    );
    let snapshot = tracker
        .snapshot("run.telemetry", /*observed_at_ms*/ 225)
        .expect("run dwell");
    assert_eq!(snapshot.current_phase_entered_at_ms, 180);
    assert_eq!(snapshot.durations[2].elapsed_ms, 45);
    assert!(snapshot.durations[2].current);
    assert!(
        tracker
            .snapshot("run.telemetry", /*observed_at_ms*/ 179)
            .is_none()
    );
}

#[test]
fn only_a_fresh_admission_after_closed_state_resets_the_retained_history() {
    let tracker = RunDwellTracker::default();
    tracker.observe(
        &receipt(RunPhase::Succeeded, /*revision*/ 4),
        /*observed_at_ms*/ 100,
    );
    let mut replay = receipt(RunPhase::Admitted, /*revision*/ 1);
    replay.idempotent = true;
    tracker.observe(&replay, /*observed_at_ms*/ 120);
    assert!(
        tracker
            .snapshot("run.telemetry", /*observed_at_ms*/ 125)
            .expect("old run")
            .durations[5]
            .current
    );
    replay.idempotent = false;
    tracker.observe(&replay, /*observed_at_ms*/ 130);
    let fresh = tracker
        .snapshot("run.telemetry", /*observed_at_ms*/ 150)
        .expect("fresh run");
    assert_eq!(fresh.current_phase_entered_at_ms, 130);
    assert_eq!(fresh.durations[0].elapsed_ms, 20);
    assert_eq!(fresh.durations[5].elapsed_ms, 0);
}

#[test]
fn dwell_storage_is_bounded_and_rejects_unbounded_identity() {
    let tracker = RunDwellTracker::default();
    for index in 0..=MAX_TRACKED_RUN_DWELL {
        let mut value = receipt(RunPhase::Admitted, /*revision*/ 1);
        value.run_id = format!("run.{index:04}");
        tracker.observe(&value, index as u64);
    }
    assert_eq!(tracker.counts(), (MAX_TRACKED_RUN_DWELL as u64, 1));
    assert!(!tracker.tracks("run.0000"));
    assert!(tracker.tracks("run.1024"));
    let mut invalid = receipt(RunPhase::Admitted, /*revision*/ 1);
    invalid.run_id = "a".repeat(MAX_RUN_ID_BYTES + 1);
    tracker.observe(&invalid, /*observed_at_ms*/ 2_000);
    assert_eq!(tracker.counts(), (MAX_TRACKED_RUN_DWELL as u64, 1));
}
