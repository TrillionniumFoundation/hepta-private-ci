//! Fixed-size process-local latency histograms; snapshots are observational.

use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;

use crate::ArtifactOwnerActionV1;

use super::saturating_add;
use super::update_maximum;

pub const ARTIFACT_OWNER_STAGE_COUNT_V1: usize = 12;
const LATENCY_BUCKET_UPPER_MICROS: [u64; 24] = [
    1,
    2,
    4,
    8,
    16,
    32,
    64,
    128,
    256,
    512,
    1_000,
    2_000,
    4_000,
    8_000,
    16_000,
    32_000,
    64_000,
    125_000,
    250_000,
    500_000,
    1_000_000,
    5_000_000,
    60_000_000,
    u64::MAX,
];

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum ArtifactOwnerStageV1 {
    PayloadEncodeHash,
    PayloadWriteSync,
    CurrentHeadSwitch,
    CheckpointSync,
    StartupRecoveryScan,
    PinnedLoad,
    PublicationTotal,
    RecoveryReconciliation,
    RequestDispatch,
    WithdrawalPersistence,
    Backup,
    DrainTransition,
}

impl ArtifactOwnerStageV1 {
    pub const ALL: [Self; ARTIFACT_OWNER_STAGE_COUNT_V1] = [
        Self::PayloadEncodeHash,
        Self::PayloadWriteSync,
        Self::CurrentHeadSwitch,
        Self::CheckpointSync,
        Self::StartupRecoveryScan,
        Self::PinnedLoad,
        Self::PublicationTotal,
        Self::RecoveryReconciliation,
        Self::RequestDispatch,
        Self::WithdrawalPersistence,
        Self::Backup,
        Self::DrainTransition,
    ];

    pub(super) const fn index(self) -> usize {
        match self {
            Self::PayloadEncodeHash => 0,
            Self::PayloadWriteSync => 1,
            Self::CurrentHeadSwitch => 2,
            Self::CheckpointSync => 3,
            Self::StartupRecoveryScan => 4,
            Self::PinnedLoad => 5,
            Self::PublicationTotal => 6,
            Self::RecoveryReconciliation => 7,
            Self::RequestDispatch => 8,
            Self::WithdrawalPersistence => 9,
            Self::Backup => 10,
            Self::DrainTransition => 11,
        }
    }

    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::PayloadEncodeHash => "payload_encode_hash",
            Self::PayloadWriteSync => "payload_write_sync",
            Self::CurrentHeadSwitch => "current_head_switch",
            Self::CheckpointSync => "checkpoint_sync",
            Self::StartupRecoveryScan => "startup_recovery_scan",
            Self::PinnedLoad => "pinned_load",
            Self::PublicationTotal => "publication_total",
            Self::RecoveryReconciliation => "recovery_reconciliation",
            Self::RequestDispatch => "request_dispatch",
            Self::WithdrawalPersistence => "withdrawal_persistence",
            Self::Backup => "backup",
            Self::DrainTransition => "drain_transition",
        }
    }
}

/// Selects a bounded observation stage without authorizing the action.
#[must_use]
pub const fn stage_for_artifact_owner_action(
    action: ArtifactOwnerActionV1,
) -> ArtifactOwnerStageV1 {
    match action {
        ArtifactOwnerActionV1::Publish => ArtifactOwnerStageV1::PublicationTotal,
        ArtifactOwnerActionV1::RecoverPublish => ArtifactOwnerStageV1::RecoveryReconciliation,
        ArtifactOwnerActionV1::InstallWithdrawalFrontier => {
            ArtifactOwnerStageV1::WithdrawalPersistence
        }
        ArtifactOwnerActionV1::Backup => ArtifactOwnerStageV1::Backup,
        ArtifactOwnerActionV1::Shutdown => ArtifactOwnerStageV1::DrainTransition,
        ArtifactOwnerActionV1::Health
        | ArtifactOwnerActionV1::Ready
        | ArtifactOwnerActionV1::Status
        | ArtifactOwnerActionV1::Metrics
        | ArtifactOwnerActionV1::ReloadAuthz => ArtifactOwnerStageV1::RequestDispatch,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ArtifactOwnerLatencySnapshotV1 {
    pub stage: ArtifactOwnerStageV1,
    pub samples: u64,
    pub total_micros: u64,
    pub maximum_micros: u64,
    pub p50_upper_micros: u64,
    pub p95_upper_micros: u64,
    pub p99_upper_micros: u64,
}

#[derive(Debug)]
pub(super) struct LatencyHistogramV1 {
    buckets: [AtomicU64; LATENCY_BUCKET_UPPER_MICROS.len()],
    samples: AtomicU64,
    total_micros: AtomicU64,
    maximum_micros: AtomicU64,
}

impl Default for LatencyHistogramV1 {
    fn default() -> Self {
        Self {
            buckets: std::array::from_fn(|_| AtomicU64::new(/*v*/ 0)),
            samples: AtomicU64::new(/*v*/ 0),
            total_micros: AtomicU64::new(/*v*/ 0),
            maximum_micros: AtomicU64::new(/*v*/ 0),
        }
    }
}

impl LatencyHistogramV1 {
    pub(super) fn record(&self, elapsed: Duration) {
        let micros = u64::try_from(elapsed.as_micros()).unwrap_or(u64::MAX);
        saturating_add(&self.samples, /*value*/ 1);
        saturating_add(&self.total_micros, micros);
        update_maximum(&self.maximum_micros, micros);
        let bucket = LATENCY_BUCKET_UPPER_MICROS
            .iter()
            .position(|upper| micros <= *upper)
            .unwrap_or(LATENCY_BUCKET_UPPER_MICROS.len() - 1);
        saturating_add(&self.buckets[bucket], /*value*/ 1);
    }

    pub(super) fn snapshot(&self, stage: ArtifactOwnerStageV1) -> ArtifactOwnerLatencySnapshotV1 {
        let samples = self.samples.load(Ordering::Relaxed);
        let maximum_micros = self.maximum_micros.load(Ordering::Relaxed);
        ArtifactOwnerLatencySnapshotV1 {
            stage,
            samples,
            total_micros: self.total_micros.load(Ordering::Relaxed),
            maximum_micros,
            p50_upper_micros: self.percentile(samples, /*percent*/ 50, maximum_micros),
            p95_upper_micros: self.percentile(samples, /*percent*/ 95, maximum_micros),
            p99_upper_micros: self.percentile(samples, /*percent*/ 99, maximum_micros),
        }
    }

    fn percentile(&self, samples: u64, percent: u64, maximum_micros: u64) -> u64 {
        if samples == 0 {
            return 0;
        }
        // A u64 sample count times a u64 percentile fits exactly in u128.
        let target = u128::from(samples)
            .saturating_mul(u128::from(percent))
            .div_ceil(/*rhs*/ 100)
            .max(/*other*/ 1);
        let mut observed = 0u64;
        for (index, counter) in self.buckets.iter().enumerate() {
            observed = observed.saturating_add(counter.load(Ordering::Relaxed));
            if u128::from(observed) >= target {
                let upper = LATENCY_BUCKET_UPPER_MICROS[index];
                return if upper == u64::MAX {
                    maximum_micros
                } else {
                    upper
                };
            }
        }
        maximum_micros
    }
}

#[cfg(test)]
#[path = "owner_observability_latency_tests.rs"]
mod tests;
