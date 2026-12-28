//! Read-only loading of one externally pinned candidate.
//!
//! This module verifies a complete manifest against an exact registry snapshot
//! receipt before returning payload bytes. It does not select a candidate or
//! prove that the supplied snapshot is the latest revocation view. See
//! `../PINNED_LOAD.md` for the host obligations.

use codex_hepta_types::StableId;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;
use std::fs::File;

use codex_hepta_types::Digest32;

use crate::ArtifactManifest;
use crate::ArtifactRegistry;
use crate::ArtifactStorageError;
use crate::RegistrySnapshotReceipt;
use crate::read_candidate_payload;
use crate::read_registry_snapshot;

/// A complete candidate pin supplied with an independently retained snapshot
/// receipt. The receipt must not be reconstructed from the file being checked.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PinnedCandidateSpec {
    pub registry_receipt: RegistrySnapshotReceipt,
    pub manifest: ArtifactManifest,
}

/// Exact bytes verified against [`PinnedCandidateSpec`].
///
/// This value is neither an activation token nor evidence that the registry
/// receipt is the newest revocation witness.
pub struct LoadedPinnedCandidate {
    spec: PinnedCandidateSpec,
    bytes: Vec<u8>,
}

impl LoadedPinnedCandidate {
    #[must_use]
    pub const fn spec(&self) -> &PinnedCandidateSpec {
        &self.spec
    }

    #[must_use]
    pub fn bytes(&self) -> &[u8] {
        &self.bytes
    }

    #[must_use]
    pub fn into_parts(self) -> (PinnedCandidateSpec, Vec<u8>) {
        (self.spec, self.bytes)
    }
}

impl fmt::Debug for LoadedPinnedCandidate {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("LoadedPinnedCandidate")
            .field("spec", &self.spec)
            .field("bytes", &format_args!("<{} bytes>", self.bytes.len()))
            .finish()
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PinnedCandidateLoadError {
    /// The pinned artifact is absent or any manifest field differs.
    PinMismatch,
    /// A current view changed scope, rolled back, or forked accepted history.
    FrontierMismatch,
    /// Current lineage is quarantined or revoked.
    Ineligible,
    /// An earlier failed refresh requires a newly admitted consumer.
    Unavailable,
    /// The signed CURRENT or its trusted signer expired, was revoked, or the
    /// consuming clock moved behind the time at which it was verified.
    CurrentValidity,
    /// Snapshot, lineage, eligibility, file, or payload validation failed.
    Storage(ArtifactStorageError),
}

impl fmt::Display for PinnedCandidateLoadError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::PinMismatch => formatter.write_str("pinned candidate manifest mismatch"),
            Self::FrontierMismatch => formatter.write_str("candidate registry frontier mismatch"),
            Self::Ineligible => formatter.write_str("candidate lineage is not eligible"),
            Self::Unavailable => formatter.write_str("candidate refresh failed; reload required"),
            Self::CurrentValidity => formatter.write_str("authenticated CURRENT validity ended"),
            Self::Storage(error) => write!(formatter, "pinned candidate storage error: {error}"),
        }
    }
}

impl Error for PinnedCandidateLoadError {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        match self {
            Self::PinMismatch
            | Self::FrontierMismatch
            | Self::Ineligible
            | Self::Unavailable
            | Self::CurrentValidity => None,
            Self::Storage(error) => Some(error),
        }
    }
}

impl From<ArtifactStorageError> for PinnedCandidateLoadError {
    fn from(value: ArtifactStorageError) -> Self {
        Self::Storage(value)
    }
}

/// Loads exactly one host-pinned candidate from independently opened files.
///
/// The complete manifest must match before the existing payload reader checks
/// current-in-that-snapshot lineage eligibility, length, and content digest.
/// The caller owns trusted file opening and authenticating receipt freshness.
pub fn load_pinned_candidate(
    snapshot_file: File,
    payload_file: File,
    expected: PinnedCandidateSpec,
) -> Result<LoadedPinnedCandidate, PinnedCandidateLoadError> {
    let registry = read_registry_snapshot(snapshot_file, expected.registry_receipt)?;
    let actual = registry
        .manifest(&expected.manifest.artifact_id)
        .ok_or(PinnedCandidateLoadError::PinMismatch)?;
    if actual != &expected.manifest {
        return Err(PinnedCandidateLoadError::PinMismatch);
    }
    let bytes = read_candidate_payload(payload_file, &registry, &expected.manifest.artifact_id)?;
    Ok(LoadedPinnedCandidate {
        spec: expected,
        bytes,
    })
}

/// Authenticated exact registry view for final-use revalidation.
///
/// External callers cannot construct this value directly. It is issued only
/// after the artifact authority verifies a signed CURRENT head and the exact
/// registry snapshot backing that head.
pub struct VerifiedCurrentRegistryViewV1 {
    receipt: RegistrySnapshotReceipt,
    registry: ArtifactRegistry,
    witness_digest: Digest32,
    trust_digest: Digest32,
    signed_head: crate::SignedCurrentArtifactHeadV1,
    validity: CurrentRegistryValidityV1,
    ineligible_artifacts: BTreeSet<StableId>,
    source_datasets: BTreeMap<StableId, BTreeSet<Digest32>>,
    use_window: Option<currentness::VerifiedCurrentRegistryUseWindowV1>,
    provenance_withdrawal_head: Option<Digest32>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum CurrentProvenanceRequirement {
    V1Compatible,
    Complete,
}

/// Original signed CURRENT and signer time bounds, retained after verification.
/// Times use the same unit and epoch as the owner's signed head and trust. A
/// product consumer must supply its own trusted clock in that domain; receiving
/// an opaque view does not freeze the time at which it remains valid.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CurrentRegistryValidityV1 {
    verified_at: u64,
    expires_at: u64,
    signer_revoked_at: Option<u64>,
}

impl CurrentRegistryValidityV1 {
    pub(crate) const fn new(
        verified_at: u64,
        expires_at: u64,
        signer_revoked_at: Option<u64>,
    ) -> Self {
        Self {
            verified_at,
            expires_at,
            signer_revoked_at,
        }
    }

    /// Recheck the original window, including already-known signer revocation.
    /// New upstream revocations still require a freshly verified owner view.
    pub fn validate_at(self, now: u64) -> Result<(), PinnedCandidateLoadError> {
        if now < self.verified_at
            || now > self.expires_at
            || self
                .signer_revoked_at
                .is_some_and(|revoked_at| now >= revoked_at)
        {
            return Err(PinnedCandidateLoadError::CurrentValidity);
        }
        Ok(())
    }
}

impl VerifiedCurrentRegistryViewV1 {
    pub(crate) fn new(
        receipt: RegistrySnapshotReceipt,
        registry: ArtifactRegistry,
        witness_digest: Digest32,
        trust_digest: Digest32,
        signed_head: crate::SignedCurrentArtifactHeadV1,
        validity: CurrentRegistryValidityV1,
    ) -> Self {
        Self {
            receipt,
            registry,
            witness_digest,
            trust_digest,
            signed_head,
            validity,
            ineligible_artifacts: BTreeSet::new(),
            source_datasets: BTreeMap::new(),
            use_window: None,
            provenance_withdrawal_head: None,
        }
    }

    /// Current eligibility includes any additional expiry/withdrawal exclusions
    /// validated by the owner service without mutating signed registry history.
    #[must_use]
    pub fn is_eligible(&self, artifact_id: &StableId) -> bool {
        !self.ineligible_artifacts.contains(artifact_id) && self.registry.is_eligible(artifact_id)
    }

    /// Inspect an exact manifest in this verified view without exposing the
    /// mutable registry. The host must acquire and revalidate CURRENT again at
    /// final use; this borrowed projection grants no publication or selection.
    #[must_use]
    pub fn eligible_manifest(&self, artifact_id: &StableId) -> Option<&ArtifactManifest> {
        self.is_eligible(artifact_id)
            .then(|| self.registry.manifest(artifact_id))
            .flatten()
    }

    pub(crate) fn restrict_eligibility(&mut self, ineligible: BTreeSet<StableId>) {
        self.ineligible_artifacts.extend(ineligible);
    }

    /// Check an exact eligible manifest's dataset binding. Owner-service views
    /// use complete V2 source membership, including an explicitly empty set for
    /// dataset-independent artifacts. Raw V1 views retain the historical direct
    /// support-digest binding and cannot supply full V2 provenance.
    #[must_use]
    pub fn supports_dataset(&self, manifest: &ArtifactManifest, dataset: Digest32) -> bool {
        !dataset.is_zero()
            && self.registry.manifest(&manifest.artifact_id) == Some(manifest)
            && self.is_eligible(&manifest.artifact_id)
            && self.source_datasets.get(&manifest.artifact_id).map_or_else(
                || manifest.support_digest == dataset,
                |datasets| datasets.contains(&dataset),
            )
    }

    /// Owner-local historical membership for an irreversible withdrawal. This
    /// does not make a withdrawn artifact eligible for delivery or publication.
    pub(crate) fn has_complete_dataset_binding(
        &self,
        manifest: &ArtifactManifest,
        dataset: Digest32,
    ) -> bool {
        !dataset.is_zero()
            && self.registry.manifest(&manifest.artifact_id) == Some(manifest)
            && self
                .source_datasets
                .get(&manifest.artifact_id)
                .is_some_and(|datasets| datasets.contains(&dataset))
    }

    pub(crate) fn bind_source_datasets(
        &mut self,
        datasets: BTreeMap<StableId, BTreeSet<Digest32>>,
    ) {
        self.source_datasets = datasets;
    }

    pub(crate) fn provenance_requirement(
        &self,
        artifact: &StableId,
    ) -> CurrentProvenanceRequirement {
        if self.source_datasets.contains_key(artifact) {
            CurrentProvenanceRequirement::Complete
        } else {
            CurrentProvenanceRequirement::V1Compatible
        }
    }

    pub(crate) fn bind_provenance_currentness(
        &mut self,
        withdrawal_head: Digest32,
        eligible_until: Option<u64>,
    ) {
        self.provenance_withdrawal_head = Some(withdrawal_head);
        if let Some(expires_at) = eligible_until {
            self.validity.expires_at = self.validity.expires_at.min(expires_at);
        }
        if let Some(window) = &mut self.use_window {
            window.bind_provenance_expiry(eligible_until);
        }
    }

    pub(crate) fn revalidate_provenance_currentness(
        &self,
        withdrawal_head: Digest32,
        now: u64,
    ) -> Result<(), crate::ArtifactOwnerHostError> {
        if self.provenance_withdrawal_head != Some(withdrawal_head) {
            return Err(crate::ArtifactOwnerHostError::WithdrawalFloorConflict);
        }
        self.revalidate_at(now)
    }

    /// Whole registered historical identity from this authenticated prefix.
    /// Registration history does not restore eligibility, selection or use;
    /// current consumers must separately call `eligible_manifest`.
    #[must_use]
    pub fn registered_manifest(&self, artifact: &StableId) -> Option<&ArtifactManifest> {
        self.registry.manifest(artifact)
    }

    pub(crate) fn signed_head(&self) -> &crate::SignedCurrentArtifactHeadV1 {
        &self.signed_head
    }

    #[must_use]
    pub const fn receipt(&self) -> RegistrySnapshotReceipt {
        self.receipt
    }

    #[must_use]
    pub const fn witness_digest(&self) -> Digest32 {
        self.witness_digest
    }

    #[must_use]
    pub const fn trust_digest(&self) -> Digest32 {
        self.trust_digest
    }

    #[must_use]
    pub const fn validity(&self) -> CurrentRegistryValidityV1 {
        self.validity
    }

    /// Inspect the authenticated registry without granting mutation or publication.
    #[must_use]
    pub fn registry(&self) -> &ArtifactRegistry {
        &self.registry
    }
}

impl fmt::Debug for VerifiedCurrentRegistryViewV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("VerifiedCurrentRegistryViewV1")
            .field("receipt", &self.receipt)
            .field("witness_digest", &self.witness_digest)
            .field("trust_digest", &self.trust_digest)
            .field("validity", &self.validity)
            .finish_non_exhaustive()
    }
}

/// Cached candidate guarded by monotonically extending, authority-verified
/// registry views. This is not selection authority. A trusted artifact CURRENT
/// service must issue a verified view before *each* use.
///
/// Any refresh failure permanently closes this consumer, including I/O errors.
/// The host must explicitly reload; an old backup cannot revive the cache.
#[derive(Debug)]
pub struct RevalidatingCandidate {
    candidate: LoadedPinnedCandidate,
    unavailable: bool,
    expected_trust_digest: Option<Digest32>,
    provenance_requirement: CurrentProvenanceRequirement,
}

impl RevalidatingCandidate {
    #[must_use]
    pub const fn new(candidate: LoadedPinnedCandidate) -> Self {
        Self {
            candidate,
            unavailable: false,
            expected_trust_digest: None,
            provenance_requirement: CurrentProvenanceRequirement::V1Compatible,
        }
    }

    #[must_use]
    pub const fn spec(&self) -> &PinnedCandidateSpec {
        self.candidate.spec()
    }

    pub(crate) const fn new_with_current_trust(
        candidate: LoadedPinnedCandidate,
        expected_trust_digest: Digest32,
        provenance_requirement: CurrentProvenanceRequirement,
    ) -> Self {
        Self {
            candidate,
            unavailable: false,
            expected_trust_digest: Some(expected_trust_digest),
            provenance_requirement,
        }
    }

    /// Invoke a bounded, read-only consumer only after checking an authenticated
    /// current view. The closure must not retain authority or dispatch effects.
    /// Already decoded model state may be captured by the closure: payload bytes
    /// need not be decoded again. Hosts must serialize view publication and use
    /// at their own effect boundary; this function supplies no global lock.
    pub fn with_current<T>(
        &mut self,
        current: VerifiedCurrentRegistryViewV1,
        now: u64,
        consume: impl FnOnce(&[u8]) -> T,
    ) -> Result<T, PinnedCandidateLoadError> {
        if self.unavailable {
            return Err(PinnedCandidateLoadError::Unavailable);
        }
        if let Err(error) = current.validity.validate_at(now) {
            self.unavailable = true;
            return Err(error);
        }
        if self
            .expected_trust_digest
            .is_some_and(|expected| expected != current.trust_digest())
        {
            self.unavailable = true;
            return Err(PinnedCandidateLoadError::FrontierMismatch);
        }
        if !current.is_eligible(&self.candidate.spec.manifest.artifact_id) {
            self.unavailable = true;
            return Err(PinnedCandidateLoadError::Ineligible);
        }
        let provenance_requirement =
            current.provenance_requirement(&self.candidate.spec.manifest.artifact_id);
        if self.provenance_requirement == CurrentProvenanceRequirement::Complete
            && provenance_requirement != CurrentProvenanceRequirement::Complete
        {
            self.unavailable = true;
            return Err(PinnedCandidateLoadError::FrontierMismatch);
        }
        // Selected consumers carry their independently verified owner trust;
        // explicitly host-pinned consumers bind the first accepted authority.
        // Trust rotation requires a new admission rather than cache migration.
        self.expected_trust_digest = Some(current.trust_digest());
        self.provenance_requirement = provenance_requirement;
        self.with_verified_registry(current.receipt, current.registry, consume)
    }

    /// Check the authenticated view or permanently close this cache if view
    /// acquisition failed. Forward the acquisition result instead of falling
    /// back to a previously verified view. Errors never invoke the consumer.
    pub fn with_current_result<T>(
        &mut self,
        current: Result<VerifiedCurrentRegistryViewV1, PinnedCandidateLoadError>,
        now: u64,
        consume: impl FnOnce(&[u8]) -> T,
    ) -> Result<T, PinnedCandidateLoadError> {
        match current {
            Ok(current) => self.with_current(current, now, consume),
            Err(error) => {
                if self.unavailable {
                    return Err(PinnedCandidateLoadError::Unavailable);
                }
                self.unavailable = true;
                Err(error)
            }
        }
    }

    fn with_verified_registry<T>(
        &mut self,
        current: RegistrySnapshotReceipt,
        registry: ArtifactRegistry,
        consume: impl FnOnce(&[u8]) -> T,
    ) -> Result<T, PinnedCandidateLoadError> {
        if self.unavailable {
            return Err(PinnedCandidateLoadError::Unavailable);
        }
        self.unavailable = true;
        let previous = self.candidate.spec.registry_receipt;
        if current.binding != previous.binding || current.records < previous.records {
            return Err(PinnedCandidateLoadError::FrontierMismatch);
        }
        // The selected manifest guarantees that the previous view was nonempty.
        // Comparing its actual chain prefix rejects both equal-size and longer
        // forks, not just old record counts or inconsistent file checksums.
        if previous.records == 0
            || registry
                .records()
                .get(previous.records - 1)
                .map(|record| record.chain_digest)
                != Some(previous.head_digest)
        {
            return Err(PinnedCandidateLoadError::FrontierMismatch);
        }
        let selected = &self.candidate.spec.manifest;
        if registry.manifest(&selected.artifact_id) != Some(selected) {
            return Err(PinnedCandidateLoadError::PinMismatch);
        }
        if !registry.is_eligible(&selected.artifact_id) {
            return Err(PinnedCandidateLoadError::Ineligible);
        }
        self.candidate.spec.registry_receipt = current;
        let result = consume(&self.candidate.bytes);
        // A panicking consumer remains closed rather than reopening on unwind.
        self.unavailable = false;
        Ok(result)
    }

    #[cfg(test)]
    fn with_unverified_current<T>(
        &mut self,
        snapshot: File,
        current: RegistrySnapshotReceipt,
        consume: impl FnOnce(&[u8]) -> T,
    ) -> Result<T, PinnedCandidateLoadError> {
        if self.unavailable {
            return Err(PinnedCandidateLoadError::Unavailable);
        }
        // Mirror a host that removes its cache before acquiring the verified
        // current view: acquisition errors must not leave a usable backup.
        let registry = match read_registry_snapshot(snapshot, current) {
            Ok(registry) => registry,
            Err(error) => {
                self.unavailable = true;
                return Err(error.into());
            }
        };
        self.with_verified_registry(current, registry, consume)
    }
}

#[cfg(test)]
#[path = "pinned_tests.rs"]
mod tests;

#[cfg(target_os = "linux")]
#[path = "pinned_read_channel.rs"]
mod read_channel;

#[path = "pinned_currentness.rs"]
mod currentness;
pub use currentness::VerifiedCurrentRegistryUseWindowV1;

impl VerifiedCurrentRegistryViewV1 {
    pub(crate) fn bind_use_window(&mut self, window: VerifiedCurrentRegistryUseWindowV1) {
        self.use_window = Some(window);
    }
    /// Immutable head/actor time facts retained only by the signed CURRENT owner.
    pub fn use_window(
        &self,
    ) -> Result<VerifiedCurrentRegistryUseWindowV1, crate::ArtifactOwnerHostError> {
        self.use_window
            .ok_or(crate::ArtifactOwnerHostError::CurrentHeadContext)
    }
    pub fn revalidate_at(&self, now: u64) -> Result<(), crate::ArtifactOwnerHostError> {
        self.validity
            .validate_at(now)
            .map_err(|_| crate::ArtifactOwnerHostError::CurrentHeadExpired)?;
        self.use_window()?.revalidate_at(now)
    }
}
