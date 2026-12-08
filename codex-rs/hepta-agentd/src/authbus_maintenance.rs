//! Required Agentd lifecycle for explicitly configured AuthBus maintenance.

use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_authbus::AuthBusAuthorityHost;
use codex_hepta_authbus::AuthorityMaintenanceConfig;
use codex_hepta_authbus::IssuerLifecycleState;
use codex_hepta_authbus::IssuerPurpose;
use codex_hepta_authbus::SignedTrustedTimeAttestation;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use tokio::time::MissedTickBehavior;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

use crate::AgentdAuthBusMaintenanceMetrics;
use crate::AgentdAuthBusMaintenanceObservation;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdState;
use crate::RuntimeTasks;

/// An explicitly installed observational source of independently signed time.
/// It receives no authority store or signer key. Requests may be cancelled;
/// implementations must not start unowned work or require an external effect.
pub trait AgentdAuthBusTimeSource: Send + Sync {
    fn attestation<'a>(
        &'a self,
        identity: &'a AgentdIdentity,
    ) -> Pin<Box<dyn Future<Output = Result<SignedTrustedTimeAttestation, AgentdError>> + Send + 'a>>;
}

/// Identity-bound composition input. The compaction cutoff is an explicit
/// approved absolute timestamp; the worker never invents a retention window.
pub struct AgentdAuthBusMaintenanceConfig {
    identity: AgentdIdentity,
    issuer_id: StableId,
    key_epoch: Generation,
    source: Arc<dyn AgentdAuthBusTimeSource>,
    maintenance: AuthorityMaintenanceConfig,
    interval: Duration,
    metrics: Arc<AgentdAuthBusMaintenanceMetrics>,
}

impl AgentdAuthBusMaintenanceConfig {
    pub fn new(
        identity: &AgentdIdentity,
        issuer_id: StableId,
        key_epoch: Generation,
        source: Arc<dyn AgentdAuthBusTimeSource>,
        maintenance: AuthorityMaintenanceConfig,
    ) -> Result<Self, AgentdError> {
        maintenance.validate().map_err(authority_error)?;
        Ok(Self {
            identity: identity.clone(),
            issuer_id,
            key_epoch,
            source,
            maintenance,
            interval: Duration::from_secs(30),
            metrics: Arc::new(AgentdAuthBusMaintenanceMetrics::default()),
        })
    }

    pub fn with_interval(mut self, interval: Duration) -> Result<Self, AgentdError> {
        if !(Duration::from_secs(1)..=Duration::from_secs(3_600)).contains(&interval) {
            return Err(AgentdError::Invalid(
                "AuthBus maintenance interval must be in [1s, 3600s]".to_string(),
            ));
        }
        self.interval = interval;
        Ok(self)
    }

    pub fn metrics(&self) -> Arc<AgentdAuthBusMaintenanceMetrics> {
        Arc::clone(&self.metrics)
    }

    pub(crate) fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        if &self.identity != identity {
            return Err(AgentdError::GenerationFenced(
                "AuthBus maintenance belongs to another Agentd identity or generation".to_string(),
            ));
        }
        self.maintenance.validate().map_err(authority_error)
    }
}

pub(crate) struct AuthorityMaintenanceTask {
    state: Arc<AgentdState>,
    authority: Arc<AuthBusAuthorityHost>,
    config: AgentdAuthBusMaintenanceConfig,
}

pub(crate) async fn prepare(
    state: Arc<AgentdState>,
    config: AgentdAuthBusMaintenanceConfig,
) -> Result<AuthorityMaintenanceTask, AgentdError> {
    config.require_identity(state.identity())?;
    state.refresh_generation()?;
    let authority = crate::authbus_trust::shared_authority(state.identity()).await?;
    // Startup never infers enrollment/rotation from provider output. Every tick
    // verifies the same route again against the current durable issuer record.
    let issuer = authority
        .issuer_record(
            IssuerPurpose::TrustedTime,
            &config.issuer_id,
            config.key_epoch,
        )
        .await
        .map_err(authority_error)?;
    if issuer.state() != IssuerLifecycleState::Active {
        return Err(AgentdError::Invalid(
            "AuthBus maintenance requires an active pre-enrolled time issuer".to_string(),
        ));
    }
    state.refresh_generation()?;
    state.require_authbus_maintenance()?;
    Ok(AuthorityMaintenanceTask {
        state,
        authority,
        config,
    })
}

impl AuthorityMaintenanceTask {
    pub(crate) fn spawn(
        self,
        tasks: &mut RuntimeTasks,
        cancellation: CancellationToken,
    ) -> Result<(), AgentdError> {
        tasks.spawn_required("authbus-authority-maintenance", self.run(cancellation))
    }

    async fn run(self, cancellation: CancellationToken) -> Result<(), AgentdError> {
        let _readiness = ReadinessGuard {
            state: Arc::clone(&self.state),
            metrics: Arc::clone(&self.config.metrics),
        };
        let mut ticker = tokio::time::interval(self.config.interval);
        ticker.set_missed_tick_behavior(MissedTickBehavior::Skip);
        let mut previous = None;
        loop {
            tokio::select! {
                biased;
                () = cancellation.cancelled() => return Ok(()),
                _ = ticker.tick() => {}
            }
            // A pending/failed source request is not a fresh success. In-flight
            // owner calls retain their existing guards; new admission closes.
            self.state.close_authbus_maintenance_readiness();
            self.config.metrics.unavailable();
            let attempt = async {
                self.state.refresh_generation()?;
                let attestation = timeout(
                    self.config.interval,
                    self.config.source.attestation(self.state.identity()),
                )
                .await
                .map_err(|_| {
                    AgentdError::Protocol(
                        "AuthBus trusted-time source did not answer within one interval"
                            .to_string(),
                    )
                })??;
                self.state.refresh_generation()?;
                if attestation.claims.issuer_id != self.config.issuer_id
                    || attestation.claims.key_epoch != self.config.key_epoch
                {
                    return Err(AgentdError::Invalid(
                        "AuthBus maintenance attestation differs from its configured issuer route"
                            .to_string(),
                    ));
                }
                let current = (
                    attestation.claims.source_revision,
                    attestation.claims.wall_time_ms,
                );
                if previous.is_some_and(|(revision, wall_time)| {
                    current.0 <= revision || current.1 < wall_time
                }) {
                    return Err(AgentdError::Invalid(
                        "AuthBus maintenance requires a fresh monotone time attestation"
                            .to_string(),
                    ));
                }
                Ok((attestation, current))
            };
            let received = tokio::select! {
                biased;
                () = cancellation.cancelled() => return Ok(()),
                result = attempt => result,
            };
            if cancellation.is_cancelled() {
                return Ok(());
            }
            let result = async {
                let (attestation, current) = received?;
                // Once the durable owner mutation starts, cooperate with
                // shutdown after checkpoint publication instead of abandoning
                // it midway. RuntimeTasks retains its original bounded drain.
                let report = self
                    .authority
                    .run_signed_maintenance(&self.config.maintenance, &attestation)
                    .await
                    .map_err(authority_error)?;
                self.state.refresh_generation()?;
                let observation = AgentdAuthBusMaintenanceObservation {
                    trusted_time_ms: current.1,
                    trusted_source_revision: current.0,
                    report,
                };
                let ready = observation.permits_readiness();
                self.config.metrics.publish(observation)?;
                self.state.publish_authbus_maintenance_readiness(ready)?;
                previous = Some(current);
                Ok::<(), AgentdError>(())
            }
            .await;
            if let Err(error) = result {
                self.config
                    .metrics
                    .failure()
                    .map_err(|telemetry| AgentdError::Protocol(format!("{error}; {telemetry}")))?;
                return Err(error);
            }
        }
    }
}

struct ReadinessGuard {
    state: Arc<AgentdState>,
    metrics: Arc<AgentdAuthBusMaintenanceMetrics>,
}

impl Drop for ReadinessGuard {
    fn drop(&mut self) {
        self.state.close_authbus_maintenance_readiness();
        self.metrics.unavailable();
    }
}

fn authority_error(error: codex_hepta_authbus::AuthBusAuthorityError) -> AgentdError {
    AgentdError::Invalid(format!("AuthBus authority maintenance: {error}"))
}

#[cfg(all(test, unix))]
#[path = "authbus_maintenance_tests.rs"]
mod tests;
