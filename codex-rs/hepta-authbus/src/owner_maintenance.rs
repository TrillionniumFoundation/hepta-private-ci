use super::AuthBusAdminPort;
use super::AuthBusReadPort;
use crate::AuthBusAuthorityError;
use crate::AuthBusMaintenanceReport;
use crate::AuthBusOperationalSnapshot;
use crate::AuthBusSloPolicy;
use crate::AuthorityMaintenanceConfig;
use crate::AuthorityMaintenanceReport;
use crate::ExpiredReservationSweep;
use crate::SignedTrustedTimeAttestation;
use crate::TrustedTimeSample;

impl AuthBusAdminPort<'_> {
    /// Accepted sweeps retain the owner and finish checkpoint publication even
    /// if their caller stops waiting, like other owner mutations.
    pub async fn sweep_expired_reservations(
        &self,
        time: TrustedTimeSample,
        limit: u32,
    ) -> Result<ExpiredReservationSweep, AuthBusAuthorityError> {
        self.owner
            .mutate(
                || move |host| async move { host.sweep_expired_reservations(time, limit).await },
            )
            .await
    }

    pub async fn run_maintenance(
        &self,
        config: &AuthorityMaintenanceConfig,
        time: TrustedTimeSample,
    ) -> Result<AuthorityMaintenanceReport, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let config = config.clone();
                move |host| async move { host.run_maintenance(&config, time).await }
            })
            .await
    }

    pub async fn run_signed_maintenance(
        &self,
        config: &AuthorityMaintenanceConfig,
        attestation: &SignedTrustedTimeAttestation,
    ) -> Result<AuthorityMaintenanceReport, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let config = config.clone();
                let attestation = SignedTrustedTimeAttestation {
                    claims: attestation.claims.clone(),
                    signature: attestation.signature.clone(),
                };
                move |host| async move { host.run_signed_maintenance(&config, &attestation).await }
            })
            .await
    }

    pub async fn maintenance_tick(
        &self,
        time: TrustedTimeSample,
        limit: u32,
        policy: AuthBusSloPolicy,
    ) -> Result<AuthBusMaintenanceReport, AuthBusAuthorityError> {
        self.owner
            .mutate(|| move |host| async move { host.maintenance_tick(time, limit, policy).await })
            .await
    }
}

impl AuthBusReadPort<'_> {
    /// Inspect one committed read snapshot. This cutoff is diagnostic data and
    /// cannot advance the authority's trusted-time floor.
    pub async fn maintenance_snapshot(
        &self,
        expiry_cutoff_ms: u64,
    ) -> Result<AuthBusOperationalSnapshot, AuthBusAuthorityError> {
        self.owner.state.lease.assert_current()?;
        self.owner
            .state
            .host
            .maintenance_snapshot(expiry_cutoff_ms)
            .await
    }
}
