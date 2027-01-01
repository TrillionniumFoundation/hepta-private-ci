//! Bounded authority time for a deployment that trusts its operator and OS.
//!
//! A fresh wall-clock sample is projected by the OS monotonic clock. Each
//! acknowledged millisecond is retained in a separate durable CAS frontier.
//! The frontier must survive replacement of the local authority directory.
//! This is not remote time attestation: initial OS time, monotonic-clock rate,
//! and external-frontier custody remain explicit deployment assumptions.

use crate::AuthorityClock;
use crate::AuthorityFrontierStore;
use crate::AuthorityTrustError;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

/// Operator-selected bounds for one live time anchor.
///
/// These bounds limit stale anchors and observed disagreement with OS wall
/// time. The skew bound also limits the age of a persistence acknowledgment.
/// They do not certify the initial wall time or bound an adversarial OS.
/// Leases issued by this composition use its projected time domain; external
/// deadlines require their own allowance for the declared time uncertainty.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HostAuthorityClockPolicyV1 {
    pub maximum_anchor_age: Duration,
    pub maximum_wall_clock_skew: Duration,
}

/// Host-owned, bounded monotonic authority time with a durable restart floor.
///
/// The frontier owner must be dedicated to this clock and have one active
/// writer. A fresh store may start at zero; an existing store is always opened
/// with its retained history. Never recreate it to recover from a refusal.
/// Every uncertain sample or CAS result permanently fences this instance.
/// Recovery requires the original owner, retained frontier and a fresh host
/// sample; this type never reanchors itself or retries an uncertain CAS.
pub struct HostAnchoredAuthorityClockV1 {
    owner_id: String,
    anchor_instant: Instant,
    frontier: Arc<dyn AuthorityFrontierStore<u64>>,
    projection: Mutex<ClockProjection>,
}

struct ClockProjection {
    policy: HostAuthorityClockPolicyV1,
    anchor_unix_ms: u64,
    previous_elapsed: Duration,
    acknowledged_unix_ms: u64,
    unavailable: bool,
}

struct ClockSample {
    elapsed: Option<Duration>,
    wall_unix_ms: Result<u64, AuthorityTrustError>,
}

impl HostAnchoredAuthorityClockV1 {
    /// Samples the actual host clocks and durably acknowledges the new anchor.
    ///
    /// Callers explicitly trust the host OS and must provide a protected,
    /// independently retained frontier. No serialized timestamp can construct
    /// a clock. A restart below the retained time floor is refused.
    pub fn from_host(
        owner_id: String,
        policy: HostAuthorityClockPolicyV1,
        frontier: Arc<dyn AuthorityFrontierStore<u64>>,
    ) -> Result<Self, AuthorityTrustError> {
        if owner_id.is_empty()
            || owner_id.len() > 256
            || !owner_id.bytes().all(|byte| (33..=126).contains(&byte))
            || policy.maximum_wall_clock_skew < Duration::from_millis(1)
            || policy.maximum_anchor_age <= policy.maximum_wall_clock_skew
            || u64::try_from(policy.maximum_anchor_age.as_millis()).is_err()
        {
            return Err(AuthorityTrustError::Invalid);
        }
        let sample_started = Instant::now();
        let anchor_unix_ms = host_unix_ms()?;
        let anchor_instant = Instant::now();
        let sampling_span = anchor_instant
            .checked_duration_since(sample_started)
            .ok_or(AuthorityTrustError::Unavailable)?;
        if sampling_span > policy.maximum_wall_clock_skew {
            return Err(AuthorityTrustError::Unavailable);
        }
        let acknowledged_unix_ms = frontier.load(&owner_id)?;
        let clock = Self {
            owner_id,
            anchor_instant,
            frontier,
            projection: Mutex::new(ClockProjection {
                policy,
                anchor_unix_ms,
                previous_elapsed: Duration::ZERO,
                acknowledged_unix_ms,
                unavailable: false,
            }),
        };
        clock.now_unix_ms()?;
        Ok(clock)
    }
}

impl AuthorityClock for HostAnchoredAuthorityClockV1 {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        // Sampling under the same lock orders all concurrent acknowledgments.
        let mut projection = self
            .projection
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        if projection.unavailable {
            return Err(AuthorityTrustError::Unavailable);
        }
        let sample = ClockSample {
            elapsed: Instant::now().checked_duration_since(self.anchor_instant),
            wall_unix_ms: host_unix_ms(),
        };
        projection.observe(&self.owner_id, self.frontier.as_ref(), sample)?;
        // Persistence may block. A durable but now-stale sample must not be
        // returned as live authority time after the acknowledgment arrives.
        projection.finish(ClockSample {
            elapsed: Instant::now().checked_duration_since(self.anchor_instant),
            wall_unix_ms: host_unix_ms(),
        })
    }
}

impl ClockProjection {
    fn finish(&mut self, sample: ClockSample) -> Result<u64, AuthorityTrustError> {
        if self.unavailable {
            return Err(AuthorityTrustError::Unavailable);
        }
        self.unavailable = true;
        let elapsed = sample.elapsed.ok_or(AuthorityTrustError::Unavailable)?;
        let wall_unix_ms = sample.wall_unix_ms?;
        let elapsed_ms =
            u64::try_from(elapsed.as_millis()).map_err(|_| AuthorityTrustError::Unavailable)?;
        let current_projected = self
            .anchor_unix_ms
            .checked_add(elapsed_ms)
            .ok_or(AuthorityTrustError::Unavailable)?;
        if elapsed < self.previous_elapsed
            || elapsed >= self.policy.maximum_anchor_age
            || elapsed.saturating_sub(self.previous_elapsed) > self.policy.maximum_wall_clock_skew
            || Duration::from_millis(wall_unix_ms.abs_diff(current_projected))
                > self.policy.maximum_wall_clock_skew
            || Duration::from_millis(wall_unix_ms.abs_diff(self.acknowledged_unix_ms))
                > self.policy.maximum_wall_clock_skew
        {
            return Err(AuthorityTrustError::Unavailable);
        }
        self.previous_elapsed = elapsed;
        self.unavailable = false;
        Ok(self.acknowledged_unix_ms)
    }

    fn observe(
        &mut self,
        owner_id: &str,
        frontier: &dyn AuthorityFrontierStore<u64>,
        sample: ClockSample,
    ) -> Result<u64, AuthorityTrustError> {
        if self.unavailable {
            return Err(AuthorityTrustError::Unavailable);
        }
        // Latch first: every early return, including an unknown CAS outcome,
        // leaves this original instance unavailable.
        self.unavailable = true;
        let elapsed = sample.elapsed.ok_or(AuthorityTrustError::Unavailable)?;
        let wall_unix_ms = sample.wall_unix_ms?;
        if elapsed < self.previous_elapsed || elapsed >= self.policy.maximum_anchor_age {
            return Err(AuthorityTrustError::Unavailable);
        }
        let elapsed_ms =
            u64::try_from(elapsed.as_millis()).map_err(|_| AuthorityTrustError::Unavailable)?;
        let projected = self
            .anchor_unix_ms
            .checked_add(elapsed_ms)
            .ok_or(AuthorityTrustError::Unavailable)?;
        let skew = Duration::from_millis(wall_unix_ms.abs_diff(projected));
        if projected < self.acknowledged_unix_ms || skew > self.policy.maximum_wall_clock_skew {
            return Err(AuthorityTrustError::Unavailable);
        }
        // The CAS is required even for an unchanged millisecond: the owner
        // must detect replacement or a conflicting writer before answering.
        frontier
            .compare_and_set(owner_id, &self.acknowledged_unix_ms, &projected)
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        self.previous_elapsed = elapsed;
        self.acknowledged_unix_ms = projected;
        self.unavailable = false;
        Ok(projected)
    }
}

fn host_unix_ms() -> Result<u64, AuthorityTrustError> {
    let elapsed = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| AuthorityTrustError::Unavailable)?;
    u64::try_from(elapsed.as_millis()).map_err(|_| AuthorityTrustError::Unavailable)
}

#[cfg(test)]
#[path = "authority_clock_host_tests.rs"]
mod tests;
