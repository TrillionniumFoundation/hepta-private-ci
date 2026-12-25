#![allow(
    clippy::expect_used,
    reason = "restart regression assertions must fail immediately"
)]

use super::super::backoff_for;
use super::ClaimPlan;
use super::RestartBudgetError;
use super::RestartBudgetState;
use super::claim_plan;
use pretty_assertions::assert_eq;
use std::time::Duration;

fn state() -> RestartBudgetState {
    RestartBudgetState {
        schema_version: 1,
        window_started_unix_ms: 100,
        attempts: 2,
        pending: false,
        next_eligible_unix_ms: 150,
    }
}

fn invalid(error: RestartBudgetError, message: &str) {
    match error {
        RestartBudgetError::Invalid(actual) => assert_eq!(actual, message),
        other => panic!("expected invalid state, got {other:?}"),
    }
}

#[test]
fn pending_replay_preserves_attempt_and_saturates_elapsed_delay() {
    let original = RestartBudgetState {
        pending: true,
        ..state()
    };
    assert_eq!(
        claim_plan(
            &original, /* maximum */ 2, /* now */ 120, /* window_ms */ 100
        )
        .expect("pending"),
        ClaimPlan::Replay {
            attempt: 2,
            remaining_ms: 30
        }
    );
    assert_eq!(
        claim_plan(
            &original, /* maximum */ 2, /* now */ 160, /* window_ms */ 100
        )
        .expect("elapsed pending"),
        ClaimPlan::Replay {
            attempt: 2,
            remaining_ms: 0
        }
    );
    assert_eq!(
        original,
        RestartBudgetState {
            pending: true,
            ..state()
        }
    );
}

#[test]
fn exact_expiry_resets_pending_before_consuming_a_new_attempt() {
    let original = RestartBudgetState {
        pending: true,
        ..state()
    };
    assert_eq!(
        claim_plan(
            &original, /* maximum */ 2, /* now */ 200, /* window_ms */ 100
        )
        .expect("expired"),
        ClaimPlan::Start {
            attempt: 1,
            window_started: 200
        }
    );
    assert_eq!(
        claim_plan(
            &original, /* maximum */ 2, /* now */ 100, /* window_ms */ 0
        )
        .expect("zero window"),
        ClaimPlan::Start {
            attempt: 1,
            window_started: 100
        }
    );
}

#[test]
fn invalid_bounds_and_clock_rollback_keep_original_error_order() {
    let original = RestartBudgetState {
        schema_version: 2,
        window_started_unix_ms: 200,
        attempts: 3,
        ..state()
    };
    invalid(
        claim_plan(
            &original, /* maximum */ 2, /* now */ 100, /* window_ms */ 0,
        )
        .expect_err("bounds"),
        "restart budget state is outside configured bounds",
    );
    let original = RestartBudgetState {
        window_started_unix_ms: 200,
        ..state()
    };
    invalid(
        claim_plan(
            &original, /* maximum */ 2, /* now */ 100, /* window_ms */ 0,
        )
        .expect_err("rollback"),
        "clock rollback cannot replenish restart budget",
    );
    let original = RestartBudgetState {
        attempts: 3,
        ..state()
    };
    invalid(
        claim_plan(
            &original, /* maximum */ 2, /* now */ 200, /* window_ms */ 1,
        )
        .expect_err("bounds before expiry"),
        "restart budget state is outside configured bounds",
    );
}

#[test]
fn zero_maximum_and_full_width_attempts_preserve_original_limits() {
    let original = RestartBudgetState {
        attempts: 0,
        pending: true,
        ..state()
    };
    assert_eq!(
        claim_plan(
            &original, /* maximum */ 0, /* now */ 100, /* window_ms */ 1
        )
        .expect("pending zero"),
        ClaimPlan::Replay {
            attempt: 0,
            remaining_ms: 50
        }
    );
    assert!(matches!(
        claim_plan(
            &original, /* maximum */ 0, /* now */ 101, /* window_ms */ 1
        ),
        Err(RestartBudgetError::Exhausted)
    ));
    let original = RestartBudgetState {
        attempts: u32::MAX - 1,
        ..state()
    };
    assert_eq!(
        claim_plan(
            &original,
            u32::MAX,
            /* now */ 100,
            /* window_ms */ 1
        )
        .expect("last attempt"),
        ClaimPlan::Start {
            attempt: u32::MAX,
            window_started: 100
        }
    );
    let original = RestartBudgetState {
        attempts: u32::MAX,
        ..state()
    };
    assert!(matches!(
        claim_plan(
            &original,
            u32::MAX,
            /* now */ 100,
            /* window_ms */ 1
        ),
        Err(RestartBudgetError::Exhausted)
    ));
}

#[test]
fn backoff_preserves_nanoseconds_and_the_original_shift_cap() {
    let base = Duration::new(/* secs */ 2, /* nanos */ 800_000_001);
    assert_eq!(
        backoff_for(/* attempt */ 0, Duration::MAX).expect("zero"),
        Duration::ZERO
    );
    assert_eq!(backoff_for(/* attempt */ 1, base).expect("first"), base);
    assert_eq!(
        backoff_for(/* attempt */ 2, base).expect("second"),
        Duration::new(/* secs */ 5, /* nanos */ 600_000_002)
    );
    for attempt in [17, 18, u32::MAX] {
        assert_eq!(
            backoff_for(attempt, base).expect("capped"),
            Duration::new(/* secs */ 183_500, /* nanos */ 800_065_536)
        );
    }
}

#[test]
fn backoff_retains_full_duration_range_and_detects_carry_overflow() {
    assert_eq!(
        backoff_for(/* attempt */ 1, Duration::MAX).expect("full duration"),
        Duration::MAX
    );
    assert_eq!(
        backoff_for(
            /* attempt */ 2,
            Duration::new(u64::MAX / 2, /* nanos */ 500_000_000)
        )
        .expect("carry fits"),
        Duration::new(u64::MAX, /* nanos */ 0)
    );
    invalid(
        backoff_for(/* attempt */ 2, Duration::from_secs(u64::MAX / 2 + 1)).expect_err("overflow"),
        "restart backoff overflow",
    );
    invalid(
        backoff_for(/* attempt */ 2, Duration::MAX).expect_err("full overflow"),
        "restart backoff overflow",
    );
}
