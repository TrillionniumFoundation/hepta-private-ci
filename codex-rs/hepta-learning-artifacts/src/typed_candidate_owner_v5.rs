//! Owner-aware serving checks both registry eligibility and source withdrawals.
//! The owner must install the authenticated withdrawal feed and serialize reads
//! at its effect boundary. This wrapper grants no selector or dispatch authority.
//! The selected host clock is sampled after I/O and immediately before bounded
//! read-only use; clock failure closes an existing cache. A supplied clock is
//! not provisioned or authenticated by this wrapper.

use super::*;
use crate::ArtifactAdmissionError;
use crate::DatasetWithdrawalRegistrySnapshotV1;
use crate::LearningArtifactManifestV2;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceError;
use crate::admit_manifest_at_withdrawal_head_v3;
use std::convert::Infallible;

/// Exact full manifest and current host owner used for a load or rollback.
/// The manifest is checked against every field of the selected compact record.
/// `now` is an admission floor, not a reusable final-use timestamp. `clock` must
/// be the actual clock already selected by the owning host; there is no fixed
/// timestamp fallback. Decoders and consumers remain bounded and read-only.
pub struct OwnerCandidateContextV5<'a> {
    pub owner: &'a LearningArtifactOwnerService,
    pub manifest: &'a LearningArtifactManifestV2,
    pub now: u64,
    pub clock: &'a mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
}

pub struct OwnerTypedSelectedCandidateV5<T> {
    selected: TypedSelectedCandidateV5<T>,
    manifest: LearningArtifactManifestV2,
    withdrawals: DatasetWithdrawalRegistrySnapshotV1,
    last_now: u64,
    owner_trust: Digest32,
}

impl<T> OwnerTypedSelectedCandidateV5<T> {
    pub fn load<E>(
        snapshot: File,
        payload: File,
        selection: VerifiedArtifactSelectionV1,
        context: OwnerCandidateContextV5<'_>,
        compatibility: Digest32,
        decode: impl FnOnce(&[u8], &ArtifactManifest) -> Result<T, E>,
    ) -> Result<Self, OwnerTypedCandidateErrorV5<E>> {
        let mut floor = context.now;
        Self::load_with_floor(
            snapshot,
            payload,
            selection,
            context,
            compatibility,
            decode,
            &mut floor,
        )
    }

    fn load_with_floor<E>(
        snapshot: File,
        payload: File,
        selection: VerifiedArtifactSelectionV1,
        context: OwnerCandidateContextV5<'_>,
        compatibility: Digest32,
        decode: impl FnOnce(&[u8], &ArtifactManifest) -> Result<T, E>,
        floor: &mut u64,
    ) -> Result<Self, OwnerTypedCandidateErrorV5<E>> {
        let observed_at = sample_clock(context.clock, floor, context.now)?;
        let current = context
            .owner
            .current_registry_view(observed_at)
            .map_err(OwnerTypedCandidateErrorV5::Owner)?;
        let compact = context
            .owner
            .registry()
            .manifest(selection.artifact_id())
            .ok_or(OwnerTypedCandidateErrorV5::ManifestBinding)?;
        let admitted_at = sample_clock(context.clock, floor, context.now)?;
        check_manifest(context.owner, context.manifest, compact, admitted_at)?;
        context
            .owner
            .revalidate_current_registry_view(&current, admitted_at)
            .map_err(OwnerTypedCandidateErrorV5::Owner)?;
        let mut selected = TypedSelectedCandidateV5::load(
            snapshot,
            payload,
            selection,
            current,
            admitted_at,
            compatibility,
            decode,
        )
        .map_err(OwnerTypedCandidateErrorV5::Typed)?;
        // Payload reads and the reviewed decoder may have consumed time.
        // Refresh through the real owner, then validate at a new clock sample.
        let observed_at = sample_clock(context.clock, floor, context.now)?;
        let current = context
            .owner
            .current_registry_view(observed_at)
            .map_err(OwnerTypedCandidateErrorV5::Owner)?;
        let final_now = sample_clock(context.clock, floor, context.now)?;
        check_manifest(
            context.owner,
            context.manifest,
            &selected.spec().manifest,
            final_now,
        )?;
        context
            .owner
            .revalidate_current_registry_view(&current, final_now)
            .map_err(OwnerTypedCandidateErrorV5::Owner)?;
        selected
            .with_current(current, final_now, |_| ())
            .map_err(|error| {
                OwnerTypedCandidateErrorV5::Typed(TypedCandidateErrorV5::Current(error))
            })?;
        Ok(Self {
            selected,
            manifest: context.manifest.clone(),
            withdrawals: context.owner.withdrawal_registry().snapshot(),
            last_now: *floor,
            owner_trust: context.owner.trust_digest(),
        })
    }

    #[must_use]
    pub fn spec(&self) -> &PinnedCandidateSpec {
        self.selected.spec()
    }

    /// Read only after fresh CURRENT and full-manifest provenance validation.
    /// Any failure closes this reader until an explicit eligible predecessor
    /// reload. A newer withdrawal frontier remains remembered even on failure.
    pub fn with_owner<R>(
        &mut self,
        owner: &LearningArtifactOwnerService,
        now: u64,
        clock: &mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
        consume: impl FnOnce(&T) -> R,
    ) -> Result<R, OwnerTypedCandidateErrorV5<Infallible>> {
        let was_unavailable = self.selected.unavailable;
        self.selected.unavailable = true;
        if owner.trust_digest() != self.owner_trust {
            return Err(OwnerTypedCandidateErrorV5::ManifestBinding);
        }
        let observed_at = sample_clock(clock, &mut self.last_now, now)?;
        let current = owner
            .current_registry_view(observed_at)
            .map_err(OwnerTypedCandidateErrorV5::Owner)?;
        self.observe(owner, &current)?;
        if was_unavailable {
            return Err(OwnerTypedCandidateErrorV5::Typed(
                TypedCandidateErrorV5::Current(PinnedCandidateLoadError::Unavailable),
            ));
        }
        let final_now = sample_clock(clock, &mut self.last_now, now)?;
        check_manifest(owner, &self.manifest, &self.spec().manifest, final_now)?;
        owner
            .revalidate_current_registry_view(&current, final_now)
            .map_err(OwnerTypedCandidateErrorV5::Owner)?;
        // The inner method immediately latches again before its bounded check
        // and callback. A panic or failed check therefore leaves it closed.
        self.selected.unavailable = false;
        self.selected
            .with_current(current, final_now, consume)
            .map_err(|error| {
                OwnerTypedCandidateErrorV5::Typed(TypedCandidateErrorV5::Current(error))
            })
    }

    /// Restore only the selected artifact's eligible immutable predecessor.
    /// Source withdrawals and registry history must both extend every previously
    /// observed view, including views that made the old cache unusable.
    /// Any failed attempt keeps the decoded value but closes serving. Successful
    /// clock samples and independently valid history observations remain retained.
    pub fn rollback_to_predecessor<E>(
        &mut self,
        snapshot: File,
        payload: File,
        selection: VerifiedArtifactSelectionV1,
        context: OwnerCandidateContextV5<'_>,
        decode: impl FnOnce(&[u8], &ArtifactManifest) -> Result<T, E>,
    ) -> Result<(), OwnerTypedCandidateErrorV5<E>> {
        self.selected.unavailable = true;
        if context.owner.trust_digest() != self.owner_trust {
            return Err(OwnerTypedCandidateErrorV5::ManifestBinding);
        }
        let observed_at = sample_clock(context.clock, &mut self.last_now, context.now)?;
        let current = context
            .owner
            .current_registry_view(observed_at)
            .map_err(OwnerTypedCandidateErrorV5::Owner)?;
        self.observe(context.owner, &current)?;
        let final_now = sample_clock(context.clock, &mut self.last_now, context.now)?;
        context
            .owner
            .revalidate_current_registry_view(&current, final_now)
            .map_err(OwnerTypedCandidateErrorV5::Owner)?;
        if self.spec().manifest.predecessor_id.as_ref() != Some(selection.artifact_id())
            || self.manifest.rollback_predecessor.as_ref() != Some(selection.artifact_id())
        {
            return Err(OwnerTypedCandidateErrorV5::Typed(
                TypedCandidateErrorV5::RollbackTarget,
            ));
        }
        let replacement = Self::load_with_floor(
            snapshot,
            payload,
            selection,
            context,
            self.selected.compatibility,
            decode,
            &mut self.last_now,
        )?;
        if replacement.spec().manifest.objective_digest != self.spec().manifest.objective_digest {
            return Err(OwnerTypedCandidateErrorV5::ManifestBinding);
        }
        *self = replacement;
        Ok(())
    }

    fn observe<E>(
        &mut self,
        owner: &LearningArtifactOwnerService,
        current: &VerifiedCurrentRegistryViewV1,
    ) -> Result<(), OwnerTypedCandidateErrorV5<E>> {
        let registry_result = self.selected.observe_frontier(current);
        let next = owner.withdrawal_registry().snapshot();
        let withdrawal_matches = next.scope_digest() == self.withdrawals.scope_digest()
            && next.records().len() >= self.withdrawals.records().len()
            && next.records().get(..self.withdrawals.records().len())
                == Some(self.withdrawals.records());
        // Preserve each independently valid observation even if the other
        // frontier fails; a mixed stale/current view must not erase knowledge.
        if withdrawal_matches {
            self.withdrawals = next;
        }
        registry_result.map_err(|error| {
            OwnerTypedCandidateErrorV5::Typed(TypedCandidateErrorV5::Current(error))
        })?;
        if !withdrawal_matches {
            return Err(OwnerTypedCandidateErrorV5::WithdrawalFrontier);
        }
        Ok(())
    }
}

// Only successful samples advance the remembered floor. An unavailable or
// regressing clock propagates the existing owner error; it never reuses now.
fn sample_clock<E>(
    clock: &mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
    floor: &mut u64,
    minimum: u64,
) -> Result<u64, OwnerTypedCandidateErrorV5<E>> {
    let now = clock().map_err(OwnerTypedCandidateErrorV5::Owner)?;
    if now < *floor || now < minimum {
        return Err(OwnerTypedCandidateErrorV5::Owner(
            LearningArtifactOwnerServiceError::ClockRegression,
        ));
    }
    *floor = now;
    Ok(now)
}

fn check_manifest<E>(
    owner: &LearningArtifactOwnerService,
    manifest: &LearningArtifactManifestV2,
    compact: &ArtifactManifest,
    now: u64,
) -> Result<(), OwnerTypedCandidateErrorV5<E>> {
    let admission = admit_manifest_at_withdrawal_head_v3(
        owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(),
        manifest.clone(),
        now,
    )
    .map_err(OwnerTypedCandidateErrorV5::Admission)?;
    let full = &admission.validated_manifest.manifest;
    let expected = ArtifactManifest {
        artifact_id: full.artifact_id.clone(),
        kind: full.kind,
        generation: full.generation,
        predecessor_id: if full.predecessor_ids.len() == 1 {
            full.predecessor_ids.first().cloned()
        } else {
            None
        },
        content_digest: full.bytes_digest,
        objective_digest: full.objective_class_digest,
        support_digest: admission.validated_manifest.manifest_digest,
        producer_id: full.producer_id.clone(),
        compatibility_digest: full.compatibility_digest,
        encoded_size_bytes: full.encoded_size_bytes,
    };
    if &expected != compact {
        return Err(OwnerTypedCandidateErrorV5::ManifestBinding);
    }
    Ok(())
}

#[derive(Debug)]
pub enum OwnerTypedCandidateErrorV5<E> {
    Owner(LearningArtifactOwnerServiceError),
    Typed(TypedCandidateErrorV5<E>),
    Admission(ArtifactAdmissionError),
    ManifestBinding,
    WithdrawalFrontier,
}

impl<E: std::fmt::Debug> std::fmt::Display for OwnerTypedCandidateErrorV5<E> {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl<E: std::error::Error + 'static> std::error::Error for OwnerTypedCandidateErrorV5<E> {}
