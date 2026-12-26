//! Retained product-selection evidence and explicit versioned payloads.
use super::*;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductSelfEvolutionSelectionBindingV1 {
    pub qualification_evidence_digest: Digest32,
    pub qualification_publication_digest: Digest32,
    pub temporal_execution_digest: Digest32,
    pub candidate_binding_evidence_digest: Digest32,
}

/// Bind the unchanged V2 payload plus the independent evaluator's actual-byte
/// binding. Product-bound preparations require this version at admission.
pub fn selection_signing_payload_v3(
    receipt: &SelfEvolutionSelectionReceiptV1,
) -> Result<Vec<u8>, SelfEvolutionSelectionError> {
    let binding = receipt
        .product_qualification_binding
        .as_ref()
        .ok_or(SelfEvolutionSelectionError::CanonicalQualificationRequired)?;
    if binding.qualification_evidence_digest != receipt.qualification_evidence_digest
        || binding.qualification_publication_digest != receipt.qualification_publication_digest
    {
        return Err(SelfEvolutionSelectionError::BindingMismatch);
    }
    let mut bytes = b"hepta.intelligence-eval.self-evolution-selection.v3\0".to_vec();
    bytes.extend_from_slice(&selection_signing_payload_v2(receipt)?);
    for digest in [
        binding.qualification_evidence_digest,
        binding.qualification_publication_digest,
        binding.temporal_execution_digest,
        binding.candidate_binding_evidence_digest,
    ] {
        require_digest(digest)?;
        bytes.extend_from_slice(digest.as_array());
    }
    Ok(bytes)
}

impl VerifiedSelfEvolutionSelectionV1 {
    /// Recheck evidence against this admission's pinned trust and time bounds.
    /// Hosts with current trust must continue to use revalidate_current.
    pub fn validate_at(&self, now: u64) -> Result<(), SelfEvolutionSelectionError> {
        if now < self.admitted_at {
            return Err(SelfEvolutionSelectionError::BindingMismatch);
        }
        validate_retained_product_at(
            &self.receipt,
            self.product_qualification.as_deref(),
            self.candidate_binding.as_ref(),
            &self.evaluation_actors[0],
            now,
        )?;
        for actor in &self.evaluation_actors {
            verify_verified_role_separation(&self.selector, actor, now)?;
        }
        Ok(())
    }

    pub fn require_product_qualification(&self) -> Result<(), SelfEvolutionSelectionError> {
        let qualification = self
            .product_qualification
            .as_ref()
            .ok_or(SelfEvolutionSelectionError::CanonicalQualificationRequired)?;
        if self.candidate_binding.is_none() {
            return Err(SelfEvolutionSelectionError::CanonicalQualificationRequired);
        }
        product_selection::validate_product_binding(&self.receipt, qualification)
    }
}

impl VerifiedSelfEvolutionRollbackV1 {
    /// The rollback evaluator and selector remain live; historical generator
    /// and observer identities remain exclusions even after their expiry.
    pub fn validate_at(&self, now: u64) -> Result<(), SelfEvolutionSelectionError> {
        if now < self.admitted_at {
            return Err(SelfEvolutionSelectionError::BindingMismatch);
        }
        verify_rollback_evaluator(&self.selection, &self.evaluator, now)
    }
}

pub(super) fn validate_retained_product_at(
    receipt: &SelfEvolutionSelectionReceiptV1,
    qualification: Option<&ProductQualificationReceiptV1>,
    candidate_binding: Option<&VerifiedLearningEvidenceV1>,
    generator: &VerifiedLearningEvidenceV1,
    now: u64,
) -> Result<(), SelfEvolutionSelectionError> {
    match (
        qualification,
        candidate_binding,
        &receipt.product_qualification_binding,
    ) {
        (None, None, None) => Ok(()),
        (Some(qualification), Some(binding), Some(_)) => {
            product_selection::validate_product_binding(receipt, qualification)?;
            if binding.principal() != &qualification.evaluator {
                return Err(SelfEvolutionSelectionError::BindingMismatch);
            }
            verify_verified_role_separation(generator, binding, now)?;
            Ok(())
        }
        _ => Err(SelfEvolutionSelectionError::CanonicalQualificationRequired),
    }
}
