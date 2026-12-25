//! Restored deterministic restart identity checks, using the current shared codec.

use super::*;
use crate::restart_journal::RESTART_JOURNAL_FILE;
use pretty_assertions::assert_eq;

fn claim(root: &Path, now: u64) -> Result<RestartClaim, RestartBudgetError> {
    claim_restart_at(
        root,
        /*maximum_attempts*/ 3,
        Duration::from_millis(100),
        Duration::from_millis(10),
        now,
    )
}

fn pending(
    root: &Path,
    maximum: u32,
    now: u64,
) -> Result<Option<RestartClaim>, RestartBudgetError> {
    Ok(recover_restart_budget_at(root, maximum, now)?.and_then(|budget| budget.pending))
}

#[test]
fn pending_window_rollover_preserves_original_attempt_and_bytes() {
    let dir = tempfile::tempdir().expect("temp");
    assert_eq!(claim(dir.path(), /*now*/ 1_000).expect("claim").attempt, 1);
    let path = dir.path().join(RESTART_JOURNAL_FILE);
    let original = std::fs::read(&path).expect("original");
    for now in [1_100, 1_101, 10_000] {
        let replay = claim(dir.path(), now).expect("same pending claim");
        assert_eq!(replay.attempt, 1);
        assert_eq!(replay.window_started_unix_ms, 1_000);
        assert_eq!(replay.backoff, Duration::ZERO);
        assert_eq!(std::fs::read(&path).expect("unchanged"), original);
    }
}

#[test]
fn recovery_uses_remaining_eligibility_without_restarting_backoff() {
    let dir = tempfile::tempdir().expect("temp");
    claim(dir.path(), /*now*/ 1_000).expect("claim");
    for (now, remaining) in [(1_000, 10), (1_007, 3), (1_010, 0), (2_000, 0)] {
        let recovered = pending(dir.path(), /*maximum*/ 3, now)
            .expect("read")
            .expect("pending");
        assert_eq!(recovered.attempt, 1);
        assert_eq!(recovered.window_started_unix_ms, 1_000);
        assert_eq!(recovered.backoff, Duration::from_millis(remaining));
    }
}

#[test]
fn clock_rollback_rejects_claim_preflight_and_recovery_without_rewrite() {
    let dir = tempfile::tempdir().expect("temp");
    claim(dir.path(), /*now*/ 1_000).expect("claim");
    let path = dir.path().join(RESTART_JOURNAL_FILE);
    let original = std::fs::read(&path).expect("original");
    assert!(claim(dir.path(), /*now*/ 999).is_err());
    assert!(
        restart_available_at(
            dir.path(),
            /*maximum_attempts*/ 3,
            Duration::from_millis(100),
            /*now_ms*/ 999
        )
        .is_err()
    );
    assert!(pending(dir.path(), /*maximum*/ 3, /*now*/ 999).is_err());
    assert_eq!(std::fs::read(&path).expect("unchanged"), original);
}

#[test]
fn invalid_policy_does_not_publish_a_restart_claim() {
    let dir = tempfile::tempdir().expect("temp");
    for (maximum, window, backoff) in [
        (0, Duration::from_secs(1), Duration::from_millis(1)),
        (3, Duration::ZERO, Duration::from_millis(1)),
        (3, Duration::from_secs(1), Duration::ZERO),
    ] {
        assert!(claim_restart_at(dir.path(), maximum, window, backoff, /*now_ms*/ 1_000).is_err());
    }
    assert!(!dir.path().join(RESTART_JOURNAL_FILE).exists());
}
