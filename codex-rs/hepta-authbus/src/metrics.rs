//! Bounded, label-free Prometheus exposition from a single committed snapshot.
//! The supervisor supplies transport health; this module never invents an `up`
//! signal or exports identifiers, paths, claims, keys, signatures, or payloads.

use std::fmt::Write as _;

use crate::AuthBusOperationalSnapshot;

impl AuthBusOperationalSnapshot {
    /// Render one coherent snapshot. The exporter must publish this response
    /// atomically, retain observed_at_ms unchanged, and report transport failure
    /// separately. Re-serving an old snapshot cannot refresh its observation time.
    pub fn prometheus_text(&self) -> Result<String, std::fmt::Error> {
        let values = [
            ("hepta_authbus_observed_at_ms", self.observed_at_ms),
            (
                "hepta_authbus_checkpoint_generation",
                self.checkpoint_generation,
            ),
            (
                "hepta_authbus_checkpoint_dirty",
                u64::from(self.checkpoint_dirty),
            ),
            (
                "hepta_authbus_recovery_required",
                u64::from(self.recovery_required),
            ),
            (
                "hepta_authbus_active_reservations",
                self.active_reservations,
            ),
            (
                "hepta_authbus_expired_active_reservations",
                self.expired_active_reservations,
            ),
            (
                "hepta_authbus_indeterminate_reservations",
                self.indeterminate_reservations,
            ),
            (
                "hepta_authbus_oldest_active_reservation_age_ms",
                self.oldest_active_reservation_age_ms,
            ),
            ("hepta_authbus_quota_available", self.quota_available),
            ("hepta_authbus_quota_reserved", self.quota_reserved),
            ("hepta_authbus_quota_consumed", self.quota_consumed),
            (
                "hepta_authbus_quota_utilization_basis_points",
                self.quota_utilization_basis_points,
            ),
            (
                "hepta_authbus_active_issuer_epochs",
                self.active_issuer_epochs,
            ),
            (
                "hepta_authbus_revoked_issuer_epochs",
                self.revoked_issuer_epochs,
            ),
            (
                "hepta_authbus_retired_issuer_epochs",
                self.retired_issuer_epochs,
            ),
        ];
        let mut text = String::with_capacity(/*capacity*/ 4096);
        for (name, value) in values {
            writeln!(&mut text, "# HELP {name} AuthBus committed snapshot gauge.")?;
            writeln!(&mut text, "# TYPE {name} gauge")?;
            writeln!(&mut text, "{name} {value}")?;
        }
        Ok(text)
    }
}

#[cfg(test)]
#[path = "metrics_tests.rs"]
mod tests;
