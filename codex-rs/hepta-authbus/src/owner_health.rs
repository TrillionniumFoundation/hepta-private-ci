//! Health reads and maintenance use the existing owner lease and mutation queue.

use codex_hepta_types::AuthorityPosture;

use super::AuthBusAdminPort;
use super::AuthBusReadPort;
use crate::AuthBusAuthorityError;
use crate::AuthBusHealthMaintenanceReport;
use crate::AuthBusHealthSnapshot;
use crate::AuthBusSloThresholds;
use crate::AuthorityMaintenanceConfig;
use crate::TrustedTimeSample;

impl AuthBusReadPort<'_> {
    /// The observation time is diagnostic input. Expiry counts use only the
    /// persisted trusted-time floor; this read cannot advance authority time.
    pub async fn health_snapshot(
        &self,
        observed_at_ms: u64,
    ) -> Result<AuthBusHealthSnapshot, AuthBusAuthorityError> {
        self.owner.state.lease.assert_current()?;
        let snapshot = self
            .owner
            .state
            .host
            .health_snapshot(observed_at_ms)
            .await?;
        self.owner.state.lease.assert_current()?;
        Ok(snapshot)
    }
}

impl AuthBusAdminPort<'_> {
    /// Run the existing bounded maintenance operation, publish its checkpoint,
    /// and observe health before the same owner queue accepts another mutation.
    pub async fn run_maintenance_with_health(
        &self,
        config: &AuthorityMaintenanceConfig,
        time: TrustedTimeSample,
        observed_at_ms: u64,
        thresholds: AuthBusSloThresholds,
    ) -> Result<AuthBusHealthMaintenanceReport, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let config = config.clone();
                move |host| async move {
                    let maintenance = host.run_maintenance(&config, time).await?;
                    let health = host.health_snapshot(observed_at_ms).await?;
                    let alerts = health.alerts(observed_at_ms, thresholds);
                    Ok(AuthBusHealthMaintenanceReport {
                        maintenance,
                        health,
                        alerts,
                        authority: AuthorityPosture::DENY_ALL,
                    })
                }
            })
            .await
    }
}
