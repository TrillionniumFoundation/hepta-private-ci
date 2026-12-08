//! Optional explicit Fleet product composition inside the sole Supervisor owner.
//! Startup opens/creates only as requested; maintenance never recreates state.

use crate::FleetProcessAdmissionV2;
use crate::SupervisorError;
use codex_hepta_fleet::CapacityObservationError;
use codex_hepta_fleet::DurableFleetError;
use codex_hepta_fleet::DurableFleetOwner;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::LeaseLedgerError;
use codex_hepta_fleet::LinuxProcfsCapacityObserverV1;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;
use tokio::time::MissedTickBehavior;
use tokio_util::sync::CancellationToken;

#[path = "fleet_runtime_identity.rs"]
mod identity;
use identity::LocalFleetIdentityV2;

const CAPACITY_TTL_MS: u64 = 60_000;
const CAPACITY_REFRESH_INTERVAL: Duration = Duration::from_secs(20);
const MAX_MEMORY_PRESSURE_BASIS_POINTS: u16 = 5_000;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum FleetInitialState {
    /// Reopen only; missing, partial or corrupt prior state is an error.
    #[default]
    OpenExisting,
    /// Explicit first initialization. Any existing owner/index directory is an error.
    CreateNew,
}

#[derive(Clone, Debug, Default)]
pub struct FleetProductConfig {
    pub initial_state: FleetInitialState,
    pub final_use_profile: Option<PathBuf>,
    /// Overrides naming only. The actual OS boot UUID always determines the
    /// durable monotonic incarnation; no arbitrary generation is accepted.
    pub host_identity: Option<(String, String)>,
}

/// Parse explicit product configuration without reading or mutating state.
/// No Fleet options retain the existing legacy entrypoint. Supplying a profile
/// or host naming opts in with strict reopen unless create-new is explicit.
pub fn parse_fleet_product_config(
    mode: Option<&str>,
    profile: Option<PathBuf>,
    host_id: Option<String>,
    failure_domain_id: Option<String>,
    legacy_generation_present: bool,
) -> Result<Option<FleetProductConfig>, SupervisorError> {
    if legacy_generation_present {
        return Err(SupervisorError::Invalid("HEPTA_FLEET_HOST_GENERATION is not an ordered boot identity; remove it and use the durable incarnation counter".into()));
    }
    if mode.is_none() && profile.is_none() && host_id.is_none() && failure_domain_id.is_none() {
        return Ok(None);
    }
    let initial_state = match mode.unwrap_or("open-existing") {
        "open-existing" => FleetInitialState::OpenExisting,
        "create-new" => FleetInitialState::CreateNew,
        _ => {
            return Err(SupervisorError::Invalid(
                "fleet state mode must be open-existing or create-new".into(),
            ));
        }
    };
    let host_identity = match (host_id, failure_domain_id) {
        (None, None) => None,
        (Some(host), Some(domain)) => Some((host, domain)),
        _ => {
            return Err(SupervisorError::Invalid(
                "fleet host and failure-domain names must be supplied together".into(),
            ));
        }
    };
    if profile.as_ref().is_some_and(|path| !path.is_absolute()) {
        return Err(SupervisorError::Invalid(
            "fleet final-use profile path must be absolute".into(),
        ));
    }
    Ok(Some(FleetProductConfig {
        initial_state,
        final_use_profile: profile,
        host_identity,
    }))
}

pub(crate) struct FleetRuntimeProduct {
    pub admission: Arc<FleetProcessAdmissionV2>,
    identity: Option<LocalFleetIdentityV2>,
}

impl FleetRuntimeProduct {
    /// The daemon invokes this only after SingleInstanceLock acquisition and
    /// before recovery can dispatch any process effects.
    pub(crate) fn prepare(
        registry: &FleetRegistry,
        config: FleetProductConfig,
    ) -> Result<Self, SupervisorError> {
        let state_root = registry.layout().state_root().to_path_buf();
        let admission = Arc::new(
            FleetProcessAdmissionV2::configure(
                registry.layout().fleet_root().as_path().to_path_buf(),
                state_root.clone(),
                config.final_use_profile,
            )
            .map_err(process_error)?,
        );
        // Validate configuration and actual host identity before the first
        // fleet-state publication. No NotFound error triggers initialization.
        let identity = LocalFleetIdentityV2::discover(config.host_identity)?;
        let mut owner = open_initial_owner(&state_root, config.initial_state, admission.clock())?;
        let product = Self {
            admission,
            identity,
        };
        product.maintain_owner(&mut owner)?;
        Ok(product)
    }

    fn maintain_owner(&self, owner: &mut DurableFleetOwner) -> Result<(), SupervisorError> {
        self.admission
            .refresh_frontier(owner)
            .map_err(process_error)?;
        if owner
            .metrics()
            .map_err(owner_error)?
            .fleet_expired_uncollected_grants
            > 0
        {
            owner
                .reconcile_expired(&format!("supervisor-expiry-{}", uuid::Uuid::new_v4()))
                .map_err(owner_error)?;
        }
        let Some(identity) = &self.identity else {
            return Ok(());
        };
        let generation = owner
            .observe_host_incarnation(
                &identity.host_id,
                &identity.failure_domain_id,
                &identity.boot_id,
            )
            .map_err(owner_error)?;
        let observer = LinuxProcfsCapacityObserverV1::for_current_host(
            identity.host_id.clone(),
            identity.failure_domain_id.clone(),
            generation,
            CAPACITY_TTL_MS,
            MAX_MEMORY_PRESSURE_BASIS_POINTS,
        )
        .map_err(|error| SupervisorError::Invalid(format!("fleet capacity observer: {error}")))?;
        match owner.refresh_capacity(
            &format!("supervisor-capacity-{}", uuid::Uuid::new_v4()),
            &observer,
        ) {
            Ok(_) => Ok(()),
            // Preserve the last observation only until its original TTL. New
            // allocations fail closed as it expires; no zero capacity is forged.
            Err(error) if nonfatal_capacity_refresh(&error) => Ok(()),
            Err(error) => Err(owner_error(error)),
        }
    }

    fn maintain(&self) -> Result<(), SupervisorError> {
        let mut owner = self.admission.open_owner().map_err(process_error)?;
        self.maintain_owner(&mut owner)
    }

    pub(crate) async fn run(
        self: Arc<Self>,
        cancellation: CancellationToken,
    ) -> Result<(), SupervisorError> {
        let mut interval = tokio::time::interval(CAPACITY_REFRESH_INTERVAL);
        interval.set_missed_tick_behavior(MissedTickBehavior::Skip);
        interval.tick().await; // Startup maintenance already completed.
        loop {
            tokio::select! {
                _ = cancellation.cancelled() => return Ok(()),
                _ = interval.tick() => {
                    let product = Arc::clone(&self);
                    // Await every owned blocking worker, including during
                    // cancellation. Both inner errors and JoinError reach the
                    // daemon's common cancel-and-drain path.
                    tokio::task::spawn_blocking(move || product.maintain()).await
                        .map_err(|error| SupervisorError::Invalid(format!("fleet maintenance task failed: {error}")))??;
                }
            }
        }
    }
}

fn open_initial_owner(
    root: &std::path::Path,
    initial: FleetInitialState,
    clock: Arc<dyn codex_hepta_fleet::FleetClock>,
) -> Result<DurableFleetOwner, SupervisorError> {
    match initial {
        FleetInitialState::CreateNew => {
            DurableFleetOwner::create_supervisor_state_root(root, clock)
        }
        FleetInitialState::OpenExisting => {
            DurableFleetOwner::open_supervisor_state_root(root, clock)
        }
    }
    .map_err(owner_error)
}

fn nonfatal_capacity_refresh(error: &DurableFleetError) -> bool {
    matches!(
        error,
        DurableFleetError::Capacity(CapacityObservationError::PressureLimitExceeded { .. })
            | DurableFleetError::Ledger(LeaseLedgerError::CapacityExceeded)
    )
}
fn owner_error(error: DurableFleetError) -> SupervisorError {
    SupervisorError::Invalid(format!("fleet owner: {error}"))
}
fn process_error(error: crate::ProcessDriverError) -> SupervisorError {
    SupervisorError::Invalid(format!("fleet product: {error}"))
}

/// Neither owned service is detached when the other fails. The maintenance
/// handle includes its blocking worker, so JoinError follows the same drain
/// contract as an ordinary maintenance error.
pub(crate) async fn run_owned_services<F>(
    server: F,
    mut maintenance: tokio::task::JoinHandle<Result<(), SupervisorError>>,
    cancellation: CancellationToken,
) -> Result<(), SupervisorError>
where
    F: std::future::Future<Output = Result<(), SupervisorError>>,
{
    tokio::pin!(server);
    let (server_result, maintenance_result) = tokio::select! {
        result = &mut server => {
            cancellation.cancel();
            (result, maintenance.await)
        }
        result = &mut maintenance => {
            cancellation.cancel();
            (server.await, result)
        }
    };
    let maintenance_result = maintenance_result.map_err(|error| {
        SupervisorError::Invalid(format!("fleet maintenance task failed: {error}"))
    })?;
    if let Err(error) = &server_result {
        if let Err(maintenance_error) = &maintenance_result {
            eprintln!(
                "fleet maintenance also failed while server drained: {maintenance_error}; server: {error}"
            );
        }
        return server_result;
    }
    maintenance_result
}

#[cfg(all(test, unix))]
#[path = "fleet_runtime_product_tests.rs"]
mod tests;
