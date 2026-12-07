//! Revalidates refreshable signed proposals against startup-pinned host trust.

use super::fleet_admission_authority::ConfiguredFleetAuthority;
use super::fleet_admission_profile::FleetProcessAdmissionProfileV2;
use super::fleet_admission_profile::load_profile;
use super::fleet_process_binding::*;
use crate::AdoptSpec;
use crate::MatrixAdoptSpec;
use crate::MatrixSpawnSpec;
use crate::ProcessAdmission;
use crate::ProcessDriverError;
use crate::SpawnSpec;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::DurableFleetOwner;
use codex_hepta_fleet::FleetClock;
use codex_hepta_fleet::FleetEffectKindV1;
use codex_hepta_fleet::FleetEffectRequestV1;
use codex_hepta_fleet::SystemFleetClock;
use codex_hepta_fleet::dispatch_final_use_with_revocation;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

pub struct FleetProcessAdmissionV2 {
    fleet_root: PathBuf,
    state_root: PathBuf,
    profile_path: Option<PathBuf>,
    configured: Option<ConfiguredFleetAuthority>,
    clock: Arc<dyn FleetClock>,
}

impl FleetProcessAdmissionV2 {
    /// Called only after the daemon holds its sole-instance lease. This opens
    /// real existing protected trust but does not initialize fleet state.
    pub(crate) fn configure(
        fleet_root: PathBuf,
        state_root: PathBuf,
        profile_path: Option<PathBuf>,
    ) -> Result<Self, ProcessDriverError> {
        if !fleet_root.is_absolute()
            || !state_root.is_absolute()
            || !state_root.starts_with(&fleet_root)
        {
            return Err(invalid(
                "fleet admission roots must be absolute and share the configured fleet",
            ));
        }
        let profile = profile_path.as_deref().map(load_profile).transpose()?;
        let configured = profile
            .as_ref()
            .map(super::fleet_admission_authority::open)
            .transpose()?;
        let clock: Arc<dyn FleetClock> = match &configured {
            Some(authority) => Arc::clone(&authority.fleet_clock),
            None => Arc::new(SystemFleetClock),
        };
        Ok(Self {
            fleet_root,
            state_root,
            profile_path,
            configured,
            clock,
        })
    }

    pub(crate) fn clock(&self) -> Arc<dyn FleetClock> {
        Arc::clone(&self.clock)
    }

    pub(crate) fn open_owner(&self) -> Result<DurableFleetOwner, ProcessDriverError> {
        DurableFleetOwner::open_supervisor_state_root(&self.state_root, self.clock())
            .map_err(owner_error)
    }

    /// Every publication reuses startup-pinned trust. Fresh signed input may
    /// change; new keys, clock owners, authority paths or node policy may not.
    fn current_profile(
        &self,
    ) -> Result<Option<FleetProcessAdmissionProfileV2>, ProcessDriverError> {
        match (&self.profile_path, &self.configured) {
            (Some(path), Some(authority)) => {
                let profile = load_profile(path)?;
                if profile.trust.digest()? != authority.trust_sha256 {
                    return Err(invalid("fleet trust configuration changed after startup"));
                }
                Ok(Some(profile))
            }
            (None, None) => Ok(None),
            _ => Err(invalid("incomplete fleet authority configuration")),
        }
    }

    pub(crate) fn refresh_frontier(
        &self,
        owner: &mut DurableFleetOwner,
    ) -> Result<(), ProcessDriverError> {
        if let Some(profile) = self.current_profile()? {
            self.persist_frontier(owner, &profile)?;
        } else {
            owner
                .dispatch_unconfigured_effect(|| ())
                .map_err(owner_error)?;
        }
        Ok(())
    }

    fn persist_frontier(
        &self,
        owner: &mut DurableFleetOwner,
        profile: &FleetProcessAdmissionProfileV2,
    ) -> Result<(), ProcessDriverError> {
        let authority = self
            .configured
            .as_ref()
            .ok_or_else(|| invalid("missing pinned authority"))?;
        // Historical operation receipts remain replayable, but maintenance
        // must not treat an expired replay as a fresh current publication.
        authority
            .revocation
            .current_report(&profile.revocation_snapshot)
            .map_err(|error| {
                invalid(format!(
                    "fleet revocation publication is not current: {error}"
                ))
            })?;
        let digest = profile
            .revocation_snapshot
            .semantic_digest()
            .map_err(|error| invalid(error.to_string()))?;
        owner
            .persist_revocation_snapshot(
                &format!("supervisor-feed-{digest}"),
                profile.revocation_snapshot.clone(),
                &authority.revocation,
            )
            .map_err(owner_error)?;
        Ok(())
    }

    fn dispatch<T>(
        &self,
        agent: &AgentId,
        generation: u64,
        fleet_root: Option<&Path>,
        kind: FleetEffectKindV1,
        effect_sha256: [u8; 32],
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError> {
        if generation == 0 || fleet_root.is_some_and(|root| root != self.fleet_root) {
            return Err(invalid("fleet process generation or root mismatch"));
        }
        let profile = self.current_profile()?;
        let mut owner = self.open_owner()?;
        let Some(profile) = profile else {
            return owner
                .dispatch_unconfigured_effect(effect)
                .map_err(owner_error)?;
        };
        let assignment = profile
            .assignments
            .iter()
            .find(|entry| entry.agent_id == *agent && entry.kind == kind)
            .ok_or_else(|| {
                invalid(format!(
                    "no independently signed {kind:?} assignment for {agent}"
                ))
            })?;
        if assignment.agent_generation != generation {
            return Err(invalid(
                "signed assignment generation does not match the actual process",
            ));
        }
        let request = FleetEffectRequestV1 {
            kind,
            node_id: profile.trust.node_id.clone(),
            agent_id: agent.to_string(),
            agent_generation: generation,
            allocation_id: assignment.allocation_id.clone(),
            lease_generation: assignment.lease_generation,
            host_id: assignment.host_id.clone(),
            host_generation: assignment.host_generation,
            semantic_digest: assignment.semantic_digest.clone(),
            effect_sha256,
        };
        self.persist_frontier(&mut owner, &profile)?;
        let authority = self
            .configured
            .as_ref()
            .ok_or_else(|| invalid("missing pinned authority"))?;
        let (result, _witness) = dispatch_final_use_with_revocation(
            &mut owner,
            &authority.authority,
            &authority.revocation,
            &assignment.signed_final_use_grant,
            &request,
            |_| effect(),
        )
        .map_err(|error| invalid(format!("fleet physical effect rejected: {error}")))?;
        // Return the exact inner result. No fallible action follows the actual
        // spawn/adopt; Supervisor retains the sole process handle and cleanup.
        result
    }
}

impl ProcessAdmission for FleetProcessAdmissionV2 {
    fn dispatch_spawn<T>(
        &self,
        spec: &SpawnSpec,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError> {
        self.dispatch(
            &spec.agent_id,
            spec.generation,
            Some(&spec.fleet_root),
            FleetEffectKindV1::AgentSpawn,
            fleet_spawn_spec_sha256(spec)?,
            effect,
        )
    }
    fn dispatch_adopt<T>(
        &self,
        spec: &AdoptSpec,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError> {
        self.dispatch(
            &spec.agent_id,
            spec.registry_generation,
            None,
            FleetEffectKindV1::AgentAdopt,
            fleet_adopt_spec_sha256(spec)?,
            effect,
        )
    }
    fn dispatch_matrix_spawn<T>(
        &self,
        spec: &MatrixSpawnSpec,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError> {
        self.dispatch(
            &spec.agent_id,
            spec.agent_generation,
            Some(&spec.fleet_root),
            FleetEffectKindV1::MatrixSpawn,
            fleet_matrix_spawn_spec_sha256(spec)?,
            effect,
        )
    }
    fn dispatch_matrix_adopt<T>(
        &self,
        spec: &MatrixAdoptSpec,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError> {
        self.dispatch(
            &spec.agent_id,
            spec.agent_generation,
            None,
            FleetEffectKindV1::MatrixAdopt,
            fleet_matrix_adopt_spec_sha256(spec)?,
            effect,
        )
    }
}

fn invalid(message: impl Into<String>) -> ProcessDriverError {
    ProcessDriverError::new(message.into())
}
fn owner_error(error: codex_hepta_fleet::DurableFleetError) -> ProcessDriverError {
    invalid(format!("fleet owner: {error}"))
}

#[cfg(all(test, unix))]
#[path = "fleet_process_admission_tests.rs"]
mod tests;
