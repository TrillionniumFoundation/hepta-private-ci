//! Bounded read-only preparation from the sole publisher's original V2 bytes.

use super::*;
use crate::ArtifactManifest;
use crate::ValidatedArtifactManifestV2;

impl LearningArtifactOwnerService {
    /// Consume the original full V2 provenance and payload under an exact
    /// expected CURRENT head and complete compatibility registration.
    ///
    /// The host supplies its actual clock before and after I/O and bounded
    /// read-only preparation. Every durable CURRENT reread is followed by a
    /// fresh clock sample before the final in-memory eligibility checks. The
    /// consumer receives the time sampled after its preceding CURRENT reread.
    /// The shared owner borrow excludes publication and
    /// withdrawal installation through this service during the call. Missing or
    /// corrupt provenance fails closed, including legacy stores without it.
    ///
    /// This is not a selection, effect lock or FinalUse grant. The callback must
    /// only prepare immutable values; a later publisher, selector or inference
    /// owner must enforce its own authorization and reacquire CURRENT. Results
    /// are released only after the final live manifest and CURRENT checks.
    pub fn with_current_published_artifact_v1<T>(
        &self,
        expected: &ArtifactManifest,
        expected_registry_head: Digest32,
        maximum_payload_bytes: usize,
        mut host_clock: impl FnMut() -> Result<u64, ArtifactOwnerHostError>,
        consume: impl FnOnce(&ValidatedArtifactManifestV2, &[u8], u64) -> T,
    ) -> Result<T, LearningArtifactOwnerServiceError> {
        let started_at = host_clock()?;
        let current = self.current_registry_view(started_at)?;
        self.revalidate_current_registry_view(&current, started_at)?;
        if expected_registry_head.is_zero()
            || current.receipt().head_digest != expected_registry_head
            || current.registry().manifest(&expected.artifact_id) != Some(expected)
        {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        let (manifest, payload) = self.host.read_published_artifact_material_v1(
            &current,
            expected,
            maximum_payload_bytes,
        )?;
        let observed_at = host_clock()?;
        if observed_at < started_at {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        let prepared_at = self.validate_published_artifact_read_v1(
            &current,
            &manifest,
            observed_at,
            &mut host_clock,
        )?;
        let result = consume(&manifest, &payload, prepared_at);
        let checked_at = host_clock()?;
        if checked_at < prepared_at {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        self.validate_published_artifact_read_v1(&current, &manifest, checked_at, &mut host_clock)?;
        Ok(result)
    }

    fn validate_published_artifact_read_v1(
        &self,
        current: &VerifiedCurrentRegistryViewV1,
        manifest: &ValidatedArtifactManifestV2,
        now: u64,
        host_clock: &mut impl FnMut() -> Result<u64, ArtifactOwnerHostError>,
    ) -> Result<u64, LearningArtifactOwnerServiceError> {
        self.revalidate_current_registry_view(current, now)?;
        // revalidate_current_registry_view checks the live in-process owner
        // frontier and signer time. Reacquire the durable CURRENT as well;
        // an earlier view is never a fallback after file I/O or preparation.
        let refreshed = self.current_registry_view(now)?;
        // The durable reread may wait. Do not release a prepared value using
        // the timestamp sampled before that I/O.
        let refreshed_at = host_clock()?;
        if refreshed_at < now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        self.revalidate_current_registry_view(&refreshed, refreshed_at)?;
        if refreshed.receipt() != current.receipt()
            || refreshed.witness_digest() != current.witness_digest()
            || refreshed.trust_digest() != current.trust_digest()
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict.into());
        }
        let live = self
            .withdrawal_registry
            .admit_manifest(manifest.manifest.clone(), refreshed_at)
            .map_err(LearningArtifactOwnerServiceError::ArtifactManifest)?;
        if live != *manifest {
            return Err(ArtifactOwnerHostError::ManifestProvenanceMismatch.into());
        }
        Ok(refreshed_at)
    }
}
