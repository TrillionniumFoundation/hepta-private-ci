//! Existing payload/cache lifecycle with an owner-issued full V2 dependency view.
use super::LoadedPinnedCandidate;
use super::PinnedCandidateLoadError;
use super::RevalidatingCandidate;
use crate::VerifiedCurrentArtifactViewV2;
use crate::read_candidate_payload;
use crate::storage::read_bound_registry_snapshot;
use std::fs::File;

/// Read exact candidate bytes under the original owner's full dependency view.
/// The caller still owns file opening and fresh host-clock/permission checks.
/// Reuses only this view's parsed registry after fully reading the duplicate
/// snapshot against its exact receipt; it does not cache CURRENT across uses.
pub fn load_pinned_candidate_v2(
    snapshot_file: File,
    payload_file: File,
    current: &VerifiedCurrentArtifactViewV2,
) -> Result<LoadedPinnedCandidate, PinnedCandidateLoadError> {
    let expected = current.pinned_spec();
    // CURRENT already replayed these exact canonical bytes. Keep the second
    // bounded file read, lock, length and full digest checks, but do not replay
    // registry events again. A bare receipt is never sufficient for this path.
    drop(read_bound_registry_snapshot(
        snapshot_file,
        expected.registry_receipt,
    )?);
    let registry = current.registry_view().registry();
    if registry.manifest(&expected.manifest.artifact_id) != Some(&expected.manifest) {
        return Err(PinnedCandidateLoadError::PinMismatch);
    }
    let bytes = read_candidate_payload(payload_file, registry, &expected.manifest.artifact_id)?;
    Ok(LoadedPinnedCandidate {
        spec: expected,
        bytes,
    })
}

impl RevalidatingCandidate {
    /// Use only a freshly obtained/revalidated target-scoped V2 view. A target
    /// mismatch closes this cache before existing prefix/payload pin checks.
    /// This grants no source permission, activation or effect authority.
    pub fn with_current_v2<T>(
        &mut self,
        current: VerifiedCurrentArtifactViewV2,
        consume: impl FnOnce(&[u8]) -> T,
    ) -> Result<T, PinnedCandidateLoadError> {
        if self.candidate.spec().manifest != current.pinned_spec().manifest {
            self.unavailable = true;
            return Err(PinnedCandidateLoadError::PinMismatch);
        }
        self.with_current(current.into_registry_view(), consume)
    }
}
