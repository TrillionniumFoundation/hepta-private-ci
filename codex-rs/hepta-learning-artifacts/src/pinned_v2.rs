//! Existing payload/cache lifecycle with an owner-issued full V2 dependency view.
use super::LoadedPinnedCandidate;
use super::PinnedCandidateLoadError;
use super::RevalidatingCandidate;
use super::load_pinned_candidate;
use crate::VerifiedCurrentArtifactViewV2;
use std::fs::File;

/// Read exact candidate bytes under the original owner's full dependency view.
/// The caller still owns file opening and fresh host-clock/permission checks.
pub fn load_pinned_candidate_v2(
    snapshot_file: File,
    payload_file: File,
    current: &VerifiedCurrentArtifactViewV2,
) -> Result<LoadedPinnedCandidate, PinnedCandidateLoadError> {
    load_pinned_candidate(snapshot_file, payload_file, current.pinned_spec())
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
