//! Restored deterministic restart identity checks, using the current shared codec.

use super::*;
use crate::restart_journal::DurableRestartWindow;
use crate::restart_journal::RESTART_JOURNAL_FILE;
use crate::restart_journal::RestartBudgetJournal;
use crate::restart_journal::read_restart_journal;
use crate::restart_journal::write_restart_journal;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ReleaseId;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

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
fn pending_window_rollover_preserves_original_attempt_and_bytes() -> TestResult {
    let dir = tempfile::tempdir()?;
    assert_eq!(claim(dir.path(), /*now*/ 1_000)?.attempt, 1);
    let path = dir.path().join(RESTART_JOURNAL_FILE);
    let original = std::fs::read(&path)?;
    for now in [1_100, 1_101, 10_000] {
        let replay = claim(dir.path(), now)?;
        assert_eq!(replay.attempt, 1);
        assert_eq!(replay.window_started_unix_ms, 1_000);
        assert_eq!(replay.backoff, Duration::ZERO);
        assert_eq!(std::fs::read(&path)?, original);
    }
    Ok(())
}

#[test]
fn recovery_uses_remaining_eligibility_without_restarting_backoff() -> TestResult {
    let dir = tempfile::tempdir()?;
    claim(dir.path(), /*now*/ 1_000)?;
    for (now, remaining) in [(1_000, 10), (1_007, 3), (1_010, 0), (2_000, 0)] {
        let recovered = pending(dir.path(), /*maximum*/ 3, now)?.ok_or("missing pending claim")?;
        assert_eq!(recovered.attempt, 1);
        assert_eq!(recovered.window_started_unix_ms, 1_000);
        assert_eq!(recovered.backoff, Duration::from_millis(remaining));
    }
    Ok(())
}

#[test]
fn clock_rollback_rejects_claim_preflight_and_recovery_without_rewrite() -> TestResult {
    let dir = tempfile::tempdir()?;
    claim(dir.path(), /*now*/ 1_000)?;
    let path = dir.path().join(RESTART_JOURNAL_FILE);
    let original = std::fs::read(&path)?;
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
    assert_eq!(std::fs::read(&path)?, original);
    Ok(())
}

#[test]
fn invalid_policy_does_not_publish_a_restart_claim() -> TestResult {
    let dir = tempfile::tempdir()?;
    for (maximum, window, backoff) in [
        (0, Duration::from_secs(1), Duration::from_millis(1)),
        (3, Duration::ZERO, Duration::from_millis(1)),
        (3, Duration::from_secs(1), Duration::ZERO),
    ] {
        assert!(claim_restart_at(dir.path(), maximum, window, backoff, /*now_ms*/ 1_000).is_err());
    }
    assert!(!dir.path().join(RESTART_JOURNAL_FILE).exists());
    Ok(())
}

#[test]
fn cancellation_reopens_without_pending_and_preserves_consumed_budget() -> TestResult {
    let dir = tempfile::tempdir()?;
    claim(dir.path(), 1_000)?;
    let mut expected = read_restart_budget(dir.path())?.ok_or("missing restart state")?;
    expected.pending = false;
    cancel_restart(dir.path())?;
    assert_eq!(read_restart_budget(dir.path())?, Some(expected));
    assert!(pending(dir.path(), 3, 1_005)?.is_none());
    assert_eq!(claim(dir.path(), 1_005)?.attempt, 2);
    Ok(())
}

#[test]
fn cancellation_does_not_replenish_an_exhausted_window() -> TestResult {
    let dir = tempfile::tempdir()?;
    for (now, attempt) in [(1_000, 1), (1_001, 2), (1_002, 3)] {
        assert_eq!(claim(dir.path(), now)?.attempt, attempt);
        cancel_restart(dir.path())?;
    }
    assert!(matches!(
        claim(dir.path(), 1_003),
        Err(RestartBudgetError::Exhausted)
    ));
    assert!(!restart_available_at(
        dir.path(),
        3,
        Duration::from_millis(100),
        1_003
    )?);
    Ok(())
}

#[test]
fn a_terminal_window_can_replenish_for_a_new_claim() -> TestResult {
    let dir = tempfile::tempdir()?;
    claim(dir.path(), 1_000)?;
    cancel_restart(dir.path())?;
    let next = claim(dir.path(), 1_100)?;
    assert_eq!(next.attempt, 1);
    assert_eq!(next.backoff, Duration::from_millis(10));
    let state = read_restart_budget(dir.path())?.ok_or("missing restart state")?;
    assert_eq!(state.window_started_unix_ms, 1_100);
    assert_eq!(state.next_eligible_unix_ms, 1_110);
    Ok(())
}

#[test]
fn missing_or_already_cancelled_state_is_an_idempotent_noop() -> TestResult {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join(RESTART_JOURNAL_FILE);
    cancel_restart(dir.path())?;
    assert!(!path.exists());
    claim(dir.path(), 1_000)?;
    cancel_restart(dir.path())?;
    let bytes = std::fs::read(&path)?;
    #[cfg(unix)]
    let inode = {
        use std::os::unix::fs::MetadataExt;
        std::fs::metadata(&path)?.ino()
    };
    cancel_restart(dir.path())?;
    assert_eq!(std::fs::read(&path)?, bytes);
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        assert_eq!(std::fs::metadata(&path)?.ino(), inode);
    }
    Ok(())
}

#[test]
fn cancellation_preserves_companion_state_and_companion_write_preserves_cancellation() -> TestResult
{
    let dir = tempfile::tempdir()?;
    let companion = RestartBudgetJournal::new(
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
        ReleaseId::parse("release-a")?,
        DurableRestartWindow::empty(),
        DurableRestartWindow {
            attempts: 2,
            window_started_unix_millis: Some(1_000),
        },
    )?;
    write_restart_journal(dir.path(), &companion)?;
    claim(dir.path(), 1_000)?;
    cancel_restart(dir.path())?;
    assert_eq!(read_restart_journal(dir.path())?, Some(companion.clone()));
    let cancelled = read_restart_budget(dir.path())?;
    write_restart_journal(dir.path(), &companion)?;
    assert_eq!(read_restart_budget(dir.path())?, cancelled);
    assert!(pending(dir.path(), 3, 1_010)?.is_none());
    Ok(())
}

#[test]
fn corrupt_state_cannot_be_erased_by_cancellation() -> TestResult {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join(RESTART_JOURNAL_FILE);
    let corrupt = b"{\"schema_version\":2,\"main\":";
    std::fs::write(&path, corrupt)?;
    assert!(cancel_restart(dir.path()).is_err());
    assert_eq!(std::fs::read(&path)?, corrupt);
    Ok(())
}
