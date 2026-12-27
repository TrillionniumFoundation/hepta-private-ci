//! One monotonic budget from admission and preparation through terminal observation.
//! Wall time remains an authorization input; this is not a trusted-clock service.

use std::time::Duration;

use tokio::time::Instant;

use super::Result;

pub(super) struct ExecutionDeadline {
    started: Instant,
    wall_anchor_ms: u64,
    wall_deadline_ms: u64,
    budget: Duration,
}

impl ExecutionDeadline {
    pub(super) fn new(wall_anchor_ms: u64, budget: Duration) -> Result<Self> {
        if budget.is_zero() {
            return Err("native deadline budget must be positive".into());
        }
        let milliseconds = u64::try_from(budget.as_millis())?;
        let wall_deadline_ms = wall_anchor_ms
            .checked_add(milliseconds)
            .ok_or("native deadline overflow")?;
        let started = Instant::now();
        let _ = started
            .checked_add(budget)
            .ok_or("native execution deadline overflow")?;
        Ok(Self {
            started,
            wall_anchor_ms,
            wall_deadline_ms,
            budget,
        })
    }

    pub(super) fn with_cutoffs(
        mut self,
        wall_deadline_ms: u64,
        monotonic_deadline: Instant,
    ) -> Result<Self> {
        // Tightening a canonical or plan cutoff must retain the entry anchor.
        let budget = monotonic_deadline
            .checked_duration_since(self.started)
            .filter(|value| !value.is_zero())
            .ok_or("runtime.codex monotonic execution deadline elapsed")?;
        self.budget = self.budget.min(budget);
        self.wall_deadline_ms = self.wall_deadline_ms.min(wall_deadline_ms);
        if self.wall_deadline_ms <= self.wall_anchor_ms {
            return Err("runtime.codex wall execution deadline elapsed".into());
        }
        Ok(self)
    }

    pub(super) fn wall_deadline_ms(&self) -> u64 {
        self.wall_deadline_ms
    }

    pub(super) fn remaining(&self, now_wall_ms: u64) -> Result<Duration> {
        self.remaining_at(self.started.elapsed(), now_wall_ms)
    }

    fn remaining_at(&self, elapsed: Duration, now_wall_ms: u64) -> Result<Duration> {
        budget_remaining(
            self.wall_anchor_ms,
            self.wall_deadline_ms,
            self.budget,
            elapsed,
            now_wall_ms,
        )
    }

    pub(super) fn observation_deadline(&self, now_wall_ms: u64) -> Result<Instant> {
        Instant::now()
            .checked_add(self.remaining(now_wall_ms)?)
            .ok_or_else(|| "runtime.codex observation deadline overflow".into())
    }
}

fn budget_remaining(
    wall_anchor_ms: u64,
    wall_deadline_ms: u64,
    budget: Duration,
    elapsed: Duration,
    now_wall_ms: u64,
) -> Result<Duration> {
    // A clock rollback cannot renew an already consumed runtime budget.
    if now_wall_ms < wall_anchor_ms {
        return Err("runtime.codex wall clock moved behind its execution anchor".into());
    }
    let projected = wall_anchor_ms
        .checked_add(u64::try_from(elapsed.as_millis())?)
        .ok_or("native clock projection overflow")?;
    if now_wall_ms.saturating_add(2_000) < projected {
        return Err("wall clock moved backwards during native execution".into());
    }
    let monotonic = budget
        .checked_sub(elapsed)
        .filter(|remaining| !remaining.is_zero())
        .ok_or("runtime.codex monotonic execution deadline elapsed")?;
    let wall = wall_deadline_ms
        .checked_sub(now_wall_ms)
        .filter(|remaining| *remaining > 0)
        .ok_or("runtime.codex wall execution deadline elapsed")?;
    Ok(monotonic.min(Duration::from_millis(wall)))
}

#[cfg(test)]
#[path = "native_deadline_tests.rs"]
mod tests;
