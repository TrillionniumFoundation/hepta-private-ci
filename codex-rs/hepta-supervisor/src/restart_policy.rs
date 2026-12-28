use std::time::Duration;
use std::time::Instant;

use crate::restart_budget::RestartBudgetError;

/// Maximum automatic restart attempts before an operator-visible stop/degraded state.
///
/// The runtime.supervisor dossier caps restart attempts at three per recovery window.
pub(crate) const RESTART_ATTEMPT_BUDGET: u32 = 3;
pub(crate) const RESTART_RECOVERY_WINDOW: Duration = Duration::from_secs(300);
pub(crate) const RESTART_BACKOFF_MIN: Duration = Duration::from_millis(250);
pub(crate) const RESTART_BACKOFF_MAX: Duration = Duration::from_secs(30);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum RestartSchedule {
    Retry { attempt: u32, retry_at: Instant },
    Exhausted { attempts: u32 },
}

pub(crate) fn schedule_restart(
    attempt: &mut u32,
    window_started_at: &mut Option<Instant>,
    now: Instant,
) -> Result<RestartSchedule, RestartBudgetError> {
    schedule_restart_with_backoff(
        attempt,
        window_started_at,
        now,
        crate::restart_budget::backoff_for,
    )
}

fn schedule_restart_with_backoff(
    attempt: &mut u32,
    window_started_at: &mut Option<Instant>,
    now: Instant,
    backoff: impl FnOnce(u32, Duration) -> Result<Duration, RestartBudgetError>,
) -> Result<RestartSchedule, RestartBudgetError> {
    let window_expired = window_started_at
        .and_then(|started| now.checked_duration_since(started))
        .is_some_and(|elapsed| elapsed >= RESTART_RECOVERY_WINDOW);
    let reset_window = window_started_at.is_none() || window_expired;
    let current_attempt = if reset_window { 0 } else { *attempt };

    if current_attempt >= RESTART_ATTEMPT_BUDGET {
        return Ok(RestartSchedule::Exhausted {
            attempts: current_attempt,
        });
    }

    let next_attempt = current_attempt.saturating_add(1);
    // The budget restricts the shared calculator to attempts 1..=3, so both
    // the old shift cap of 7 and its cap of 16 yield shifts 0, 1 and 2.
    // At 250ms the resulting delays remain below the original 30s cap.
    let delay = backoff(next_attempt, RESTART_BACKOFF_MIN)?.min(RESTART_BACKOFF_MAX);
    let retry_at = now.checked_add(delay).unwrap_or(now);
    // A failed native calculation must not consume an attempt or reset its window.
    if reset_window {
        *window_started_at = Some(now);
    }
    *attempt = next_attempt;
    Ok(RestartSchedule::Retry {
        attempt: next_attempt,
        retry_at,
    })
}

pub(crate) fn clear_restart_budget(attempt: &mut u32, window_started_at: &mut Option<Instant>) {
    *attempt = 0;
    *window_started_at = None;
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn restart_schedule_is_exponential_and_stops_after_three_attempts()
    -> Result<(), RestartBudgetError> {
        let now = Instant::now();
        let mut attempts = 0;
        let mut window = None;

        let first = schedule_restart(&mut attempts, &mut window, now)?;
        let second = schedule_restart(&mut attempts, &mut window, now)?;
        let third = schedule_restart(&mut attempts, &mut window, now)?;
        let exhausted = schedule_restart(&mut attempts, &mut window, now)?;

        assert_eq!(
            first,
            RestartSchedule::Retry {
                attempt: 1,
                retry_at: now + RESTART_BACKOFF_MIN,
            }
        );
        assert_eq!(
            second,
            RestartSchedule::Retry {
                attempt: 2,
                retry_at: now + RESTART_BACKOFF_MIN * 2,
            }
        );
        assert_eq!(
            third,
            RestartSchedule::Retry {
                attempt: 3,
                retry_at: now + RESTART_BACKOFF_MIN * 4,
            }
        );
        assert_eq!(
            exhausted,
            RestartSchedule::Exhausted {
                attempts: RESTART_ATTEMPT_BUDGET,
            }
        );
        Ok(())
    }

    #[test]
    fn restart_schedule_resets_after_recovery_window() -> Result<(), RestartBudgetError> {
        let now = Instant::now();
        let mut attempts = RESTART_ATTEMPT_BUDGET;
        let mut window = Some(now);
        let after_window = now + RESTART_RECOVERY_WINDOW;

        assert_eq!(
            schedule_restart(&mut attempts, &mut window, after_window)?,
            RestartSchedule::Retry {
                attempt: 1,
                retry_at: after_window + RESTART_BACKOFF_MIN,
            }
        );
        Ok(())
    }

    #[test]
    fn restart_schedule_exhaustion_precedes_backoff() -> Result<(), RestartBudgetError> {
        let now = Instant::now();
        for exhausted in [RESTART_ATTEMPT_BUDGET, u32::MAX] {
            let mut attempts = exhausted;
            let mut window = Some(now);
            let result = schedule_restart_with_backoff(&mut attempts, &mut window, now, |_, _| {
                panic!("exhausted budget must not calculate backoff")
            })?;
            assert_eq!(
                result,
                RestartSchedule::Exhausted {
                    attempts: exhausted
                }
            );
            assert_eq!(attempts, exhausted);
            assert_eq!(window, Some(now));
        }
        Ok(())
    }

    #[test]
    fn restart_schedule_clock_rollback_does_not_replenish_budget() -> Result<(), RestartBudgetError>
    {
        let now = Instant::now();
        let future = now + Duration::from_secs(1);
        let mut attempts = RESTART_ATTEMPT_BUDGET;
        let mut window = Some(future);
        let result = schedule_restart(&mut attempts, &mut window, now)?;
        assert_eq!(
            result,
            RestartSchedule::Exhausted {
                attempts: RESTART_ATTEMPT_BUDGET
            }
        );
        assert_eq!(attempts, RESTART_ATTEMPT_BUDGET);
        assert_eq!(window, Some(future));
        Ok(())
    }

    #[test]
    fn restart_schedule_absent_window_resets_stale_attempts() -> Result<(), RestartBudgetError> {
        let now = Instant::now();
        let mut attempts = u32::MAX;
        let mut window = None;
        let result = schedule_restart(&mut attempts, &mut window, now)?;
        assert_eq!(
            result,
            RestartSchedule::Retry {
                attempt: 1,
                retry_at: now + RESTART_BACKOFF_MIN,
            }
        );
        assert_eq!(attempts, 1);
        assert_eq!(window, Some(now));
        Ok(())
    }

    #[test]
    fn restart_schedule_recovery_window_is_not_rounded_early() -> Result<(), RestartBudgetError> {
        let start = Instant::now();
        let now = start + RESTART_RECOVERY_WINDOW - Duration::from_nanos(1);
        let mut attempts = RESTART_ATTEMPT_BUDGET;
        let mut window = Some(start);
        let result = schedule_restart(&mut attempts, &mut window, now)?;
        assert_eq!(
            result,
            RestartSchedule::Exhausted {
                attempts: RESTART_ATTEMPT_BUDGET
            }
        );
        assert_eq!(attempts, RESTART_ATTEMPT_BUDGET);
        assert_eq!(window, Some(start));
        Ok(())
    }

    #[test]
    fn restart_schedule_backoff_error_preserves_attempt_and_window() {
        let start = Instant::now();
        for (original_attempt, original_window, now, expected_attempt) in [
            (1, Some(start), start, 2),
            (
                RESTART_ATTEMPT_BUDGET,
                Some(start),
                start + RESTART_RECOVERY_WINDOW,
                1,
            ),
            (u32::MAX, None, start, 1),
        ] {
            let mut attempts = original_attempt;
            let mut window = original_window;
            let Err(error) =
                schedule_restart_with_backoff(&mut attempts, &mut window, now, |attempt, base| {
                    assert_eq!(attempt, expected_attempt);
                    assert_eq!(base, RESTART_BACKOFF_MIN);
                    Err(RestartBudgetError::Invalid(
                        "calculation failed".to_string(),
                    ))
                })
            else {
                panic!("backoff failure must not produce a retry");
            };
            assert!(
                matches!(error, RestartBudgetError::Invalid(message) if message == "calculation failed")
            );
            assert_eq!(attempts, original_attempt);
            assert_eq!(window, original_window);
        }
    }
}
