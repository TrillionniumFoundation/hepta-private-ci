//! Read-only dataset binding derived from the original Artifact owner.
//!
//! The weak observer owns no store, journal, lease or writer. The original
//! service updates its live view while excluding bounded readers. An observer
//! cannot survive service shutdown/drop or revive after the store is reopened.

use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;
use std::sync::RwLock;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_hepta_types::Digest32;

use super::LearningArtifactOwnerService;
use super::LearningArtifactOwnerServiceError;
use crate::ArtifactClosureError;
use crate::ArtifactManifest;
use crate::ArtifactOwnerHostError;
use crate::ArtifactRegistry;
use crate::DatasetWithdrawalRegistry;
use crate::LearningArtifactManifestV2;
use crate::ProvenanceModeV1;
use crate::ValidatedArtifactManifestV2;
use crate::VerifiedCurrentRegistryViewV1;
use crate::owner_host::OriginalArtifactReadAuthorityV1;

#[derive(Debug)]
pub(super) struct LiveOwnerReadStateV1 {
    open: bool,
    withdrawals: DatasetWithdrawalRegistry,
    registry_head: Digest32,
    registry_records: usize,
    storage_binding: Digest32,
    authority: OriginalArtifactReadAuthorityV1,
    last_now: u64,
    draining: bool,
    recovery_required: bool,
    preparation_fenced: Arc<AtomicBool>,
}

impl LiveOwnerReadStateV1 {
    pub(super) fn new(
        config: &super::LearningArtifactOwnerServiceConfigV1,
        registry: &ArtifactRegistry,
        authority: OriginalArtifactReadAuthorityV1,
        draining: bool,
        recovery_required: bool,
        preparation_fenced: Arc<AtomicBool>,
    ) -> Arc<RwLock<Self>> {
        Arc::new(RwLock::new(Self {
            open: true,
            withdrawals: config.withdrawal_registry.clone(),
            registry_head: registry
                .records()
                .last()
                .map_or(Digest32::ZERO, |record| record.chain_digest),
            registry_records: registry.records().len(),
            storage_binding: config.storage_binding,
            authority,
            last_now: config.now,
            draining,
            recovery_required,
            preparation_fenced,
        }))
    }

    fn refresh(&mut self, service: &LearningArtifactOwnerService) {
        if self.withdrawals.head_digest() != service.withdrawal_registry.head_digest() {
            self.withdrawals = service.withdrawal_registry.clone();
        }
        self.registry_head = service
            .registry
            .records()
            .last()
            .map_or(Digest32::ZERO, |record| record.chain_digest);
        self.registry_records = service.registry.records().len();
        self.last_now = service.last_now;
        self.draining = service.draining;
        self.recovery_required = service.recovery_required.is_some()
            || service.observation_guard.is_some()
            || service.withdrawal_persistence_uncertain
            || !service.withdrawals_settled()
            || service.original_preparation_active.is_some();
    }

    fn require_current(
        &self,
        view: &VerifiedCurrentRegistryViewV1,
        now: u64,
    ) -> Result<(), LiveArtifactDatasetErrorV1> {
        if !self.open
            || self.draining
            || self.recovery_required
            || self.preparation_fenced.load(Ordering::Acquire)
        {
            return Err(LiveArtifactDatasetErrorV1::Unavailable);
        }
        if now < self.last_now {
            return Err(LiveArtifactDatasetErrorV1::ClockOrLease);
        }
        self.authority
            .revalidate(view, now)
            .map_err(LiveArtifactDatasetErrorV1::Authority)?;
        if view.receipt().binding != self.storage_binding
            || view.receipt().head_digest != self.registry_head
            || view.receipt().records != self.registry_records
        {
            return Err(LiveArtifactDatasetErrorV1::OwnerCurrentMismatch);
        }
        Ok(())
    }
}

/// A rich manifest authenticated against this owner's actual registry. The
/// manifest digest is registry support; its sole source dataset is a separate
/// identity. Neither field is substituted for the other.
///
/// Construction is available only on the existing service. Cloning this value
/// clones a Weak reference, never the service or its writer fence.
#[derive(Clone, Debug)]
pub struct LiveArtifactDatasetBindingV1 {
    owner: Weak<RwLock<LiveOwnerReadStateV1>>,
    validated: ValidatedArtifactManifestV2,
    compatibility: ArtifactManifest,
    dataset_digest: Digest32,
}

impl LiveArtifactDatasetBindingV1 {
    #[must_use]
    pub fn manifest(&self) -> &ArtifactManifest {
        &self.compatibility
    }

    #[must_use]
    pub const fn dataset_digest(&self) -> Digest32 {
        self.dataset_digest
    }

    /// Check a fresh authenticated CURRENT and the original service's *live*
    /// withdrawal frontier, then execute a bounded read-only consumer while
    /// that same service excludes publication, withdrawal installation and
    /// shutdown. The host clock is sampled after acquiring the guard, in the
    /// original Artifact/Ledger millisecond domain. Waiting for a publisher
    /// cannot reuse a timestamp from before that wait.
    ///
    /// The closure must not call back into this service, wait on its actor,
    /// retain a permission, or dispatch effects. This guard does not freeze
    /// independent Fleet, Memory or Ledger owners.
    pub fn with_current_with_clock<T>(
        &self,
        current: VerifiedCurrentRegistryViewV1,
        mut clock: impl FnMut() -> Result<u64, ArtifactOwnerHostError>,
        consume: impl FnOnce(VerifiedCurrentRegistryViewV1) -> T,
    ) -> Result<T, LiveArtifactDatasetErrorV1> {
        let owner = self
            .owner
            .upgrade()
            .ok_or(LiveArtifactDatasetErrorV1::Unavailable)?;
        let state = owner
            .read()
            .map_err(|_| LiveArtifactDatasetErrorV1::Unavailable)?;
        let now = clock().map_err(LiveArtifactDatasetErrorV1::Authority)?;
        state.require_current(&current, now)?;
        let manifest = &self.validated.manifest;
        if now < manifest.created_at || now > manifest.expires_at {
            return Err(LiveArtifactDatasetErrorV1::ManifestTimeWindow);
        }
        if state.withdrawals.scope_digest() != Some(state.authority.withdrawal_scope_digest())
            || current.registry().manifest(&self.compatibility.artifact_id)
                != Some(&self.compatibility)
        {
            return Err(LiveArtifactDatasetErrorV1::OwnerCurrentMismatch);
        }
        state
            .withdrawals
            .check_dataset_eligibility(&self.validated)
            .map_err(LiveArtifactDatasetErrorV1::Manifest)?;
        // Keep the original owner's read guard alive through the actual use.
        let result = consume(current);
        drop(state);
        Ok(result)
    }
}

impl LearningArtifactOwnerService {
    /// Bind one independently selected dataset to its full published manifest.
    /// This verifies the compatibility projection in an independently anchored
    /// signed CURRENT; it does not create a publication ACK or selection.
    pub fn bind_live_dataset_v1(
        &self,
        manifest: LearningArtifactManifestV2,
        dataset_digest: Digest32,
        mut clock: impl FnMut() -> Result<u64, ArtifactOwnerHostError>,
    ) -> Result<LiveArtifactDatasetBindingV1, LiveArtifactDatasetErrorV1> {
        let now = clock().map_err(LiveArtifactDatasetErrorV1::Authority)?;
        let validated = self
            .withdrawal_registry
            .admit_manifest(manifest, now)
            .map_err(LiveArtifactDatasetErrorV1::Manifest)?;
        if dataset_digest.is_zero()
            || validated.manifest.provenance_mode != ProvenanceModeV1::DatasetDerived
            || validated.manifest.source_dataset_digests.as_slice() != [dataset_digest]
        {
            return Err(LiveArtifactDatasetErrorV1::DatasetMismatch);
        }
        let v2 = &validated.manifest;
        let compatibility = ArtifactManifest {
            artifact_id: v2.artifact_id.clone(),
            kind: v2.kind,
            generation: v2.generation,
            predecessor_id: if v2.predecessor_ids.len() == 1 {
                v2.predecessor_ids.first().cloned()
            } else {
                None
            },
            content_digest: v2.bytes_digest,
            objective_digest: v2.objective_class_digest,
            support_digest: validated.manifest_digest,
            producer_id: v2.producer_id.clone(),
            compatibility_digest: v2.compatibility_digest,
            encoded_size_bytes: v2.encoded_size_bytes,
        };
        let current = self
            .anchored_current_registry_view(now)
            .map_err(LiveArtifactDatasetErrorV1::Owner)?;
        let binding = LiveArtifactDatasetBindingV1 {
            owner: Arc::downgrade(&self.live_reads),
            validated,
            compatibility,
            dataset_digest,
        };
        binding.with_current_with_clock(current, clock, |_| ())?;
        Ok(binding)
    }

    // The only mutable fact remains in the original service. Every public
    // mutation of its observed fields shares this exclusion and refreshes the
    // view even on an ordinary Err. An unwinding writer poisons future reads.
    pub(super) fn with_live_read_excluded<T, E>(
        &mut self,
        mutate: impl FnOnce(&mut Self) -> Result<T, E>,
    ) -> Result<T, E>
    where
        E: From<LearningArtifactOwnerServiceError>,
    {
        let observer = Arc::clone(&self.live_reads);
        let mut state = observer.write().map_err(|_| {
            LearningArtifactOwnerServiceError::Host(ArtifactOwnerHostError::InternalInvariant)
        })?;
        let result = mutate(self);
        state.refresh(self);
        result
    }

    pub(super) fn close_live_readers(&mut self) {
        let mut state = self
            .live_reads
            .write()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        state.open = false;
    }
}

impl Drop for LearningArtifactOwnerService {
    fn drop(&mut self) {
        self.close_live_readers();
    }
}

#[derive(Debug)]
pub enum LiveArtifactDatasetErrorV1 {
    Unavailable,
    ClockOrLease,
    ManifestTimeWindow,
    DatasetMismatch,
    OwnerCurrentMismatch,
    Manifest(ArtifactClosureError),
    Authority(ArtifactOwnerHostError),
    Owner(LearningArtifactOwnerServiceError),
}

impl fmt::Display for LiveArtifactDatasetErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for LiveArtifactDatasetErrorV1 {}
