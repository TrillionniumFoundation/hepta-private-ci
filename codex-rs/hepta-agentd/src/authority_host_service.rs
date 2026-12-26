//! Root service lanes for the single canonical issuer. Registration is a
//! launcher input; no peer can choose an identity, lease, signer or publisher.

use std::io;
use std::os::fd::OwnedFd;
use std::os::unix::net::UnixStream;
use std::sync::Arc;
use std::time::Instant;

#[path = "authority_host_lane_admission.rs"]
mod lane_admission;
use lane_admission::LaneAdmission;
use lane_admission::check_frame_deadline;

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::HostAuthorityClock;
use codex_hepta_contracts::HostAuthorityClockProjection;
use codex_hepta_contracts::HostAuthorityPeerChannel;
use codex_hepta_contracts::HostAuthorityPeerPolicy;
use codex_hepta_contracts::HostIssuerTransportError;
use codex_hepta_contracts::SignedFinalUseGrant;
use serde::Deserialize;
use serde::Serialize;

use crate::AgentdIdentity;
use crate::AuthBusObjectiveBody;
use crate::AuthBusObjectiveIngress;
use crate::DeploymentFinalUseIssuer;

/// Fixed Root deployment choice for a profile derived after Dataset freeze.
/// Recovery never infers registration from a missing or partial store.
pub(crate) enum OriginalDerivedLearningMode {
    Register,
    Reopen,
}

#[path = "authority_host_writer.rs"]
mod writer;
pub use writer::FreshHostCognitiveState;
pub use writer::HostAuthorityLearningRegistrationV1;
pub(crate) use writer::RegisteredHostLearningCheckpointV1;
pub(crate) use writer::RegisteredPairedTrainingPlan;
use writer::RegisteredWriter;
#[path = "authority_host_checkpoint_lane.rs"]
mod checkpoint;
use checkpoint::RegisteredCheckpoint;
#[path = "authority_host_consumers.rs"]
mod consumers;
#[path = "authority_host_generation_initial.rs"]
pub(crate) mod generation_initial;
pub use generation_initial::HostGenerationInitialDeploymentV1;
pub use generation_initial::RootGenerationInitialEnrollmentV1;
pub use generation_initial::RootGenerationInitialModeV1;
pub use generation_initial::RootGenerationInitialOfferV1;
pub use generation_initial::RootHistoricalSourceInputsV1;
#[path = "authority_host_generation_publication.rs"]
pub(crate) mod generation_publication;
#[path = "authority_host_learning_checkpoint.rs"]
mod learning_checkpoint;
#[path = "authority_host_learning_time.rs"]
mod learning_time;
#[path = "authority_host_q24_model.rs"]
pub(crate) mod q24_model;
use consumers::RegisteredConsumers;
pub use generation_publication::RootArtifactPublicationInputsV1;
pub use generation_publication::RootGenerationJournalInputsV1;
pub use generation_publication::RootGenerationPublicationEnrollmentV1;
pub use generation_publication::RootGenerationPublicationModeV1;
pub use generation_publication::RootGenerationPublicationOfferV1;
pub use generation_publication::RootPublicationFinalUseConsumerV1;
pub use q24_model::HostAuthorityQ24ModelFactoryProfileV1;
pub use q24_model::HostAuthorityQ24ModelFactoryReservationV1;
pub use q24_model::RootQ24ModelFactoryOfferV1;
pub use q24_model::register_host_q24_model_factory;
#[path = "authority_host_text_ui.rs"]
mod text_ui;
pub use text_ui::HostAuthorityTextUiRegistration;
#[path = "authority_host_admin_service.rs"]
mod admin;
#[path = "authority_host_admin_effect.rs"]
mod admin_effect;
#[path = "authority_host_admin_issuer.rs"]
mod admin_issuer;
pub(crate) use admin_issuer::CommittedIssuerRevocation;
#[path = "authority_host_desktop_successor.rs"]
mod desktop_successor;
#[path = "authority_host_human_text.rs"]
mod human_text;
pub(crate) use human_text::OriginalHumanLifetime;
#[path = "authority_host_logind.rs"]
mod logind;
#[cfg(test)]
pub(crate) use logind::paired_human_tests::SyntheticOriginalHuman;
#[path = "authority_host_notes_successor.rs"]
mod notes_successor;
#[path = "authority_host_paired_admission.rs"]
mod paired_admission;
#[path = "authority_host_paired_material.rs"]
mod paired_material;
#[path = "authority_host_learning_resident.rs"]
pub(crate) mod resident;

/// A lane is fixed by its private listener, never selected by a wire request.
#[derive(Clone, Copy, Debug)]
pub enum HostAuthorityLane {
    Observation,
    Issuer,
    Checkpoint,
    DeviceConsumerFrontier,
    NotesConsumerFrontier,
}

/// All lanes share this exact original issuer/key/head/sequence. The clock
/// and registered identity are retained by the root launcher, not supplied in
/// requests. Missing checkpoint registration never initializes a cut.
pub struct HostAuthorityService {
    issuer: Arc<DeploymentFinalUseIssuer>,
    clock: Arc<HostAuthorityClock>,
    identity: AgentdIdentity,
    writer: Option<RegisteredWriter>,
    notes: Option<crate::RootNotesGrantAdmission>,
    calculator: Option<crate::deployment_issuer::RootCalculatorGrantAdmission>,
    paired: Option<crate::deployment_issuer::RegisteredRootPaired>,
    paired_training: Option<paired_material::InstalledPairedTraining>,
    // The exact Registry object opened by the original Root factory. Its Arc
    // shares the existing lock/owner; Notes registration must never reopen it.
    root_registry: Option<Arc<codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry>>,
    // Same original protected Root directory, never inferred from a profile.
    resident_store_root: Option<Arc<codex_hepta_contracts::RootAuthorityDirectory>>,
    checkpoint: Option<RegisteredCheckpoint>,
    consumers: Option<RegisteredConsumers>,
    human_text: Option<(HostAuthorityTextUiRegistration, OwnedFd)>,
    logind_session: Option<logind::OriginalLogindSession>,
    // Exactly one active connection per fixed original lane. This ownership
    // also prevents a second checkpoint dispatcher from waiting on its mutex.
    lane_admission: LaneAdmission,
}

impl HostAuthorityService {
    pub fn from_registered_owner(
        issuer: Arc<DeploymentFinalUseIssuer>,
        clock: Arc<HostAuthorityClock>,
        identity: AgentdIdentity,
    ) -> io::Result<Self> {
        if identity.spawn_generation == 0 {
            return Err(io::Error::other("registered spawn required"));
        }
        Ok(Self {
            issuer,
            clock,
            identity,
            writer: None,
            notes: None,
            calculator: None,
            paired: None,
            paired_training: None,
            root_registry: None,
            resident_store_root: None,
            checkpoint: None,
            consumers: None,
            human_text: None,
            logind_session: None,
            lane_admission: LaneAdmission::new(),
        })
    }

    /// Open a previously root-provisioned original writer proof. This does not
    /// create a lease/proof, select a peer identity or activate a publisher.
    pub fn with_registered_writer(
        mut self,
        registration: crate::HostAuthorityWriterRegistration,
        leases: codex_hepta_contracts::authority_lease::AuthorityLeaseVerifier,
    ) -> io::Result<Self> {
        self.writer = Some(RegisteredWriter::open(
            &self.issuer,
            &self.identity,
            registration,
            leases,
        )?);
        Ok(self)
    }

    /// Install one Root-created fixed Notes delegation for this same retained
    /// writer. The peer wire cannot create policy or select a lease identity.
    pub fn with_registered_notes(
        mut self,
        notes: crate::RootNotesGrantAdmission,
    ) -> io::Result<Self> {
        let writer = self
            .writer
            .as_ref()
            .ok_or_else(|| io::Error::other("registered writer required for Notes"))?;
        if !writer.matches_notes(&notes) {
            return Err(io::Error::other("Notes delegation writer mismatch"));
        }
        self.notes = Some(notes);
        Ok(self)
    }

    pub(crate) fn retain_original_root_registry(
        mut self,
        registry: Arc<codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry>,
    ) -> Self {
        self.root_registry = Some(registry);
        self
    }

    /// Trusted Root installation only, opening exact existing records. This
    /// adds no lane, grant route, material reader or dispatch capability.
    pub fn with_registered_paired(
        mut self,
        registration: crate::HostAuthorityPairedRegistration,
    ) -> io::Result<Self> {
        if self.paired.is_some() {
            return Err(io::Error::other(
                "original paired registration already installed",
            ));
        }
        let (human, _) = self
            .human_text
            .as_ref()
            .ok_or_else(|| io::Error::other("original human registration required"))?;
        if registration.original_route != human.route
            || registration.preparation.principal_id != human.principal_id
            || registration.permission_revision != human.permission_revision
            || registration.human_expires_at_ms != human.expires_at_ms
        {
            return Err(io::Error::other(
                "paired registration differs from original human owner",
            ));
        }
        let writer = self
            .writer
            .as_ref()
            .ok_or_else(|| io::Error::other("original writer required"))?;
        let registry = self
            .root_registry
            .as_ref()
            .ok_or_else(|| io::Error::other("original Root Registry required"))?;
        self.paired = Some(
            crate::deployment_issuer::RegisteredRootPaired::from_registered(
                Arc::clone(&self.issuer),
                Arc::clone(registry),
                writer.registration.clone(),
                registration,
            )?,
        );
        Ok(self)
    }

    /// Non-authorizing current readback; unavailable unless explicitly installed.
    pub fn observe_registered_paired(&self) -> io::Result<crate::PairedRootObservation> {
        self.paired
            .as_ref()
            .ok_or_else(|| io::Error::other("original paired registration unavailable"))?
            .observe()
    }

    /// Read-only original-signature and live-handle inspection under the same
    /// four-record owner. This does not prove a Core turn, prepare an operation,
    /// return a continuation, consume a grant or authorize a material read.
    pub fn observe_registered_paired_human(
        &self,
        ingress: &crate::AuthBusTextIngress,
    ) -> io::Result<crate::PairedRootObservation> {
        let end = std::time::Instant::now() + std::time::Duration::from_secs(1);
        let held = OriginalHumanLifetime::from_original(
            self.human_text.as_ref(),
            self.logind_session.as_ref(),
            end,
        )?;
        self.paired
            .as_ref()
            .ok_or_else(|| io::Error::other("original paired registration unavailable"))?
            .observe_original_human(&self.identity, ingress, &held)
    }

    /// Only the original Root runtime factory transfers this exact opened
    /// directory. Keeping it does not register or authorize resident work.
    pub(crate) fn retain_original_resident_root(
        mut self,
        directory: Arc<codex_hepta_contracts::RootAuthorityDirectory>,
    ) -> Self {
        self.resident_store_root = Some(directory);
        self
    }

    pub(crate) fn with_notes_from_original_session(
        self,
        target: &codex_hepta_memory::NotesTargetIdentity,
        lifetime_ms: u64,
    ) -> io::Result<Self> {
        if self.notes.is_some() {
            return Err(io::Error::other(
                "the original Notes route is already registered",
            ));
        }
        let registry = self.root_registry.as_ref().ok_or_else(|| {
            io::Error::other("retained original Root Registry required for Notes")
        })?;
        let writer = self
            .writer
            .as_ref()
            .ok_or_else(|| io::Error::other("original registered writer required"))?;
        let notes = crate::RootNotesGrantAdmission::from_registered_notes(
            &self.issuer,
            Arc::clone(registry),
            writer.registration.clone(),
            target,
            lifetime_ms,
        )?;
        self.with_registered_notes(notes)
    }

    /// Attach only an exact Calculator policy already provisioned by the same
    /// original issuer, registry and live writer proof.
    pub(crate) fn with_calculator_from_original_session(
        mut self,
        target: &codex_hepta_memory::CalculatorTargetIdentity,
        lifetime_ms: u64,
    ) -> io::Result<Self> {
        if self.calculator.is_some() {
            return Err(io::Error::other(
                "original Calculator route already registered",
            ));
        }
        let registry = self
            .root_registry
            .as_ref()
            .ok_or_else(|| io::Error::other("retained original Root registry required"))?;
        let writer = self
            .writer
            .as_ref()
            .ok_or_else(|| io::Error::other("original registered writer required"))?;
        let admission =
            crate::deployment_issuer::RootCalculatorGrantAdmission::from_registered_calculator(
                &self.issuer,
                Arc::clone(registry),
                writer.registration.clone(),
                target,
                lifetime_ms,
            )?;
        if !admission.matches_writer(&writer.registration, &writer.proof) {
            return Err(io::Error::other(
                "Calculator delegation differs from original writer",
            ));
        }
        self.calculator = Some(admission);
        Ok(self)
    }

    /// Open the existing protected checkpoint for this verified writer and
    /// trusted launcher's actual peer lifetime. Missing state never initializes.
    pub fn with_registered_checkpoint(
        mut self,
        directory: Arc<codex_hepta_contracts::RootAuthorityDirectory>,
        publisher_epoch: u64,
        peer: codex_hepta_memory::CognitiveCheckpointPeerLifetime,
    ) -> io::Result<Self> {
        let writer = self
            .writer
            .as_ref()
            .ok_or_else(|| io::Error::other("registered writer required"))?;
        let registration = writer.checkpoint_registration(&self.issuer, publisher_epoch, peer)?;
        self.checkpoint = Some(RegisteredCheckpoint::open(
            directory,
            registration,
            self.clock.clone(),
        )?);
        Ok(self)
    }

    /// Open both existing original consumer stores with fixed root namespaces.
    /// The trusted launcher supplies these fields; no wire initializes an owner.
    pub fn with_registered_consumers(
        mut self,
        protected_state: &std::path::Path,
        config: &crate::HostAuthorityConsumersConfig,
    ) -> io::Result<Self> {
        let writer = self
            .writer
            .as_ref()
            .ok_or_else(|| io::Error::other("registered writer required"))?;
        self.consumers = Some(RegisteredConsumers::open(
            protected_state,
            config,
            &self.issuer.trust_key()?.key_id,
            self.clock.clone(),
            writer.registration.authority_lease.expires_at_unix_ms,
        )?);
        Ok(self)
    }

    /// Serve one pre-accepted root-launcher channel until EOF or uncertainty.
    /// Independent lane threads keep observation out of an issuer work queue;
    /// underlying durability stalls still legitimately expire feed freshness.
    pub fn serve(
        &self,
        lane: HostAuthorityLane,
        stream: UnixStream,
        policy: HostAuthorityPeerPolicy,
        owner_pidfd: OwnedFd,
    ) -> Result<(), HostIssuerTransportError> {
        let end = Instant::now()
            .checked_add(policy.lifetime)
            .ok_or(HostIssuerTransportError::InvalidConfiguration)?;
        self.serve_until(lane, stream, policy, owner_pidfd, end)
    }

    /// The actual listener retains one original end through bind, readiness,
    /// accept and worker scheduling. A queued worker cannot renew this budget.
    pub(crate) fn serve_until(
        &self,
        lane: HostAuthorityLane,
        stream: UnixStream,
        mut policy: HostAuthorityPeerPolicy,
        owner_pidfd: OwnedFd,
        end: Instant,
    ) -> Result<(), HostIssuerTransportError> {
        let _lane = self.lane_admission.enter(lane, end)?;
        let bound = match lane {
            HostAuthorityLane::Observation => 16 * 1024,
            HostAuthorityLane::Issuer => 64 * 1024,
            HostAuthorityLane::Checkpoint => 32 * 1024,
            HostAuthorityLane::DeviceConsumerFrontier
            | HostAuthorityLane::NotesConsumerFrontier => 16 * 1024,
        };
        policy.request_bound = bound;
        policy.response_bound = bound;
        if matches!(lane, HostAuthorityLane::Checkpoint)
            && let Some(checkpoint) = &self.checkpoint
        {
            checkpoint.validate_peer(policy.peer).map_err(unavailable)?;
        }
        let mut channel = HostAuthorityPeerChannel::from_stream(stream, policy, owner_pidfd)?;
        channel.limit_original_end(end)?;
        while channel
            .exchange_with_original_deadline(|bytes, deadline| self.handle(lane, bytes, deadline))?
        {
        }
        Ok(())
    }

    fn handle(
        &self,
        lane: HostAuthorityLane,
        bytes: &[u8],
        deadline: Instant,
    ) -> Result<Vec<u8>, HostIssuerTransportError> {
        check_frame_deadline(deadline)?;
        self.check_logind_lifetime().map_err(unavailable)?;
        check_frame_deadline(deadline)?;
        let result = match lane {
            HostAuthorityLane::Observation => self.observe(bytes),
            HostAuthorityLane::Issuer => self.issue(bytes),
            HostAuthorityLane::Checkpoint => self
                .writer
                .as_ref()
                .ok_or(HostIssuerTransportError::Unavailable)?
                .exchange_checkpoint(
                    &self.issuer,
                    &self.clock,
                    &self
                        .checkpoint
                        .as_ref()
                        .ok_or(HostIssuerTransportError::Unavailable)?
                        .backend,
                    bytes,
                    deadline,
                ),
            HostAuthorityLane::DeviceConsumerFrontier
            | HostAuthorityLane::NotesConsumerFrontier => {
                let consumers = self
                    .consumers
                    .as_ref()
                    .ok_or(HostIssuerTransportError::Unavailable)?;
                let backend = if matches!(lane, HostAuthorityLane::DeviceConsumerFrontier) {
                    &consumers.device
                } else {
                    &consumers.notes
                };
                self.writer
                    .as_ref()
                    .ok_or(HostIssuerTransportError::Unavailable)?
                    .exchange_consumer(&self.issuer, &self.clock, backend, bytes, deadline)
            }
        };
        self.check_logind_lifetime().map_err(unavailable)?;
        check_frame_deadline(deadline)?;
        result
    }

    fn observe(&self, bytes: &[u8]) -> Result<Vec<u8>, HostIssuerTransportError> {
        let request: ObservationRequest = decode(bytes)?;
        if request.operation != "runtime.authority.observation.v1" {
            return self
                .writer
                .as_ref()
                .ok_or(HostIssuerTransportError::Unavailable)?
                .observe(&self.issuer, &self.clock, &self.identity, &request);
        }
        if request.schema_version != 1 {
            return Err(HostIssuerTransportError::InvalidRequest);
        }
        self.issuer
            .with_live_lease(|lease| {
                if lease.binding.principal_id != self.identity.agent_id.as_str() {
                    return Err(io::Error::new(
                        io::ErrorKind::PermissionDenied,
                        "registered lease owner mismatch",
                    ));
                }
                let revocations = self.issuer.revocations()?;
                // The original lease fence remains held through these local reads.
                // Sample after durability work and refuse a lease expiring during it.
                // Do not do another clock-writing verification after this projection.
                let observation = self.clock.refresh_projection().map_err(io::Error::other)?;
                validate_observation_lease(lease, &revocations, observation.observed_unix_ms)?;
                encode_bounded(
                    &ObservationResponse {
                        schema_version: 1,
                        operation: "runtime.authority.observation.v1",
                        authority_epoch: revocations.authority_epoch,
                        revocations,
                        clock: observation.projection,
                        observed_unix_ms: observation.observed_unix_ms,
                        registered_agent_id: self.identity.agent_id.as_str(),
                        spawn_generation: self.identity.spawn_generation,
                    },
                    16 * 1024,
                )
                .map_err(io::Error::other)
            })
            .map_err(unavailable)
    }

    fn issue(&self, bytes: &[u8]) -> Result<Vec<u8>, HostIssuerTransportError> {
        let request: IssuerRequest = decode(bytes)?;
        match request {
            IssuerRequest::VerifyHumanText {
                schema_version: 1,
                ingress,
            } => {
                let owner = self.verify_original_human_text(&ingress)?;
                encode_bounded(
                    &serde_json::json!({
                        "schema_version":1,
                        "operation":"runtime.authbus.human_text.verified.v1",
                        "ingress_sha256":codex_hepta_types::Digest32::of_bytes(&serde_json::to_vec(&ingress).map_err(|_| HostIssuerTransportError::InvalidRequest)?).to_string(),
                        "owner":owner,
                    }),
                    16 * 1024,
                )
            }
            IssuerRequest::VerifyHumanText { .. } => Err(HostIssuerTransportError::InvalidRequest),
            IssuerRequest::FinalUse {
                schema_version,
                binding,
            } => {
                // Paired registration is currently observation-only. Even a
                // preinstalled policy must not reach the generic grant issuer
                // until the actual human/material consumer boundary exists.
                if schema_version != 1
                    || bytes.len() > 16 * 1024
                    || binding.destination_id == crate::paired_preparation::DESTINATION
                {
                    return Err(HostIssuerTransportError::InvalidRequest);
                }
                let result = match &self.calculator {
                    Some(calculator) if binding.destination_id == calculator.destination() => {
                        calculator.issue(&self.issuer, &binding)
                    }
                    _ => match &self.notes {
                        Some(notes) => notes.issue_registered_route(&self.issuer, &binding),
                        None => self.issuer.issue(&binding),
                    },
                };
                let grant = match result {
                    Ok(grant) => grant,
                    Err(error) if error.kind() == io::ErrorKind::PermissionDenied => None,
                    Err(error) => return Err(unavailable(error)),
                };
                let revocations = self.issuer.revocations().map_err(unavailable)?;
                let observation = self.clock.refresh_projection().map_err(unavailable)?;
                if grant.as_ref().is_some_and(|grant| {
                    observation.observed_unix_ms >= grant.grant.expires_at_unix_ms
                }) {
                    return Err(HostIssuerTransportError::Unavailable);
                }
                let denied = grant.is_none();
                encode_bounded(
                    &FinalUseResponse {
                        schema_version: 1,
                        revocations,
                        grant,
                        denial_reason: denied.then_some("authorization_denied"),
                    },
                    64 * 1024,
                )
            }
            IssuerRequest::Objective {
                schema_version,
                body,
            } => {
                if schema_version != 1 {
                    return Err(HostIssuerTransportError::InvalidRequest);
                }
                let ingress = self
                    .writer
                    .as_ref()
                    .ok_or(HostIssuerTransportError::Unavailable)?
                    .sign_objective(&self.issuer, &self.identity, body)
                    .map_err(unavailable)?;
                let observation = self.clock.refresh_projection().map_err(unavailable)?;
                if observation.observed_unix_ms >= ingress.expires_at_ms {
                    return Err(HostIssuerTransportError::Unavailable);
                }
                encode_bounded(
                    &ObjectiveResponse {
                        schema_version: 1,
                        operation: "runtime.authbus.objective.signed.v1",
                        ingress,
                    },
                    64 * 1024,
                )
            }
            IssuerRequest::Text {
                schema_version,
                request_id,
                body,
                mode,
            } => {
                if schema_version != 1 || bytes.len() > 32 * 1024 {
                    return Err(HostIssuerTransportError::InvalidRequest);
                }
                let ingress = self
                    .writer
                    .as_ref()
                    .ok_or(HostIssuerTransportError::Unavailable)?
                    .text(&self.issuer, &self.identity, &request_id, body, mode)
                    .map_err(unavailable)?;
                // A lookup may return an expired original envelope as identity
                // evidence. It never extends its expiry or permits a new send.
                encode_bounded(
                    &TextResponse {
                        schema_version: 1,
                        operation: "runtime.authbus.text.signed.v1",
                        request_id,
                        ingress,
                    },
                    32 * 1024,
                )
            }
        }
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ObservationRequest {
    schema_version: u32,
    operation: String,
}

#[derive(Serialize)]
struct ObservationResponse<'a> {
    schema_version: u32,
    operation: &'static str,
    authority_epoch: u64,
    revocations: FinalUseRevocations,
    clock: HostAuthorityClockProjection,
    observed_unix_ms: u64,
    registered_agent_id: &'a str,
    spawn_generation: u64,
}

#[derive(Deserialize)]
#[serde(tag = "operation", deny_unknown_fields)]
enum IssuerRequest {
    #[serde(rename = "runtime.authbus.human_text.verify.v1")]
    VerifyHumanText {
        schema_version: u32,
        ingress: crate::AuthBusTextIngress,
    },
    #[serde(rename = "runtime.authbus.text.v1")]
    Text {
        schema_version: u32,
        request_id: String,
        body: crate::AuthBusTextBody,
        mode: crate::TextIssuerOperation,
    },
    #[serde(rename = "runtime.agentd.production_operation")]
    FinalUse {
        schema_version: u32,
        binding: FinalUseBinding,
    },
    #[serde(rename = "runtime.authbus.objective.sign.v1")]
    Objective {
        schema_version: u32,
        body: AuthBusObjectiveBody,
    },
}

#[derive(Serialize)]
struct TextResponse {
    schema_version: u32,
    operation: &'static str,
    request_id: String,
    ingress: crate::AuthBusTextIngress,
}

#[derive(Serialize)]
struct FinalUseResponse {
    schema_version: u32,
    revocations: FinalUseRevocations,
    grant: Option<SignedFinalUseGrant>,
    denial_reason: Option<&'static str>,
}

#[derive(Serialize)]
struct ObjectiveResponse {
    schema_version: u32,
    operation: &'static str,
    ingress: AuthBusObjectiveIngress,
}

fn validate_observation_lease(
    lease: &codex_hepta_contracts::authority_lease::AuthorityLease,
    head: &FinalUseRevocations,
    post_io_unix_ms: u64,
) -> io::Result<()> {
    if lease.authority_epoch != head.authority_epoch
        || post_io_unix_ms < lease.issued_at_unix_ms
        || post_io_unix_ms >= lease.expires_at_unix_ms
    {
        return Err(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "lease no longer live after observation I/O",
        ));
    }
    Ok(())
}

fn decode<T: serde::de::DeserializeOwned>(bytes: &[u8]) -> Result<T, HostIssuerTransportError> {
    serde_json::from_slice(bytes).map_err(|_| HostIssuerTransportError::InvalidRequest)
}

fn encode_bounded(
    value: &impl Serialize,
    bound: usize,
) -> Result<Vec<u8>, HostIssuerTransportError> {
    let bytes = serde_json::to_vec(value).map_err(unavailable)?;
    if bytes.is_empty() || bytes.len() > bound {
        return Err(HostIssuerTransportError::Unavailable);
    }
    Ok(bytes)
}

fn unavailable(_: impl std::fmt::Display) -> HostIssuerTransportError {
    HostIssuerTransportError::Unavailable
}

#[cfg(test)]
#[path = "authority_host_service_tests.rs"]
mod tests;
