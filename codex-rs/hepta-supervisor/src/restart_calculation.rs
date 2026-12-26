//! Pure decisions at the existing restart journal observation point.

#[cfg(not(feature = "hia-native"))]
use super::RESTART_BUDGET_SCHEMA_VERSION;
use super::RestartBudgetError;
use super::RestartBudgetState;
#[cfg(feature = "hia-native")]
use std::time::Duration;

#[cfg(feature = "hia-native")]
#[path = "restart_calculation_native.rs"]
mod native;

#[derive(Debug, Eq, PartialEq)]
pub(super) enum ClaimPlan {
    Start { attempt: u32, window_started: u64 },
    Replay { attempt: u32, remaining_ms: u64 },
}

pub(super) fn claim_plan(
    state: &RestartBudgetState,
    maximum: u32,
    now: u64,
    window_ms: u64,
) -> Result<ClaimPlan, RestartBudgetError> {
    #[cfg(feature = "hia-native")]
    {
        let reply = native::decide(
            native::Step::Claim,
            [
                u64::from(state.schema_version),
                state.window_started_unix_ms,
                u64::from(state.attempts),
                u64::from(maximum),
                now,
                window_ms,
                u64::from(state.pending),
                state.next_eligible_unix_ms,
            ],
        )?;
        match reply.status {
            0 => Ok(ClaimPlan::Start {
                attempt: u32::try_from(reply.values[0]).map_err(|_| native::boundary_error())?,
                window_started: reply.values[1],
            }),
            1 => Ok(ClaimPlan::Replay {
                attempt: u32::try_from(reply.values[0]).map_err(|_| native::boundary_error())?,
                remaining_ms: reply.values[2],
            }),
            2 => Err(RestartBudgetError::Invalid(
                "restart budget state is outside configured bounds".to_string(),
            )),
            3 => Err(RestartBudgetError::Invalid(
                "clock rollback cannot replenish restart budget".to_string(),
            )),
            4 => Err(RestartBudgetError::Exhausted),
            _ => Err(native::boundary_error()),
        }
    }
    #[cfg(not(feature = "hia-native"))]
    {
        if state.schema_version != RESTART_BUDGET_SCHEMA_VERSION
            || state.window_started_unix_ms == 0
            || state.attempts > maximum
        {
            return Err(RestartBudgetError::Invalid(
                "restart budget state is outside configured bounds".to_string(),
            ));
        }
        if now < state.window_started_unix_ms {
            return Err(RestartBudgetError::Invalid(
                "clock rollback cannot replenish restart budget".to_string(),
            ));
        }
        let expired = now.saturating_sub(state.window_started_unix_ms) >= window_ms;
        let (attempts, window_started, pending) = if expired {
            (0, now, false)
        } else {
            (state.attempts, state.window_started_unix_ms, state.pending)
        };
        if pending {
            return Ok(ClaimPlan::Replay {
                attempt: attempts,
                remaining_ms: state.next_eligible_unix_ms.saturating_sub(now),
            });
        }
        if attempts >= maximum {
            return Err(RestartBudgetError::Exhausted);
        }
        Ok(ClaimPlan::Start {
            attempt: attempts.checked_add(1).ok_or_else(|| {
                RestartBudgetError::Invalid("restart attempts overflow".to_string())
            })?,
            window_started,
        })
    }
}

#[cfg(feature = "hia-native")]
pub(super) fn backoff(attempt: u32, base: Duration) -> Result<Duration, RestartBudgetError> {
    let reply = native::decide(
        native::Step::Backoff,
        [
            u64::from(attempt),
            base.as_secs(),
            u64::from(base.subsec_nanos()),
            0,
            0,
            0,
            0,
            0,
        ],
    )?;
    if reply.status == 5 {
        return Err(RestartBudgetError::Invalid(
            "restart backoff overflow".to_string(),
        ));
    }
    Ok(Duration::new(
        reply.values[0],
        u32::try_from(reply.values[1]).map_err(|_| native::boundary_error())?,
    ))
}

#[cfg(test)]
#[path = "restart_calculation_tests.rs"]
mod tests;
