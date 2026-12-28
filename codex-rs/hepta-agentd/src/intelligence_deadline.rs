//! Conservative conversion of an existing wall-clock cutoff to a monotonic one.
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use super::AgentdIntelligenceProductError;

/// Injectable sampling for conservative conversion of the durable run cutoff.
trait RunStartClock {
    fn instant(&mut self) -> Instant;
    fn wall_since_epoch(&mut self) -> Result<Duration, AgentdIntelligenceProductError>;
}

struct SystemRunStartClock;
impl RunStartClock for SystemRunStartClock {
    fn instant(&mut self) -> Instant {
        Instant::now()
    }
    fn wall_since_epoch(&mut self) -> Result<Duration, AgentdIntelligenceProductError> {
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| AgentdIntelligenceProductError::Clock)
    }
}

pub(super) fn run_start_window(
    record: &codex_hepta_learning_ledger::RunStartRecordV1,
) -> Result<(Instant, u64), AgentdIntelligenceProductError> {
    with_clock(
        record.admission.deadline_unix_micros,
        record.authentication.expires_at_ms,
        &mut SystemRunStartClock,
    )
}

fn with_clock(
    deadline_unix_micros: u64,
    expires_at_ms: u64,
    clock: &mut impl RunStartClock,
) -> Result<(Instant, u64), AgentdIntelligenceProductError> {
    // Capture the anchor first. A pause before the wall-clock sample must
    // shorten the window, never add that pause to the original signed cutoff.
    let anchor = clock.instant();
    let wall = clock.wall_since_epoch()?;
    // Rounding wall time down can add almost one whole unit to the budget.
    // Round the sampled time up, while retaining the original conservative
    // millisecond cutoff used by the run/context attachment.
    let now_micros = u64::try_from(wall.as_nanos().div_ceil(1_000))
        .map_err(|_| AgentdIntelligenceProductError::Clock)?;
    let deadline_ms = (deadline_unix_micros / 1_000).min(expires_at_ms);
    let deadline_micros = deadline_ms
        .checked_mul(1_000)
        .ok_or(AgentdIntelligenceProductError::Clock)?;
    let remaining = deadline_micros
        .checked_sub(now_micros)
        .filter(|remaining| *remaining > 0)
        .ok_or(AgentdIntelligenceProductError::TimedOut)?;
    let cutoff = anchor
        .checked_add(Duration::from_micros(remaining))
        .ok_or(AgentdIntelligenceProductError::Clock)?;
    Ok((cutoff, deadline_ms))
}

#[cfg(test)]
#[path = "intelligence_deadline_tests.rs"]
mod tests;
