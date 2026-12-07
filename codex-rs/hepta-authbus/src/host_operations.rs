//! Bounded operational work under the host's complete mutation/checkpoint fence.

use super::AuthBusAuthorityHost;
use crate::AuthBusAuthorityError;
use crate::AuthorityMaintenanceConfig;
use crate::AuthorityMaintenanceReport;
use crate::AuthorityOperationalSnapshot;
use crate::TrustedTimeSample;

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
        let result = async {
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
        .await;
        let (sweep, compacted) = self.finish(&writer, result).await?;
        let snapshot = self.store.operational_snapshot(now_ms).await?;
        Ok(AuthorityMaintenanceReport::from_parts(
            config, sweep, compacted, snapshot,
        ))
    }
}
