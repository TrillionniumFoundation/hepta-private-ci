//! Verified provider evidence tied to the current final-request proof.
use codex_hepta_contracts::ProviderInvocationReceipt;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CanonicalSerializedContextV2;
use crate::CompiledContextV2;
use crate::ContextAttachmentV2;
use crate::ContextDeliveryReceiptV2;
use crate::ContextModelProfileV2;
use crate::ContextProviderDeliveryVerifierV2;
use crate::ProviderBoundDeliveryPreparationV2;
use crate::ProviderRequestProofErrorV2;
use crate::observe_delivery;

const VERIFIED_PROVIDER_DELIVERY_DOMAIN: &[u8] =
    b"hepta.context-provider-bound-verified-delivery.v2";

/// Combines owner-verified provider delivery with the exact preparation proof.
/// This receipt is evidence only and grants no authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct VerifiedProviderBoundDeliveryReceiptV2 {
    delivery: ContextDeliveryReceiptV2,
    preparation_digest: Digest32,
    wire_semantic_digest: Digest32,
    tokenization_receipt_digest: Digest32,
    receipt_digest: Digest32,
    authority: AuthorityPosture,
}

impl VerifiedProviderBoundDeliveryReceiptV2 {
    #[must_use]
    pub const fn delivery(&self) -> &ContextDeliveryReceiptV2 {
        &self.delivery
    }

    #[must_use]
    pub const fn receipt_digest(&self) -> Digest32 {
        self.receipt_digest
    }

    #[must_use]
    pub const fn preparation_digest(&self) -> Digest32 {
        self.preparation_digest
    }

    #[must_use]
    pub const fn authority(&self) -> AuthorityPosture {
        self.authority
    }

    pub fn validate_for(
        &self,
        preparation: &ProviderBoundDeliveryPreparationV2,
        compiled: &CompiledContextV2,
        canonical: &CanonicalSerializedContextV2,
        attachment: &ContextAttachmentV2,
        profile: &ContextModelProfileV2,
    ) -> Result<(), ProviderRequestProofErrorV2> {
        validate_preparation(preparation, compiled, canonical, attachment, profile)?;
        self.delivery.validate_for(
            preparation.context_preparation(),
            attachment,
            canonical.serialized_context(),
            profile,
        )?;
        let proof = preparation.final_request_proof();
        if self.delivery.provider_recorded_at_unix_ms() < proof.prepared_at_unix_ms() {
            return Err(ProviderRequestProofErrorV2::InvalidTime);
        }
        if self.preparation_digest != preparation.preparation_digest()
            || self.wire_semantic_digest != proof.wire_semantic_digest()
            || self.tokenization_receipt_digest != proof.tokenization().receipt_digest()
            || self.authority.grants_any()
            || self.receipt_digest != self.compute_digest()
        {
            return Err(ProviderRequestProofErrorV2::ReceiptMismatch);
        }
        Ok(())
    }

    fn compute_digest(&self) -> Digest32 {
        let mut bytes = VERIFIED_PROVIDER_DELIVERY_DOMAIN.to_vec();
        for digest in [
            self.delivery.receipt_digest(),
            self.preparation_digest,
            self.wire_semantic_digest,
            self.tokenization_receipt_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        Digest32::of_bytes(&bytes)
    }
}

fn validate_preparation(
    preparation: &ProviderBoundDeliveryPreparationV2,
    compiled: &CompiledContextV2,
    canonical: &CanonicalSerializedContextV2,
    attachment: &ContextAttachmentV2,
    profile: &ContextModelProfileV2,
) -> Result<(), ProviderRequestProofErrorV2> {
    canonical.validate_for(compiled, profile)?;
    preparation.validate_for(attachment, canonical.serialized_context(), profile)?;
    if preparation
        .final_request_proof()
        .canonical_context_coverage_digest()
        != canonical.coverage_digest()
    {
        return Err(ProviderRequestProofErrorV2::PreparationMismatch);
    }
    Ok(())
}

#[allow(clippy::too_many_arguments)]
pub fn observe_provider_bound_delivery_v2(
    preparation: &ProviderBoundDeliveryPreparationV2,
    compiled: &CompiledContextV2,
    canonical: &CanonicalSerializedContextV2,
    attachment: &ContextAttachmentV2,
    profile: &ContextModelProfileV2,
    delivery_id: StableId,
    provider_receipt: &ProviderInvocationReceipt,
    delivery_verifier: &impl ContextProviderDeliveryVerifierV2,
    observed_unix_ms: u64,
) -> Result<VerifiedProviderBoundDeliveryReceiptV2, ProviderRequestProofErrorV2> {
    validate_preparation(preparation, compiled, canonical, attachment, profile)?;
    let proof = preparation.final_request_proof();
    if provider_receipt
        .intent
        .binding
        .wire_semantic_sha256
        .as_str()
        != proof.wire_semantic_digest().to_string()
    {
        return Err(ProviderRequestProofErrorV2::FinalRequestMismatch);
    }
    let delivery = observe_delivery(
        preparation.context_preparation(),
        attachment,
        canonical.serialized_context(),
        profile,
        delivery_id,
        provider_receipt,
        delivery_verifier,
        observed_unix_ms,
    )?;
    let mut receipt = VerifiedProviderBoundDeliveryReceiptV2 {
        delivery,
        preparation_digest: preparation.preparation_digest(),
        wire_semantic_digest: proof.wire_semantic_digest(),
        tokenization_receipt_digest: proof.tokenization().receipt_digest(),
        receipt_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    receipt.receipt_digest = receipt.compute_digest();
    receipt.validate_for(preparation, compiled, canonical, attachment, profile)?;
    Ok(receipt)
}
