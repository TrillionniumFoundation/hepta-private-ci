use pretty_assertions::assert_eq;
use std::time::Duration;

use super::ExecutionDeadline as NativeDeadline;
use super::budget_remaining;

#[test]
fn backward_wall_adjustment_cannot_extend_monotonic_budget() {
    assert_eq!(
        budget_remaining(
            /*wall_anchor_ms*/ 1_000,
            /*wall_deadline_ms*/ 11_000,
            Duration::from_secs(/*secs*/ 10),
            Duration::from_secs(/*secs*/ 9),
            /*now_wall_ms*/ 8_500
        )
        .unwrap(),
        Duration::from_secs(/*secs*/ 1),
    );
}

#[test]
fn forward_wall_adjustment_shortens_budget() {
    assert_eq!(
        budget_remaining(
            /*wall_anchor_ms*/ 1_000,
            /*wall_deadline_ms*/ 11_000,
            Duration::from_secs(/*secs*/ 10),
            Duration::from_secs(/*secs*/ 1),
            /*now_wall_ms*/ 10_500
        )
        .unwrap(),
        Duration::from_millis(/*millis*/ 500),
    );
}

#[test]
fn either_expired_clock_or_rollback_before_anchor_denies_entry() {
    for (elapsed_ms, wall) in [(10_000, 2_000), (1_000, 11_000), (1_000, 999)] {
        assert!(
            budget_remaining(
                /*wall_anchor_ms*/ 1_000,
                /*wall_deadline_ms*/ 11_000,
                Duration::from_secs(/*secs*/ 10),
                Duration::from_millis(elapsed_ms),
                wall,
            )
            .is_err()
        );
    }
}

#[test]
fn arbitrary_wall_progress_cannot_exceed_original_remaining_budget() {
    for elapsed in 0..100 {
        for wall_elapsed in 0..100 {
            let remaining = budget_remaining(
                /*wall_anchor_ms*/ 1_000,
                /*wall_deadline_ms*/ 1_100,
                Duration::from_millis(/*millis*/ 100),
                Duration::from_millis(elapsed),
                1_000 + wall_elapsed,
            )
            .unwrap();
            assert_eq!(
                remaining,
                Duration::from_millis(100 - elapsed.max(wall_elapsed))
            );
        }
    }
}

#[test]
fn a_backward_clock_never_refunds_monotonic_budget() {
    let clock = NativeDeadline::new(
        /*wall_anchor_ms*/ 10_000,
        Duration::from_secs(/*secs*/ 10),
    )
    .unwrap();
    assert_eq!(
        clock
            .remaining_at(Duration::from_secs(/*secs*/ 8), /*now_wall_ms*/ 16_500)
            .unwrap(),
        Duration::from_secs(/*secs*/ 2)
    );
    assert!(
        clock
            .remaining_at(Duration::from_secs(/*secs*/ 8), /*now_wall_ms*/ 10_000)
            .is_err()
    );
    assert!(
        clock
            .remaining_at(
                Duration::from_secs(/*secs*/ 10),
                /*now_wall_ms*/ 18_000
            )
            .is_err()
    );
}

#[test]
fn forward_clock_and_overflow_fail_closed() {
    let clock = NativeDeadline::new(
        /*wall_anchor_ms*/ 10_000,
        Duration::from_secs(/*secs*/ 10),
    )
    .unwrap();
    assert!(
        clock
            .remaining_at(Duration::ZERO, /*now_wall_ms*/ 20_000)
            .is_err()
    );
    assert!(NativeDeadline::new(u64::MAX, Duration::from_secs(/*secs*/ 1)).is_err());
    assert!(NativeDeadline::new(/*wall_anchor_ms*/ 1, Duration::ZERO).is_err());
}

#[test]
fn budget_is_nonincreasing_for_every_legal_elapsed_prefix() {
    let clock = NativeDeadline::new(
        /*wall_anchor_ms*/ 10_000,
        Duration::from_secs(/*secs*/ 10),
    )
    .unwrap();
    let mut previous = Duration::from_secs(/*secs*/ 10);
    for milliseconds in 0..10_000 {
        let elapsed = Duration::from_millis(milliseconds);
        let current = clock.remaining_at(elapsed, 10_000 + milliseconds).unwrap();
        assert!(current <= previous);
        previous = current;
    }
}

#[test]
fn relative_wall_lag_beyond_two_seconds_is_rejected() {
    let clock = NativeDeadline::new(
        /*wall_anchor_ms*/ 10_000,
        Duration::from_secs(/*secs*/ 10),
    )
    .unwrap();
    assert_eq!(
        clock
            .remaining_at(Duration::from_secs(/*secs*/ 8), /*now_wall_ms*/ 16_000)
            .unwrap(),
        Duration::from_secs(/*secs*/ 2),
    );
    assert!(
        clock
            .remaining_at(Duration::from_secs(/*secs*/ 8), /*now_wall_ms*/ 15_999)
            .is_err()
    );
}

#[test]
fn preparation_and_later_cutoffs_share_the_entry_budget() {
    let clock = NativeDeadline::new(
        /*wall_anchor_ms*/ 10_000,
        Duration::from_secs(/*secs*/ 10),
    )
    .unwrap();
    let started = clock.started;
    let clock = clock
        .with_cutoffs(
            /*wall_deadline_ms*/ 19_000,
            started + Duration::from_secs(/*secs*/ 9),
        )
        .unwrap()
        .with_cutoffs(
            /*wall_deadline_ms*/ 30_000,
            started + Duration::from_secs(/*secs*/ 20),
        )
        .unwrap();
    assert_eq!(
        clock
            .remaining_at(Duration::from_secs(/*secs*/ 8), /*now_wall_ms*/ 18_000)
            .unwrap(),
        Duration::from_secs(/*secs*/ 1),
    );
    assert!(
        clock
            .remaining_at(Duration::from_secs(/*secs*/ 9), /*now_wall_ms*/ 19_000)
            .is_err()
    );
    let earlier_wall = clock
        .with_cutoffs(
            /*wall_deadline_ms*/ 18_500,
            started + Duration::from_secs(/*secs*/ 20),
        )
        .unwrap();
    assert_eq!(
        earlier_wall
            .remaining_at(Duration::from_secs(/*secs*/ 8), /*now_wall_ms*/ 18_000)
            .unwrap(),
        Duration::from_millis(/*millis*/ 500),
    );
}
