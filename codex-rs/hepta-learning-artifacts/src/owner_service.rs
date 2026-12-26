//! Named product writer service for the immutable learning-artifact store.
//!
//! Publications are serialized under the existing owner fence. Authentication
//! and deterministic request validation precede the first durable checkpoint.
//! A terminal retry is a receipt lookup, never permission to execute again.

use crate::owner_host::owner_observation::CurrentObservationGuardV1;
use std::error::Error as StdError;
use std::fmt;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signature;
use ed25519_dalek::VerifyingKey;

use crate::ArtifactEvent;
use crate::ArtifactOwnerHostError;
use crate::ArtifactOwnerPublicationCheckpointV1;
use crate::ArtifactOwnerTrustV1;
use crate::ArtifactPublicationError;
use crate::ArtifactPublicationPhaseV1;
use crate::ArtifactPublicationReceiptV1;
use crate::ArtifactPublicationTransactionV1;
use crate::ArtifactRegistry;
use crate::DatasetWithdrawalRegistry;
use crate::LearningArtifactOwnerHost;
use crate::PftParameterShardPayloadV1;
use crate::RegistryHeadRequirementV1;
use crate::SignedArtifactWriterLeaseV1;
use crate::SignedCurrentArtifactHeadV1;
use crate::VerifiedCurrentRegistryViewV1;
use crate::VerifiedPftParameterShardsV1;
use crate::WithdrawalBoundArtifactAdmissionV3;
use crate::owner_host::PublicationPayloadV1;
use crate::validate_registry_head_witness;
use crate::verify_artifact_admission_v3;

#[cfg(target_os = "linux")]
#[path = "owner_service_read_channel.rs"]
mod read_channel;

#[path = "owner_service_preparation.rs"]
mod original_preparation;
#[path = "owner_service_readback.rs"]
mod original_readback;
pub use original_preparation::OriginalArtifactPreparationErrorV1;
pub use original_preparation::OriginalArtifactPreparedPublicationV1;
pub use original_preparation::OriginalArtifactPublicationContextV1;

#[cfg(all(test, target_os = "linux"))]
#[path = "owner_service_original_protocol_test_support.rs"]
mod original_protocol_test_support;
#[cfg(all(test, target_os = "linux"))]
#[path = "owner_service_readback_tests.rs"]
mod original_publication_readback_tests;

#[path = "owner_service_clock.rs"]
mod clock;
#[path = "owner_service_observation.rs"]
mod observation;
use clock::PublicationClock;

#[path = "owner_service_status.rs"]
mod status;
pub use status::LearningArtifactPublicationStatusV1;

#[path = "owner_revocation_service.rs"]
mod revocation;
#[path = "owner_service_revocation.rs"]
mod dataset_revocation;
pub use revocation::ArtifactRevocationReceiptV1;
pub use revocation::LearningArtifactRevokeRequestV1;

#[path = "owner_service_suffix.rs"]
mod suffix;
#[path = "owner_service_withdrawal.rs"]
mod withdrawal;
pub use suffix::ArtifactPublicationHeadPreviewV1;

#[path = "owner_service_current_closure.rs"]
mod current_closure;
#[path = "owner_service_retirement.rs"]
mod retirement;
#[path = "owner_service_withdrawn_current_closure.rs"]
mod withdrawn_current_closure;

#[path = "owner_service_original_read_view.rs"]
mod original_read_view;
#[path = "owner_service_source16d_profile.rs"]
mod source16d_profile;
use source16d_profile::OwnerPublicationProfile;
#[path = "owner_request_journal.rs"]
mod request_journal;
#[path = "owner_request_journal_codec.rs"]
mod request_journal_codec;
pub use request_journal::OwnerRequestDispositionV1;
pub use request_journal::OwnerRequestIdentityV1;
pub use request_journal::OwnerRequestJournalV1;
pub use request_journal::OwnerRequestOutcomeV1;

#[path = "owner_request_capability.rs"]
mod request_capability;
pub use request_capability::ArtifactOwnerActionV1;
pub use request_capability::ArtifactOwnerCapabilityError;
pub use request_capability::ArtifactOwnerClientGrantV1;
pub use request_capability::ArtifactOwnerKeyringV1;
pub use request_capability::SignedArtifactOwnerRequestV1;
pub use request_capability::VerifiedArtifactOwnerRequestV1;

#[path = "owner_request_store.rs"]
mod request_store;
pub use request_store::FsOwnerDurableStoreV1;
pub use request_store::OwnerDurableStoreV1;
pub use request_store::OwnerJournalBindingV1;
pub use request_store::OwnerJournalError;

#[path = "owner_service_controls.rs"]
mod controls;
#[path = "owner_service_durable_control.rs"]
mod durable_control;
#[path = "owner_service_durable_withdrawals.rs"]
mod durable_withdrawals;
pub(crate) use durable_withdrawals::DurableWithdrawalFloor;

#[derive(Clone, Debug)]
pub struct LearningArtifactOwnerServiceConfigV1 {
    pub root: PathBuf,
    pub trust: ArtifactOwnerTrustV1,
    pub writer_lease: SignedArtifactWriterLeaseV1,
    pub required_current_head: Option<SignedCurrentArtifactHeadV1>,
    pub withdrawal_registry: DatasetWithdrawalRegistry,
    pub storage_binding: Digest32,
    pub now: u64,
}

#[derive(Clone, Debug)]
pub struct LearningArtifactPublishRequestV1 {
    pub operation_id: StableId,
    pub admission: WithdrawalBoundArtifactAdmissionV3,
    pub payload: Vec<u8>,
    pub signed_current_head: SignedCurrentArtifactHeadV1,
    pub expected_registry_predecessor_head: Digest32,
    pub now: u64,
}

/// An observation of this process, not a persisted qualification or authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LearningArtifactOwnerServiceStatusV1 {
    pub ready: bool,
    pub draining: bool,
    pub recovery_required: Option<StableId>,
    pub successful_requests: u64,
    pub rejected_requests: u64,
    pub terminal_replays: u64,
    pub authority: AuthorityPosture,
}

pub struct LearningArtifactOwnerService {
    host: LearningArtifactOwnerHost,
    observation_guard: Option<CurrentObservationGuardV1>,
    controls: controls::OwnerDurableControls,
    withdrawal_registry: DatasetWithdrawalRegistry,
    withdrawal_persistence_uncertain: bool,
    original_withdrawal_frontier: Option<DatasetWithdrawalRegistry>,
    registry: ArtifactRegistry,
    storage_binding: Digest32,
    recovery_required: Option<StableId>,
    trust: ArtifactOwnerTrustV1,
    lease: SignedArtifactWriterLeaseV1,
    last_now: u64,
    draining: bool,
    successful_requests: u64,
    rejected_requests: u64,
    terminal_replays: u64,
    original_preparation_instance: Arc<()>,
    original_preparation_fenced: AtomicBool,
    original_preparation_active: Option<StableId>,
    publication_profile: OwnerPublicationProfile,
}

impl fmt::Debug for LearningArtifactOwnerService {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("LearningArtifactOwnerService")
            .field("host", &self.host)
            .field("registry_head", &self.registry.snapshot().head_digest)
            .field("withdrawal_head", &self.withdrawal_registry.head_digest())
            .field("storage_binding", &self.storage_binding)
            .field("status_at_last_observed_time", &self.status(self.last_now))
            .finish()
    }
}

impl LearningArtifactOwnerService {
    pub fn open(
        config: LearningArtifactOwnerServiceConfigV1,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_internal(config, /*complete_provenance*/ false)
    }

    /// Open the existing writer with complete V2 admission preservation and
    /// current provenance checks. This creates no signer or publication authority.
    /// Existing stores require their independently retained signed CURRENT floor.
    pub fn open_with_complete_provenance(
        config: LearningArtifactOwnerServiceConfigV1,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_internal(config, /*complete_provenance*/ true)
    }

    fn open_internal(
        config: LearningArtifactOwnerServiceConfigV1,
        complete_provenance: bool,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_with_modes(config, complete_provenance, false)
    }

    fn open_inner(
        config: LearningArtifactOwnerServiceConfigV1,
        require_durable_withdrawals: bool,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_with_modes(config, false, require_durable_withdrawals)
    }

    fn open_with_modes(
        config: LearningArtifactOwnerServiceConfigV1,
        complete_provenance: bool,
        require_durable_withdrawals: bool,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_with_profile(
            config,
            complete_provenance,
            require_durable_withdrawals,
            OwnerPublicationProfile::Current,
        )
    }

    fn open_with_profile(
        mut config: LearningArtifactOwnerServiceConfigV1,
        complete_provenance: bool,
        require_durable_withdrawals: bool,
        publication_profile: OwnerPublicationProfile,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        controls::require_platform_durability(require_durable_withdrawals)?;
        if config.storage_binding.is_zero()
            || config.withdrawal_registry.scope_digest()
                != Some(config.trust.withdrawal_scope_digest)
        {
            return Err(LearningArtifactOwnerServiceError::InvalidConfiguration);
        }
        let independently_anchored = config.required_current_head.is_some();
        let trust = config.trust.clone();
        let lease = config.writer_lease.clone();
        let mut host = if complete_provenance {
            LearningArtifactOwnerHost::open_with_complete_provenance(
                &config.root,
                config.trust,
                config.writer_lease,
                config.required_current_head,
                config.now,
            )?
        } else {
            match config.required_current_head {
                Some(current) => LearningArtifactOwnerHost::open_with_required_current_head(
                    &config.root,
                    config.trust,
                    config.writer_lease,
                    current,
                    config.now,
                )?,
                None => LearningArtifactOwnerHost::open(
                    &config.root,
                    config.trust,
                    config.writer_lease,
                    config.now,
                )?,
            }
        };
        let observation_guard = Some(host.acquire_current_observation_exclusive()?);
        if publication_profile == OwnerPublicationProfile::Source16dV1 {
            // The legacy physical frontier can only extend this authenticated
            // prefix under the same writer fence. It can withdraw authority;
            // it cannot authenticate an actor or renew the supplied lease.
            if let Some(current) = host.discover_current_head(config.now)?
                && current.signed.binding != config.storage_binding
            {
                return Err(LearningArtifactOwnerServiceError::InvalidConfiguration);
            }
            config.withdrawal_registry = host.recover_original_withdrawal_frontier(
                &config.withdrawal_registry,
                config.storage_binding,
            )?;
            // Preserve the source profile's exact read-only drain-record
            // diagnosis before the current host's stricter custody checks.
            // The same bounded decoder is used by the current local controls;
            // no error is relabelled and no drain is created or acknowledged.
            durable_control::DurableDrain::new(
                &config.root,
                &trust.registry_id,
                trust.withdrawal_scope_digest,
                config.storage_binding,
            )
            .requested()
            .map_err(ArtifactOwnerHostError::from)?;
        }
        host.reconcile_readable_acknowledgements()?;
        let draining = host.has_durable_drain(config.storage_binding)?;
        let registry = host.recover_current_registry(config.now)?;
        if complete_provenance {
            if let Some(current) = host.discover_current_head(config.now)?
                && (!independently_anchored || current.signed.binding != config.storage_binding)
            {
                return Err(LearningArtifactOwnerServiceError::InvalidConfiguration);
            }
            host.current_provenance(&registry, &config.withdrawal_registry, config.now)?;
        }
        let recovery = host.recovery_required_operations()?;
        let recovery = host.reconcile_retired_operations(
            recovery,
            &config.withdrawal_registry,
            config.storage_binding,
            config.now,
        )?;
        let recovery = host.reconcile_current_closures(
            recovery,
            &config.withdrawal_registry,
            config.storage_binding,
            config.now,
        )?;
        let recovery = host.reconcile_withdrawn_current_closures(
            recovery,
            &config.withdrawal_registry,
            config.storage_binding,
            config.now,
        )?;
        let mut recovery: Vec<_> = recovery
            .into_iter()
            .map(|checkpoint| checkpoint.operation_id)
            .collect();
        recovery.extend(host.pending_dataset_revocations()?);
        if recovery.len() > 1 {
            return Err(LearningArtifactOwnerServiceError::RecoveryConflict);
        }
        let recovery_required = recovery.into_iter().next();
        host.persist_withdrawal_floor(&config.withdrawal_registry, config.storage_binding)?;
        let controls = controls::OwnerDurableControls::open(
            &config.root,
            &trust,
            config.storage_binding,
            &config.withdrawal_registry,
            require_durable_withdrawals,
        )?;
        let draining = draining || controls.initial_draining;
        let original_withdrawal_frontier =
            if publication_profile == OwnerPublicationProfile::Source16dV1 {
                host.require_original_withdrawal_frontier(
                    &config.withdrawal_registry,
                    config.storage_binding,
                )?;
                Some(config.withdrawal_registry.clone())
            } else {
                None
            };
        let mut service = Self {
            host,
            observation_guard,
            controls,
            withdrawal_registry: config.withdrawal_registry,
            withdrawal_persistence_uncertain: false,
            original_withdrawal_frontier,
            registry,
            storage_binding: config.storage_binding,
            recovery_required,
            trust,
            lease,
            last_now: config.now,
            draining,
            successful_requests: 0,
            rejected_requests: 0,
            terminal_replays: 0,
            original_preparation_instance: Arc::new(()),
            original_preparation_fenced: AtomicBool::new(false),
            original_preparation_active: None,
            publication_profile,
        };
        service.release_settled_observation()?;
        Ok(service)
    }

    #[must_use]
    pub fn registry(&self) -> &ArtifactRegistry {
        &self.registry
    }

    /// Authenticated trust configuration of this sole artifact owner.
    #[must_use]
    pub fn trust_digest(&self) -> Digest32 {
        self.host.trust_digest()
    }

    pub fn current_registry_view(
        &self,
        now: u64,
    ) -> Result<VerifiedCurrentRegistryViewV1, LearningArtifactOwnerServiceError> {
        self.require_durable_withdrawal_floor()?;
        self.require_settled_withdrawals()?;
        if let Some(operation_id) = &self.recovery_required {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                operation_id.clone(),
            ));
        }
        let observation = self.observe_settled_current()?;
        let mut view = self.host.current_registry_view(now)?;
        if self.host.requires_complete_provenance() {
            let provenance =
                self.host
                    .current_provenance(view.registry(), &self.withdrawal_registry, now)?;
            view.restrict_eligibility(provenance.ineligible);
            view.bind_source_datasets(provenance.source_datasets);
            view.bind_provenance_currentness(
                self.withdrawal_registry.head_digest(),
                provenance.eligible_until,
            );
        }
        observation.validate()?;
        Ok(view)
    }

    /// Recheck a previously owner-read opaque view immediately before bounded
    /// read-only use. Trust, storage binding, current head and recovery state
    /// come from this sole writer, never from the caller's proposed authority.
    ///
    /// The host supplies its actual clock after waits/I/O. Holding this shared
    /// borrow excludes publication through this owner during the check, but
    /// this method does not refresh Memory or provide a distributed effect lock.
    pub fn revalidate_current_registry_view(
        &self,
        view: &VerifiedCurrentRegistryViewV1,
        now: u64,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        self.require_durable_withdrawal_floor()?;
        self.require_settled_withdrawals()?;
        if let Some(operation_id) = &self.recovery_required {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                operation_id.clone(),
            ));
        }
        let observation = self.observe_settled_current()?;
        if now < self.last_now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        if view.receipt().binding != self.storage_binding
            || view.receipt().head_digest
                != self
                    .registry
                    .records()
                    .last()
                    .map_or(Digest32::ZERO, |record| record.chain_digest)
            || view.receipt().records != self.registry.records().len()
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict.into());
        }
        self.host.revalidate_current_registry_view(view, now)?;
        if self.host.requires_complete_provenance() {
            view.revalidate_provenance_currentness(self.withdrawal_registry.head_digest(), now)?;
        }
        observation.validate()?;
        Ok(())
    }

    #[must_use]
    pub fn withdrawal_registry(&self) -> &DatasetWithdrawalRegistry {
        &self.withdrawal_registry
    }

    #[must_use]
    pub fn recovery_required(&self) -> Option<&StableId> {
        self.recovery_required.as_ref()
    }

    /// Process-local admission readiness. A transport must additionally check
    /// its authentication and independently supplied current-head freshness.
    /// `now` is supplied by the trusted host clock, never by a wire request.
    #[must_use]
    pub fn status(&self, now: u64) -> LearningArtifactOwnerServiceStatusV1 {
        let signer_live = self.trust.writer_signers.iter().any(|signer| {
            signer.signer_id == self.lease.signer_id
                && now <= signer.expires_at
                && signer.revoked_at.is_none_or(|at| now < at)
        });
        LearningArtifactOwnerServiceStatusV1 {
            ready: !self.draining
                && self.observation_guard.is_none()
                && !self.withdrawal_persistence_uncertain
                && !self.original_preparation_fenced.load(Ordering::Acquire)
                && self.withdrawals_settled()
                && self.recovery_required.is_none()
                && now >= self.last_now
                && now >= self.lease.issued_at
                && now <= self.lease.expires_at
                && signer_live
                && (!self.is_source16d_profile()
                    || (self.host.check_current_writer(now).is_ok()
                        && self.require_original_withdrawal().is_ok())),
            draining: self.draining,
            recovery_required: self.recovery_required.clone(),
            successful_requests: self.successful_requests,
            rejected_requests: self.rejected_requests,
            terminal_replays: self.terminal_replays,
            authority: AuthorityPosture::DENY_ALL,
        }
    }

    /// Close admission while retaining the writer fence. Publication takes
    /// `&mut self`, so the host serializes drain after an in-flight call. Drop
    /// the drained service only after the transport has stopped admitting work.
    pub fn begin_shutdown(&mut self) {
        self.draining = true;
    }

    /// Install a same-scope monotonic prefix extension. Authentication and
    /// durable distribution of this frontier are host duties. An uncertain
    /// local write retains the new frontier and blocks use until an exact or
    /// longer authenticated prefix is persisted.
    pub fn install_withdrawal_frontier(
        &mut self,
        next: DatasetWithdrawalRegistry,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        if self.draining {
            return Err(LearningArtifactOwnerServiceError::ShuttingDown);
        }
        if next.scope_digest() != self.withdrawal_registry.scope_digest() {
            return Err(LearningArtifactOwnerServiceError::WithdrawalFrontierConflict);
        }
        let current = self.withdrawal_registry.snapshot();
        let next_snapshot = next.snapshot();
        if next_snapshot.records().len() < current.records().len()
            || &next_snapshot.records()[..current.records().len()] != current.records()
        {
            return Err(LearningArtifactOwnerServiceError::WithdrawalFrontierConflict);
        }
        self.ensure_observation_guard()?;
        if let Some(before) = &self.original_withdrawal_frontier
            && self.withdrawal_persistence_uncertain
            && next_snapshot != current
        {
            // Complete the already accepted frontier before accepting a longer
            // one. The pending bytes still describe that original exact intent,
            // including an uncertain idempotent update of the same frontier.
            self.host
                .persist_withdrawal_floor(&self.withdrawal_registry, self.storage_binding)?;
            self.host.install_original_withdrawal_frontier(
                before,
                &self.withdrawal_registry,
                self.storage_binding,
            )?;
            self.original_withdrawal_frontier = Some(self.withdrawal_registry.clone());
        }

        self.withdrawal_registry = next;
        self.withdrawal_persistence_uncertain = true;
        self.host
            .persist_withdrawal_floor(&self.withdrawal_registry, self.storage_binding)?;
        if let Some(before) = &self.original_withdrawal_frontier {
            self.host.install_original_withdrawal_frontier(
                before,
                &self.withdrawal_registry,
                self.storage_binding,
            )?;
            self.original_withdrawal_frontier = Some(self.withdrawal_registry.clone());
        }
        self.persist_withdrawal_frontier()?;
        self.withdrawal_persistence_uncertain = false;
        self.release_settled_observation()?;
        Ok(())
    }

    fn require_durable_withdrawal_floor(&self) -> Result<(), LearningArtifactOwnerServiceError> {
        if self.withdrawal_persistence_uncertain {
            return Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown);
        }
        if self.original_withdrawal_frontier.is_some() {
            self.host.require_original_withdrawal_frontier(
                &self.withdrawal_registry,
                self.storage_binding,
            )?;
        }
        Ok(())
    }

    pub fn publish(
        &mut self,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.publish_payload(request, PublicationPayloadV1::Ordinary)
    }

    /// Publish while sampling the embedding host's existing fallible clock at
    /// durable phase boundaries. This does not provision or attest a clock.
    /// Exact terminal retries keep their historical receipt without sampling.
    pub fn publish_with_clock(
        &mut self,
        request: LearningArtifactPublishRequestV1,
        clock: &mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.publish_payload_with_clock(request, PublicationPayloadV1::Ordinary, clock)
    }

    /// Publish complete PFT shard bytes through the existing authorized owner.
    /// A previous manifest-only checkpoint is rejected, not silently upgraded.
    pub fn publish_pft_shards<'a>(
        &mut self,
        request: LearningArtifactPublishRequestV1,
        verified: &'a VerifiedPftParameterShardsV1,
        payloads: &'a [PftParameterShardPayloadV1<'a>],
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.publish_payload(
            request,
            PublicationPayloadV1::PftShards { verified, payloads },
        )
    }

    /// Apply the same phase clock to the existing PFT mode and sidecar path.
    /// All descriptor, immutable contract and durable sidecar checks remain owned
    /// by the existing host; a clock sample is not a sidecar durability receipt.
    pub fn publish_pft_shards_with_clock<'a>(
        &mut self,
        request: LearningArtifactPublishRequestV1,
        verified: &'a VerifiedPftParameterShardsV1,
        payloads: &'a [PftParameterShardPayloadV1<'a>],
        clock: &mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.publish_payload_with_clock(
            request,
            PublicationPayloadV1::PftShards { verified, payloads },
            clock,
        )
    }

    fn publish_payload(
        &mut self,
        request: LearningArtifactPublishRequestV1,
        payload: PublicationPayloadV1<'_>,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        // Preserve the existing fixed logical-time embedding contract.
        let now = request.now;
        self.publish_payload_with_clock(request, payload, &mut || Ok(now))
    }

    fn publish_payload_with_clock(
        &mut self,
        request: LearningArtifactPublishRequestV1,
        payload: PublicationPayloadV1<'_>,
        source: &mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.publish_payload_with_state_changes_and_clock(request, payload, None, source)
    }

    fn publish_payload_with_state_changes_and_clock(
        &mut self,
        mut request: LearningArtifactPublishRequestV1,
        payload: PublicationPayloadV1<'_>,
        state_changes: Option<&[ArtifactEvent]>,
        source: &mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.require_durable_withdrawal_floor()?;
        self.require_settled_withdrawals()?;
        if self.is_source16d_profile() {
            match self.source16d_publication_preflight(&request, &payload, state_changes) {
                Ok(Some(receipt)) => {
                    // This exact historical ACK is an observation. In
                    // particular it neither samples nor advances last_now.
                    self.successful_requests = self.successful_requests.saturating_add(1);
                    self.terminal_replays = self.terminal_replays.saturating_add(1);
                    return Ok(receipt);
                }
                Ok(None) => {}
                Err(error) => {
                    return Err(self.source16d_preflight_rejected(&request.operation_id, error));
                }
            }
        } else if self.draining {
            return Err(LearningArtifactOwnerServiceError::ShuttingDown);
        }
        if request.now < self.last_now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        self.last_now = request.now;
        // A fresh split-protocol continuation is the only writer for its intent.
        // Keep all existing time, drain, withdrawal and retirement checks.
        if let Some(operation) = &self.original_preparation_active
            && self.recovery_required.as_ref() == Some(operation)
        {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                operation.clone(),
            ));
        }
        if let Some(blocked) = &self.recovery_required
            && blocked != &request.operation_id
        {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                blocked.clone(),
            ));
        }
        self.ensure_observation_guard()?;
        let operation_id = request.operation_id.clone();
        if let Err(error) = self.host.require_unretired_operation(&operation_id) {
            self.rejected_requests = self.rejected_requests.saturating_add(1);
            // A known terminal disposition must not recreate the recovery fence from its
            // deliberately preserved non-ACK checkpoint. Uncertain reads do.
            if !matches!(
                &error,
                ArtifactOwnerHostError::PublicationRetired
                    | ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement
            ) {
                self.recovery_required = Some(operation_id);
            }
            self.release_settled_observation()?;
            return Err(error.into());
        }
        let mut clock = PublicationClock::new(request.now, source);
        let result = match self.publish_inner(&mut request, &payload, state_changes, &mut clock) {
            Ok(receipt) => {
                self.recovery_required = None;
                self.successful_requests = self.successful_requests.saturating_add(1);
                Ok(receipt)
            }
            Err(error) => {
                self.rejected_requests = self.rejected_requests.saturating_add(1);
                // A failed recovery read is itself an uncertainty fence. Do not
                // let `?` discard this guard and admit a different operation ID.
                match self.host.recover_publication(&operation_id) {
                    Ok(Some(recovery))
                        if recovery.checkpoint.phase
                            != ArtifactPublicationPhaseV1::Acknowledged =>
                    {
                        self.recovery_required = Some(operation_id);
                    }
                    Err(recovery_error) => {
                        self.recovery_required = Some(operation_id);
                        return Err(recovery_error.into());
                    }
                    Ok(Some(_))
                        if matches!(
                            &error,
                            LearningArtifactOwnerServiceError::Host(
                                ArtifactOwnerHostError::Indeterminate
                            ) | LearningArtifactOwnerServiceError::Host(
                                ArtifactOwnerHostError::Storage(
                                    crate::ArtifactStorageError::Indeterminate
                                )
                            )
                        ) =>
                    {
                        self.recovery_required = Some(operation_id);
                    }
                    Ok(Some(_)) | Ok(None) => {}
                }
                Err(error)
            }
        };
        self.release_settled_observation()?;
        result
    }

    fn refresh_publication_time(
        &mut self,
        request: &mut LearningArtifactPublishRequestV1,
        clock: &mut PublicationClock<'_>,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        let now = clock.sample()?;
        self.last_now = now;
        request.now = now;
        Ok(())
    }

    fn publish_inner(
        &mut self,
        request: &mut LearningArtifactPublishRequestV1,
        payload: &PublicationPayloadV1<'_>,
        state_changes: Option<&[ArtifactEvent]>,
        clock: &mut PublicationClock<'_>,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.validate_request(request)?;
        payload.validate_bytes(request)?;

        let checkpoint = self.host.recover_publication(&request.operation_id)?;
        if let Some(recovery) = checkpoint.as_ref() {
            validate_request_against_checkpoint(request, &recovery.checkpoint)?;
            if recovery.checkpoint.phase == ArtifactPublicationPhaseV1::Acknowledged {
                let receipt = self.authenticated_receipt(request, &recovery.checkpoint)?;
                // Even the ordinary API must not omit a previously committed suffix.
                suffix::replay_acknowledged_suffix(
                    &self.host,
                    request,
                    &recovery.checkpoint,
                    state_changes.unwrap_or(&[]),
                )?;
                payload.recheck_ack(&self.host, &recovery.checkpoint, request)?;
                self.host
                    .reconcile_acknowledged_publication(&recovery.checkpoint)?;
                if self.recovery_required.is_some() {
                    self.registry = self.host.recover_current_registry(request.now)?;
                }
                self.terminal_replays = self.terminal_replays.saturating_add(1);
                return Ok(receipt);
            }
        } else if request.expected_registry_predecessor_head != self.registry.snapshot().head_digest
        {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }

        self.refresh_publication_time(request, clock)?;
        self.authenticate_head(request, request.now, /*historical*/ false)?;
        if let Some(current) = self.host.discover_current_head(request.now)? {
            let witness = &request.signed_current_head.witness;
            if current.signed == request.signed_current_head {
                if checkpoint.is_none() {
                    return Err(LearningArtifactOwnerServiceError::RequestMismatch);
                }
            } else if current.signed.witness.head_digest
                != request.expected_registry_predecessor_head
                || witness.generation <= current.signed.witness.generation
                || witness.authority_epoch < current.signed.witness.authority_epoch
            {
                return Err(LearningArtifactOwnerServiceError::RequestMismatch);
            }
        }
        let predecessor = self
            .host
            .recover_registry_by_head(request.expected_registry_predecessor_head)?;
        let mut staged = predecessor.clone();
        // Pure preview: invalid content, signature, lineage or head must not
        // leave a Prepared checkpoint that blocks subsequent valid operations.
        self.refresh_publication_time(request, clock)?;
        let preview = ArtifactPublicationTransactionV1::begin(
            request.operation_id.clone(),
            request.admission.clone(),
            &self.withdrawal_registry,
            &predecessor,
            request.expected_registry_predecessor_head,
            request.now,
        )?;
        self.host
            .stage_compatibility_registration(&preview, &mut staged, request.now)?;
        if let Some(state_changes) = state_changes {
            crate::publication_registry_suffix::stage_state_changes(
                preview.intent(),
                &mut staged,
                state_changes,
            )?;
        }
        if staged.snapshot().head_digest != request.signed_current_head.witness.head_digest {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        if self.is_source16d_profile()
            && let Some(recovery) = &checkpoint
        {
            // Original recovery revalidates the actual payload/snapshot/witness
            // before any phase can advance. The host retains and rechecks the
            // same verified descriptors through each original content read.
            self.host
                .verify_source16d_durable_inputs(&staged, request, &recovery.checkpoint)?;
        }
        // Authentication and pure preview have completed, with the real writer
        // lease checked by staging. The mode marker must precede Prepared, but
        // sidecar I/O follows it so failures retain the existing recovery fence.
        self.refresh_publication_time(request, clock)?;
        payload.prepare_contract(&self.host, &preview, request)?;
        self.refresh_publication_time(request, clock)?;
        let mut transaction = match checkpoint {
            Some(recovery) => {
                let rebuilt = rebuild_transaction(
                    &self.host,
                    preview,
                    &staged,
                    &self.withdrawal_registry,
                    request,
                    &recovery.checkpoint,
                )?;
                self.refresh_publication_time(request, clock)?;
                // Do not overwrite Prepared with the new lease's digest.
                self.host
                    .resume_publication(rebuilt.snapshot(), request.now)?
            }
            None => self.host.begin_publication(
                request.operation_id.clone(),
                request.admission.clone(),
                &self.withdrawal_registry,
                &predecessor,
                request.expected_registry_predecessor_head,
                request.now,
            )?,
        };
        self.refresh_publication_time(request, clock)?;
        if let Some(state_changes) = state_changes
            && !state_changes.is_empty()
        {
            // The pure preview is rechecked under the actual persisted phase.
            // Replaying these exact event IDs does not append a second suffix.
            self.host.stage_publication_state_changes(
                &transaction,
                &mut staged,
                state_changes,
                request.now,
            )?;
        }
        let sidecars = payload.persist(&self.host, &transaction, request)?;
        if transaction.phase() == ArtifactPublicationPhaseV1::Prepared {
            self.refresh_publication_time(request, clock)?;
            match &sidecars {
                Some(guard) => self.host.ensure_pft_payload_durable(
                    &mut transaction,
                    &staged,
                    &request.payload,
                    guard,
                    request.now,
                )?,
                None => self.host.ensure_payload_durable(
                    &mut transaction,
                    &staged,
                    &request.payload,
                    request.now,
                )?,
            };
        }
        if transaction.phase() == ArtifactPublicationPhaseV1::PayloadDurable {
            self.refresh_publication_time(request, clock)?;
            match &sidecars {
                Some(guard) => self.host.ensure_pft_registry_durable(
                    &mut transaction,
                    &staged,
                    &self.withdrawal_registry,
                    self.storage_binding,
                    guard,
                    request.now,
                )?,
                None => self.host.ensure_registry_durable(
                    &mut transaction,
                    &staged,
                    &self.withdrawal_registry,
                    self.storage_binding,
                    request.now,
                )?,
            };
        }
        if transaction.phase() == ArtifactPublicationPhaseV1::RegistryDurable {
            self.refresh_publication_time(request, clock)?;
            match &sidecars {
                Some(guard) => self.host.ensure_pft_witness_durable(
                    &mut transaction,
                    &request.signed_current_head,
                    &self.withdrawal_registry,
                    guard,
                    request.now,
                )?,
                None => self.host.ensure_witness_durable(
                    &mut transaction,
                    &request.signed_current_head,
                    &self.withdrawal_registry,
                    request.now,
                )?,
            };
        }
        if transaction.phase() != ArtifactPublicationPhaseV1::WitnessDurable {
            return Err(LearningArtifactOwnerServiceError::UnexpectedPhase);
        }
        self.refresh_publication_time(request, clock)?;
        let receipt = match &sidecars {
            Some(guard) => self.host.acknowledge_pft(
                &mut transaction,
                guard,
                &self.withdrawal_registry,
                request.now,
            )?,
            None => {
                self.host
                    .acknowledge(&mut transaction, &self.withdrawal_registry, request.now)?
            }
        };
        self.registry = staged;
        Ok(receipt)
    }

    /// Read an exact historical ACK without admitting or resuming publication.
    /// This remains available while draining or after source/lease expiry. It
    /// returns recovery evidence only and never a currently usable candidate.
    pub fn acknowledged_publication_receipt(
        &self,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<Option<ArtifactPublicationReceiptV1>, LearningArtifactOwnerServiceError> {
        self.acknowledged_receipt(request, PublicationPayloadV1::Ordinary, None)
    }

    /// Recheck an exact historical sharded ACK without writing or renewing a lease.
    pub fn acknowledged_pft_publication_receipt(
        &self,
        request: &LearningArtifactPublishRequestV1,
        verified: &VerifiedPftParameterShardsV1,
    ) -> Result<Option<ArtifactPublicationReceiptV1>, LearningArtifactOwnerServiceError> {
        self.acknowledged_receipt(
            request,
            PublicationPayloadV1::PftShards {
                verified,
                payloads: &[],
            },
            None,
        )
    }

    fn acknowledged_receipt(
        &self,
        request: &LearningArtifactPublishRequestV1,
        payload: PublicationPayloadV1<'_>,
        state_changes: Option<&[ArtifactEvent]>,
    ) -> Result<Option<ArtifactPublicationReceiptV1>, LearningArtifactOwnerServiceError> {
        self.validate_request(request)?;
        payload.validate_descriptor(request)?;
        let Some(recovery) = self.host.recover_publication(&request.operation_id)? else {
            return Ok(None);
        };
        validate_request_against_checkpoint(request, &recovery.checkpoint)?;
        if recovery.checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged {
            return Ok(None);
        }
        let receipt = self.authenticated_receipt(request, &recovery.checkpoint)?;
        // Even the ordinary API must not omit a previously committed suffix.
        suffix::replay_acknowledged_suffix(
            &self.host,
            request,
            &recovery.checkpoint,
            state_changes.unwrap_or(&[]),
        )?;
        payload.recheck_ack(&self.host, &recovery.checkpoint, request)?;
        Ok(Some(receipt))
    }

    fn validate_request(
        &self,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        let manifest = &request.admission.validated_manifest.manifest;
        if request.signed_current_head.binding != self.storage_binding
            || request.signed_current_head.witness.predecessor_head_digest
                != request.expected_registry_predecessor_head
            || request.signed_current_head.withdrawal_scope_digest
                != self.trust.withdrawal_scope_digest
            || request.admission.withdrawal_scope_digest != self.trust.withdrawal_scope_digest
            || request.payload.len() as u64 != manifest.encoded_size_bytes
            || request.payload.len() > 64 * 1024 * 1024
            || Digest32::of_bytes(&request.payload) != manifest.bytes_digest
        {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        // Validate the whole admission, not only caller-writable digest fields,
        // including for terminal receipt lookups after credential expiry.
        verify_artifact_admission_v3(
            &request.admission,
            request.admission.withdrawal_head_digest,
            request.admission.admitted_at,
        )
        .map_err(ArtifactPublicationError::from)?;

        Ok(())
    }

    fn authenticated_receipt(
        &self,
        request: &LearningArtifactPublishRequestV1,
        checkpoint: &ArtifactOwnerPublicationCheckpointV1,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        let at = checkpoint
            .acknowledged_at
            .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?;
        let witness_digest = self.authenticate_head(request, at, /*historical*/ true)?;
        if checkpoint
            .witness_receipt
            .is_none_or(|receipt| receipt.witness_digest != witness_digest)
            || checkpoint.registry_receipt.is_none_or(|receipt| {
                receipt.head_digest != request.signed_current_head.witness.head_digest
                    || receipt.binding != self.storage_binding
            })
        {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        receipt_from_checkpoint(checkpoint)
    }

    fn authenticate_head(
        &self,
        request: &LearningArtifactPublishRequestV1,
        now: u64,
        historical: bool,
    ) -> Result<Digest32, LearningArtifactOwnerServiceError> {
        let signed = &request.signed_current_head;
        let witness = &signed.witness;
        let signer = self
            .trust
            .head_signers
            .iter()
            .find(|signer| signer.signer_id == witness.signer_id)
            .ok_or(LearningArtifactOwnerServiceError::RequestMismatch)?;
        if witness.registry_id != self.trust.registry_id
            || witness.signing_key_digest != Digest32::of_bytes(&signer.verifying_key)
            || witness.authority_epoch < signer.minimum_authority_epoch
            || witness.authority_epoch > signer.maximum_authority_epoch
            || witness.issued_at < signer.valid_from
            || witness.issued_at > signer.expires_at
            || signer.revoked_at.is_some_and(|at| witness.issued_at >= at)
            || (!historical
                && (now > signer.expires_at || signer.revoked_at.is_some_and(|at| now >= at)))
        {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        VerifyingKey::from_bytes(&signer.verifying_key)
            .map_err(|_| LearningArtifactOwnerServiceError::RequestMismatch)?
            .verify_strict(
                &signed.signing_bytes(),
                &Signature::from_bytes(&signed.signature),
            )
            .map_err(|_| LearningArtifactOwnerServiceError::RequestMismatch)?;
        let requirement = RegistryHeadRequirementV1 {
            registry_id: self.trust.registry_id.clone(),
            minimum_generation: self.trust.minimum_registry_generation,
            expected_predecessor_head_digest: request.expected_registry_predecessor_head,
            minimum_authority_epoch: self.trust.minimum_authority_epoch,
            now,
        };
        Ok(validate_registry_head_witness(witness, &requirement)
            .map_err(|_| LearningArtifactOwnerServiceError::RequestMismatch)?
            .witness_digest)
    }
}

fn validate_request_against_checkpoint(
    request: &LearningArtifactPublishRequestV1,
    checkpoint: &ArtifactOwnerPublicationCheckpointV1,
) -> Result<(), LearningArtifactOwnerServiceError> {
    if checkpoint.operation_id != request.operation_id
        || checkpoint.admission_digest != request.admission.admission_digest
        || checkpoint.withdrawal_scope_digest != request.admission.withdrawal_scope_digest
        || checkpoint.withdrawal_head_digest != request.admission.withdrawal_head_digest
        || checkpoint.expected_registry_predecessor_head
            != request.expected_registry_predecessor_head
    {
        return Err(LearningArtifactOwnerServiceError::RequestMismatch);
    }
    Ok(())
}

fn rebuild_transaction(
    host: &LearningArtifactOwnerHost,
    mut transaction: ArtifactPublicationTransactionV1,
    staged: &ArtifactRegistry,
    withdrawals: &DatasetWithdrawalRegistry,
    request: &LearningArtifactPublishRequestV1,
    checkpoint: &ArtifactOwnerPublicationCheckpointV1,
) -> Result<ArtifactPublicationTransactionV1, LearningArtifactOwnerServiceError> {
    if phase_at_least(checkpoint.phase, ArtifactPublicationPhaseV1::PayloadDurable) {
        let manifest = &request.admission.validated_manifest.manifest;
        transaction.record_payload_durable(manifest.bytes_digest, manifest.encoded_size_bytes)?;
    }
    if phase_at_least(
        checkpoint.phase,
        ArtifactPublicationPhaseV1::RegistryDurable,
    ) {
        let receipt = checkpoint
            .registry_receipt
            .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?;
        // The checkpoint describes what was persisted; recheck the actual
        // snapshot before publishing a witness or acknowledging recovery.
        if host.read_durable_registry(receipt)?.snapshot() != staged.snapshot() {
            return Err(LearningArtifactOwnerServiceError::CheckpointMismatch);
        }
        transaction.record_registry_durable(staged, receipt, withdrawals, request.now)?;
    }
    if phase_at_least(checkpoint.phase, ArtifactPublicationPhaseV1::WitnessDurable) {
        let witness = &request.signed_current_head.witness;
        let requirement = RegistryHeadRequirementV1 {
            registry_id: witness.registry_id.clone(),
            minimum_generation: witness.generation,
            expected_predecessor_head_digest: request.expected_registry_predecessor_head,
            minimum_authority_epoch: witness.authority_epoch,
            now: request.now,
        };
        transaction.record_witness_durable(
            witness,
            &requirement,
            checkpoint
                .witness_receipt
                .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?,
            withdrawals,
            request.now,
        )?;
    }
    if transaction.state_digest() != checkpoint.state_digest {
        return Err(LearningArtifactOwnerServiceError::CheckpointMismatch);
    }
    Ok(transaction)
}

fn receipt_from_checkpoint(
    checkpoint: &ArtifactOwnerPublicationCheckpointV1,
) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
    let registry = checkpoint
        .registry_receipt
        .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?;
    let witness = checkpoint
        .witness_receipt
        .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?;
    Ok(ArtifactPublicationReceiptV1 {
        operation_id: checkpoint.operation_id.clone(),
        admission_digest: checkpoint.admission_digest,
        registry_head_digest: registry.head_digest,
        witness_digest: witness.witness_digest,
        state_digest: checkpoint.state_digest,
        acknowledged_at: checkpoint
            .acknowledged_at
            .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?,
        authority: AuthorityPosture::DENY_ALL,
    })
}

const fn phase_at_least(
    actual: ArtifactPublicationPhaseV1,
    expected: ArtifactPublicationPhaseV1,
) -> bool {
    phase_rank(actual) >= phase_rank(expected)
}

const fn phase_rank(phase: ArtifactPublicationPhaseV1) -> u8 {
    match phase {
        ArtifactPublicationPhaseV1::Prepared => 0,
        ArtifactPublicationPhaseV1::PayloadDurable => 1,
        ArtifactPublicationPhaseV1::RegistryDurable => 2,
        ArtifactPublicationPhaseV1::WitnessDurable => 3,
        ArtifactPublicationPhaseV1::Acknowledged => 4,
    }
}

#[derive(Debug)]
pub enum LearningArtifactOwnerServiceError {
    Host(ArtifactOwnerHostError),
    Publication(ArtifactPublicationError),
    DatasetRevocation(crate::DatasetRevocationError),
    ControlIo(std::io::Error),
    InvalidConfiguration,
    WithdrawalFrontierConflict,
    WithdrawalDurabilityUnknown,
    RecoveryConflict,
    RecoveryRequired(StableId),
    RequestMismatch,
    CheckpointShape,
    CheckpointMismatch,
    UnexpectedPhase,
    ShuttingDown,
    NonMonotonicTime,
    ClockUnavailable,
    ClockRegression,
}

impl fmt::Display for LearningArtifactOwnerServiceError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for LearningArtifactOwnerServiceError {}

impl From<ArtifactOwnerHostError> for LearningArtifactOwnerServiceError {
    fn from(value: ArtifactOwnerHostError) -> Self {
        Self::Host(value)
    }
}

impl From<ArtifactPublicationError> for LearningArtifactOwnerServiceError {
    fn from(value: ArtifactPublicationError) -> Self {
        Self::Publication(value)
    }
}

impl From<crate::DatasetRevocationError> for LearningArtifactOwnerServiceError {
    fn from(value: crate::DatasetRevocationError) -> Self {
        Self::DatasetRevocation(value)
    }
}

#[cfg(test)]
#[path = "owner_service_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "owner_service_original_publication_tests.rs"]
mod original_publication_tests;

#[cfg(test)]
#[path = "owner_service_observation_tests.rs"]
mod observation_tests;
#[cfg(all(test, unix))]
#[path = "owner_service_legacy_withdrawal_tests.rs"]
mod withdrawal_tests;

#[cfg(all(test, unix))]
#[path = "owner_request_store_tests.rs"]
mod request_store_tests;

#[cfg(all(test, unix))]
#[path = "owner_request_prepared_tests.rs"]
mod request_prepared_tests;

#[cfg(all(test, unix))]
#[path = "owner_request_terminal_tests.rs"]
mod request_terminal_tests;

#[cfg(test)]
#[path = "owner_service_source16d_tests.rs"]
mod source16d_tests;

#[cfg(test)]
#[path = "owner_service_source16d_readback_tests.rs"]
mod source16d_publication_readback_tests;

#[cfg(all(test, unix))]
#[path = "owner_service_crash_tests.rs"]
mod process_crash_tests;
