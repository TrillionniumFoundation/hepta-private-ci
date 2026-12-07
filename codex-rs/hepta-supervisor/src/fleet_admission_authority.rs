//! Composition from already provisioned, independently protected host trust.
//! This consumer never initializes an oracle or creates signing material.

use super::fleet_admission_profile::FleetProcessAdmissionProfileV2;
use crate::ProcessDriverError;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_fleet::FleetClock;
use codex_hepta_fleet::FleetClockError;
use codex_hepta_fleet::FleetRevocationTrustV1;
use std::sync::Arc;

pub(super) struct ConfiguredFleetAuthority {
    pub authority: FinalUseAuthority,
    pub revocation: FleetRevocationTrustV1,
    pub fleet_clock: Arc<dyn FleetClock>,
    pub trust_sha256: [u8; 32],
}

struct ProtectedFleetClock(Arc<dyn AuthorityClock>);
impl std::fmt::Debug for ProtectedFleetClock {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("ProtectedFleetClock")
    }
}
impl FleetClock for ProtectedFleetClock {
    fn now_unix_ms(&self) -> Result<u64, FleetClockError> {
        self.0
            .now_unix_ms()
            .map_err(|_| FleetClockError::Unavailable)
    }
}

#[cfg(target_os = "linux")]
pub(super) fn open(
    profile: &FleetProcessAdmissionProfileV2,
) -> Result<ConfiguredFleetAuthority, ProcessDriverError> {
    use codex_hepta_contracts::FinalUseFrontier;
    use codex_hepta_contracts::HostAuthorityClock;
    use codex_hepta_contracts::HostAuthorityFrontierStore;
    use codex_hepta_contracts::RootAuthorityDirectory;

    let config = &profile.trust;
    let root = RootAuthorityDirectory::open(&config.authority_directory).map_err(|error| {
        invalid(format!(
            "open existing protected authority directory: {error}"
        ))
    })?;
    let clock: Arc<dyn AuthorityClock> = Arc::new(
        HostAuthorityClock::open(Arc::clone(&root), config.clock_owner_id.clone())
            .map_err(|error| invalid(format!("open existing protected clock: {error}")))?,
    );
    let frontier = Arc::new(
        HostAuthorityFrontierStore::<FinalUseFrontier>::open(root, config.signer_id.clone())
            .map_err(|error| invalid(format!("open existing final-use frontier: {error}")))?,
    );
    let update = profile
        .revocation_snapshot
        .current_update
        .as_ref()
        .ok_or_else(|| invalid("missing actual signed revocation update"))?;
    let feed = config.feed()?;
    let convergence = config.convergence()?;
    // A real fresh signed update supplies the initial-head argument. Existing
    // key-ring state and the separately provisioned frontier still must match.
    // No zero/empty genesis or caller-clock fallback is synthesized here.
    let now = clock
        .now_unix_ms()
        .map_err(|error| invalid(format!("protected clock unavailable: {error}")))?;
    convergence
        .verify(
            &feed,
            update,
            &profile.revocation_snapshot.acknowledgements,
            now,
        )
        .map_err(|error| invalid(format!("authenticate configured frontier: {error}")))?;
    let authority = FinalUseAuthority::open_state_dir_with_issuer_keys(
        &config.final_use_state_directory,
        config.signer_id.clone(),
        config.issuer_keys()?,
        update.update.head.clone(),
        Arc::clone(&clock),
        frontier,
    )
    .map_err(|error| invalid(format!("open actual final-use authority: {error}")))?;
    let revocation = FleetRevocationTrustV1::new(
        feed,
        convergence,
        Arc::clone(&clock),
        config.convergence_sla_ms,
    )
    .map_err(|error| invalid(format!("construct pinned fleet revocation trust: {error}")))?;
    Ok(ConfiguredFleetAuthority {
        authority,
        revocation,
        fleet_clock: Arc::new(ProtectedFleetClock(clock)),
        trust_sha256: config.digest()?,
    })
}

#[cfg(not(target_os = "linux"))]
pub(super) fn open(
    _profile: &FleetProcessAdmissionProfileV2,
) -> Result<ConfiguredFleetAuthority, ProcessDriverError> {
    Err(invalid(
        "configured fleet effects require the existing protected Linux host clock backend",
    ))
}

fn invalid(message: impl Into<String>) -> ProcessDriverError {
    ProcessDriverError::new(message.into())
}
