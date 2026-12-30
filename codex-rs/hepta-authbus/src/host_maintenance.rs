//! Bounded maintenance runs inside the public owner's accepted mutation queue.

use super::AuthBusAuthorityHost;
use crate::AuthBusAuthorityError;
use crate::AuthBusMaintenanceReport;
use crate::AuthBusOperationalSnapshot;
use crate::AuthBusSloPolicy;
use crate::AuthorityMaintenanceConfig;
use crate::AuthorityMaintenanceReport;
use crate::ExpiredReservationSweep;
use crate::SignedTrustedTimeAttestation;
use crate::TrustedTimeSample;

impl AuthBusAuthorityHost {
    pub(crate) async fn maintenance_snapshot(
        &self,
        expiry_cutoff_ms: u64,
    ) -> Result<AuthBusOperationalSnapshot, AuthBusAuthorityError> {
        self.store.maintenance_snapshot(expiry_cutoff_ms).await
    }

    pub(crate) async fn sweep_expired_reservations(
        &self,
        time: TrustedTimeSample,
        limit: u32,
    ) -> Result<ExpiredReservationSweep, AuthBusAuthorityError> {
        let result = self.store.sweep_expired_reservations(time, limit).await;
        self.finish(result).await
    }

    pub(crate) async fn run_maintenance(
        &self,
        config: &AuthorityMaintenanceConfig,
        time: TrustedTimeSample,
    ) -> Result<AuthorityMaintenanceReport, AuthBusAuthorityError> {
        config.validate()?;
        let now_ms = time.wall_time_ms();
        if config.terminal_compaction_before_ms > now_ms {
            return Err(AuthBusAuthorityError::InvalidInput(
                "terminal compaction cutoff exceeds trusted time",
            ));
        }
        let result = self.maintenance_mutations(config, time).await;
        self.finish_maintenance(config, now_ms, result).await
    }

    pub(crate) async fn run_signed_maintenance(
        &self,
        config: &AuthorityMaintenanceConfig,
        attestation: &SignedTrustedTimeAttestation,
    ) -> Result<AuthorityMaintenanceReport, AuthBusAuthorityError> {
        config.validate()?;
        let now_ms = attestation.claims.wall_time_ms;
        if config.terminal_compaction_before_ms > now_ms {
            return Err(AuthBusAuthorityError::InvalidInput(
                "terminal compaction cutoff exceeds trusted time",
            ));
        }
        // Issuer changes and this entire operation use the same owner queue.
        // The durable monotone check supplements the existing signature and
        // challenge verification; it cannot authorize an attestation by itself.
        let result = async {
            if let Some(previous) = self.store.last_trusted_time().await?
                && (attestation.claims.source_revision <= previous.source_revision()
                    || attestation.claims.wall_time_ms < previous.wall_time_ms())
            {
                return Err(AuthBusAuthorityError::InvalidInput(
                    "signed maintenance requires a fresh monotone durable time attestation",
                ));
            }
            let time = self
                .store
                .observe_trusted_time_attestation(attestation)
                .await?;
            self.maintenance_mutations(config, time).await
        }
        .await;
        self.finish_maintenance(config, now_ms, result).await
    }

    async fn maintenance_mutations(
        &self,
        config: &AuthorityMaintenanceConfig,
        time: TrustedTimeSample,
    ) -> Result<(ExpiredReservationSweep, u32), AuthBusAuthorityError> {
        let sweep = self
            .store
            .sweep_expired_reservations(time, config.sweep_limit)
            .await?;
        let compacted = self
            .store
            .compact_terminal_reservations(
                config.terminal_compaction_before_ms,
                config.terminal_compaction_limit,
            )
            .await?;
        Ok((sweep, compacted))
    }

    async fn finish_maintenance(
        &self,
        config: &AuthorityMaintenanceConfig,
        now_ms: u64,
        result: Result<(ExpiredReservationSweep, u32), AuthBusAuthorityError>,
    ) -> Result<AuthorityMaintenanceReport, AuthBusAuthorityError> {
        // Publish even when a later maintenance phase failed after a commit.
        // A compound maintenance error cannot prove that its earlier phases
        // did not commit; retain that distinction in the queue observation.
        crate::owner::record_partial_maintenance(&result);
        let (sweep, compacted) = self.finish(result).await?;
        let snapshot = self.store.operational_snapshot(now_ms).await?;
        Ok(AuthorityMaintenanceReport::from_parts(
            config, sweep, compacted, snapshot,
        ))
    }

    pub(crate) async fn maintenance_tick(
        &self,
        time: TrustedTimeSample,
        limit: u32,
        policy: AuthBusSloPolicy,
    ) -> Result<AuthBusMaintenanceReport, AuthBusAuthorityError> {
        if limit == 0 || limit > 1024 {
            return Err(AuthBusAuthorityError::InvalidInput(
                "authority worker batch must be in 1..=1024",
            ));
        }
        let policy = policy.validate()?;
        let now_ms = time.wall_time_ms();
        // Restart reconciliation belongs only to opening the owner. In
        // particular, an unexpired live dispatch is never reclassified here.
        let result = self.store.sweep_expired_reservations(time, limit).await;
        let expired_reservation_sweep = self.finish(result).await?;
        let snapshot = self.store.maintenance_snapshot(now_ms).await?;
        let recovery_complete = !snapshot.recovery_required;
        let alerts = snapshot.evaluate(policy)?;
        Ok(AuthBusMaintenanceReport {
            recovery_complete,
            expired_reservation_sweep,
            snapshot,
            alerts,
        })
    }
}

#[cfg(test)]
#[cfg(unix)]
#[path = "maintenance_tests.rs"]
mod tests;
