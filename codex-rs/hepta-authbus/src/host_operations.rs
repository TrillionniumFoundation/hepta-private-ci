//! Bounded operational work under the host's complete mutation/checkpoint fence.

use super::AuthBusAuthorityHost;
use crate::AuthBusAuthorityError;
use crate::AuthorityMaintenanceConfig;
use crate::AuthorityMaintenanceReport;
use crate::AuthorityOperationalSnapshot;
use crate::ExpiredReservationSweep;
use crate::SignedTrustedTimeAttestation;
use crate::TrustedTimeSample;
use tokio::sync::MutexGuard;

impl AuthBusAuthorityHost {
    /// Read one coherent database snapshot without acknowledging or repairing
    /// pending durability work. Dirty/recovery flags remain visible to operators.
    pub async fn operational_snapshot(
        &self,
        now_ms: u64,
    ) -> Result<AuthorityOperationalSnapshot, AuthBusAuthorityError> {
        let _writer = self.writer_fence.lock().await;
        self.store.operational_snapshot(now_ms).await
    }

    /// Run one bounded expiry sweep and one bounded terminal compaction. The
    /// report is returned only after publishing every committed mutation, and
    /// its snapshot is taken before another host writer can begin.
    pub async fn run_maintenance(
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
        let writer = self.begin_write().await?;
        let result = self.maintenance_mutations(&writer, config, time).await;
        self.finish_maintenance(&writer, config, now_ms, result)
            .await
    }

    /// Verify the current TrustedTime issuer and signature while retaining the
    /// issuer gate through the complete writer/checkpoint transaction. Periodic
    /// maintenance never invokes startup-only crash reconciliation.
    pub async fn run_signed_maintenance(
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
        let _issuer_read = self.issuer_gate.read().await;
        let writer = self.begin_write().await?;
        let result = async {
            // A fresh maintenance observation must advance durable time even
            // after this task or owner restarts. General time observation and
            // reconciliation retain their separate exact-replay semantics.
            // Both the read and observation are inside the same writer fence;
            // this precondition alone never authorizes a signed attestation.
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
            self.maintenance_mutations(&writer, config, time).await
        }
        .await;
        self.finish_maintenance(&writer, config, now_ms, result)
            .await
    }

    async fn maintenance_mutations(
        &self,
        _writer: &MutexGuard<'_, ()>,
        config: &AuthorityMaintenanceConfig,
        time: TrustedTimeSample,
    ) -> Result<(ExpiredReservationSweep, u32), AuthBusAuthorityError> {
        let sweep = self
            .store
            .reconcile_expired_reservations(time, config.sweep_limit)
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
        writer: &MutexGuard<'_, ()>,
        config: &AuthorityMaintenanceConfig,
        now_ms: u64,
        result: Result<(ExpiredReservationSweep, u32), AuthBusAuthorityError>,
    ) -> Result<AuthorityMaintenanceReport, AuthBusAuthorityError> {
        let (sweep, compacted) = self.finish(writer, result).await?;
        let snapshot = self.store.operational_snapshot(now_ms).await?;
        Ok(AuthorityMaintenanceReport::from_parts(
            config, sweep, compacted, snapshot,
        ))
    }
}

#[cfg(all(test, unix))]
#[path = "host_maintenance_tests.rs"]
mod tests;
