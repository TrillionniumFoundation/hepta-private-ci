//! Retain the authenticated CURRENT view's original clock and signer bounds.

use crate::CurrentRegistryValidityV1;

use super::ArtifactOwnerHostError;
use super::ArtifactOwnerVerifierV1;
use super::SignedCurrentArtifactHeadV1;

impl ArtifactOwnerVerifierV1 {
    pub(super) fn current_validity(
        &self,
        signed: &SignedCurrentArtifactHeadV1,
        verified_at: u64,
    ) -> Result<CurrentRegistryValidityV1, ArtifactOwnerHostError> {
        let signer = self
            .head_signers
            .get(&signed.witness.signer_id)
            .ok_or(ArtifactOwnerHostError::UnknownSigner)?;
        Ok(CurrentRegistryValidityV1::new(
            verified_at,
            signed.witness.expires_at.min(signer.expires_at),
            signer.revoked_at,
        ))
    }
}
