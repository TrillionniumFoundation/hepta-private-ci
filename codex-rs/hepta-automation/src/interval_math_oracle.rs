//! Literal arithmetic retained from the fixed 550 lifecycle implementation.
use crate::AutomationError;

pub(super) fn baseline(scheduled_for_ms: u64, interval: u64) -> Result<u64, AutomationError> {
    let baseline = scheduled_for_ms
        .checked_add(interval)
        .ok_or(AutomationError::Invalid)?;
    Ok(baseline)
}

pub(super) fn first_after(
    baseline: u64,
    interval: u64,
    now_ms: u64,
) -> Result<u64, AutomationError> {
    if baseline > now_ms {
        return Ok(baseline);
    }
    let missed = now_ms
        .checked_sub(baseline)
        .ok_or(AutomationError::Invalid)?
        / interval;
    baseline
        .checked_add(
            missed
                .checked_add(1)
                .ok_or(AutomationError::Invalid)?
                .checked_mul(interval)
                .ok_or(AutomationError::Invalid)?,
        )
        .ok_or(AutomationError::Invalid)
}

pub(super) fn latest_not_after(
    baseline: u64,
    interval: u64,
    now_ms: u64,
) -> Result<u64, AutomationError> {
    if baseline > now_ms {
        return Ok(baseline);
    }
    let missed = now_ms
        .checked_sub(baseline)
        .ok_or(AutomationError::Invalid)?
        / interval;
    baseline
        .checked_add(
            missed
                .checked_mul(interval)
                .ok_or(AutomationError::Invalid)?,
        )
        .ok_or(AutomationError::Invalid)
}

pub(super) fn initial_catch_up_remaining(
    baseline: u64,
    interval: u64,
    observed_at_ms: u64,
    max_occurrences: u16,
) -> Result<u16, AutomationError> {
    let overdue_count = observed_at_ms
        .checked_sub(baseline)
        .ok_or(AutomationError::Invalid)?
        .checked_div(interval)
        .ok_or(AutomationError::Invalid)?
        .checked_add(1)
        .ok_or(AutomationError::Invalid)?;
    let allowed = overdue_count.min(u64::from(max_occurrences));
    let remaining =
        u16::try_from(allowed.saturating_sub(1)).map_err(|_| AutomationError::Invalid)?;
    Ok(remaining)
}
