//! Sample the existing Unix clock only after acquiring the run owner.

use std::sync::Mutex;
use std::sync::MutexGuard;

use crate::AgentRunCoordinator;
use crate::AgentdError;

/// The caller keeps both existing AuthBus/Fleet checks before this lock.
/// Waiting must not reuse their earlier time to admit an expired run. Keeping
/// that time as a lower bound avoids rewinding the admission timestamp.
/// This is not an atomic snapshot of those owners.
pub(super) fn lock_after_authentication(
    runs: &Mutex<AgentRunCoordinator>,
    authenticated_at_ms: u64,
) -> Result<(MutexGuard<'_, AgentRunCoordinator>, u64), AgentdError> {
    let runs = runs.lock().map_err(super::poisoned_state)?;
    let now_ms = authenticated_at_ms.max(crate::authbus_ingress::now_ms()?);
    Ok((runs, now_ms))
}

#[cfg(test)]
#[path = "state_run_admission_clock_tests.rs"]
mod tests;
