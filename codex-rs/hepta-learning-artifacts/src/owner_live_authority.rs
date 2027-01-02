//! Internal read-only authority retained from the original host.
//! This reuses its admitted trust, lease and existing locked file; it never
//! opens a store or creates a second writer and has no public constructor.

use std::path::PathBuf;
use std::sync::Arc;

use super::ArtifactOwnerHostError;
use super::ArtifactOwnerVerifierV1;
use super::LearningArtifactOwnerHost;
use super::RetainedArtifactOwnerFence;
use super::SignedArtifactWriterLeaseV1;
use super::verify_owner_file;
use super::verify_signer_context;
use crate::VerifiedCurrentRegistryViewV1;
use codex_hepta_types::Digest32;

#[derive(Debug)]
pub(crate) struct OriginalArtifactReadAuthorityV1 {
    verifier: ArtifactOwnerVerifierV1,
    lease: SignedArtifactWriterLeaseV1,
    writer_fence: Arc<RetainedArtifactOwnerFence>,
    writer_fence_path: PathBuf,
}

impl LearningArtifactOwnerHost {
    pub(crate) fn live_read_authority(&self) -> OriginalArtifactReadAuthorityV1 {
        OriginalArtifactReadAuthorityV1 {
            verifier: self.verifier.clone(),
            lease: self.lease.clone(),
            writer_fence: Arc::clone(&self.writer_fence),
            writer_fence_path: self.root.join("writer").join("owner.lock"),
        }
    }
}

impl OriginalArtifactReadAuthorityV1 {
    pub(crate) fn withdrawal_scope_digest(&self) -> Digest32 {
        self.verifier.trust.withdrawal_scope_digest
    }

    pub(crate) fn revalidate(
        &self,
        current: &VerifiedCurrentRegistryViewV1,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        verify_owner_file(&self.writer_fence.file, &self.writer_fence_path)?;
        self.verifier.verify_writer_lease(&self.lease, now)?;
        revalidate_retained_current_view(&self.verifier, current, now)
    }
}

// Shared with the original host's revalidation method. This exact check does
// not read CURRENT; the actual read and same-owner live-head check are separate.
pub(super) fn revalidate_retained_current_view(
    verifier: &ArtifactOwnerVerifierV1,
    view: &VerifiedCurrentRegistryViewV1,
    now: u64,
) -> Result<(), ArtifactOwnerHostError> {
    let signed = view.signed_head();
    if view.trust_digest() != verifier.trust_digest()
        || signed.withdrawal_scope_digest != verifier.trust.withdrawal_scope_digest
        || signed.binding != view.receipt().binding
        || signed.witness.head_digest != view.receipt().head_digest
    {
        return Err(ArtifactOwnerHostError::CurrentHeadContext);
    }
    let signer = verifier
        .head_signers
        .get(&signed.witness.signer_id)
        .ok_or(ArtifactOwnerHostError::UnknownSigner)?;
    verify_signer_context(
        signer,
        signed.witness.signing_key_digest,
        signed.witness.authority_epoch,
        signed.witness.issued_at,
        now,
        /*require_current*/ true,
    )?;
    if now > signed.witness.expires_at {
        return Err(ArtifactOwnerHostError::CurrentHeadExpired);
    }
    Ok(())
}
