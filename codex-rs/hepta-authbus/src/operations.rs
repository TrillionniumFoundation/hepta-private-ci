use serde::Serialize;

use crate::AuthBusAuthorityError;
use crate::AuthorityOperationalSnapshot;
use crate::ExpiredReservationSweep;

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum AuthBusAlertSeverity {
    Warning,
    Critical,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum AuthBusAlertKind {
    CheckpointDirty,
    RecoveryRequired,
    ExpiredActiveReservation,
    IndeterminateReservation,
    ActiveReservationCapacity,
    QuotaUtilization,
    OldestActiveReservation,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct AuthBusOperationalAlert {
    pub kind: AuthBusAlertKind,
    pub severity: AuthBusAlertSeverity,
    pub observed: u64,
    pub threshold: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub struct AuthBusSloPolicy {
    pub max_indeterminate_reservations: u64,
    pub max_active_reservations: u64,
    pub max_quota_utilization_basis_points: u64,
    pub max_oldest_active_reservation_age_ms: u64,
}

impl AuthBusSloPolicy {
    pub const PRODUCTION: Self = Self {
        max_indeterminate_reservations: 0,
        max_active_reservations: 13_107,
        max_quota_utilization_basis_points: 9_000,
        max_oldest_active_reservation_age_ms: 120_000,
    };

    pub fn validate(self) -> Result<Self, AuthBusAuthorityError> {
        if self.max_active_reservations == 0
            || self.max_active_reservations > 16_384
            || self.max_quota_utilization_basis_points == 0
            || self.max_quota_utilization_basis_points > 10_000
            || self.max_oldest_active_reservation_age_ms == 0
        {
            return Err(AuthBusAuthorityError::InvalidInput(
                "AuthBus SLO policy is outside supported bounds",
            ));
        }
        Ok(self)
    }
}

impl Default for AuthBusSloPolicy {
    fn default() -> Self {
        Self::PRODUCTION
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct AuthBusOperationalSnapshot {
    pub observed_at_ms: u64,
    pub checkpoint_generation: u64,
    pub checkpoint_dirty: bool,
    pub recovery_required: bool,
    pub active_reservations: u64,
    pub expired_active_reservations: u64,
    pub indeterminate_reservations: u64,
    pub oldest_active_reservation_age_ms: u64,
    pub quota_available: u64,
    pub quota_reserved: u64,
    pub quota_consumed: u64,
    pub quota_utilization_basis_points: u64,
    pub active_issuer_epochs: u64,
    pub revoked_issuer_epochs: u64,
    pub retired_issuer_epochs: u64,
}

impl AuthBusOperationalSnapshot {
    pub fn evaluate(
        &self,
        policy: AuthBusSloPolicy,
    ) -> Result<Vec<AuthBusOperationalAlert>, AuthBusAuthorityError> {
        let policy = policy.validate()?;
        let mut alerts = Vec::new();
        if self.checkpoint_dirty {
            alerts.push(alert(
                AuthBusAlertKind::CheckpointDirty,
                AuthBusAlertSeverity::Critical,
                /*observed*/ 1,
                /*threshold*/ 0,
            ));
        }
        if self.recovery_required {
            alerts.push(alert(
                AuthBusAlertKind::RecoveryRequired,
                AuthBusAlertSeverity::Critical,
                /*observed*/ 1,
                /*threshold*/ 0,
            ));
        }
        if self.expired_active_reservations > 0 {
            alerts.push(alert(
                AuthBusAlertKind::ExpiredActiveReservation,
                AuthBusAlertSeverity::Critical,
                self.expired_active_reservations,
                /*threshold*/ 0,
            ));
        }
        if self.indeterminate_reservations > policy.max_indeterminate_reservations {
            alerts.push(alert(
                AuthBusAlertKind::IndeterminateReservation,
                AuthBusAlertSeverity::Warning,
                self.indeterminate_reservations,
                policy.max_indeterminate_reservations,
            ));
        }
        if self.active_reservations >= policy.max_active_reservations {
            alerts.push(alert(
                AuthBusAlertKind::ActiveReservationCapacity,
                AuthBusAlertSeverity::Warning,
                self.active_reservations,
                policy.max_active_reservations,
            ));
        }
        if self.quota_utilization_basis_points >= policy.max_quota_utilization_basis_points {
            alerts.push(alert(
                AuthBusAlertKind::QuotaUtilization,
                AuthBusAlertSeverity::Warning,
                self.quota_utilization_basis_points,
                policy.max_quota_utilization_basis_points,
            ));
        }
        if self.oldest_active_reservation_age_ms >= policy.max_oldest_active_reservation_age_ms {
            alerts.push(alert(
                AuthBusAlertKind::OldestActiveReservation,
                AuthBusAlertSeverity::Warning,
                self.oldest_active_reservation_age_ms,
                policy.max_oldest_active_reservation_age_ms,
            ));
        }
        Ok(alerts)
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct AuthBusMaintenanceReport {
    pub recovery_complete: bool,
    pub expired_reservation_sweep: ExpiredReservationSweep,
    pub snapshot: AuthBusOperationalSnapshot,
    pub alerts: Vec<AuthBusOperationalAlert>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AuthorityAlert {
    CheckpointDirty,
    RecoveryRequired,
    ExpiredReservationBacklog { count: u64 },
    IndeterminateReservationBacklog { count: u64 },
    ActiveReservationCapacity { active: u64, threshold: u64 },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AuthorityMaintenanceConfig {
    pub sweep_limit: u32,
    pub terminal_compaction_limit: u32,
    pub terminal_compaction_before_ms: u64,
    pub active_reservation_warning: u64,
    pub expired_reservation_warning: u64,
    pub indeterminate_reservation_warning: u64,
}

impl AuthorityMaintenanceConfig {
    pub fn validate(&self) -> Result<(), AuthBusAuthorityError> {
        if self.sweep_limit == 0
            || self.sweep_limit > 1024
            || self.terminal_compaction_limit == 0
            || self.terminal_compaction_limit > 1024
            || self.terminal_compaction_before_ms == 0
            || self.active_reservation_warning == 0
            || self.expired_reservation_warning == 0
            || self.indeterminate_reservation_warning == 0
        {
            return Err(AuthBusAuthorityError::InvalidInput(
                "authority maintenance bounds must be non-zero and batches <= 1024",
            ));
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AuthorityMaintenanceReport {
    pub sweep: ExpiredReservationSweep,
    pub compacted_terminal_reservations: u32,
    pub snapshot: AuthorityOperationalSnapshot,
    pub alerts: Vec<AuthorityAlert>,
}

impl AuthorityMaintenanceReport {
    pub(crate) fn from_parts(
        config: &AuthorityMaintenanceConfig,
        sweep: ExpiredReservationSweep,
        compacted_terminal_reservations: u32,
        snapshot: AuthorityOperationalSnapshot,
    ) -> Self {
        let mut alerts = Vec::new();
        if snapshot.checkpoint_dirty {
            alerts.push(AuthorityAlert::CheckpointDirty);
        }
        if snapshot.recovery_required {
            alerts.push(AuthorityAlert::RecoveryRequired);
        }
        if snapshot.expired_active_reservations >= config.expired_reservation_warning {
            alerts.push(AuthorityAlert::ExpiredReservationBacklog {
                count: snapshot.expired_active_reservations,
            });
        }
        if snapshot.indeterminate_reservations >= config.indeterminate_reservation_warning {
            alerts.push(AuthorityAlert::IndeterminateReservationBacklog {
                count: snapshot.indeterminate_reservations,
            });
        }
        if snapshot.active_reservations >= config.active_reservation_warning {
            alerts.push(AuthorityAlert::ActiveReservationCapacity {
                active: snapshot.active_reservations,
                threshold: config.active_reservation_warning,
            });
        }
        Self {
            sweep,
            compacted_terminal_reservations,
            snapshot,
            alerts,
        }
    }
}

fn alert(
    kind: AuthBusAlertKind,
    severity: AuthBusAlertSeverity,
    observed: u64,
    threshold: u64,
) -> AuthBusOperationalAlert {
    AuthBusOperationalAlert {
        kind,
        severity,
        observed,
        threshold,
    }
}
