//! Selected composite consumption through the real artifact owner's CURRENT.
//!
//! This bounded read holds a shared owner borrow across numerical evaluation.
//! Publication and withdrawal installation through that owner need a mutable
//! borrow. Both time and durable CURRENT are checked again before any result is
//! returned. The receipt grants no effect, deployment or distributed lock.

use std::error::Error;
use std::fmt;
use std::fs::File;

use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactSelectionError;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::load_selected_candidate;
use codex_hepta_neuron::CellCompositeErrorV1;
use codex_hepta_neuron::CellCompositeHeadV1;
use codex_hepta_neuron::CellCompositeOutputV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// Files are independently opened read-only by the host. The signed selection
/// and full V2 manifest are checked against the actual owner's current registry.
pub struct CellCompositeLoadRequestV1 {
    pub manifest: LearningArtifactManifestV2,
    pub selection: SignedArtifactSelectionV1,
    pub registry_file: File,
    pub payload_file: File,
}

/// A decoded selected artifact. Any failed use permanently closes this cache;
/// a new CURRENT head requires a new independently signed selection and load.
pub struct SelectedCellCompositeV1 {
    candidate: RevalidatingCandidate,
    composite: CellCompositeHeadV1,
    manifest: LearningArtifactManifestV2,
    selection: SignedArtifactSelectionV1,
    last_now: u64,
    unavailable: bool,
}

/// Complete numerical output, issued only after the final currentness check.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCompositeReadReceiptV1 {
    output: CellCompositeOutputV1,
    winner_action: StableId,
    checked_at: u64,
    registry_head: Digest32,
    withdrawal_head: Digest32,
    receipt_digest: Digest32,
}

#[derive(Debug)]
pub enum CellCompositeCurrentErrorV1 {
    Owner(LearningArtifactOwnerServiceError),
    Selection(ArtifactSelectionError),
    Candidate(PinnedCandidateLoadError),
    Manifest(ArtifactClosureError),
    Composite(CellCompositeErrorV1),
    Binding,
    ClockRollback,
    Unavailable,
}

impl fmt::Display for CellCompositeCurrentErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for CellCompositeCurrentErrorV1 {}

impl SelectedCellCompositeV1 {
    /// Load the selected bytes through the existing pinned reader. For this
    /// consumer, the V2 runtime tuple is the composite's definition digest.
    /// Loading alone does not authorize later numerical use.
    pub fn load(
        owner: &LearningArtifactOwnerService,
        verifier: &ArtifactSelectionVerifierV1,
        request: CellCompositeLoadRequestV1,
        now: u64,
    ) -> Result<Self, CellCompositeCurrentErrorV1> {
        use CellCompositeCurrentErrorV1 as E;
        let view = current_view(owner, verifier, &request.selection, &request.manifest, now)?;
        let verified = verifier
            .verify(&request.selection, &view, now)
            .map_err(E::Selection)?;
        let mut candidate =
            load_selected_candidate(request.registry_file, request.payload_file, verified)
                .map_err(E::Selection)?;
        let composite = candidate
            .with_current(view, now, |bytes| {
                CellCompositeHeadV1::from_artifact(bytes, request.manifest.bytes_digest)
            })
            .map_err(E::Candidate)?
            .map_err(E::Composite)?;
        if composite.definition_digest() != request.manifest.runtime_tuple_digest {
            return Err(E::Binding);
        }
        Ok(Self {
            candidate,
            composite,
            manifest: request.manifest,
            selection: request.selection,
            last_now: now,
            unavailable: false,
        })
    }

    /// Recheck the owner, independent selector and full dataset provenance both
    /// before and after all blocks execute. The host clock is sampled after I/O
    /// and arithmetic; callers must supply their actual clock, not request time.
    pub fn evaluate_current(
        &mut self,
        owner: &LearningArtifactOwnerService,
        verifier: &ArtifactSelectionVerifierV1,
        batch: &SharedFeatureBatchV1,
        mut host_clock: impl FnMut() -> u64,
    ) -> Result<CellCompositeReadReceiptV1, CellCompositeCurrentErrorV1> {
        use CellCompositeCurrentErrorV1 as E;
        if self.unavailable {
            return Err(E::Unavailable);
        }
        self.unavailable = true;
        let started_at = host_clock();
        if started_at < self.last_now {
            return Err(E::ClockRollback);
        }
        let before = current_view(owner, verifier, &self.selection, &self.manifest, started_at)?;
        if batch.generation() != self.manifest.generation {
            return Err(E::Binding);
        }
        let output = self
            .candidate
            .with_current(before, started_at, |_| self.composite.evaluate(batch))
            .map_err(E::Candidate)?
            .map_err(E::Composite)?;
        let observed_at = host_clock();
        if observed_at < started_at {
            return Err(E::ClockRollback);
        }
        let after = current_view(
            owner,
            verifier,
            &self.selection,
            &self.manifest,
            observed_at,
        )?;
        let checked_at = host_clock();
        if checked_at < observed_at {
            return Err(E::ClockRollback);
        }
        validate_view(
            owner,
            verifier,
            &self.selection,
            &self.manifest,
            &after,
            checked_at,
        )?;
        let registry_head = after.receipt().head_digest;
        let withdrawal_head = owner.withdrawal_registry().head_digest();
        let mut bytes = b"hepta.intelligence.current-cell-composite.v1\0".to_vec();
        for digest in [
            output.decision_digest(),
            self.manifest.runtime_tuple_digest,
            Digest32::of_bytes(&self.selection.signing_bytes()),
            verifier.trust_digest(),
            after.trust_digest(),
            after.witness_digest(),
            after.receipt().binding,
            after.receipt().file_digest,
            registry_head,
            withdrawal_head,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.selection.signature);
        bytes.extend_from_slice(&checked_at.to_be_bytes());
        self.candidate
            .with_current(after, checked_at, |_| ())
            .map_err(E::Candidate)?;
        let receipt = CellCompositeReadReceiptV1 {
            winner_action: self.composite.action_ids()[output.winner_index()].clone(),
            output,
            checked_at,
            registry_head,
            withdrawal_head,
            receipt_digest: Digest32::of_bytes(&bytes),
        };
        self.last_now = checked_at;
        self.unavailable = false;
        Ok(receipt)
    }
}

fn current_view(
    owner: &LearningArtifactOwnerService,
    verifier: &ArtifactSelectionVerifierV1,
    selection: &SignedArtifactSelectionV1,
    manifest: &LearningArtifactManifestV2,
    now: u64,
) -> Result<VerifiedCurrentRegistryViewV1, CellCompositeCurrentErrorV1> {
    use CellCompositeCurrentErrorV1 as E;
    let view = owner.current_registry_view(now).map_err(E::Owner)?;
    validate_view(owner, verifier, selection, manifest, &view, now)?;
    Ok(view)
}

fn validate_view(
    owner: &LearningArtifactOwnerService,
    verifier: &ArtifactSelectionVerifierV1,
    selection: &SignedArtifactSelectionV1,
    manifest: &LearningArtifactManifestV2,
    view: &VerifiedCurrentRegistryViewV1,
    now: u64,
) -> Result<(), CellCompositeCurrentErrorV1> {
    use CellCompositeCurrentErrorV1 as E;
    owner
        .revalidate_current_registry_view(view, now)
        .map_err(E::Owner)?;
    verifier
        .verify(selection, view, now)
        .map_err(E::Selection)?;
    let full = owner
        .withdrawal_registry()
        .admit_manifest(manifest.clone(), now)
        .map_err(E::Manifest)?;
    // The owner's compatibility registration commits the complete V2 manifest
    // as support_digest. This binds source datasets even after new withdrawals.
    if manifest.kind != ArtifactKind::Parameters || full.manifest_digest != selection.support_digest
    {
        return Err(E::Binding);
    }
    Ok(())
}

impl CellCompositeReadReceiptV1 {
    pub fn output(&self) -> &CellCompositeOutputV1 {
        &self.output
    }
    pub fn winner_action_id(&self) -> &StableId {
        &self.winner_action
    }
    pub fn checked_at(&self) -> u64 {
        self.checked_at
    }
    pub fn registry_head_digest(&self) -> Digest32 {
        self.registry_head
    }
    pub fn withdrawal_head_digest(&self) -> Digest32 {
        self.withdrawal_head
    }
    pub fn receipt_digest(&self) -> Digest32 {
        self.receipt_digest
    }
}

#[cfg(test)]
#[path = "cell_composite_current_tests.rs"]
mod tests;
