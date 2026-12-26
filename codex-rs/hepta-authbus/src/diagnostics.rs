//! Bounded process-local observations of the actual authority owner queue.
//! These snapshots are diagnostics, not durable receipts or mutation authority.
//! No request identities, payloads, keys or unbounded error strings are retained.

use std::sync::Mutex;
use std::time::Duration;

use serde::Serialize;

use crate::AuthBusAuthorityError;

/// The requested domain transition, not incidental trusted-time metadata.
/// Unknown outcomes require durable readback before retrying the same identity.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum AuthBusMutationDisposition {
    NotStarted,
    Rejected,
    Committed,
    ReconcileRequired,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum AuthBusBlockingReason {
    OwnerActive,
    OwnerFenced,
    CheckpointUnavailable,
    CheckpointDrift,
    RecoveryRequired,
    RevisionConflict,
    Capacity,
    StorageUnavailable,
    Cancelled,
    Rejected,
}

impl AuthBusAuthorityError {
    /// A bounded observation label. It grants no authority and classifies no
    /// committed outcome without the corresponding actual command observation.
    pub fn blocking_reason(&self) -> AuthBusBlockingReason {
        use AuthBusBlockingReason as Reason;
        match self {
            Self::WriterLeaseHeld => Reason::OwnerActive,
            Self::WriterLeaseLost => Reason::OwnerFenced,
            Self::UnsafeCheckpoint => Reason::CheckpointUnavailable,
            Self::RollbackDetected => Reason::CheckpointDrift,
            Self::RecoveryRequired => Reason::RecoveryRequired,
            Self::RevisionConflict
            | Self::IdempotencyConflict
            | Self::StalePolicyRevision
            | Self::KeyEpochRegression => Reason::RevisionConflict,
            Self::CapacityExceeded | Self::QuotaExceeded => Reason::Capacity,
            Self::Storage(_) => Reason::StorageUnavailable,
            Self::CryptoProfileMismatch
            | Self::InvalidInput(_)
            | Self::CorruptState(_)
            | Self::NotFound
            | Self::AlreadyExists
            | Self::QuotaMissing
            | Self::ReservationMissing
            | Self::SettlementIssuerMismatch
            | Self::SettlementIssuerRevoked
            | Self::SettlementEvidenceMismatch
            | Self::InvalidSettlementEvidence
            | Self::InvalidSettlementSignature
            | Self::ObservedCostExceedsReservation
            | Self::InvalidIssuerRegistry
            | Self::IssuerMissing
            | Self::TrustedTimeIssuerMismatch
            | Self::InvalidTrustedTimeSignature
            | Self::InvalidTrustedTimeFreshness
            | Self::InvalidTransition
            | Self::ClockRollback
            | Self::TimeConflict
            | Self::PolicyMissing
            | Self::PolicyUnavailable
            | Self::PolicyInUse => Reason::Rejected,
        }
    }
}

/// Non-cumulative buckets, in microseconds. Quantiles are bucket UPPER BOUNDS,
/// not exact samples; overflow returns None rather than a fabricated bound.
#[derive(Clone, Debug, Default, Eq, PartialEq, Serialize)]
pub struct LatencyDistribution {
    pub samples: u64,
    pub total_micros: u64,
    pub max_micros: u64,
    pub buckets: [u64; 16],
}

impl LatencyDistribution {
    pub const UPPER_BOUNDS_MICROS: [u64; 16] = [
        1,
        10,
        100,
        500,
        1_000,
        5_000,
        10_000,
        50_000,
        100_000,
        500_000,
        1_000_000,
        5_000_000,
        10_000_000,
        30_000_000,
        60_000_000,
        u64::MAX,
    ];

    pub(crate) fn observe(&mut self, duration: Duration) {
        let micros = u64::try_from(duration.as_micros()).unwrap_or(u64::MAX);
        let index = Self::UPPER_BOUNDS_MICROS
            .iter()
            .position(|upper| micros <= *upper)
            .unwrap_or(/*default*/ 15);
        self.samples = self.samples.saturating_add(/*rhs*/ 1);
        self.total_micros = self.total_micros.saturating_add(micros);
        self.max_micros = self.max_micros.max(micros);
        self.buckets[index] = self.buckets[index].saturating_add(/*rhs*/ 1);
    }

    pub fn percentile_upper_bound_micros(&self, percentile: u8) -> Option<u64> {
        if self.samples == 0 || percentile == 0 || percentile > 100 {
            return None;
        }
        let target = (u128::from(self.samples) * u128::from(percentile)).div_ceil(/*rhs*/ 100);
        let mut count = 0_u128;
        for (bucket, upper) in self.buckets.iter().zip(Self::UPPER_BOUNDS_MICROS) {
            count += u128::from(*bucket);
            if count >= target {
                return (upper != u64::MAX).then_some(upper);
            }
        }
        None
    }
}

/// Queue and checkpoint observations for one live process owner instance.
/// A cancelled waiter and the later completion of its accepted command are
/// counted separately. Successful checkpoint-only commands have no domain
/// commit result and use completed_without_domain_result.
#[derive(Clone, Debug, Default, Eq, PartialEq, Serialize)]
pub struct AuthBusOwnerDiagnostics {
    pub attempts: u64,
    pub waiting: u64,
    pub in_flight: u64,
    pub committed: u64,
    pub rejected: u64,
    pub not_started: u64,
    pub reconcile_required: u64,
    pub completed_without_domain_result: u64,
    pub checkpoint_pending_returns: u64,
    pub cancelled: u64,
    pub abandoned_commands: u64,
    pub checkpoint_sync_failures: u64,
    pub revision_conflicts: u64,
    pub storage_failures: u64,
    pub checkpoint_pending: bool,
    pub last_blocking_reason: Option<AuthBusBlockingReason>,
    pub operation_latency: LatencyDistribution,
    pub gate_wait_latency: LatencyDistribution,
    pub checkpoint_latency: LatencyDistribution,
}

#[derive(Default)]
pub(crate) struct OwnerDiagnostics(Mutex<AuthBusOwnerDiagnostics>);

impl OwnerDiagnostics {
    pub(crate) fn with<R>(&self, f: impl FnOnce(&mut AuthBusOwnerDiagnostics) -> R) -> R {
        let mut state = self
            .0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        f(&mut state)
    }

    pub(crate) fn snapshot(&self) -> AuthBusOwnerDiagnostics {
        self.with(|state| state.clone())
    }
}

pub(crate) fn failed_domain(error: &AuthBusAuthorityError) -> AuthBusMutationDisposition {
    match error {
        AuthBusAuthorityError::Storage(_)
        | AuthBusAuthorityError::CorruptState(_)
        | AuthBusAuthorityError::WriterLeaseLost
        | AuthBusAuthorityError::RollbackDetected
        | AuthBusAuthorityError::RecoveryRequired
        | AuthBusAuthorityError::UnsafeCheckpoint => AuthBusMutationDisposition::ReconcileRequired,
        AuthBusAuthorityError::CryptoProfileMismatch
        | AuthBusAuthorityError::InvalidInput(_)
        | AuthBusAuthorityError::NotFound
        | AuthBusAuthorityError::AlreadyExists
        | AuthBusAuthorityError::RevisionConflict
        | AuthBusAuthorityError::IdempotencyConflict
        | AuthBusAuthorityError::QuotaMissing
        | AuthBusAuthorityError::QuotaExceeded
        | AuthBusAuthorityError::ReservationMissing
        | AuthBusAuthorityError::SettlementIssuerMismatch
        | AuthBusAuthorityError::SettlementIssuerRevoked
        | AuthBusAuthorityError::SettlementEvidenceMismatch
        | AuthBusAuthorityError::InvalidSettlementEvidence
        | AuthBusAuthorityError::InvalidSettlementSignature
        | AuthBusAuthorityError::ObservedCostExceedsReservation
        | AuthBusAuthorityError::InvalidIssuerRegistry
        | AuthBusAuthorityError::IssuerMissing
        | AuthBusAuthorityError::KeyEpochRegression
        | AuthBusAuthorityError::TrustedTimeIssuerMismatch
        | AuthBusAuthorityError::InvalidTrustedTimeSignature
        | AuthBusAuthorityError::InvalidTrustedTimeFreshness
        | AuthBusAuthorityError::InvalidTransition
        | AuthBusAuthorityError::ClockRollback
        | AuthBusAuthorityError::TimeConflict
        | AuthBusAuthorityError::PolicyMissing
        | AuthBusAuthorityError::PolicyUnavailable
        | AuthBusAuthorityError::StalePolicyRevision
        | AuthBusAuthorityError::CapacityExceeded
        | AuthBusAuthorityError::WriterLeaseHeld
        | AuthBusAuthorityError::PolicyInUse => AuthBusMutationDisposition::Rejected,
    }
}

#[cfg(test)]
#[path = "diagnostics_tests.rs"]
mod tests;
