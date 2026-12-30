//! Explicit process-local owner telemetry and bounded stage measurement.
//!
//! Counters and ages are observations, never authorization, durability evidence
//! or proof of deletion. Hosts explicitly share a metrics object. The independent
//! ArtifactPinAccountingV1 remains the API for real retained candidate pins;
//! the byte leases here account only for quantities explicitly supplied by callers.
//! Concurrent snapshots may observe different points of individual counters.

use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

#[path = "owner_observability_failure.rs"]
mod failure;
#[path = "owner_observability_latency.rs"]
mod latency;
#[path = "owner_observability_retry.rs"]
mod retry;

pub use failure::ArtifactOwnerFailureClassV1;
pub use latency::ARTIFACT_OWNER_STAGE_COUNT_V1;
pub use latency::ArtifactOwnerLatencySnapshotV1;
pub use latency::ArtifactOwnerStageV1;
use latency::LatencyHistogramV1;
pub use latency::stage_for_artifact_owner_action;
pub use retry::ArtifactOwnerErrorClassificationV1;
pub use retry::ArtifactOwnerRetryDispositionV1;

const NONE_TIMESTAMP: u64 = u64::MAX;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactOwnerOperationalSnapshotV1 {
    pub stage_latencies: [ArtifactOwnerLatencySnapshotV1; ARTIFACT_OWNER_STAGE_COUNT_V1],
    pub oldest_pending_attempt_age_seconds: Option<u64>,
    pub withdrawal_block_duration_seconds: Option<u64>,
    pub drain_duration_seconds: Option<u64>,
    pub identity_conflicts: u64,
    pub stale_owner_rejections: u64,
    pub withdrawal_blocks: u64,
    pub persistence_unknown_events: u64,
    pub capacity_rejections: u64,
    pub recovery_reconciliation_failures: u64,
    pub owner_epoch_conflicts: u64,
    pub withdrawal_epoch_conflicts: u64,
    pub current_pinned_bytes: u64,
    pub peak_pinned_bytes: u64,
    pub pending_erasure_bytes: u64,
}

#[derive(Debug)]
pub struct ArtifactOwnerOperationalMetricsV1 {
    stage_latencies: [LatencyHistogramV1; ARTIFACT_OWNER_STAGE_COUNT_V1],
    oldest_pending_started_at: AtomicU64,
    withdrawal_blocked_since: AtomicU64,
    drain_started_at: AtomicU64,
    identity_conflicts: AtomicU64,
    stale_owner_rejections: AtomicU64,
    withdrawal_blocks: AtomicU64,
    persistence_unknown_events: AtomicU64,
    capacity_rejections: AtomicU64,
    recovery_reconciliation_failures: AtomicU64,
    owner_epoch_conflicts: AtomicU64,
    withdrawal_epoch_conflicts: AtomicU64,
    current_pinned_bytes: AtomicU64,
    peak_pinned_bytes: AtomicU64,
    pending_erasure_bytes: AtomicU64,
}

impl Default for ArtifactOwnerOperationalMetricsV1 {
    fn default() -> Self {
        Self {
            stage_latencies: std::array::from_fn(|_| LatencyHistogramV1::default()),
            oldest_pending_started_at: AtomicU64::new(NONE_TIMESTAMP),
            withdrawal_blocked_since: AtomicU64::new(NONE_TIMESTAMP),
            drain_started_at: AtomicU64::new(NONE_TIMESTAMP),
            identity_conflicts: AtomicU64::new(/*v*/ 0),
            stale_owner_rejections: AtomicU64::new(/*v*/ 0),
            withdrawal_blocks: AtomicU64::new(/*v*/ 0),
            persistence_unknown_events: AtomicU64::new(/*v*/ 0),
            capacity_rejections: AtomicU64::new(/*v*/ 0),
            recovery_reconciliation_failures: AtomicU64::new(/*v*/ 0),
            owner_epoch_conflicts: AtomicU64::new(/*v*/ 0),
            withdrawal_epoch_conflicts: AtomicU64::new(/*v*/ 0),
            current_pinned_bytes: AtomicU64::new(/*v*/ 0),
            peak_pinned_bytes: AtomicU64::new(/*v*/ 0),
            pending_erasure_bytes: AtomicU64::new(/*v*/ 0),
        }
    }
}

impl ArtifactOwnerOperationalMetricsV1 {
    pub fn record_stage(&self, stage: ArtifactOwnerStageV1, elapsed: Duration) {
        self.stage_latencies[stage.index()].record(elapsed);
    }

    #[must_use]
    pub fn start_stage(&self, stage: ArtifactOwnerStageV1) -> ArtifactOwnerStageTimerV1<'_> {
        ArtifactOwnerStageTimerV1 {
            metrics: self,
            stage,
            started: Instant::now(),
        }
    }

    pub fn observe_failure(&self, failure: ArtifactOwnerFailureClassV1, now: u64) {
        match failure {
            ArtifactOwnerFailureClassV1::IdentityConflict => {
                saturating_add(&self.identity_conflicts, /*value*/ 1);
            }
            ArtifactOwnerFailureClassV1::StaleOwner => {
                saturating_add(&self.stale_owner_rejections, /*value*/ 1);
                saturating_add(&self.owner_epoch_conflicts, /*value*/ 1);
            }
            ArtifactOwnerFailureClassV1::WithdrawalFrontier => {
                saturating_add(&self.withdrawal_blocks, /*value*/ 1);
                saturating_add(&self.withdrawal_epoch_conflicts, /*value*/ 1);
                set_earliest(&self.withdrawal_blocked_since, now);
            }
            ArtifactOwnerFailureClassV1::PersistenceUnknown => {
                saturating_add(&self.persistence_unknown_events, /*value*/ 1);
            }
            ArtifactOwnerFailureClassV1::Capacity => {
                saturating_add(&self.capacity_rejections, /*value*/ 1);
            }
            ArtifactOwnerFailureClassV1::RecoveryRequired
            | ArtifactOwnerFailureClassV1::CorruptDurableState => {
                saturating_add(&self.recovery_reconciliation_failures, /*value*/ 1);
                set_earliest(&self.oldest_pending_started_at, now);
            }
            ArtifactOwnerFailureClassV1::Draining
            | ArtifactOwnerFailureClassV1::Busy
            | ArtifactOwnerFailureClassV1::NotReady
            | ArtifactOwnerFailureClassV1::InvalidConfiguration
            | ArtifactOwnerFailureClassV1::UnauthorizedOrIntegrity
            | ArtifactOwnerFailureClassV1::PublicationRejected
            | ArtifactOwnerFailureClassV1::InternalInvariant => {}
        }
    }

    pub fn mark_pending_attempt(&self, started_at: u64) {
        set_earliest(&self.oldest_pending_started_at, started_at);
    }

    pub fn clear_pending_attempts(&self) {
        self.oldest_pending_started_at
            .store(NONE_TIMESTAMP, Ordering::Release);
    }

    pub fn clear_withdrawal_block(&self) {
        self.withdrawal_blocked_since
            .store(NONE_TIMESTAMP, Ordering::Release);
    }

    pub fn begin_drain(&self, started_at: u64) {
        set_earliest(&self.drain_started_at, started_at);
    }

    pub fn finish_drain(&self) {
        self.drain_started_at
            .store(NONE_TIMESTAMP, Ordering::Release);
    }

    pub fn note_reconciliation_failure(&self, now: u64) {
        saturating_add(&self.recovery_reconciliation_failures, /*value*/ 1);
        set_earliest(&self.oldest_pending_started_at, now);
    }

    pub fn note_owner_epoch_conflict(&self) {
        saturating_add(&self.owner_epoch_conflicts, /*value*/ 1);
    }

    pub fn note_withdrawal_epoch_conflict(&self, now: u64) {
        saturating_add(&self.withdrawal_epoch_conflicts, /*value*/ 1);
        saturating_add(&self.withdrawal_blocks, /*value*/ 1);
        set_earliest(&self.withdrawal_blocked_since, now);
    }

    pub fn track_pinned_bytes(
        self: &Arc<Self>,
        bytes: u64,
    ) -> Result<ArtifactPinLeaseV1, ArtifactByteAccountingError> {
        if bytes == 0 {
            return Err(ArtifactByteAccountingError::ZeroBytes);
        }
        let current = checked_add(&self.current_pinned_bytes, bytes)?;
        update_maximum(&self.peak_pinned_bytes, current);
        Ok(ArtifactPinLeaseV1 {
            metrics: Arc::clone(self),
            bytes,
            released: false,
        })
    }

    pub fn reserve_erasure_bytes(&self, bytes: u64) -> Result<(), ArtifactByteAccountingError> {
        if bytes == 0 {
            return Err(ArtifactByteAccountingError::ZeroBytes);
        }
        checked_add(&self.pending_erasure_bytes, bytes)?;
        Ok(())
    }

    pub fn complete_erasure_bytes(&self, bytes: u64) -> Result<(), ArtifactByteAccountingError> {
        if bytes == 0 {
            return Err(ArtifactByteAccountingError::ZeroBytes);
        }
        checked_subtract(&self.pending_erasure_bytes, bytes)
    }

    #[must_use]
    pub fn snapshot(&self, now: u64) -> ArtifactOwnerOperationalSnapshotV1 {
        ArtifactOwnerOperationalSnapshotV1 {
            stage_latencies: std::array::from_fn(|index| {
                let stage = ArtifactOwnerStageV1::ALL[index];
                self.stage_latencies[index].snapshot(stage)
            }),
            oldest_pending_attempt_age_seconds: age_seconds(
                now,
                self.oldest_pending_started_at.load(Ordering::Acquire),
            ),
            withdrawal_block_duration_seconds: age_seconds(
                now,
                self.withdrawal_blocked_since.load(Ordering::Acquire),
            ),
            drain_duration_seconds: age_seconds(now, self.drain_started_at.load(Ordering::Acquire)),
            identity_conflicts: self.identity_conflicts.load(Ordering::Relaxed),
            stale_owner_rejections: self.stale_owner_rejections.load(Ordering::Relaxed),
            withdrawal_blocks: self.withdrawal_blocks.load(Ordering::Relaxed),
            persistence_unknown_events: self.persistence_unknown_events.load(Ordering::Relaxed),
            capacity_rejections: self.capacity_rejections.load(Ordering::Relaxed),
            recovery_reconciliation_failures: self
                .recovery_reconciliation_failures
                .load(Ordering::Relaxed),
            owner_epoch_conflicts: self.owner_epoch_conflicts.load(Ordering::Relaxed),
            withdrawal_epoch_conflicts: self.withdrawal_epoch_conflicts.load(Ordering::Relaxed),
            current_pinned_bytes: self.current_pinned_bytes.load(Ordering::Acquire),
            peak_pinned_bytes: self.peak_pinned_bytes.load(Ordering::Relaxed),
            pending_erasure_bytes: self.pending_erasure_bytes.load(Ordering::Acquire),
        }
    }
}

pub struct ArtifactOwnerStageTimerV1<'a> {
    metrics: &'a ArtifactOwnerOperationalMetricsV1,
    stage: ArtifactOwnerStageV1,
    started: Instant,
}

impl Drop for ArtifactOwnerStageTimerV1<'_> {
    fn drop(&mut self) {
        self.metrics
            .record_stage(self.stage, self.started.elapsed());
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ArtifactByteAccountingError {
    ZeroBytes,
    Overflow,
    Underflow,
}

pub struct ArtifactPinLeaseV1 {
    metrics: Arc<ArtifactOwnerOperationalMetricsV1>,
    bytes: u64,
    released: bool,
}

impl ArtifactPinLeaseV1 {
    #[must_use]
    pub const fn bytes(&self) -> u64 {
        self.bytes
    }

    pub fn release(mut self) -> Result<(), ArtifactByteAccountingError> {
        checked_subtract(&self.metrics.current_pinned_bytes, self.bytes)?;
        self.released = true;
        Ok(())
    }
}

impl Drop for ArtifactPinLeaseV1 {
    fn drop(&mut self) {
        if self.released {
            return;
        }
        if checked_subtract(&self.metrics.current_pinned_bytes, self.bytes).is_err() {
            saturating_add(
                &self.metrics.recovery_reconciliation_failures,
                /*value*/ 1,
            );
        }
        self.released = true;
    }
}

pub fn measure_artifact_owner_stage<T, E>(
    metrics: &ArtifactOwnerOperationalMetricsV1,
    stage: ArtifactOwnerStageV1,
    operation: impl FnOnce() -> Result<T, E>,
) -> Result<T, E> {
    let _timer = metrics.start_stage(stage);
    operation()
}

fn checked_add(counter: &AtomicU64, value: u64) -> Result<u64, ArtifactByteAccountingError> {
    let mut current = counter.load(Ordering::Acquire);
    loop {
        let next = current
            .checked_add(value)
            .ok_or(ArtifactByteAccountingError::Overflow)?;
        match counter.compare_exchange_weak(current, next, Ordering::AcqRel, Ordering::Acquire) {
            Ok(_) => return Ok(next),
            Err(observed) => current = observed,
        }
    }
}

fn checked_subtract(counter: &AtomicU64, value: u64) -> Result<(), ArtifactByteAccountingError> {
    let mut current = counter.load(Ordering::Acquire);
    loop {
        let next = current
            .checked_sub(value)
            .ok_or(ArtifactByteAccountingError::Underflow)?;
        match counter.compare_exchange_weak(current, next, Ordering::AcqRel, Ordering::Acquire) {
            Ok(_) => return Ok(()),
            Err(observed) => current = observed,
        }
    }
}

fn saturating_add(counter: &AtomicU64, value: u64) {
    let mut current = counter.load(Ordering::Relaxed);
    loop {
        let next = current.saturating_add(value);
        match counter.compare_exchange_weak(current, next, Ordering::Relaxed, Ordering::Relaxed) {
            Ok(_) => return,
            Err(observed) => current = observed,
        }
    }
}

fn update_maximum(counter: &AtomicU64, candidate: u64) {
    let mut current = counter.load(Ordering::Relaxed);
    while candidate > current {
        match counter.compare_exchange_weak(
            current,
            candidate,
            Ordering::Relaxed,
            Ordering::Relaxed,
        ) {
            Ok(_) => return,
            Err(observed) => current = observed,
        }
    }
}

fn set_earliest(counter: &AtomicU64, candidate: u64) {
    let mut current = counter.load(Ordering::Acquire);
    while current == NONE_TIMESTAMP || candidate < current {
        match counter.compare_exchange_weak(current, candidate, Ordering::AcqRel, Ordering::Acquire)
        {
            Ok(_) => return,
            Err(observed) => current = observed,
        }
    }
}

fn age_seconds(now: u64, since: u64) -> Option<u64> {
    (since != NONE_TIMESTAMP).then(|| now.saturating_sub(since))
}

#[cfg(test)]
#[path = "owner_observability_tests.rs"]
mod tests;
