//! Explicit finite Notes consumer of the original Root launch capabilities.
//! The ordinary daemon path retains its existing configuration and Full runtime.

use std::ffi::OsString;
use std::fs::File;
use std::os::fd::OwnedFd;
use std::os::unix::net::UnixDatagram;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_types::Digest32;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdFinalUseGrantProvider;
use crate::AgentdIdentity;
use crate::AgentdNotesObjectiveConfig;
use crate::AgentdProductionWriterHost;
use crate::AgentdRootProductionInputs;
use crate::PreparedRootAgentdConfig;

#[path = "notes_root_inputs.rs"]
mod inputs;

enum Startup {
    Ordinary(Box<AgentdConfig>),
    Root(Box<RootStartup>),
}

struct RootStartup {
    config: PreparedRootAgentdConfig,
    bootstrap: File,
    root_pidfd: OwnedFd,
    control: OwnedFd,
    notes: UnixDatagram,
    profile_digest: Digest32,
    deadline: Instant,
    session_end: Instant,
}

/// Single-threaded preflight for the explicit notes-organ-v1 process profile.
/// It retains the original writer descriptor across the actual credential drop.
pub struct AgentdNotesProductionStartup(Startup);

/// The original five-lane Root session and inherited application/control rights.
/// No public constructor, Clone or deserializer can substitute a session DTO.
pub struct AgentdNotesProductionLaunch {
    root: AgentdRootProductionInputs,
    control: OwnedFd,
    notes: UnixDatagram,
    profile_digest: Digest32,
    deadline: Instant,
}

impl AgentdNotesProductionStartup {
    /// Helper dispatch must have completed, and no runtime thread may exist.
    /// Inherited descriptors are parsed before Config opens the writer lock.
    /// The absence of explicit Notes flags keeps the ordinary Full startup.
    pub fn from_process_environment(
        arguments: Vec<OsString>,
    ) -> Result<(Self, Vec<OsString>), AgentdError> {
        let (launch, ordinary) = inputs::parse(arguments)?;
        let config = AgentdConfig::from_process_environment()?;
        let startup = match launch {
            None => Startup::Ordinary(Box::new(config)),
            Some(launch) => {
                let inputs::LaunchInputs {
                    handoff,
                    uid,
                    gid,
                    control,
                    notes,
                    profile_digest,
                    deadline,
                    session_end,
                } = launch;
                let config = config.prepare_root_handoff(uid, gid)?.drop_to_owner()?;
                // Wait for the original Root's filesystem grant and sealed
                // publication before arg0 creates aliases under the final UID.
                let (bootstrap, root_pidfd) =
                    crate::receive_root_production_handoff(handoff, remaining(deadline)?)?;
                remaining(deadline)?;
                Startup::Root(Box::new(RootStartup {
                    config,
                    bootstrap,
                    root_pidfd,
                    control,
                    notes,
                    profile_digest,
                    deadline,
                    session_end,
                }))
            }
        };
        Ok((Self(startup), ordinary))
    }

    pub fn identity(&self) -> &AgentdIdentity {
        match &self.0 {
            Startup::Ordinary(config) => config.identity(),
            Startup::Root(root) => root.config.identity(),
        }
    }

    /// Consume the same sealed handoff, pre-held Root pidfd and five original
    /// lanes. Original ControlRequired and all issuer/frontier failures propagate.
    pub async fn receive(
        self,
    ) -> Result<(AgentdConfig, Option<AgentdNotesProductionLaunch>), AgentdError> {
        match self.0 {
            Startup::Ordinary(config) => Ok((*config, None)),
            Startup::Root(root) => {
                let RootStartup {
                    config,
                    bootstrap,
                    root_pidfd,
                    control,
                    notes,
                    profile_digest,
                    deadline,
                    session_end,
                } = *root;
                let root = tokio::time::timeout(
                    remaining(deadline)?,
                    crate::root_production_inputs::receive_prepared_root_production_inputs(
                        bootstrap,
                        root_pidfd,
                        &config,
                        remaining(deadline)?.min(Duration::from_millis(500)),
                        session_end,
                    ),
                )
                .await
                .map_err(|_| expired())??;
                remaining(deadline)?;
                let config = config.finish(&root)?;
                // Validate before recovering a writer. Listening remains the
                // finite runtime's final readiness step, under the same UID.
                crate::root_bound_socket::validate_root_bound_socket(
                    &control,
                    &config.identity().control_socket,
                )?;
                Ok((
                    config,
                    Some(AgentdNotesProductionLaunch {
                        root,
                        control,
                        notes,
                        profile_digest,
                        deadline,
                    }),
                ))
            }
        }
    }
}

impl AgentdNotesProductionLaunch {
    /// Compose one protected original writer and the actual inherited Notes
    /// target, then enter the finite runtime through its pre-bound control FD.
    /// This does not create UI/model owners, authority, or an operation receipt.
    pub async fn run(self, config: AgentdConfig) -> Result<(), AgentdError> {
        config.require_unconfigured_production_hosts()?;
        remaining(self.deadline)?;
        // Retain the current independently trusted recovery prerequisite under
        // the original startup deadline before recovering the writable owner.
        tokio::time::timeout(
            remaining(self.deadline)?,
            crate::preflight_evidence_recovery(&config),
        )
        .await
        .map_err(|_| expired())??;
        remaining(self.deadline)?;
        let AgentdRootProductionInputs {
            session,
            checkpoint,
            device: _device,
            notes,
            grants,
            bootstrap,
            ..
        } = self.root;
        validate_writer_registration(&bootstrap.writer)?;
        if bootstrap.writer.registered_agent_id != config.identity().agent_id
            || bootstrap.writer.spawn_generation != config.identity().spawn_generation
        {
            return Err(AgentdError::GenerationFenced(
                "Root Notes handoff differs from this actual Agentd identity".into(),
            ));
        }
        // The live session retains both activated original frontier owners.
        // Device has no effect target in this explicit finite Notes profile.
        let root = Arc::new(session);
        let authority = root.authority();
        let verifier = root.verifier();
        verifier
            .verify_sender_process_binding(
                &authority,
                &config.identity().agent_id,
                &bootstrap.writer.local_lease_id,
                bootstrap.writer.local_lease_generation,
                config.identity().spawn_generation,
            )
            .map_err(AgentdError::GenerationFenced)?;
        config.retain_root_session(&root)?;
        let (host, checkpoint) = tokio::time::timeout(
            remaining(self.deadline)?,
            AgentdProductionWriterHost::open_with_protected_recovery(
                &config,
                authority,
                verifier,
                bootstrap.writer.local_lease_id,
                bootstrap.writer.local_lease_generation,
                checkpoint,
            ),
        )
        .await
        .map_err(|_| expired())??;
        remaining(self.deadline)?;
        let operation_grants: Arc<dyn AgentdFinalUseGrantProvider> = grants.clone();
        let (host, target, observer) = tokio::time::timeout(
            remaining(self.deadline)?,
            host.attach_notes_from_session_with_observer(self.notes, notes, operation_grants),
        )
        .await
        .map_err(|_| expired())??;
        remaining(self.deadline)?;
        let writer = host.writer();
        tokio::time::timeout(remaining(self.deadline)?, writer.verify_current_authority())
            .await
            .map_err(|_| expired())??;
        remaining(self.deadline)?;
        let config = config
            .with_notes_objective(AgentdNotesObjectiveConfig {
                profile_digest: self.profile_digest,
                target,
            })?
            .with_production_writer_host(Arc::new(host))?;
        config.require_notes_organ_profile()?;
        let result =
            crate::notes_organ::run_notes_organ_from_root_control(config, root, self.control).await;
        // Keep the exact checkpoint, original grant transport and observer
        // until the finite runtime has joined every accepted control request.
        drop((checkpoint, grants, observer));
        result
    }
}

// Original donor shape check only; the retained live Root verifier above
// independently authenticates the writer and its actual sender process.
fn validate_writer_registration(
    registration: &crate::HostAuthorityWriterRegistration,
) -> std::io::Result<()> {
    if registration.spawn_generation == 0
        || registration.owner_epoch == 0
        || registration.local_lease_generation == 0
        || registration.local_lease_id.is_empty()
        || registration.local_lease_id.len() > 128
        || registration.local_lease_id.as_bytes().contains(&0)
        || registration.authority_lease.binding.principal_id
            != registration.registered_agent_id.as_str()
        || registration.authority_lease.binding.operation_class
            != "runtime.agentd.production_writer"
    {
        return Err(std::io::Error::other("invalid trusted writer registration"));
    }
    Ok(())
}

fn remaining(deadline: Instant) -> Result<Duration, AgentdError> {
    deadline
        .checked_duration_since(Instant::now())
        .filter(|remaining| !remaining.is_zero() && *remaining <= Duration::from_secs(30))
        .ok_or_else(expired)
}

fn expired() -> AgentdError {
    AgentdError::Protocol("original finite Notes startup deadline expired".into())
}
