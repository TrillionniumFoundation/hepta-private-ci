use std::future::Future;
use std::sync::Arc;
use std::time::Duration;

use tokio::sync::watch;
use tokio::time::MissedTickBehavior;

use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityOwner;
use crate::AuthBusMaintenanceReport;
use crate::AuthBusSloPolicy;
use crate::TrustedTimeSample;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct AuthBusAuthorityWorkerConfig {
    pub interval: Duration,
    pub batch_limit: u32,
    pub slo: AuthBusSloPolicy,
}

impl Default for AuthBusAuthorityWorkerConfig {
    fn default() -> Self {
        Self {
            interval: Duration::from_secs(/*secs*/ 30),
            batch_limit: 256,
            slo: AuthBusSloPolicy::PRODUCTION,
        }
    }
}

pub struct AuthBusAuthorityWorker {
    owner: Arc<AuthBusAuthorityOwner>,
    config: AuthBusAuthorityWorkerConfig,
}

impl AuthBusAuthorityWorker {
    pub fn new(
        owner: Arc<AuthBusAuthorityOwner>,
        config: AuthBusAuthorityWorkerConfig,
    ) -> Result<Self, AuthBusAuthorityError> {
        if config.interval < Duration::from_secs(/*secs*/ 1)
            || config.interval > Duration::from_secs(/*secs*/ 3_600)
            || config.batch_limit == 0
            || config.batch_limit > 1024
        {
            return Err(AuthBusAuthorityError::InvalidInput(
                "authority worker interval or batch is outside supported bounds",
            ));
        }
        config.slo.validate()?;
        Ok(Self { owner, config })
    }

    pub async fn run_once(
        &self,
        time: TrustedTimeSample,
    ) -> Result<AuthBusMaintenanceReport, AuthBusAuthorityError> {
        self.owner
            .admin()
            .maintenance_tick(time, self.config.batch_limit, self.config.slo)
            .await
    }

    /// Run periodic maintenance with shutdown observable during time acquisition
    /// AND database maintenance, not just while waiting for the next tick.
    /// Each awaited phase has an interval-sized deadline. Once a maintenance
    /// command enters the owner queue, cancelling this waiter does not cancel
    /// that command or its checkpoint publication. A timeout or shutdown never
    /// acknowledges success and never proves that accepted work rolled back.
    ///
    /// The time callback must return a freshly verified sample. The synchronous
    /// observer must be nonblocking (for example, try_send to a supervised
    /// exporter). Failure is returned, never discarded. A blocking callback
    /// cannot be preempted by an async deadline and is not supported here.
    pub async fn run_until_shutdown<TimeFn, TimeFuture, ObserveFn>(
        &self,
        mut trusted_time: TimeFn,
        mut observe: ObserveFn,
        mut shutdown: watch::Receiver<bool>,
    ) -> Result<(), AuthBusAuthorityError>
    where
        TimeFn: FnMut() -> TimeFuture,
        TimeFuture: Future<Output = Result<TrustedTimeSample, AuthBusAuthorityError>>,
        ObserveFn: FnMut(&AuthBusMaintenanceReport) -> Result<(), AuthBusAuthorityError>,
    {
        let mut ticker = tokio::time::interval(self.config.interval);
        ticker.set_missed_tick_behavior(MissedTickBehavior::Skip);
        loop {
            // Keep ALL awaits inside the selected future. Awaiting them in the
            // ticker branch body would stop polling shutdown indefinitely.
            let iteration = async {
                ticker.tick().await;
                let time = tokio::time::timeout(self.config.interval, trusted_time())
                    .await
                    .map_err(|_| {
                        AuthBusAuthorityError::Storage(
                            "trusted-time provider deadline exceeded".into(),
                        )
                    })??;
                tokio::time::timeout(self.config.interval, self.run_once(time))
                    .await
                    .map_err(|_| {
                        AuthBusAuthorityError::Storage(
                            "authority maintenance deadline exceeded".into(),
                        )
                    })?
            };
            tokio::select! {
                biased;
                () = shutdown_requested(&mut shutdown) => return Ok(()),
                result = iteration => observe(&result?)?,
            }
        }
    }
}

async fn shutdown_requested(shutdown: &mut watch::Receiver<bool>) {
    loop {
        let requested = *shutdown.borrow_and_update();
        if requested {
            return;
        }
        if shutdown.changed().await.is_err() {
            return;
        }
    }
}

#[cfg(test)]
#[cfg(unix)]
#[path = "worker_tests.rs"]
mod tests;
