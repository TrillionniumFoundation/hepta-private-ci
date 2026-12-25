#![allow(
    clippy::expect_used,
    reason = "durable restart regression setup and assertions must fail immediately"
)]

use super::RestartBudgetError;
use super::RestartBudgetState;
use super::claim_restart;
use super::read_restart_budget;
use super::write_restart_budget;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;

fn snapshot(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    let mut pending = vec![root.to_path_buf()];
    let mut files = BTreeMap::new();
    while let Some(directory) = pending.pop() {
        for entry in std::fs::read_dir(directory).expect("list journal") {
            let entry = entry.expect("journal entry");
            let kind = entry.file_type().expect("journal file kind");
            if kind.is_dir() {
                pending.push(entry.path());
            } else if kind.is_file() {
                files.insert(
                    entry
                        .path()
                        .strip_prefix(root)
                        .expect("relative path")
                        .to_path_buf(),
                    std::fs::read(entry.path()).expect("journal bytes"),
                );
            }
        }
    }
    files
}

fn state(attempts: u32, pending: bool) -> RestartBudgetState {
    RestartBudgetState {
        schema_version: 1,
        window_started_unix_ms: 1,
        attempts,
        pending,
        next_eligible_unix_ms: u64::MAX,
    }
}

#[test]
fn pending_replay_does_not_recompute_backoff_or_change_journal_bytes() {
    let dir = tempfile::tempdir().expect("run root");
    let original = state(/* attempts */ 2, /* pending */ true);
    write_restart_budget(dir.path(), &original).expect("seed pending");
    let before = snapshot(dir.path());
    let result = claim_restart(
        dir.path(),
        /* maximum_attempts */ 2,
        Duration::from_millis(u64::MAX),
        Duration::MAX,
    )
    .expect("pending replay");
    assert_eq!(result.attempt, 2);
    assert_eq!(snapshot(dir.path()), before);
    assert_eq!(
        read_restart_budget(dir.path()).expect("read pending"),
        Some(original)
    );
}

#[test]
fn overflow_keeps_existing_journal_unchanged() {
    let dir = tempfile::tempdir().expect("run root");
    let original = state(/* attempts */ 1, /* pending */ false);
    write_restart_budget(dir.path(), &original).expect("seed prior attempt");
    let before = snapshot(dir.path());
    let error = claim_restart(
        dir.path(),
        /* maximum_attempts */ 2,
        Duration::from_millis(u64::MAX),
        Duration::MAX,
    )
    .err()
    .expect("overflow");
    assert!(
        matches!(error, RestartBudgetError::Invalid(ref message) if message == "restart backoff overflow")
    );
    assert_eq!(snapshot(dir.path()), before);
    assert_eq!(
        read_restart_budget(dir.path()).expect("read unchanged"),
        Some(original)
    );
}

#[test]
fn lower_limit_is_rejected_before_expired_window_reset() {
    let dir = tempfile::tempdir().expect("run root");
    write_restart_budget(dir.path(), &state(/* attempts */ 3, /* pending */ true))
        .expect("seed exhausted");
    let before = snapshot(dir.path());
    let error = claim_restart(
        dir.path(),
        /* maximum_attempts */ 2,
        Duration::ZERO,
        Duration::ZERO,
    )
    .err()
    .expect("bounds error");
    assert!(
        matches!(error, RestartBudgetError::Invalid(ref message) if message == "restart budget state is outside configured bounds")
    );
    assert_eq!(snapshot(dir.path()), before);
}

#[test]
fn expired_pending_restart_publishes_the_new_attempt_for_recovery() {
    let dir = tempfile::tempdir().expect("run root");
    write_restart_budget(dir.path(), &state(/* attempts */ 2, /* pending */ true))
        .expect("seed pending");
    let claim = claim_restart(
        dir.path(),
        /* maximum_attempts */ 2,
        Duration::ZERO,
        Duration::ZERO,
    )
    .expect("expired pending");
    assert_eq!(claim.attempt, 1);
    assert_eq!(claim.backoff, Duration::ZERO);
    let recovered = read_restart_budget(dir.path())
        .expect("reopen")
        .expect("published state");
    assert_eq!(recovered.attempts, 1);
    assert!(recovered.pending);
    assert_eq!(
        recovered.window_started_unix_ms,
        recovered.next_eligible_unix_ms
    );
    assert!(recovered.window_started_unix_ms > 1);
}
